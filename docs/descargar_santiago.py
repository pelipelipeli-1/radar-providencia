"""Python 3.10+. Descarga en un ZIP local los PDF pendientes de revisión del Radar.

Ejecutar con python descargar_santiago.py en la carpeta donde se quiera guardar
el ZIP. No instala paquetes, no ejecuta lo descargado ni sube archivos.
"""
import json
import os
import re
import subprocess
import time
from datetime import date, datetime
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

RADAR = 'https://pelipelipeli-1.github.io/radar-providencia/santiago.js'
BASE = 'https://transparencia.munistgo.cl/web2/file/tei/INFORMATICA%202014/DECRETOS%202DA/'
LINK = re.compile(re.escape(BASE) + r'(20\d\d)/(?:\d{1,2}_\d{4}/)?(\d{1,6})\.pdf')


class DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def windows_fetch(exe, url, limit):
    # Schannel del sistema. Sin curlrc, sin redirecciones y con validación TLS.
    result = subprocess.run([
        str(exe), '--disable', '--silent', '--show-error', '--proto', '=https',
        '--connect-timeout', '15', '--max-time', '45', '--max-filesize', str(limit),
        '--write-out', '%{http_code}', '--url', url
    ], capture_output=True)
    data, status = result.stdout[:-3], result.stdout[-3:]
    if result.returncode:
        raise OSError('Windows: ' + result.stderr.decode('utf8','replace').strip())
    if status != b'200':
        raise HTTPError(url, int(status), 'Respuesta del servidor', {}, None)
    if len(data)>limit:
        raise ValueError('Se superó el límite de tamaño')
    return data


def fetch(url, limit):
    if url != RADAR and not LINK.fullmatch(url):
        raise ValueError('Enlace ajeno al radar')
    if os.name=='nt' and os.environ.get('SystemRoot'):
        exe = Path(os.environ['SystemRoot'])/'System32'/'curl.exe'
        if exe.is_file():
            return windows_fetch(exe, url, limit)
    req = Request(url, headers={'User-Agent':'RadarUrbano/1.3 (consulta de transparencia municipal)'})
    with build_opener(DirectOnly).open(req, timeout=20) as response:
        data = response.read(limit+1)
    if len(data) > limit:
        raise ValueError('Se superó el límite de tamaño')
    return data


def pending(raw, today):
    content = raw.decode('utf8').removeprefix('window.SANTIAGO=').strip().rstrip(';')
    rows = json.loads(content)['cases']
    start = today.replace(year=today.year-1, day=28 if (today.month,today.day)==(2,29) else today.day)
    files = {}
    for c in sorted(rows, key=lambda row: bool(row.get('address'))):
        if c.get('addressProof') or c.get('kind')!='Clausura':
            continue
        if c.get('address') and c.get('precision') not in ('pendiente','interpolada','aproximada'):
            continue
        match = LINK.fullmatch(c.get('url',''))
        if not match or not start <= date.fromisoformat(c['date']) <= today:
            continue
        if c['date'][:4] == match[1] and c['number']==str(int(match[2])):
            files[f'{match[1]}/{match[2]}.pdf'] = c['url']
    return files


def download(files, path, get=fetch):
    saved, failures = 0, 0
    with ZipFile(path, 'x') as archive:
        for i,(name,url) in enumerate(files.items(),1):
            if i>1:
                time.sleep(1)
            print(f'{i}/{len(files)}  {name}',flush=True)
            try:
                data = get(url, 15_000_000)
                if not data.startswith(b'%PDF-') or b'%%EOF' not in data[-4096:]:
                    raise ValueError('Respuesta sin PDF válido')
            except (OSError, HTTPException, ValueError) as exc:
                failures += 1
                print('No se pudo descargar.', str(exc)[:120])
                if failures>=3 or (isinstance(exc,HTTPError) and exc.code in (403,429,503)):
                    print('Se detuvo la consulta. Intenta más tarde.')
                    break
                continue
            archive.writestr(name, data)
            saved += 1
            failures = 0
    if saved:
        print(f'{saved} PDF guardados en {path.resolve()}')
    else:
        path.unlink()
        print('No se recibieron documentos válidos.')
    return saved


def main():
    print('Radar Santiago v2 · Descarga segura de decretos', flush=True)
    try:
        from zoneinfo import ZoneInfo
        today = datetime.now(ZoneInfo('America/Santiago')).date()
    except (KeyError, ImportError):
        today = date.today()  # Windows sin tzdata
    files = pending(fetch(RADAR, 4_000_000), today)
    if not files:
        print('No hay PDF pendientes en el registro del último año.')
        return
    path = Path('Decretos_Santiago_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.zip')
    print(f'{len(files)} PDF por revisar. Se guardarán en {path.resolve()}')
    print('Los documentos pueden contener datos personales. Conserva el ZIP en privado.')
    download(files, path)


if __name__=='__main__':
    try:
        main()
    except (OSError, HTTPException, ValueError) as exc:
        print('No se pudo completar la descarga.',str(exc)[:160])

