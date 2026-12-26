"""Verificación de direcciones comerciales. No publicar PDF ni transcripciones."""
import json
import re
import shutil
import subprocess
import time
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .santiago import PDF, STREETS as SANTIAGO_STREETS, location
from . import nunoa
from .update import clean, fold, locate, streetkey

LIMIT = 15_000_000
VERIFIED = json.loads(Path(__file__).with_name('direcciones.json').read_text(encoding='utf8'))


def apply_verified(city, cases, index):
    """El folio se reutiliza entre comunas y años. Nunca crear una orden nueva."""
    for case in cases:
        record = VERIFIED.get(city, {}).get(case['number'])
        if not record or case['date'] != record['date']:
            continue
        if (case.get('address') and case['address'] not in (record['address'], record.get('previous'))
                or case.get('unit') and case['unit'] != record['unit']):
            continue  # El registro cambió tras la revisión. Requiere un nuevo cotejo.
        number = record.get('sourceNumber', case['number'])
        if number != case['number'] and not any(h['number'] == number for h in case['history']):
            continue
        proof = dict(number=number, page=record['page'], method='manual')
        if 'fullAddress' in record:
            proof['fullAddress'] = record['fullAddress']
        case.update(address=record['address'], unit=record['unit'], addressProof=proof)
        for field in ('trade', 'reason', 'notice', 'reviewLift'):
            if field in record and case.get(field) in ('', None, 'Consultar el decreto original'):
                case[field] = record[field]
        if 'replacedBy' in record:
            case['replacedBy'] = record['replacedBy']
        if 'reference' in record:
            # La fuente solo permite señalar una esquina o un acceso.
            case.update(point=record['point'], precision='referencia', geoReference=record['reference'])
        elif 'point' in record:
            accuracy = 'municipal' if 'streetCode' in record else 'predio'
            case.update(point=record['point'], precision=accuracy)
        else:
            # El primer número sirve para posicionar los rangos. No perder sufijos ni unidades.
            match = re.fullmatch(r'(.+) (\d+)([- A-Z0-9]*)', record['address'])
            if not match:
                case.update(point=None, precision='pendiente')
                continue
            street, num, suffix = match.groups()
            key = record.get('streetKey', streetkey(street))
            if city == 'Santiago' and key in SANTIAGO_STREETS:
                key = SANTIAGO_STREETS[key][0]
            point, precision = locate(index, key, num)
            if suffix and precision == 'numeración':
                precision = 'aproximada'
            case.update(point=point, precision=precision)


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def valid_link(case, city):
    url = case.get('url', '')
    if city == 'Ñuñoa':
        return nunoa.valid_link(case)
    if city == 'Providencia':
        return bool(re.fullmatch(
            r'https://firma\.providencia\.cl/dsign/cgi/sdoc\.exe/sdoc/document\?id=[\w%+/=.-]+', url))
    if city == 'Las Condes':
        match = re.fullmatch(
            r'https://archivos\.lascondes\.cl/descargas/transparencia/actos_resoluciones/'
            r'decretos/dec-alcaldicios-patentes/(\d{4})/[a-z]+/decreto\.(\d+)\.\w+\.pdf', url)
        return bool(match and match[1] == case['date'][:4] and str(int(match[2])) == case['number'])
    match = PDF.fullmatch(f"href='{url}'")
    return bool(city == 'Santiago' and url.startswith('https://') and match
                and match[2] == case['date'][:4] and str(int(match[3])) == case['number'])


def get_pdf(case, city='Santiago'):
    if not valid_link(case, city):
        raise ValueError('El enlace no corresponde al decreto')
    req = Request(case['url'], headers={'User-Agent': 'RadarUrbano/1.3 (consulta de decretos municipales)',
                                        'Accept': 'application/pdf'})
    with build_opener(DirectOnly).open(req, timeout=12) as res:
        blob = res.read(LIMIT + 1)
    if len(blob) > LIMIT or not blob.startswith(b'%PDF-') or b'%%EOF' not in blob[-4096:]:
        raise ValueError('PDF inválido o incompleto')
    return blob


# Solo el establecimiento de la orden. Ni denunciantes ni domicilios de notificación.
ORDER = re.compile(r'\b(?:CLAUSURESE|CLAUSURASE|(?:PROCEDASE|ORDENASE|DISPONESE)\b'
                   r'[^;]{0,165}?\b[LI]A CLAUSURA)\b')
