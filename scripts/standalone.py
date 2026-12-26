"""Produce una copia portátil del sitio actual, sin dependencias externas."""
from pathlib import Path
import base64,re,sys
root=Path(__file__).resolve().parents[1]/'docs'
def source(name):return (root/name).read_text(encoding='utf8')
html=source('index.html')
for path in ['vendor/leaflet.css','styles.css']:
    css=source(path).replace('vendor/dm.woff2','data:font/woff2;base64,'+base64.b64encode((root/'vendor/dm.woff2').read_bytes()).decode())
    css=re.sub(r'url\(images/[^)]+\)','none',css)
    html=html.replace(f'<link rel="stylesheet" href="{path}">',f'<style>{css}</style>')
for path in ['vendor/leaflet.js','base.js','oriente.js','centro.js','santiago.js','datos.js','condes.js','limite_nunoa.js','nunoa.js','map.js','xlsx.js','excel.js','app.js']:
    js=source(path).replace('</script',r'<\/script')
    html=html.replace(f'<script src="{path}"></script>',f'<script>{js}\n</script>')
licenses='\n'.join(source('vendor/'+f) for f in ['LICENSE','DM-LICENSE.txt'])
html=html.replace('</body>','<script type="text/plain" id="licencias">'+licenses+'</script></body>')
Path(sys.argv[1] if len(sys.argv)>1 else 'Radar_Urbano.html').write_text(html,encoding='utf8')
