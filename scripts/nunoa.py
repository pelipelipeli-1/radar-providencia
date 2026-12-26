"""MU186: serie mensual Decretos Histórico de Transparencia Activa desde 2026."""
from datetime import datetime
import re
import unicodedata

from . import portal_santiago as portal
from .update import clean, fold, locate, streetkey

ORG = b'MU186'
FIRST_PAGE = 62170389  # Enero de 2026. Las futuras tablas se descubren por su ruta.
START = '2026-01-01'
DIRECTORY = 'https://www.portaltransparencia.cl/PortalPdT/directorio-de-organismos-regulados/?org=MU186'
MONTHS = 'ENERO FEBRERO MARZO ABRIL MAYO JUNIO JULIO AGOSTO SEPTIEMBRE OCTUBRE NOVIEMBRE DICIEMBRE'.split()
PATH = re.compile(r'ACTOS Y RESOLUCIONES CON EFECTOS SOBRE TERCEROS/DECRETOS HISTORICO/'
                  r'DECRETOS (20\d\d)/([A-Z]+)(?: \1)?')
# El portal publica HTTP en este servidor. Aceptar solo los formatos municipales
# comprobados, sin credenciales, parámetros, fragmentos ni redirecciones.
PDF = re.compile(r'https?://sidi\.nunoa\.cl/(?:Decretos|transparencia/(?:admun/)?)'
                 r'(20\d{2})/(?:Decreto_)?(\d{1,6})\.pdf')
ORDER = re.compile(r'^(?:(?:CLAUSURASE|CLAUSURESE|CLUSURASE|CLAUSURA Y PROHIBASE)\b'
                   r'|(?:ORDENESE|ORDENASE|DISPONESE|DECRETASE) LA CLAUSURA\b)')

# Fecha y folio del acto -> fecha y folio de las órdenes citadas en su PDF.
# Una misma alza puede referirse a varias unidades. () indica que los antecedentes
# son anteriores a 2026. No se vincula por dirección ni por similitud de nombres.
REVIEWED = {
    '2026-11-19/2834': ('2026-08-03/1900',),
    '2026-10-19/2526': ('2026-05-12/1183',),
    '2026-10-16/2521': (),
    '2026-09-30/2396': ('2026-09-02/2169',),
    '2026-09-30/2392': ('2026-09-03/2187',),
    '2026-09-30/2391': ('2026-09-09/2239',),
    '2026-09-11/2272': ('2026-08-24/2077',),
    '2026-09-10/2260': ('2026-08-03/1900',),
    '2026-09-09/2238': ('2026-06-30/1608',),
    '2026-08-25/2098': ('2026-05-12/1183',),
    '2026-08-14/2007': ('2026-06-30/1608',),
    '2026-08-07/1953': ('2026-06-19/1541',),
    '2026-07-30/1873': ('2026-07-01/1613',),
    '2026-07-14/1750': ('2026-06-08/1438',),
    '2026-07-14/1747': (),
    '2026-07-01/1614': ('2026-06-08/1438',),
    '2026-06-19/1543': ('2026-05-13/1212',),
    '2026-06-19/1540': ('2026-03-27/822',),  # Fecha y numeración discordantes. Aviso en ficha.
    '2026-06-18/1529': (),
    '2026-06-18/1528': ('2026-05-13/1213',),
    '2026-05-20/1280': ('2026-04-27/1057',),
    '2026-05-15/1232': ('2026-04-25/1051','2026-04-27/1064','2026-04-27/1065'),
    '2026-04-02/861': ('2026-03-27/820',),
    '2026-03-09/634': (),
    '2026-03-03/588': ('2026-02-10/411',),
    '2026-02-18/490': (),
    '2026-02-10/410': (),
    '2026-02-06/371': (),
    '2026-02-05/357': (),
    '2026-01-09/52': (),
    '2026-01-07/34': (),
}


def valid_link(event):
    match = PDF.fullmatch(event.get('url', ''))
    return bool(match and match[1] == event['date'][:4] and str(int(match[2])) == event['number'])