MARK = r"""N(?:RO|UMERO|[O°º*%?'".|]{0,2})\s*"""
PLACE = re.compile(
    r'\b(?:UBICAD[AO]|SITUAD[AO]|EMPLAZAD[AO]) EN (?:LA )?'
    r"(?P<street>[A-ZÁÉÍÓÚÜÑ0-9 .'-]{2,68}?) " + MARK +
    r'(?P<num>\d{1,5})(?P<end>\s*-\s*\d{1,5}(?:-[A-Z])?)?(?![\w/-]|\.\d)'
    r'(?:[, ]+(?P<kind>LOCAL(?:ES)?|CASA|OFICINA|DEPTO\.?|DEPARTAMENTO|PISO|BODEGA|FOOD TRUCK) '
    r'(?:' + MARK + r')?(?P<label>[A-Z]?-?\d{1,5}(?:-?[A-Z0-9]{1,5})?)(?!\w))?')
UNRELATED = re.compile(r'\b(?:DOMICILIO PARTICULAR|DOMICILIAD[OA]|REPRESENTANTE LEGAL|'
                       r'NOTIFIQUESE|ALZAMIENTO|SIN EFECTO|SUSPENDASE|SOLICITUD DE)\b')
PUNCT = str.maketrans({'’':"'", '‘':"'", '”':'"', '“':'"', '–':'-'})


def place_for(match, city, index):
    street = re.sub(r'^(?:(?:CALLE|AVDA|AVENIDA|AV)\b\.? )+', '', match['street'])
    num, end = match['num'], match['end'] or ''
    kind, label = match['kind'], match['label']
    if kind == 'DEPARTAMENTO':
        kind = 'DEPTO.'
    if city == 'Santiago':
        if street.startswith('ALAMEDA ') or streetkey(street) in (
                "LIBERTADOR BERNARDO O'HIGGINS", "LIBERTADOR BERNARDO O HIGGINS"):
            if not re.fullmatch(r"(?:ALAMEDA )?(?:LIBERTADOR )?(?:BERNARDO )?O[ ']*HIGGINS", fold(street)):
                return None
            street = 'ALAMEDA'
        return location(f'{street} N°{num}{end}' + (f' {kind} {label}' if kind else ''), index)
    from .las_condes import STREETS
    from .update import NAMES
    key = streetkey(street)
    if key not in index or end:
        return None
    title = (STREETS if city == 'Las Condes' else NAMES).get(key, street.title())
    point, precision = locate(index, key, num)
    return dict(address=title+' '+num, unit=kind.capitalize()+' '+label if kind else '',
                point=point, precision=precision)


def consistent(case, found):
    def normalized(s):
        return re.sub(r'\W+', '', fold(s))
    return all(not case.get(k) or not found.get(k) or normalized(case[k]) == normalized(found[k])
               for k in ('address', 'unit'))


def extract(pages, case, city, index, method='texto'):
    """Exige una orden explícita, dirección única y corroboración independiente."""
    if city == 'Ñuñoa':
        return nunoa.extract_pdf(pages, case, index, method)
    pages = [clean(p.upper().translate(PUNCT)) for p in pages]
    if not pages:
        return None
    if city == 'Santiago':
        # El OCR incorporado puede equivocarse en un dígito. Se reintenta sobre la imagen.
        header = re.search(r'\bDECRETO SECC(?:ION)?\.? 2DA\.? [^0-9]{0,10}(\d{1,6})\b',
                           fold(pages[0][:500]))
        if not header or str(int(header[1])) != case['number']:
            return None
    mentions, resolved = [], []
    for number, page in enumerate(pages, 1):
        text = fold(page)
        for match in PLACE.finditer(page):
            found = place_for(match, city, index)
            before = text[max(0,match.start()-520):match.start()]
            order = ORDER.search(before)
            if order and (not re.search(r'\bDECRETO\s*[:.]?\s*(?:1[ .º°)-]+)?$|\b1[ .º°)-]+$',
                                        before[:order.start()]) or re.search(r'\b2[.)-] ', before[order.end():])):
                order = None
            if order and (not found or UNRELATED.search(before[order.start():])):
                return None
            if not found:
                continue
            mentions.append(found)
            if order and re.search(r'\b(?:ESTAB\w*|LOCAL|INMUEBLE|COMERCIO|NEGOCIO)\b', before[order.start():]):
                resolved.append((number, found))
    if not resolved:
        return None
    page, found = resolved[0]
    if (len({x['unit'] for x in mentions if x['unit']}) > 1 or not consistent(case, found)
            or any(not consistent(found, other) for other in mentions)):
        return None
    if not case.get('address') and len(mentions) < 2:
        return None
    if not found['point'] and case.get('point'):
        return None
    if case.get('address'):
        found['address'] = case['address']
    if case.get('unit'):
        found['unit'] = case['unit']
    found['addressProof'] = dict(number=case['number'], page=page, method=method)
    return found


