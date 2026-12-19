"""Descarga y valida el CSV municipal. Sin dependencias externas en Python 3.11+."""
from pathlib import Path
from datetime import datetime, date
from zoneinfo import ZoneInfo
import csv, gzip, json, re, io, time, sys, unicodedata, urllib.request, math
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
CSV='https://transparencia.providencia.cl/tabla/export/10402?exportType=csv'
START=2026

def clean(s):
    return ' '.join(s.split())

def fold(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.upper()) if not unicodedata.combining(c))

def streetkey(s):
    s=clean(re.sub(r'^(?:(?:CALLE|AVENIDA|AVDA|AVEDA|AV|DR|DOCTOR)\b\.?\s*)+', '',fold(s)))
    return {'GUARDA VIEJA':'GUARDIA VIEJA','MABUEL BARROS BRGONO':'MANUEL BARROS BORGONO',
            'PEDO DE VALDIVIA':'PEDRO DE VALDIVIA','PIONONO':'PIO NONO'}.get(s,s)

def locate(index,key,num):
    """No se asignan centros de calles ni coordenadas aleatorias."""
    pts=index.get(key,[])
    n=int(num)
    def pos(p):return p[1:]
    def dist(a,b):return math.hypot((a[1]-b[1])*111100,(a[2]-b[2])*92800)
    for candidate in (num,str(n),'0'+str(n)):
        subset=[p for p in pts if p[0]==candidate]
        if subset:
            if any(dist(subset[0],p)>120 for p in subset):return None,'pendiente'
            return pos(subset[0]),'numeración' if num==candidate else 'aproximada'
    same=[p for p in pts if p[0].startswith('0')==num.startswith('0')]
    if num.startswith('0') and any(int(p[0])<n for p in same) and any(int(p[0])>n for p in same):pts=same
    for parity in (True,False):
        s=[p for p in pts if not parity or int(p[0])%2==n%2]
        lo=max((p for p in s if int(p[0])<n),key=lambda p:int(p[0]),default=None)
        hi=min((p for p in s if int(p[0])>n),key=lambda p:int(p[0]),default=None)
        if lo and hi and int(hi[0])-int(lo[0])<=210 and dist(lo,hi)<235:
            frac=(n-int(lo[0]))/(int(hi[0])-int(lo[0]))
            return [round(x+(y-x)*frac,6) for x,y in zip(pos(lo),pos(hi))],'interpolada'
    if pts:
        near=min(pts,key=lambda p:abs(int(p[0])-n))
        if abs(int(near[0])-n)<=60:return pos(near),'aproximada'
    return None,'pendiente'

NAMES={'PIO NONO':'Pío Nono','ELIODORO YANEZ':'Av. Eliodoro Yáñez','MANUEL BARROS BORGONO':'Dr. Manuel Barros Borgoño',
       'NORMANDIA':'Normandía','CREDITO':'Crédito','CAUPOLICAN':'Caupolicán','ANDRES BELLO':'Av. Andrés Bello',
       'PROVIDENCIA':'Av. Providencia','NUEVA PROVIDENCIA':'Av. Nueva Providencia',
       'PEDRO DE VALDIVIA NORTE':'Av. Pedro de Valdivia Norte','PEDRO DE VALDIVIA':'Av. Pedro de Valdivia',
       'SALVADOR':'Av. Salvador','GENERAL BUSTAMANTE':'Av. General Bustamante','MANUEL MONTT':'Av. Manuel Montt'}

