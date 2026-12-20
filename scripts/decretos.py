"""Consulta de documentos originales. Nunca guardar el PDF o su texto en el sitio."""
import re
import shutil
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .santiago import PDF

LIMIT = 15_000_000


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_pdf(case):
    url = case.get('url', '')
    match = PDF.fullmatch(f"href='{url}'")
    if (not url.startswith('https://') or not match
            or match[2] != case['date'][:4] or int(match[3]) != int(case['number'])):
        raise ValueError('El enlace no corresponde al decreto')
    req = Request(url, headers={'User-Agent': 'RadarUrbano/1.2 (consulta de decretos municipales)',
                                'Accept': 'application/pdf'})
    with build_opener(DirectOnly).open(req, timeout=14) as res:
        blob = res.read(LIMIT + 1)
    if len(blob) > LIMIT or not blob.startswith(b'%PDF-') or b'%%EOF' not in blob[-4096:]:
        raise ValueError('PDF inválido o incompleto')
    return blob


def read_text(blob):
    if not shutil.which('pdftotext'):
        return ''
    cmd = ['pdftotext', '-layout', '-f', '1', '-l', '2', '-', '-']
    result = subprocess.run(cmd, input=blob, capture_output=True, timeout=15, check=True)
    return ' '.join(result.stdout.decode('utf8', 'replace').split())


def check_documents(cases):
    """Comprobar disponibilidad sin imprimir datos personales de los decretos."""
    missing = [c for c in cases if not c.get('address') and c.get('url')]
    for case in missing[:2]:
        try:
            data = get_pdf(case)
            page = read_text(data)
            words = len(re.findall(r'\w+', page))
            result = f'{len(data)} bytes, {words} palabras, OCR {bool(shutil.which("tesseract"))}'
        except HTTPError as exc:
            result = f'HTTP {exc.code}'
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            result = type(exc).__name__
        print('PDF Santiago', case['number'], result)
        if result in ('HTTP 429', 'HTTP 403'):
            break
        time.sleep(1)

