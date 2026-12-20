"""Órdenes de clausura de Santiago en los CSV anuales del Portal de Transparencia."""
import csv
import io
import re
from collections import defaultdict
from datetime import datetime

from . import portal_santiago as portal
from .update import clean, fold, locate, streetkey, summarize

STREETS = {
    'BIOBIO': ('BIO-BIO', 'Bío-Bío'),
    '10 DE JULIO': ('DIEZ DE JULIO HUAMACHUCO', '10 de Julio'),
    'AILLAVILU': ('AILLAVILLU', 'Aillavilú'),
    'ALAMEDA': ("LIBERTADOR BERNARDO O'HIGGINS", 'Alameda'),
    'VICTOR MANUEL': ('VICTOR MANUEL', 'Víctor Manuel'),
    'MAIPU': ('MAIPU', 'Maipú'),
}
PDF = re.compile(
    r"""href\s*=\s*['"](https?://transparencia\.munistgo\.cl/web2/file/tei/INFORMATICA%202014/"""
    r"""DECRETOS%202DA/(20\d\d)/(?:\d{1,2}_\d{4}/)?(\d+)\.pdf)['"]""", re.I)
REF = re.compile(r'\b2DA\.?\s*N[°º|.]?\s*(\d+)\s*/\s*(20\d\d|\d\d)\b')
ADDRESS = re.compile(
    r"^([A-ZÁÉÍÓÚÜÑ0-9 .'-]{2,58}?)\s+N[°º|.]?\s*(\d{1,5})(\s*-\s*\d{1,5}(?:-[A-Z])?)?"
    r"(?:[,.]?\s+(LOCAL(?:ES)?|FOOD TRUCK|CASA|PISO|OFICINA|BODEGA|DEPTO\.?)\s+(?:N[°º|.]?\s*)?"
    r"([A-Z]?[-]?\d{1,5}(?:-?[A-Z0-9]{1,5})?(?: Y \d{1,5})?))?\.?$")


def start_day(today):
    try:
        return today.replace(year=today.year - 1)
    except ValueError:  # 29 de febrero
        return today.replace(year=today.year - 1, day=28)


def classify(t):
    if re.match(r'^CLAUSURA(?:$|\s)', t) and not re.search(
            r'\b(?:ALZA|ALZAMIENTO|LEVANTA|RECHAZA|SUSPENDE|MODIFICA|SIN EFECTO|SOLICITUD)\b', t):
        return 'Clausura'
    if t.startswith(('ALZA CLAUSURA', 'DEJA SIN EFECTO CLAUSURA', 'ALZAMIENTO DE CLAUSURA')):
        if 'PARCIAL' in t:
            return 'Alzamiento parcial'
        if 'TEMPORAL' in t or 'PROVISORI' in t:
            return 'Alzamiento temporal'
        return 'Alzamiento'
    if t.startswith('SUSPENDE CLAUSURA'):
        return 'Suspensión'
    if t.startswith('MODIFICA CLAUSURA'):
        return 'Modificación'
    if t.startswith('RECHAZA ALZA CLAUSURA'):
        return 'Rechazo de alzamiento'
    return 'Otro acto'


def location(text, index):
    match = ADDRESS.fullmatch(text.strip(' ,').upper())
    if not match:
        return None
    street, num, end, unit, label = match.groups()
    alias = streetkey(street)
    key, title = STREETS.get(alias, (alias, street.title().replace(' De ', ' de ')))
    if key not in index:
        return None
    point, accuracy = locate(index, key, num)
    address = title + ' ' + num + re.sub(r'\s+', '', end or '')
    return dict(address=address, unit=unit.capitalize() + ' ' + label.replace(" Y ", " y ") if unit else '',
                point=point, precision=accuracy)


def rows(raw, year, expected):
    if not raw and expected == 0:
        return []
    try:
        data = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        data = raw.decode('latin1')
    records = csv.reader(io.StringIO(data), delimiter=';')
    header = [fold(clean(s)) for s in next(records, [])]
    if (len(header) < 13 or header[5:7] != ['NUMERO DEL ACTO', 'FECHA']
            or 'DESCRIPCION' not in header[11]):
        raise ValueError('Cambió la tabla de Santiago')
    items = [row for row in records if row and any(row)]
    if expected is not None and len(items) != expected:
        raise ValueError('Descarga incompleta de Santiago')
    for row in items:
        if (len(row) < 13 or row[0] != str(year) or not row[5].isdigit()
                or 'DECRETO SECCION 2DA' not in fold(row[4]) or 'CLAUSUR' not in fold(row[11])):
            raise ValueError('Fila ajena a la serie filtrada de Santiago')
    return items