def address(d,uid):
    # Datos faltantes del extracto cotejados en el PDF firmado.
    if uid=='2026-871':d='ubicado en AVDA. ELIODORO YAÑEZ N°1649, OFICINA 608'
    m=re.search(r'\bubicad[oa]s?\s+(?:en\s+)?([A-ZÁÉÍÓÚÑÜ .\-]{2,60}?)\s*(?:N[º°.]?\s*|#\s*|\s)(\d{1,5})\b',d,re.I)
    if not m:return '','','',''
    key=streetkey(m[1]);num=m[2]
    if uid=='2026-720' and num=='0101':key='PEDRO DE VALDIVIA NORTE'
    title=NAMES.get(key,key.title().replace(' De ',' de '))
    u=re.match(r'[, .]*(OFICINA|OFIICNA|OF\.?|LOCAL|DEPARTAMENTO|DEPTO\.?|PISO|BODEGA)\s*(?:N[º°.])?\s*(-?[0-9]+(?:-?[A-Z])?)\b',d[m.end():],re.I)
    unit=''
    if u:
        kind=u[1].upper()
        unit=('Oficina' if kind.startswith('OF') else 'Depto.' if kind.startswith('DEP') else kind.title())+' '+u[2]
        tower=re.match(r'[, ]*TORRE\s+([A-Z0-9]{1,3})\b',d[m.end()+u.end():],re.I)
        if tower:unit+=', torre '+tower[1]
    return key,num,title+' '+num,unit

def giro(d):
    m=re.search(r'\b(?:giro|grio)\s+es\s+(.+?)(?=,?\s+(?:de propied|ubicad|de la sociedad|de la empresa|perteneciente))',d,re.I)
    if not m:
        m=re.search(r'ROL N[°º]?[\d\- ]+,?\s*([a-záéíóúñü ]+?),\s*corresp',d,re.I)
        if not m:return ''
    val=clean(m[1].strip(' ,.-')).replace(' ,',',')
    if re.search(r'\b(?:rut|don|doña|propiedad|spa|ltda)\b',val,re.I) or len(val)>210:return ''
    return val.capitalize().replace('Admistrativa','Administrativa').replace('admistrativa','administrativa').replace('Clinica','Clínica').replace('elaoración','elaboración').replace('procedimeintos','procedimientos').replace('procedimentos','procedimientos')

def reason(d):
    t=fold(d)
    if 'MORA EN' in t or 'NO PAGO' in t or 'EN MORA DESDE' in t:return 'Falta de pago de patente'
    if 'SIN AUTORIZACION MUNICIPAL' in t.replace('MUNICPIAL','MUNICIPAL'):return 'Funcionamiento sin autorización municipal'
    if 'SIN AUTORIZACION' in t:return 'Funcionamiento sin autorización'
    if 'SIN PATENTE' in t:return 'Funcionamiento sin patente'
    if 'ACCESIBILIDAD' in t:return 'Mención de accesibilidad. Revisar decreto'
    if 'RECEPCION DEFINITIVA' in t:return 'Mención de recepción definitiva. Revisar decreto'
    return 'Consultar el decreto original'

def event_type(t):
    if t.startswith(('CLAUSURESE','CLAUSURASE','CLAUSURA DEL','ORDENASE LA CLAUSURA')):return 'Clausura'
    if t.startswith(('SUSTIT','RECTIFI','MODIFI')):return 'Modificación'
    if 'ALZAMIENTO TEMPORAL' in t:return 'Alzamiento temporal'
    if 'ALZAMIENTO PARCIAL' in t:return 'Alzamiento parcial'
    if t.startswith(('ALZASE','ALCESE')) or 'ALZAMIENTO' in t:return 'Alzamiento'
    return 'Otro acto'

def reference(t,year,uid):
    if uid=='2026-1383':return '2026-412'
    if uid=='2026-1117':return '2026-572'
    match=re.search(r'DECRETO\s+(?:ALCAL\w+\s+)?EX\.?\s*(?:N[°º.]?\s*)?(\d{1,2}\.\s?\d{3}|\d{1,5})\b([^,;]{0,48})',t)
    if match:
        number=re.sub(r'\D','',match[1])
        y=re.search(r'\b(20\d\d)\b',match[2])
        if y:return y[1]+'-'+number
    return ''

