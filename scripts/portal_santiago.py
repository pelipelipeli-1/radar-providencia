"""Descarga por rangos del CSV oficial de actos con efectos sobre terceros del CPLT."""
from datetime import datetime
from http.client import HTTPException
import csv
import io
import re
import time
from urllib.request import Request, urlopen

SEARCH = 'https://www.portaltransparencia.cl/PortalPdT/buscador-es?search_org=MU308&search_usr=clausura'
TABLE = 'https://www.portaltransparencia.cl/PortalPdT/directorio-de-organismos-regulados/?org=MU308&pagina='
PAGES = {2025: '61172851', 2026: '62076743'}
CSV = 'https://consejotransparencia.cl/transparencia_activa/datoabierto/archivos/TA_ActosTerceros.csv'
ORG = b'MU308'
PROBE = 32768
CHUNK = 4 * 1024 * 1024


class Catalogue:
    """Exige una única versión del archivo y nunca descarga el CSV entero."""
    def __init__(self):
        self.version = None
        self.total = None
        self.started = time.monotonic()
        first = self.read(0, PROBE)
        fields = first.split(b'\n', 1)[0].strip().split(b';')
        if len(fields) != 20 or [fields[i] for i in (0, 2, 4, 6, 11, 12, 13, 17, 18)] != [
                b'idPagina', b'camino', b'organismo_codigo', b'anyo', b'numero',
                b'fecha', b'fecha_publicacion', b'descripcion_acto', b'enlace_publicacion']:
            raise ValueError('Cabecera de actos CPLT desconocida')

    def read(self, offset, size):
        if time.monotonic() - self.started > 215:
            raise ValueError('Tiempo agotado en el catálogo CPLT')
        last = offset + size - 1
        headers = {'Range': f'bytes={offset}-{last}', 'Accept-Encoding': 'identity',
                   'User-Agent': 'RadarUrbano/3.1 (lectura de datos abiertos, MU308 y MU186)'}
        try:
            with urlopen(Request(CSV, headers=headers), timeout=35) as response:
                cr = response.headers.get('Content-Range', '')
                expected = f'bytes {offset}-{last}/'
                version = response.headers.get('ETag') or response.headers.get('Last-Modified')
                if response.status != 206 or not cr.startswith(expected) or not version:
                    raise ValueError('El catálogo CPLT no devolvió el rango solicitado')
                total = int(cr.split('/')[1])
                if self.total and (self.total != total or self.version != version):
                    raise ValueError('El catálogo cambió durante la consulta')
                self.total, self.version = total, version
                block = response.read(size + 1)
                if len(block) != size:
                    raise ValueError('Rango incompleto del catálogo CPLT')
                return block
        except HTTPException as exc:
            raise ValueError('Transferencia interrumpida por el catálogo CPLT') from exc


def start_position(source, org=ORG):
    # El CSV nacional se agrupa por organismo ascendente. Mantener un margen
    # antes del primer registro para incluir incluso la fila que toca el corte.
    low, high = 0, source.total
    while high - low > 512 * 1024:
        mid = (low + high) // 2
        rows = source.read(mid, PROBE).split(b'\n')[1:-1]
        codes = [parts[4] for row in rows if len(parts := row.split(b';', 5)) == 6
                 and parts[0].isdigit() and re.fullmatch(rb'[A-Z]{2}\d{3}', parts[4])]
        if not codes or codes != sorted(codes):
            raise ValueError('No se puede determinar el orden del catálogo CPLT')
        if codes[0] < org:
            low = mid
        else:
            high = mid
    return max(0, low - PROBE)


def municipality(source, org=ORG, min_page=int(PAGES[2025])):
    """Lee solo el bloque del organismo hasta la primera tabla que se requiere."""
    offset = start_position(source, org)
    slug = org.decode('ascii')
    pending = b''
    previous = None
    before = False
    for _ in range(40):
        if offset >= source.total:
            break
        size = min(CHUNK, source.total - offset)
        block = source.read(offset, size)
        offset += size
        lines = (pending + block).split(b'\n')
        pending = lines.pop()
        if _ == 0:
            lines = lines[1:]  # el margen de búsqueda empieza en mitad de una fila
        for line in lines:
            parts = line.rstrip(b'\r').split(b';')
            if len(parts) < 5 or not parts[0].isdigit():
                continue
            code = parts[4]
            if code != org:
                if code < org:
                    before = True
                if previous is not None:
                    raise ValueError('Fin prematuro del bloque ' + slug)
                continue
            if not before:
                raise ValueError('No se encontró el inicio del bloque ' + slug)
            page_id = int(parts[0])
            if previous is not None and page_id > previous:
                raise ValueError('Cambió el orden de las tablas ' + slug)
            previous = page_id
            if page_id < min_page:
                return
            if len(parts) != 20:
                raise ValueError('Estructura inesperada en una fila de ' + slug)
            yield [field.decode('latin1').strip() for field in parts]
    raise ValueError('Bloque municipal incompleto')


