"""Actualización independiente, con última versión válida y primera detección por comuna."""
import gzip, json, os, re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from . import update as prov, las_condes as lc, santiago as stgo
from . import decretos, nunoa
import csv

ROOT=Path(__file__).resolve().parents[1]
STATE=ROOT/'.estado'
SOURCES={'Providencia':('datos.js','REGISTRO','calles.json.gz'),
         'Las Condes':('condes.js','CONDES','calles_lc.json.gz'),
         'Santiago':('santiago.js','SANTIAGO','calles_stgo.json.gz'),
         'Ñuñoa':('nunoa.js','NUNOA','calles_nunoa.json.gz')}

def key(c):
    return (c['date'], c['number'], c.get('address',''), c.get('unit',''))

def mark_seen(data,previous):
    # Corregir un número de calle no debe marcar el decreto como recién detectado.
    known={key(c):c.get('detected',previous['checked']) for c in previous.get('cases',[])}
    counts=Counter(key(c)[:2] for c in previous.get('cases',[]))
    current=Counter(key(c)[:2] for c in data['cases'])
    unique={k[:2]:day for k,day in known.items() if counts[k[:2]]==current[k[:2]]==1}
    for case in data['cases']:
        case['detected']=known.get(key(case),unique.get(key(case)[:2],data['checked']))

def validate(city,data,previous):
    if city == 'Ñuñoa':
        nunoa.validate(data,previous)
        return
    if city == 'Santiago':
        stgo.validate(data, datetime.fromisoformat(data['checked']).date(), previous)
        return
    cases=data['cases']
    floor=65 if city=='Providencia' else 10
    if len(cases)<floor or len(cases)<len(previous.get('cases',[]))*.95:
        raise ValueError('Caída de cobertura en '+city)
    if previous.get('cases') and cases[0]['date']<previous['cases'][0]['date']:
        raise ValueError('Retroceso de fecha en '+city)
    if city=='Las Condes':
        if not {f'2026-{n:02d}' for n in range(1,12)}.issubset(data['months']):
            raise ValueError('Faltan tablas de Las Condes')
    elif data['count']<140:raise ValueError('CSV de Providencia incompleto')
    if sum(bool(c['point']) for c in cases)<(60 if city=='Providencia' else 8):
        raise ValueError('Cobertura geográfica insuficiente')
    if data['count']!=len(cases)+len(data['other'])+sum(len(c['history']) for c in cases):
        raise ValueError('Revisar vinculación de actos')
    if any(c['date']>data['checked'] for c in cases):
        raise ValueError('Fecha de decreto futura')
    for c in cases:
        if c['point']:
            lat,lon=c['point']
            if not (-33.48<lat<-33.34 and -70.68<lon<-70.45):
                raise ValueError('Coordenada fuera de la zona cartográfica')

def previous_data(path,variable,cache):
    snapshot=json.loads(path.read_text(encoding='utf8').removeprefix('window.'+variable+'=').strip().rstrip(';')) if path.exists() else {}
    if cache and cache.is_file():
        try:
            saved=json.loads(cache.read_text(encoding='utf8'))
            if saved['checked']>=snapshot.get('checked',''):return saved
        except (OSError,ValueError,KeyError):pass
    return snapshot

def build(today,local=None,remember=True):
    updated=0
    for city,(file,variable,streets) in SOURCES.items():
        path=ROOT/'docs'/file
        cache=STATE/(file+'.json')
        old=previous_data(path,variable,cache if remember else None)
        index=None
        try:
            with gzip.open(ROOT/'scripts'/streets,'rt',encoding='utf8') as f:index=json.load(f)
            if city=='Providencia':
                raw=(local/'provi.csv').read_bytes() if local else prov.download()
                data=prov.parse(raw,today,index)
            elif city == 'Ñuñoa':
                if local:
                    with (local/'nunoa.csv').open(encoding='latin1',newline='') as rows:
                        data=nunoa.parse(csv.reader(rows,delimiter=';'),today,old)
                else:
                    data=nunoa.fetch(today,old)
            elif city == 'Santiago':
                if local:
                    tables = {y: ((local/f'stgo{y}.csv').read_bytes(), None)
                              for y in (today.year-1, today.year)}
                    data = stgo.parse(tables, today, index)
                else:
                    data = stgo.fetch(today, index, old)
            else:
                def get(url):
                    if not local:return lc.download(url)
                    if url==lc.INDEX:return (local/'lc/index.html').read_bytes()
                    return (local/'lc'/url.rsplit('/',1)[1]).read_bytes()
                data=lc.fetch(today,index,old,get)
            decretos.restore(city,data,old,index)
            validate(city,data,old)
            mark_seen(data,old)
            updated+=1
        except (OSError,ValueError,KeyError,IndexError,csv.Error) as exc:
            if local or not old:raise
            print(f'::warning::{city}: consulta fallida ({type(exc).__name__}). Se conserva la última versión válida del {old["checked"]}.')
            data=dict(old,stale=True)
            if city == 'Santiago':
                print('MU308:', str(exc).splitlines()[0][:180])
                stgo.trim(data, today)
            if index is not None:
                decretos.restore(city,data,old,index)
        if index is not None and not local:
            # Una lectura de PDF nunca debe impedir la publicación de las tablas.
            enriched=dict(data,cases=[dict(c) for c in data['cases']])
            try:
                pending=enriched['cases']
                if city == 'Ñuñoa':
                    enriched['other']=[dict(e) for e in data['other']]
                    pending=pending+enriched['other']
                decretos.scan(city,pending,index,STATE/(file+'.pdf.json') if remember else None)
                if city == 'Ñuñoa':
                    nunoa.link(enriched)
                validate(city,enriched,data)
                data=enriched
            except (OSError,ValueError,KeyError,IndexError) as exc:
                print(f'::warning::{city}: revisión de PDF incompleta ({type(exc).__name__}).')
        print(city,'direcciones con respaldo PDF:',sum('addressProof' in c for c in data['cases']))
        encoded=json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
        path.write_text('window.'+variable+'='+encoded+';\n',encoding='utf8')
        if remember:
            STATE.mkdir(exist_ok=True)
            cache.write_text(encoded,encoding='utf8')
        print(city,data['checked'],len(data['cases']),'clausuras,',len({c['address'] for c in data['cases'] if c['point']}),'direcciones ubicadas')
    if not updated:raise RuntimeError('Ninguna fuente respondió. Se conserva el sitio publicado.')

def version_assets(folder):
    """Evita mezclar los datos de una publicación con scripts de otra en Pages."""
    page = folder / 'index.html'
    def version(match):
        path = match['path']
        digest = sha256((folder / path).read_bytes()).hexdigest()[:16]
        return f'{match["attr"]}="{path}?v={digest}"'
    html = re.sub(r'(?P<attr>src|href)="(?P<path>[\w.-]+\.(?:js|css))(?:\?v=[a-f0-9]+)?"',
                  version, page.read_text(encoding='utf8'))
    page.write_text(html, encoding='utf8')

if __name__=='__main__':
    build(datetime.now(ZoneInfo('America/Santiago')).date())
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        version_assets(ROOT / 'docs')