def parse(data,today,index):
    events=[]; bad=0
    for r in csv.reader(io.StringIO(data.decode('utf-8-sig')),delimiter=';'):
        if not r:continue
        if len(r)<13:
            if r[0].strip().isdigit() and int(r[0])>=START:raise ValueError('Esquema no reconocido')
            continue
        try:dt=datetime.strptime(clean(r[5]).replace('.','-').replace('/','-'),'%d-%m-%Y').date()
        except ValueError:
            if r[0].strip().isdigit() and int(r[0])>=START:bad+=1
            continue
        if dt.year<START:continue
        num=re.sub(r'\D','',r[4])
        if not num or not clean(r[10]):bad+=1;continue
        uid=str(dt.year)+'-'+str(int(num))
        d=clean(r[10]);t=fold(d)
        kind='Alzamiento parcial' if uid=='2026-741' else event_type(t)
        url=r[11].strip().replace('http://','https://')
        if not re.match(r'https://(?:firma|transparencia|www)\.providencia\.cl/',url):url=''
        ev=dict(number=str(int(num)),date=dt.isoformat(),kind=kind,url=url)
        try:ev['published']=datetime.strptime(clean(r[6]).replace('.','-').replace('/','-'),'%d-%m-%Y').date().isoformat()
        except ValueError:ev['published']=None
        if ev['published'] and ev['published']<ev['date']:ev['published']=None
        if kind=='Clausura':
            key,n,addr,unit=address(d,uid)
            xy,prec=locate(index,key,n) if n else (None,'pendiente')
            ev.update(address=addr,unit=unit,point=xy,precision=prec,trade=giro(d),reason=reason(d),history=[])
        else:ev['ref']=reference(t,dt.year,uid)
        events.append((uid,ev))
    if bad:raise ValueError(f'{bad} filas recientes ilegibles. No se reemplaza la versión anterior.')
    return summarize(events,today)

def summarize(events,today):
    events.sort(key=lambda a:(a[1]['date'],int(a[1]['number'])),reverse=True)
    cases=[e for _,e in events if e['kind']=='Clausura']
    by_id=defaultdict(list)
    for uid,e in events:by_id[uid].append(e)
    extra=[]
    for uid,e in events:
        if e['kind']=='Clausura':continue
        ref=e['ref']; seen=set()
        while ref and ref not in seen and len(by_id[ref])==1:
            seen.add(ref)
            parent=by_id[ref][0]
            if parent['date']>e['date']:break
            if parent['kind']=='Clausura':
                parent['history'].append(e)
                break
            ref=parent.get('ref')
        else:
            extra.append(e); continue
        if parent['date']>e['date']:extra.append(e)
    return dict(checked=today.isoformat(),count=len(events),cases=cases,other=extra)

def download():
    for attempt in range(3):
        try:
            req=urllib.request.Request(CSV,headers={'User-Agent':'RadarProvidencia/1.0 (consulta diaria de transparencia municipal)'})
            with urllib.request.urlopen(req,timeout=70) as res:
                data=res.read(30_000_000)
            if len(data)<10000 or b'<html' in data[:500].lower():raise ValueError('Respuesta inválida del portal')
            return data
        except (OSError,ValueError):
            if attempt==2:raise
            time.sleep(5*(attempt+1))

def write(data):
    path=ROOT/'docs/datos.js'
    prefix='window.REGISTRO='
    if data['count']<140 or len(data['cases'])<65 or sum(bool(c['point']) for c in data['cases'])<60:
        raise ValueError('Cobertura insuficiente. Se conserva la última versión.')
    if path.exists():
        old=json.loads(path.read_text(encoding='utf8').removeprefix(prefix).strip().rstrip(';'))
        if data['count']<old['count']*.95 or data['cases'][0]['date']<old['cases'][0]['date']:
            raise ValueError('El registro retrocedió. Revisar el CSV antes de publicar.')
    tmp=path.with_suffix('.tmp')
    tmp.write_text(prefix+json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+';\n',encoding='utf8')
    tmp.replace(path)
    print(data['checked'],data['count'],'actos,',len(data['cases']),'clausuras,',len(data['other']),'otros actos sin vincular.')

if __name__=='__main__':
    with gzip.open(ROOT/'scripts/calles.json.gz','rt',encoding='utf8') as f:index=json.load(f)
    raw=Path(sys.argv[1]).read_bytes() if len(sys.argv)>1 else download()
    write(parse(raw,datetime.now(ZoneInfo('America/Santiago')).date(),index))