def classify(description):
    t = fold(clean(description))
    if ORDER.match(t) and not re.search(r'\b(?:SOLICITUD|ALZAMIENTO|SIN EFECTO|SUSPENDE)\b', t):
        if re.search(r'\b(?:ACTIVIDAD|ESTABLECIMIENTO|COMERCIO|LOCAL|FUNCIONAMIENTO|COMERCIAL|GIRO|PATENTE)\b', t):
            return 'Clausura'
    if t.startswith(('ALCESE ', 'ALZASE ', 'EXTIENDASE EL ALCESE ', 'LEVANTESE ')):
        if 'CLAUSUR' not in t and not t.startswith('ALCESE EN FORMA '):
            return None
        if 'PARCIAL' in t:
            return 'Alzamiento parcial'
        if 'TEMPORAL' in t or 'PROVISORI' in t:
            return 'Alzamiento temporal'
        if 'DEFINITIV' in t or 'CLAUSUR' in t:
            return 'Alzamiento'
    if 'CLAUSUR' in t:
        if t.startswith(('DEJESE SIN EFECTO', 'DEJASE SIN EFECTO')) and 'ALZAMIENTO' not in t:
            return 'Alzamiento'
        if t.startswith(('SUSPENDASE LA CLAUSURA', 'SUSPENDE LA CLAUSURA')):
            return 'Suspensión'
        return 'Otro acto'
    return None


def key(event):
    return event['date'] + '/' + event['number']


def actions(data):
    # Deduplicar los actos que se muestran en más de una ficha.
    acts = {key(a): a for c in data.get('cases', []) for a in c['history']}
    acts.update({key(a): a for a in data.get('other', [])})
    return acts


def link(data, old=None):
    prior = actions(old or {})
    events = actions(data)
    orders = {key(c): c for c in data['cases']}
    for order in orders.values():
        order['history'] = []
    data['other'] = []
    for uid, act in sorted(events.items(), reverse=True):
        previous = prior.get(uid)
        if uid in REVIEWED:
            act['targets'] = list(REVIEWED[uid])
        elif (previous and previous['url'] == act['url'] and previous['kind'] == act['kind']
              and 'targets' in previous and 'targets' not in act):
            act['targets'] = previous['targets']
        parents = act.get('targets', [])
        if not parents or any(k not in orders or k[:10] > act['date'] for k in parents):
            data['other'].append(act)
            continue
        for parent in parents:
            orders[parent]['history'].append(act)
    data['count'] = len(orders) + len(events)


def parse(records, today, old=None):
    months, events = set(), {}
    for row in records:
        if (row[4] != 'MU186' or row[3] != 'Municipalidad de Ñuñoa'
                or fold(row[19]) != 'SI' or row[9].upper() != 'DECRETO'):
            continue
        path = PATH.fullmatch(fold(clean(row[2])))
        if not path or not 2026 <= int(path[1]) <= today.year:
            continue
        if not row[0].isdigit() or path[2] not in MONTHS:
            raise ValueError('Tabla mensual desconocida de Ñuñoa')
        month = f'{path[1]}-{MONTHS.index(path[2])+1:02}'
        months.add(month)
        kind = classify(row[17])
        if not kind or not row[11].isdigit():
            continue
        day = datetime.strptime(row[12].split(' ')[0], '%Y/%m/%d').date()
        if day.year != int(path[1]) or row[6] != path[1] or day > today:
            continue
        number = str(int(row[11]))
        try:
            published = datetime.strptime(row[13].split(' ')[0], '%Y/%m/%d').date()
            publication = published.isoformat() if day <= published <= today else None
        except ValueError:
            publication = None
        match = re.search(r"""href\s*=\s*['"]?([^'"\s<>]+)""", row[18], re.I)
        event = dict(number=number, date=day.isoformat(), published=publication, kind=kind,
                     source=DIRECTORY+'&pagina='+row[0], url=match[1] if match else '')
        if not valid_link(event):
            event['url'] = ''
        if kind == 'Clausura':
            event.update(address='', unit='', trade='', reason='Consultar el decreto original',
                         precision='pendiente', point=None, history=[])
        uid = (day.year, number)
        if uid in events:
            prior = events[uid]
            if any(prior[k] != event[k] for k in ('kind', 'date', 'url')):
                raise ValueError('Dos decretos de Ñuñoa con folio incompatible')
            continue
        events[uid] = event
    ordered = sorted(events.values(), key=lambda c: (c['date'], int(c['number'])), reverse=True)
    data = dict(checked=today.isoformat(), months=sorted(months),
                cases=[e for e in ordered if e['kind'] == 'Clausura'],
                other=[e for e in ordered if e['kind'] != 'Clausura'])
    link(data, old)
    return data