def parse(tables, today, index, pages=None):
    pages = pages or portal.PAGES
    first = start_day(today)
    events, references = {}, defaultdict(list)
    for year, (raw, expected) in tables.items():
        for r in rows(raw, year, expected):
            date = datetime.strptime(clean(r[6]), '%d/%m/%Y').date()
            if not first <= date <= today or date.year != year:
                continue  # Nunca sustituir por el año de la página ni por la fecha de carga.
            number = str(int(r[5]))
            uid = f'{year}-{number}'
            description = clean(re.sub(r'^\d{6,}\s+', '', r[11]))
            text = fold(description)
            kind = classify(text)
            link = PDF.search(r[12])
            url = ''
            if link and int(link[2]) == year and int(link[3]) == int(number):
                url = link[1].replace('http://', 'https://')
            try:
                published = datetime.strptime(clean(r[7]), '%d/%m/%Y').date()
                published = published.isoformat() if date <= published <= today else None
            except ValueError:
                published = None
            ev = dict(number=number, date=date.isoformat(), kind=kind, url=url, published=published,
                      source=portal.TABLE + pages[year] if year in pages else portal.SEARCH)
            if kind == 'Clausura':
                ev.update(address='', unit='', point=None, precision='pendiente', trade='',
                          reason='Consultar el decreto original', history=[])
                ev.update(location(description[len('CLAUSURA'):], index) or {})
            else:
                ev['ref'] = ''
                matches = list(REF.finditer(text))
                if len(matches) == 1 and kind != 'Otro acto':
                    ref = matches[0]
                    parent = f'{2000 + int(ref[2]) % 100}-{int(ref[1])}'
                    ev['ref'] = parent
                    found = location(description[ref.end():], index)
                    if found:
                        references[parent].append((ev, found))
            if uid in events and events[uid] != ev:
                raise ValueError('Número de decreto de Santiago ambiguo')
            events[uid] = ev

    # Una mención de un año anterior nunca crea una clausura. Solo se completa
    # la ubicación de una orden ya leída si coinciden número, año y dirección.
    for uid, refs in references.items():
        ev = events.get(uid)
        if not ev or ev['kind'] != 'Clausura' or ev['address']:
            continue
        valid = [(e, place) for e, place in refs if e['date'] >= ev['date']]
        if len({(p['address'], p['unit']) for _, p in valid}) == 1:
            ev.update(valid[0][1], addressFrom=valid[0][0]['number'])
    result = summarize(list(events.items()), today)
    result['years'] = sorted(tables)
    validate(result, today)
    return result


def validate(data, today, old=None):
    first = start_day(today).isoformat()
    events = data['cases'] + data['other'] + [h for c in data['cases'] for h in c['history']]
    if len(events) != data['count'] or any(not first <= e['date'] <= today.isoformat() for e in events):
        raise ValueError('Revisar fechas o vínculos de Santiago')
    if any(not (-33.49 < c['point'][0] < -33.40 and -70.70 < c['point'][1] < -70.61)
           for c in data['cases'] if c['point']):
        raise ValueError('Punto ajeno a Santiago')
    if old:
        active = [c for c in old['cases'] if first <= c['date']]
        if (len(data['cases']) < len(active) * .95 or
                sum(bool(c['point']) for c in data['cases']) < sum(bool(c['point']) for c in active) * .95):
            raise ValueError('Descenso inesperado en la cobertura de Santiago')
        if not set(old['years']).intersection({today.year, today.year-1}).issubset(data['years']):
            raise ValueError('Falta una tabla ya publicada de Santiago')


def trim(data, today):
    """El vencimiento también rige al recuperar la última versión válida."""
    first = start_day(today).isoformat()
    for key in ('cases', 'other'):
        data[key] = [e for e in data[key] if first <= e['date'] <= today.isoformat()]
    data['count'] = len(data['cases']) + len(data['other']) + sum(len(c['history']) for c in data['cases'])
    return data


def fetch(today, index, old):
    catalog = portal.Catalogue()
    if (old.get('catalogVersion') == catalog.version
            and old['checked'][:4] == str(today.year) and old['checked'] <= today.isoformat()):
        print('MU308: catálogo oficial sin cambios. Se recalcula el corte anual.')
        return trim(dict(old, checked=today.isoformat(), stale=False), today)
    tables, pages = portal.extract(portal.municipality(catalog), today)
    print('MU308: filas del catálogo CPLT', {year: n for year, (_, n) in tables.items()})
    data = parse(tables, today, index, pages=pages)
    data['catalogVersion'] = catalog.version
    return data
