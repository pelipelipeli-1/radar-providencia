"""Lector de decretos alcaldicios de patentes de Las Condes. Solo biblioteca estándar."""
import re
from html.parser import HTMLParser
from datetime import datetime
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from time import sleep
from .update import START, address, clean, fold, giro, locate, reason, summarize

PORTAL = 'https://transparencia.lascondes.cl/transparencia/'
INDEX = PORTAL + 'actos_permisos_comerciales.html'
DIRECTORY = PORTAL + 'dec-alcaldicios-patentes/'
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
VALID_PDF = re.compile(r'https://(?:archivos|transparencia|www)\.lascondes\.cl/[^\s"<>]+\.pdf(?:\?[^\s"<>]*)?$',re.I)
STREETS = {
    'LAS CONDES':'Av. Las Condes', 'RIO GUADIANA':'Río Guadiana',
    'VITAL APOQUINDO':'Vital Apoquindo', 'APOQUINDO':'Av. Apoquindo',
    'PRESIDENTE RIESCO':'Av. Presidente Riesco','FRANCISCO BILBAO':'Av. Francisco Bilbao',
    'AUGUSTO LEGUIA SUR':'Augusto Leguía Sur','CERRO EL PLOMO':'Cerro El Plomo',
}

class Tables(HTMLParser):
    """Separa el contenido visible de las celdas y conserva sus enlaces."""
    def __init__(self,raw):
        super().__init__()
        self.links=[]
        self.rows=[]
        self.row=None
        self.cell=None
        self.feed(raw.decode('utf-8-sig'))
        self.close()

    def handle_starttag(self,tag,attrs):
        if tag=='tr':
            self.row=[]
            self.cell=None
        elif tag in ('td','th') and self.row is not None:
            self.cell=['','']
            self.row.append(self.cell)
        elif tag=='a':
            href=dict(attrs).get('href') or ''
            self.links.append(href)
            if self.cell is not None:self.cell[1]=href
        elif tag=='br' and self.cell is not None:self.cell[0]+=' '

    def handle_data(self,data):
        if self.cell is not None:self.cell[0]+=data

    def handle_endtag(self,tag):
        if tag in ('td','th'):self.cell=None
        if tag=='tr' and self.row is not None:
            self.rows.append([(clean(c),u) for c,u in self.row])
            self.row=None
            self.cell=None

def months(raw, today):
    found=set()
    for link in Tables(raw).links:
        url=urljoin(INDEX,link)
        if not url.startswith(DIRECTORY):continue
        m=re.fullmatch(r'(20\d\d)_([a-z]+)\.html',url[len(DIRECTORY):])
        if not m or m[2] not in MONTHS:continue
        period=(int(m[1]),MONTHS.index(m[2])+1)
        if (START,1)<=period<=(today.year,today.month):found.add(period)
    if not found:raise ValueError('El índice no contiene meses de decretos vigentes')
    return found

def iso(s):
    for fmt in ['%d-%m-%y','%d-%m-%Y']:
        try:return datetime.strptime(s.replace('/','-').replace('.','-'),fmt).date().isoformat()
        except ValueError:pass
    raise ValueError('Fecha no reconocida en el decreto')

def classify(text):
    # A veces el campo «Denominación» dice PATENTE DE ALCOHOLES incluso en una orden de clausura.
    t=fold(text)
    if 'CLAUSUR' not in t:return None
    if re.search(r'^(?:ALZASE|ALCESE|LEVANTASE|DEJASE SIN EFECTO)|\b(?:ALZAMIENTO|LEVANTAMIENTO) (?:TEMPORAL |PARCIAL )?DE (?:LA )?CLAUSURA',t):
        if t.startswith(('RECHAZ','DENIEG','NO HA LUGAR')):return 'Otro acto'
        if 'TEMPORAL' in t or 'PROVISORI' in t:return 'Alzamiento temporal'
        if 'PARCIAL' in t:return 'Alzamiento parcial'
        return 'Alzamiento'
    if t.startswith(('RECTIFI','MODIFI','SUSTIT')):return 'Modificación'
    if t.startswith(('CLAUSURESE','CLAUSURASE','ORDENASE LA CLAUSURA','DISPONESE LA CLAUSURA')):return 'Clausura'
    if re.search(r'^(?:PROCEDASE|PROCESASE|ORDENASE|DISPONESE)\b.*?\b(?:A|PARA) LA CLAUSURA\b',t):return 'Clausura'
    return 'Otro acto'

