from datetime import date
from pathlib import Path
from unittest import TestCase
import gzip
import json
from scripts import las_condes as lc
from scripts.refresh import mark_seen, validate, ROOT

def table(rows):
    header=['Año','Mes','','','','Número acto','Fecha acto','Fecha de publicación','','','','Breve descripción del objeto del acto','Enlace','']
    def tr(cols,tag='td'):
        return '<tr>'+''.join(f'<{tag}>{v}</{tag}>' for v in cols)+'</tr>'
    return ('<table>'+tr(header,'th')+''.join(
        tr(['2026','Noviembre','Decreto','Decreto alcaldicio','PATENTE ALCOHOLES',num,'05-11-26','25-11-26','','','',desc,
            '<a href="https://archivos.lascondes.cl/decreto.pdf"><img alt="PDF"></a>','']) for num,desc in rows)+'</table>').encode()

ORDER='''PROCEDASE POR LOS INSPECTORES, A LA CLAUSURA DEL INMUEBLE DONDE EJERCE
ACTIVIDAD LA SOCIEDAD EJEMPLO SPA, SIN AUTORIZACIÓN MUNICIPAL CON GIRO:
GIMNASIO, UBICADO EN AV. LAS CONDES N°12523, LOCAL 1-B'''

class ChileTests(TestCase):
    def test_index(self):
        links=['/transparencia/dec-alcaldicios-patentes/2026_noviembre.html',
               '/transparencia/actos_permisos_comerciales_2026_noviembre.html',
               'https://example.org/2026_diciembre.html',
               '/transparencia/dec-alcaldicios-patentes/2027_enero.html']
        markup=''.join(f'<a href="{href}">Enlace</a>' for href in links*2).encode()
        self.assertEqual(lc.months(markup,date(2026,12,19)),{(2026,11)})
        self.assertEqual(lc.months(markup,date(2027,1,15)),{(2026,11),(2027,1)})

    def test_classification(self):
        rows=[('3928',ORDER),('409','AUTORÍZASE EL EXPENDIO'),('410','SUSPÉNDASE LA AUTORIZACIÓN PARA EXPLOTAR PATENTE'),
              ('411','RECHÁZASE EL RECURSO CONTRA LA CLAUSURA'),('412','Álzase la clausura dispuesta por decreto alcaldicio N°3928 de 5 de noviembre de 2026')]
        events=lc.read_month(table(rows),2026,11)
        self.assertEqual([e['kind'] for _,e in events],['Clausura','Otro acto','Alzamiento'])
        c=events[0][1]
        self.assertEqual((c['address'],c['unit'],c['trade']),('Av. Las Condes 12523','Local 1-B','Gimnasio'))
        self.assertEqual(c['published'],'2026-11-25')
        self.assertEqual(c['date'],'2026-11-05')
        self.assertEqual(c['url'],'https://archivos.lascondes.cl/decreto.pdf')
        self.assertNotIn('EJEMPLO',str(c))
        self.assertEqual(events[-1][1]['ref'],'2026-3928')
        self.assertEqual(lc.classify('RECHÁZASE EL ALZAMIENTO DE CLAUSURA'),'Otro acto')

    def test_no_cross_city_overrides(self):
        c=lc.read_month(table([('871',ORDER)]),2026,11)[0][1]
        self.assertEqual(c['address'],'Av. Las Condes 12523')
        other=lc.read_month(table([('909',ORDER.replace('AV. LAS CONDES N°12523, LOCAL 1-B','APOQUINDO N°7835 OFICINA 817 TORRE B'))]),2026,11)[0][1]
        self.assertEqual(other['unit'],'Oficina 817, torre B')

    def test_no_foreign_links(self):
        html=table([('1000',ORDER)]).replace(b'https://archivos.lascondes.cl/',b'https://otro.test/')
        self.assertEqual(lc.read_month(html,2026,11)[0][1]['url'],'')
        with self.assertRaises(ValueError):lc.read_month(b'<html>Error</html>',2026,11)

    def test_ambiguous_address(self):
        idx=json.load(gzip.open(ROOT/'scripts/calles_lc.json.gz'))
        def get(url):
            if url==lc.INDEX:return b'<a href="/transparencia/dec-alcaldicios-patentes/2026_noviembre.html">mes</a>'
            return table([('3928',ORDER),('4000',ORDER.split('UBICADO')[0]),('3928',ORDER)])
        db=lc.fetch(date(2026,12,19),idx,get=get)
        self.assertEqual(db['count'],2)
        self.assertEqual(sum(c['point'] is not None for c in db['cases']),1)
        self.assertEqual(next(c for c in db['cases'] if not c['point'])['precision'],'pendiente')

    def test_first_detection_and_fallback(self):
        case=dict(number='3928',date='2026-11-05',address='Av. Las Condes 12523')
        old=dict(checked='2026-12-20',cases=[dict(case,detected='2026-12-19')])
        new=dict(checked='2026-12-21',cases=[case,dict(case,number='4233')])
        mark_seen(new,old)
        self.assertEqual([c['detected'] for c in new['cases']],['2026-12-19','2026-12-21'])
        with self.assertRaises(ValueError):validate('Las Condes',new,old)

    def test_live_snapshot(self):
        raw=(ROOT/'docs/condes.js').read_text(encoding='utf-8')
        db=json.loads(raw.removeprefix('window.CONDES=').strip().rstrip(';'))
        validate('Las Condes',db,{})
        self.assertTrue(all(not c['url'] or lc.VALID_PDF.fullmatch(c['url']) for c in db['cases']))
        self.assertTrue(all(c['detected']<=db['checked'] for c in db['cases']))