def run(args, blob):
    return subprocess.run(args, input=blob, capture_output=True, timeout=12, check=True).stdout


def read_pdf(blob, case, city, index):
    """Las primeras tres páginas cubren antecedentes y parte resolutiva del formato conocido."""
    if shutil.which('pdftotext'):
        raw = run(['pdftotext', '-layout', '-f', '1', '-l', '3', '-', '-'], blob)
        result = extract(raw.decode('utf8', 'replace').split('\f'), case, city, index)
        if result:
            return result
    if not shutil.which('tesseract') or not shutil.which('pdftoppm'):
        return None
    pages = []
    for n in range(1, 4):
        try:
            pgm = run(['pdftoppm','-gray','-scale-to','2400','-singlefile','-f',str(n),'-l',str(n),'-'], blob)
        except subprocess.CalledProcessError:
            break
        if not pgm:
            break
        words = run(['tesseract', 'stdin', 'stdout', '-l', 'spa', '--psm', '6'], pgm)
        pages.append(words.decode('utf8', 'replace'))
    return extract(pages, case, city, index, 'ocr')


def case_id(c):
    return f"{c['date']}/{c['number']}"


def restore(city, data, previous, index):
    """Reaplicar los cotejos aunque cambie el CSV o se use la última descarga válida."""
    data['cases'] = [dict(c) for c in data['cases']]
    apply_verified(city, data['cases'], index)
    old = {case_id(c): c for c in previous.get('cases', [])}
    for c in data['cases']:
        prior = old.get(case_id(c))
        if (not prior or c.get('addressProof') or not prior.get('addressProof')
                or prior['addressProof']['method'] not in ('ocr', 'texto')
                or c.get('url') != prior.get('url') or not consistent(c, prior)):
            continue
        c['addressProof'] = prior['addressProof']
        if city == 'Ñuñoa' and prior.get('reason'):
            c['reason'] = prior['reason']
        if not c.get('address'):
            for field in ('address', 'point', 'precision'):
                c[field] = prior[field]
        if not c.get('unit'):
            c['unit'] = prior['unit']


def scan(city, cases, index, cache=None, fetch=get_pdf):
    """Cola rotativa acotada. Los errores de un PDF no descartan el registro municipal."""
    pending = [c for c in cases if not c.get('addressProof') and valid_link(c, city)
               and (not c.get('address') or c['precision'] in ('pendiente','aproximada','interpolada'))
               and (city != 'Ñuñoa' or c['kind'] == 'Clausura' or
                    (c['kind'] != 'Otro acto' and 'targets' not in c))]
    if not pending or not (shutil.which('pdftotext') or shutil.which('tesseract')):
        return
    # El contador reparte el trabajo entre las consultas diarias, incluso si hay errores.
    tried = {}
    if cache and cache.exists():
        try:
            tried = json.loads(cache.read_text(encoding='utf8'))
        except (ValueError, OSError):
            pass
    queue = {case_id(c): tried.get(case_id(c), 0) for c in pending}
    pending.sort(key=lambda c: (queue[case_id(c)], bool(c.get('address'))))
    start = time.monotonic()
    failures = 0
    large = city in ('Santiago', 'Ñuñoa')
    for i, case in enumerate(pending[:15 if large else 3]):
        if time.monotonic() - start > (80 if large else 20):
            break
        if i:
            time.sleep(1)
        queue[case_id(case)] += 1
        try:
            blob = fetch(case, city)
            failures = 0
            found = read_pdf(blob, case, city, index)
            if found:
                case.update(found)
                result = ('vínculo explícito con la orden original' if 'targets' in found else
                          'dirección respaldada en página ' + str(found['addressProof']['page']))
            else:
                result = 'sin coincidencia inequívoca'
        except HTTPError as exc:
            result = f'HTTP {exc.code}'
            if exc.code in (403, 429, 503):
                failures = 2
        except (OSError, ValueError, HTTPException, subprocess.SubprocessError) as exc:
            failures += 1
            result = type(exc).__name__
            if hasattr(exc, 'reason'):
                result += ' / ' + type(exc.reason).__name__
        print('PDF', city, case['number'], result, flush=True)
        if failures >= 2:
            break
    if cache:
        cache.parent.mkdir(exist_ok=True)
        cache.write_text(json.dumps(queue), encoding='utf8')