def trade(text):
    m=re.search(r'(?:EL\s*)?GIRO\b\s*:?\s*(.+?)(?=,?\s+UBICAD[OA]\b)',text,re.I)
    if not m:return ''
    # No se incluye el segmento que identifica al titular.
    return giro('cuyo giro es '+m[1]+', ubicado').replace('Mimercado','Minimercado').replace('bebidad','bebidas')

def read_month(raw,year,month):
    rows=Tables(raw).rows
    events=[]
    header=False
    nrows=0
    for row in rows:
        cols=[v for v,_ in row]
        if len(row)>=13 and fold(cols[5])=='NUMERO ACTO' and 'DESCRIPCION' in fold(cols[11]):
            header=True
            continue
        if not header or not cols or cols[0]!=str(year):continue
        if len(row)<13:raise ValueError('Estructura de tabla incompleta')
        if fold(cols[1])!=MONTHS[month-1].upper():raise ValueError('Mes inesperado')
        nrows+=1
        desc=cols[11]
        kind=classify(desc)
        if not kind:continue
        num=cols[5].replace('.','')
        if not num.isdigit():raise ValueError('Número de decreto inválido')
        day=iso(cols[6])
        if not day.startswith(f'{year}-{month:02d}-'):raise ValueError('Fecha de decreto fuera del mes')
        try:published=iso(cols[7])
        except ValueError:published=None
        if published and published<day:published=None
        url=urljoin(DIRECTORY,row[12][1]).replace('http://','https://')
        uid=f'{year}-{int(num)}'
        ev=dict(number=str(int(num)),date=day,published=published,kind=kind,
                url=url if VALID_PDF.fullmatch(url) else '',
                source=DIRECTORY+f'{year}_{MONTHS[month-1]}.html')
        if kind=='Clausura':
            # No aplicar correcciones específicas de Providencia a decretos homónimos.
            key,n,addr,unit=address(desc,'lc-'+uid)
            if key in STREETS:addr=STREETS[key]+' '+n
            ev.update(key=key,num=n,address=addr,unit=unit,trade=trade(desc),reason=reason(desc),history=[])
        else:
            ref=re.search(r'DECRETO (?:ALCALDICIO )?(?:EXENTO )?N[°º.]?\s*([0-9.]+)\s+DE[L]?\s+[^,;]{0,30}?(20\d\d)\b',fold(desc))
            ev['ref']=ref[2]+'-'+ref[1].replace('.','') if ref else ''
        events.append((uid,ev))
    if not header or not nrows:raise ValueError('Sin tabla válida para '+str((year,month)))
    return events

def download(url):
    if url!=INDEX and not re.fullmatch(re.escape(DIRECTORY)+r'20\d\d_[a-z]+\.html',url):
        raise ValueError('URL municipal no válida')
    for attempt in range(2):
        try:
            req=Request(url,headers={'User-Agent':'RadarUrbano/2.0 (consulta diaria de decretos municipales)'})
            with urlopen(req,timeout=15) as res:
                if not res.geturl().startswith(PORTAL):raise ValueError('Redirección inesperada')
                return res.read(4_000_000)
        except OSError:
            if attempt:raise
            sleep(1)

def fetch(today,index,previous=None,get=download):
    # Al cambio de año se siguen revisando los meses anteriores ya descubiertos.
    periods=months(get(INDEX),today)
    for old_month in (previous or {}).get('months',[]):
        year,month=map(int,old_month.split('-'))
        if START<=year<=today.year and 1<=month<=12:periods.add((year,month))
    events={}
    for year,month in sorted(periods):
        url=DIRECTORY+f'{year}_{MONTHS[month-1]}.html'
        for uid,ev in read_month(get(url),year,month):
            if uid in events and events[uid]!=ev:raise ValueError('Conflicto de decretos '+uid)
            events[uid]=ev
    for ev in events.values():
        if ev['kind']=='Clausura':
            key,n=ev.pop('key'),ev.pop('num')
            ev['point'],ev['precision']=locate(index,key,n) if n else (None,'pendiente')
    out=summarize(list(events.items()),today)
    out['months']=[f'{year}-{month:02d}' for year,month in sorted(periods)]
    return out