# El archivo nacional elimina signos (p. ej., «1016-1020» se convierte en
# «10161020»). Restaurar solo los textos cotejados en la exportación de MU308
# el 20/12/2026 y únicamente cuando el resto del contenido sigue coincidiendo.
ORIGINAL = {
    10753: 'MODIFICA CLAUSURA 2DA.N°9372/2026, ALAMEDA N°2118',
    10627: 'CLAUSURA VICTORIA N°1016-1020, LOCAL 31',
    10624: 'CLAUSURA VICTORIA N°1016-1020, LOCAL 29',
    10623: 'CLAUSURA FRANKLIN N°741, LOCAL B-35',
    10621: 'ALZA CLAUSURA 2DA.N°2810/26, SAN PABLO N°2901',
    10620: 'ALZA CLAUSURA 2DA.N°8635/26, CONFERENCIA N°348',
    10618: 'DEJA SIN EFECTO CLAUSURA 2DA.N°1894/2026, SANTA ROSA N°440-446',
    10534: 'CLAUSURA VICTORIA N°1016-1020, LOCAL 38',
    10389: 'ALZA CLAUSURA 2DA.N°3830/26, ANGAMOS N°304',
    10169: 'CLAUSURA FRANKLIN N°741, LOCAL B-42',
    10051: 'CLAUSURA SAN ALFONSO N°73 - 73-A',
    10045: 'SUSPENDE CLAUSURA 2DA.N°3981/2025, 10 DE JULIO N°242, LOCALES 10-11 Y 12',
    9920: 'DEJA SIN EFECTO CLAUSURA 2DA.N|6700/2024, ALAMEDA N°921, LOCAL 115-A',
    9919: 'SUSPENDE CLAUSURA 2DA.N°7380/2026, AGUSTINAS N°1161. LOCAL 13',
    9918: 'SUSPENDE CLAUSURA 2DA.N°5668/2026, LIBERTAD N°736-738',
    9840: 'CLAUSURA 10 DE JULIO N°354 - 358',
    9837: 'DEJA SIN EFECTO CLAUSURA 2DA.N°1643/2013, CARMEN N°1320-1324',
    9836: 'SUSPENDE CLAUSURA 2DA.N°5168/2026, ARTURO PRAT N°850',
}


def restore(text, year, number):
    original = ORIGINAL.get(int(number)) if year == 2026 and number.isdigit() else None
    if original and re.sub(r'[°|,/\-]', '', original) == text:
        return original
    return text


def day(value):
    if not value or value.lower() in ('no aplica', 'null', 'sin fecha'):
        return ''
    return datetime.strptime(value.split()[0], '%Y/%m/%d').strftime('%d/%m/%Y')


def extract(records, today):
    """Conserva solo los campos del CSV de Segunda Sección. Nunca guarda el volcado nacional."""
    selected = {}
    pages = {}
    for r in records:
        if r[4] != 'MU308' or r[3] != 'Municipalidad de Santiago' or r[19].upper() not in ('SÍ','SI'):
            continue
        m = re.search(r'/Decretos Sección 2da Municipal/Decretos sección 2da (20\d\d)$', r[2], re.I)
        if not m:
            continue
        year = int(m[1])
        if year not in (today.year - 1, today.year):
            continue
        if not r[0].isdigit() or pages.setdefault(year, r[0]) != r[0]:
            raise ValueError('Identificador de tabla MU308 ambiguo')
        items = selected.setdefault(year, [])
        if 'CLAUSUR' not in r[17].upper():
            continue
        url = re.search(r'href=(https?://[^\s<>\'"]+)', r[18])
        link = f"<a href='{url[1]}'>Enlace</a>" if url else ''
        description = restore(r[17], year, r[11])
        items.append([*r[6:12], day(r[12]), day(r[13]), '', '', '', description, link, ''])
    if today.year - 1 not in selected:
        raise ValueError('Falta la serie anual de Santiago')
    out = {}
    for year, items in selected.items():
        encoded = io.StringIO()
        writer = csv.writer(encoded, delimiter=';')
        writer.writerow(['Año', 'Mes', 'Tipología', 'Tipo', 'Denominación', 'Número del acto',
                         'Fecha', 'Fecha de publicación', '', '', '', 'Descripción', 'Enlace', ''])
        writer.writerows(items)
        out[year] = (encoded.getvalue().encode('utf-8'), len(items))
    return out, pages