def validate(data, previous):
    known = set(previous.get('months', []))
    if not {'2026-01','2026-11'}.union(known).issubset(data['months']):
        raise ValueError('Faltan tablas históricas de Ñuñoa')
    cases = data['cases']
    events = actions(data)
    keys = {key(c) for c in cases}
    if (not cases or len(keys) != len(cases) or len(keys) + len(events) != data['count']
            or not {key(c) for c in previous.get('cases', [])}.issubset(keys)
            or not set(actions(previous)).issubset(events)):
        raise ValueError('Retroceso o duplicación de decretos de Ñuñoa')
    for e in [*cases, *events.values()]:
        if not START <= e['date'] <= data['checked'] or (e['url'] and not valid_link(e)):
            raise ValueError('Fecha o enlace inválido de Ñuñoa')
    for c in cases:
        if c['point']:
            lat, lon = c['point']
            if not c['address'] or not (-33.476 < lat < -33.432 and -70.633 < lon < -70.569):
                raise ValueError('Coordenada ajena a Ñuñoa')
        if any(key(c) not in a['targets'] or c['date'] > a['date'] for a in c['history']):
            raise ValueError('Vinculación inconsistente de Ñuñoa')


def fetch(today, old):
    catalog = portal.Catalogue()
    if (old.get('catalogVersion') == catalog.version and old['checked'] <= today.isoformat()
            and old['checked'][:4] == str(today.year)):
        print('MU186: catálogo sin cambios.')
        return dict(old, checked=today.isoformat(), stale=False)
    data = parse(portal.municipality(catalog, ORG, FIRST_PAGE), today, old)
    data['catalogVersion'] = catalog.version
    print('MU186: tablas mensuales hasta', data['months'][-1] if data['months'] else 'sin datos')
    return data


# No inferir domicilio a partir de la razón social ni de los datos del representante.
HEADER = re.compile(r'\bDECRETO\s+N[°O"*.?%: ]{1,6}(\d{1,6})\s*/\s*(20\d\d)\b')
MARK = r'(?:N[°O"*.?%: ]{1,5}|#\s*)'
PLACE = re.compile(
    r'\b(?:UBICAD[AO] EN |EN (?=(?:CALLE|AVDA|AVENIDA|AV)\b))'
    r'(?P<street>[A-Z .\'-]{2,55}?) '+MARK+r'(?P<num>\d{1,5})(?P<suffix>-[A-Z])?(?![\w/-]|\.\d)'
    r'(?:[, ]+(?P<unit>LOCAL(?:ES)?|OFICINA|CASA|BODEGA|DEPARTAMENTO)\s+(?:'+MARK+r')?'
    r'(?P<label>[A-Z]?\d{1,5}(?:[ -]?[A-Z]\b(?! \d))?(?: Y \d+)?|[A-Z])\b)?')
REFERENCE = re.compile(
    r'\bDECRETO (?:ALCALDICIO |DE CLAUSURA )?N[°O"*.?%: ]{1,6}(\d{1,6})\b,?\s*'
    r'(?:DE FECHA |DEL |DE )(\d{1,2})(?:[./-](\d{1,2})[./-]| DE ([A-Z]+) (?:DEL? )?)(20\d\d)\b'
    r'[, ]+(?:(?:MEDIANTE EL CUAL|QUE|POR EL CUAL) )?(?:SE )?(?:DECRETA|ORDENA|ORDENO|DISPUSO) LA CLAUSURA\b')
