"""Descarga el CSV filtrado de la tabla anual pública MU308 con su botón oficial."""
import re
import shutil
from pathlib import Path

SEARCH = 'https://www.portaltransparencia.cl/PortalPdT/buscador-es?search_org=MU308&search_usr=clausura'
TABLE = 'https://www.portaltransparencia.cl/PortalPdT/directorio-de-organismos-regulados/?org=MU308&pagina='
PAGES = {2025: '61172851', 2026: '62076743'}
SERIES = 'Decretos Sección 2da Municipal'


def annual_link(page, year):
    return page.get_by_role('link', name=re.compile(rf'^Decretos Sección 2da {year}$', re.I)).first


def open_table(page, year):
    # Al cambiar de año la sección de la tabla conocida permite descubrir las siguientes.
    page_id = PAGES.get(year, PAGES[2026])
    response = page.goto(TABLE + page_id, wait_until='domcontentloaded', timeout=45000)
    if not response or not response.ok:
        raise ValueError(f'Portal MU308, HTTP {response.status if response else "sin respuesta"}')
    if year not in PAGES:
        page.get_by_role('link', name=SERIES, exact=True).first.click()
        annual_link(page, 2026).wait_for(state='visible')
        link = annual_link(page, year)
        if not link.count():
            return False
        link.click()
    annual_link(page, year).wait_for(state='visible')
    page.get_by_role('button', name='Filtrar', exact=True).wait_for(state='visible')
    return True


def export_year(page):
    # No se recorren miles de resultados por relevancia. «clausur» incluye
    # variantes y también referencias posteriores que debemos distinguir.
    page.get_by_role('textbox').fill('clausur')
    page.get_by_role('button', name='Filtrar', exact=True).click()
    page.wait_for_function(r"""() => {
        const m = document.body.innerText.match(/mostrando\s+([\d.]+)\s+de\s+([\d.]+)\s+resultados/i);
        return m && m[1] !== m[2];
    }""", timeout=45000)
    match = re.search(r'mostrando\s+([\d.]+)\s+de\s+([\d.]+)\s+resultados',
                      page.locator('body').inner_text(), re.I)
    count = int(match[1].replace('.', ''))
    if count == 0:
        return b'', 0
    with page.expect_download(timeout=45000) as capture:
        page.get_by_role('button', name=re.compile('Descargar CSV')).click()
    path = Path(capture.value.path())
    if not 0 < path.stat().st_size < 20_000_000:
        raise ValueError('Tamaño de archivo MU308 inesperado')
    return path.read_bytes(), count


def download(today):
    try:
        from playwright.sync_api import sync_playwright, Error
    except ImportError as exc:
        raise ValueError('Falta Playwright para consultar MU308') from exc
    tables = {}
    try:
        with sync_playwright() as driver:
            # El runner de Ubuntu de GitHub incluye Google Chrome.
            exe = shutil.which('google-chrome') or shutil.which('chromium')
            browser = driver.chromium.launch(headless=True, executable_path=exe)
            try:
                page = browser.new_page(accept_downloads=True, locale='es-CL')
                page.set_default_timeout(30000)
                for year in (today.year - 1, today.year):
                    if open_table(page, year):
                        tables[year] = export_year(page)
                    elif year == today.year:
                        print(f'MU308 aún no tiene tabla para {year}')
                    else:
                        raise ValueError(f'Falta el año {year} de MU308')
            finally:
                browser.close()
    except Error as exc:
        raise ValueError('Portal MU308, no se completó el paso de navegación: ' +
                         str(exc).splitlines()[0][:160]) from exc
    return tables
