"""Fragmentos de prueba sin antecedentes personales de los decretos."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from scripts import decretos as pdf
from scripts.refresh import mark_seen

BASE = 'https://transparencia.munistgo.cl/web2/file/tei/INFORMATICA%202014/DECRETOS%202DA/'
CASE = dict(date='2026-10-28', number='9678', url=BASE+'2026/9678.pdf', address='',
            history=[], unit='', point=None, precision='pendiente')
INDEX = {"LIBERTADOR BERNARDO O'HIGGINS": [['2340',-33.448615,-70.669171]],
         'FRANKLIN': [['741',-33.47,-70.65]]}
P1 = """DECRETO SECC. 2DA
No 9678
Al establecimiento ubicado en Alameda Libertador Bernardo O’Higgins N'2340,
constatándose que en éste se ejercía el giro."""
P2 = """DECRETO:
1. PROCÉDASE a la CLAUSURA del establecimiento de comercio ubicado en
Alameda Libertador Bernardo O'Higgins N.2340, de esta comuna.
2. PRACTÍQUESE la clausura. Plaza de Armas S/N."""


def parse(pages, c=CASE):
    return pdf.extract(pages, c, 'Santiago', INDEX)


class Decretos(TestCase):
    def test_9678_dos_menciones_y_pagina_de_la_orden(self):
        found = parse([P1, P2])
        self.assertEqual(found['address'], 'Alameda 2340')
        self.assertEqual(found['point'], [-33.448615,-70.669171])
        self.assertEqual(found['precision'], 'numeración')
        self.assertEqual(found['addressProof'], dict(number='9678',page=2,method='texto'))

    def test_descarta_conflictos_domicilios_y_errores_en_folio(self):
        for pages in ([P1], [P1.replace('9678','9675'),P2], [P1.replace('2340','2310'),P2],
                      [P1,P2.replace('PROCÉDASE','SOLICITUD')],
                      [P1,P2.replace('ubicado', 'del representante legal ubicado')],
                      [P1,P2.replace('1.','2.')], [P1.split('Al establecimiento')[0],P2],
                      [P1,P2+' Otro establecimiento ubicado en Franklin N°741']):
            with self.subTest(pages=pages):
                self.assertIsNone(parse(pages))
        self.assertIsNone(parse([P1,P2],dict(CASE,address='Franklin 741')))

    def test_unidad_numero_y_calle_reconocidos(self):
        pages = [s.replace('Alameda Libertador Bernardo O’Higgins', 'calle Franklin')
                  .replace("Alameda Libertador Bernardo O'Higgins", 'Franklin')
                  .replace('2340', '741, LOCAL N°32') for s in (P1,P2)]
        self.assertEqual(parse(pages)['unit'], 'Local 32')
        self.assertIsNone(parse([pages[0].replace('32','44'),pages[1]]))
        self.assertIsNone(parse([s.replace('Franklin', 'Calle inexistente') for s in pages]))

    def test_relectura_de_imagen_si_el_texto_incrustado_falla(self):
        raw = (P1.replace('9678','9675')+'\f'+P2).encode()
        with patch.object(pdf.shutil,'which',return_value=True), patch.object(
                pdf,'run',side_effect=[raw,b'pgm',P1.encode(),b'pgm',P2.encode(),b'']):
            result=pdf.read_pdf(b'pdf', CASE, 'Santiago', INDEX)
            self.assertEqual(result['addressProof']['method'],'ocr')
            self.assertEqual(result['address'],'Alameda 2340')

    def test_enlaces_del_municipio_y_folio(self):
        self.assertTrue(pdf.valid_link(CASE, 'Santiago'))
        for url in ('file:///etc/hosts', BASE+'2025/9678.pdf', BASE+'2026/9675.pdf',
                    BASE+'2026/9678.pdf?x=1', CASE['url'].replace('.cl/', '.cl.externo/')):
            self.assertFalse(pdf.valid_link(dict(CASE,url=url), 'Santiago'))
        self.assertFalse(pdf.valid_link(CASE, 'Providencia'))

    def test_incorpora_respaldo_sin_duplicar_y_respeta_la_fecha(self):
        cases = [dict(CASE),dict(CASE,date='2025-10-28'),dict(CASE,address='Otra dirección 25')]
        pdf.apply_verified('Santiago',cases,INDEX)
        pdf.apply_verified('Santiago',cases,INDEX)
        self.assertEqual([c['address'] for c in cases],['Alameda 2340','','Otra dirección 25'])
        self.assertEqual(cases[0]['addressProof']['page'],2)
        self.assertEqual(cases[0]['trade'],'Servicios tecnológicos')
        self.assertEqual(len(cases),3)

    def test_numero_corregido_conserva_historial_y_deteccion(self):
        for city,num,day,old,new,accuracy in [
            ('Providencia','319','2026-03-06','Holanda 22','Av. Holanda 222','municipal'),
            ('Las Condes','1512','2026-05-05','Av. Apoquindo 7835','Av. Apoquindo 7935','predio')]:
            case = dict(number=num,date=day,address=old,history=[dict(number='947')])
            before = dict(checked='2026-12-19',cases=[case])
            after = dict(checked='2026-12-20',cases=[case.copy()])
            pdf.restore(city,after,before,{})
            mark_seen(after,before)
            c = after['cases'][0]
            self.assertEqual((c['address'],c['precision'],c['detected']),(new,accuracy,'2026-12-19'))
            self.assertEqual(case['address'],old)
            self.assertEqual(c['history'],case['history'])

    def test_acto_vinculado_como_fuente(self):
        c = dict(number='278',date='2026-02-25',address='Av. Eliodoro Yáñez 1352',history=[])
        pdf.apply_verified('Providencia',[c],{})
        self.assertNotIn('addressProof',c)
        c['history'].append(dict(number='1033'))
        pdf.apply_verified('Providencia',[c],{})
        self.assertEqual(c['addressProof']['number'],'1033')

    def test_fallo_de_red_no_inventa_direcciones_y_rota_la_cola(self):
        cases = [dict(CASE,number=n,url=BASE+'2026/'+n+'.pdf') for n in ('102','101')]
        tried = []
        def failed(case, city):
            tried.append(case['number'])
            raise HTTPError(case['url'],503,'No disponible',{},None)
        with TemporaryDirectory() as folder, patch.object(pdf.shutil,'which',return_value=True):
            for attempt in range(2):
                pdf.scan('Santiago',cases,INDEX,Path(folder)/'cola.json',failed)
        self.assertEqual(tried,['102','101'])
        self.assertTrue(all(not c['address'] and not c['point'] for c in cases))

    def test_conservar_respaldo_automatico_del_mismo_decreto(self):
        new = dict(CASE,number='30',url=BASE+'2026/30.pdf')
        known = dict(new,**parse([P1,P2]))
        known['addressProof']['number']='30'
        db = dict(cases=[new,dict(new,date='2025-10-28')])
        pdf.restore('Santiago',db,dict(cases=[known]),INDEX)
        self.assertEqual([e['address'] for e in db['cases']],['Alameda 2340',''])


    def test_revision_santiago_se_reaplica_a_registros_sin_direccion(self):
        import gzip
        import json
        from scripts.refresh import ROOT
        with gzip.open(ROOT/'scripts/calles_stgo.json.gz') as handle:
            index = json.load(handle)
        cases = [dict(CASE, number=num, date=record['date'])
                 for num, record in pdf.VERIFIED['Santiago'].items() if record['date'] <= '2026-12-20']
        pdf.apply_verified('Santiago', cases, index)
        by_number = {c['number']:c for c in cases}
        self.assertGreaterEqual(len(by_number),164)
        for c in cases:
            self.assertTrue(c['point'],c['number'])
            self.assertTrue(c['address'])
            self.assertEqual(c['addressProof']['number'],c['number'])
        self.assertEqual(by_number['174']['address'],'Santa Rosa 2253-B')
        self.assertEqual(by_number['10627']['unit'],'Local 31')
        self.assertEqual(by_number['10627']['address'],'Victoria 1016-1020')
        self.assertEqual(by_number['10627']['point'],by_number['10624']['point'])
        self.assertEqual(by_number['312']['replacedBy'],'8748')
        self.assertEqual(by_number['8748']['address'],'Phillips 489')
        self.assertEqual(by_number['2816']['precision'],'referencia')
        self.assertIn('Acceso', by_number['2816']['geoReference'])
        self.assertEqual(by_number['10052']['addressProof']['page'],3)