ALIASES = {'MIGUEL CLARO':'JOSE MIGUEL CLARO', 'JOAQUIN CABEZA':'JOAQUIN CABEZAS'}
NAMES = {'IRARRAZAVAL':'Av. Irarrázaval', 'MANUEL MONTT':'Av. Manuel Montt',
         'DIAGONAL ORIENTE':'Av. Diagonal Oriente', 'JOSE PEDRO ALESSANDRI':'Av. José Pedro Alessandri',
         'PEDRO DE VALDIVIA':'Av. Pedro de Valdivia', 'JOSE MIGUEL CLARO':'Miguel Claro',
         'ORTUZAR':'Ortúzar', 'SIMON BOLIVAR':'Av. Simón Bolívar', 'JOHOW':'Dr. Johow'}


def reference(text, event):
    matches = set()
    for m in REFERENCE.finditer(text):
        try:
            month = int(m[3]) if m[3] else MONTHS.index(m[4]) + 1
            day = datetime(int(m[5]), month, int(m[2])).date().isoformat()
        except ValueError:
            continue
        if day <= event['date']:
            matches.add(day+'/'+str(int(m[1])))
    # Los actos colectivos o con referencias contradictorias requieren cotejo.
    if len(matches) == 1:
        return {'targets': sorted(matches)}
    return None


def extract_pdf(pages, event, index, method='texto'):
    pages = [fold(clean(unicodedata.normalize('NFKC',p))).replace('”','"') for p in pages]
    header = HEADER.search(pages[0][:400]) if pages else None
    if not header or str(int(header[1])) != event['number'] or header[2] != event['date'][:4]:
        return None
    if event['kind'] != 'Clausura':
        return reference(' '.join(pages), event)
    for i, page in enumerate(pages, 1):
        order = re.search(r'\bDECRETO\s*:\s*(?:[1A][.)-] )?', page)
        if not order:
            continue
        clause = re.split(r' (?:2[.)-]|B[.)]|NOTIFIQUESE|LA VIOLACION DE CLAUSURA)\s',
                          page[order.end():], maxsplit=1)[0][:1100]
        if not ORDER.match(clause):
            continue
        entries = list(PLACE.finditer(clause))
        if len(entries) != 1:
            return None
        m = entries[0]
        if re.search(r'DOMICILIO|DOMICILIAD[OA]|REPRESENTANTE LEGAL|NOTIFIQUESE', clause[:m.start()]):
            return None
        street = streetkey(m['street'])
        name = ALIASES.get(street, street)
        number = m['num']
        if name not in index or not int(number):
            return None
        # Exigir un segundo respaldo de la misma calle y número en los antecedentes.
        before = ' '.join(pages[:i-1]+[page[:order.start()]])
        if not re.search(r'\b'+re.escape(street)+' '+MARK+number+r'(?!\d)', before):
            return None
        unit = m['unit'].capitalize()+' '+m['label'].replace(' Y ',' y ') if m['unit'] else ''
        if ' y ' in unit and m['unit'] == 'LOCAL':
            unit = unit.replace('Local ', 'Locales ')
        address = NAMES.get(name, street.title().replace(' De ', ' de '))+' '+number+(m['suffix'] or '')
        point, precision = locate(index, name, number)
        if m['suffix'] and precision == 'numeración':
            precision = 'aproximada'
        reason = 'Consultar el decreto original'
        if re.search(r'\b(?:SIN|SIN CONTAR CON|NO CONTAR CON) PATENTE MUNICIPAL', clause):
            reason = 'Funcionamiento sin patente'
        elif 'ADEUDAR PATENTE MUNICIPAL' in clause:
            reason = 'Falta de pago de patente'
        return dict(address=address, unit=unit, point=point, precision=precision, reason=reason,
                    addressProof=dict(number=event['number'],page=i,method=method))
    return None
