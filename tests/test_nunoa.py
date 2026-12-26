"""Corte de MU186, evidencia municipal y conservación del histórico."""
from datetime import date
import gzip
import json
from unittest import TestCase
from unittest.mock import patch

from scripts import decretos, nunoa, refresh

TODAY = date(2026, 12, 26)
ORDER = 'Claúsurase y prohíbase el funcionamiento de la actividad comercial'
BASE = 'http://sidi.nunoa.cl/transparencia/'
INDEX = {'IRARRAZAVAL': [['3502', -33.455, -70.594]]}


def record(number, day='2026-11-19', text=ORDER):
    year = day[:4]
    path = ('Actos y resoluciones con efectos sobre terceros/Decretos Histórico/'
            f'Decretos {year}/Noviembre {year}')
    url = BASE + year + '/' + str(number) + '.pdf'
    return ['62819578','62170384',path,'Municipalidad de Ñuñoa','MU186','',year,
            'Noviembre','Decretos','Decreto','Permisos y otros',str(number),
            day.replace('-','/')+' 00:00:00.000','No Aplica','','','',text,
            'a href='+url+' target=_blankEnlace/a','SÍ']


class Nunoa(TestCase):
    def test_serie_y_anios_siguientes(self):
        row = record(7, text=ORDER+' razón social TITULAR PRIVADO')
        copy = row.copy()
        copy[2] = copy[2].replace('Decretos Histórico/Decretos ', 'Decretos de Permisos y otros/')
        inactive = record(9)
        inactive[19] = 'NO'
        outside = record(10)
        outside[4] = 'MU308'
        data = nunoa.parse([record(7,'2025-11-19'),row,row,copy,inactive,outside,
                            record(7,'2027-11-19'),record(8,'2028-11-19')],date(2027,12,1))
        self.assertEqual([c['date'] for c in data['cases']], ['2027-11-19','2026-11-19'])
        self.assertEqual(data['count'],2)
        self.assertNotIn('TITULAR',str(data))
        self.assertTrue(all(c['point'] is None for c in data['cases']))
        self.assertIn('MU186&pagina=62819578', data['cases'][0]['source'])
        with self.assertRaises(ValueError):
            nunoa.parse([row,record(7,'2026-11-11')],TODAY)

    def test_separa_actos_y_errores_de_redaccion(self):
        for text in (ORDER, 'Clúsurase y prohíbase el funcionamiento comercial',
                     'Clausúra y prohíbase el funcionamiento de actividad comercial',
                     'Ordénese la clausura inmediata del establecimiento comercial'):
            self.assertEqual(nunoa.classify(text),'Clausura')
        for text in ('Se solicita la clausura del establecimiento',
                     'Apruébase cláusula de contrato', 'Autorízase el cierre temporal de la calle',
                     'Déjese sin efecto la clausura del local','Prorrógase la clausura del local',
                     'Alcese en forma definitiva la clausura','Alcese en forma temporal la clausura'):
            self.assertNotEqual(nunoa.classify(text),'Clausura')
        self.assertEqual(nunoa.classify('Álcese en forma provisoria la clausura'),'Alzamiento temporal')

    def test_url_y_folio_municipal(self):
        c = nunoa.parse([record(99)],TODAY)['cases'][0]
        self.assertTrue(decretos.valid_link(c,'Ñuñoa'))
        for bad in (BASE+'2026/98.pdf', BASE+'2025/99.pdf', BASE+'2026/99.pdf?x=1',
                    BASE+'../99.pdf',c['url'].replace('.cl/', '.cl.externo/')):
            self.assertFalse(decretos.valid_link(dict(c,url=bad),'Ñuñoa'))

    def test_direccion_corrobora_orden_y_folio(self):
        c = nunoa.parse([record(99)],TODAY)['cases'][0]
        a = 'DECRETO N°: 00099/2026. Inmueble ubicado en Avenida Irarrázaval N°3502 local 1.'
        b = ('DECRETO: 1. CLAUSÚRASE Y PROHÍBASE, el funcionamiento de la actividad comercial '
             'ubicada en Avenida Irarrázaval N°3502 local 1, por no contar con patente municipal.')
        found = decretos.extract([a,b],c,'Ñuñoa',INDEX)
        self.assertEqual(found['address'],'Av. Irarrázaval 3502')
        self.assertEqual(found['unit'],'Local 1')
        self.assertEqual(found['addressProof']['page'],2)
        self.assertEqual(found['reason'],'Funcionamiento sin patente')
        for docs in [[a.replace('99','98'),b], [a.replace('2026','2025'), b],
                     [a.replace('3502','1234'),b], [a,b.replace('ubicada','domicilio particular ubicado')]]:
            self.assertIsNone(decretos.extract(docs,c,'Ñuñoa',INDEX))

    def test_alza_futura_precisa_folio_y_fecha(self):
        rows=[record(42),record(43,'2026-11-20','Álcese en forma definitiva la clausura del local')]
        db=nunoa.parse(rows,TODAY)
        self.assertEqual(len(db['other']),1)
        doc=('DECRETO N°: 00043/2026. Decreto Alcaldicio N°42 de fecha 19 de noviembre de 2026, '
             'que decreta la clausura del local comercial.')
        act=db['other'][0]
        for day in ['18','19']:
            act.update(decretos.extract([doc.replace('19',day)],act,'Ñuñoa',INDEX))
            nunoa.link(db)
            self.assertEqual(bool(db['cases'][0]['history']), day=='19')
        new=nunoa.parse(rows,TODAY,db)
        self.assertEqual(new['cases'][0]['history'][0]['number'],'43')
        self.assertEqual(new['count'],2)

    def test_misma_version_conserva_2026(self):
        old=nunoa.parse([record(7,'2026-01-01')],TODAY)
        old.update(catalogVersion='abc',checked='2028-11-10')
        with patch.object(nunoa.portal,'Catalogue') as source:
            source.return_value.version='abc'
            new=nunoa.fetch(date(2028,11,11),old)
            self.assertEqual(new['cases'][0]['date'],'2026-01-01')
            self.assertEqual(new['checked'],'2028-11-11')
            source.return_value.read.assert_not_called()

    def test_serie_publicada_con_ordenes_y_actos_colectivos(self):
        raw = refresh.previous_data(refresh.ROOT/'docs/nunoa.js','NUNOA',None)
        nunoa.validate(raw,{})
        with gzip.open(refresh.ROOT/'scripts/calles_nunoa.json.gz') as f:
            index=json.load(f)
        cases={c['number']:c for c in raw['cases'] if c['date'][:4]=='2026'}
        self.assertGreaterEqual(len(cases),49)
        self.assertIn('IRARRAZAVAL',index)
        self.assertEqual(cases['2907']['address'],'Av. Manuel Montt 2559')
        self.assertEqual(cases['2907']['unit'],'Local 1')
        self.assertEqual(cases['1183']['addressProof']['page'],2)
        self.assertEqual(cases['1212']['precision'],'referencia')
        for n in ('1051','1064','1065'):
            self.assertIn('1232',[a['number'] for a in cases[n]['history']])
        self.assertTrue(cases['822']['reviewLift'])
        self.assertTrue(cases['1051']['notice'])
        for n in decretos.VERIFIED['Ñuñoa']:
            self.assertTrue(cases[n]['point'],n)
            self.assertTrue(decretos.valid_link(cases[n],'Ñuñoa'))
        with self.assertRaises(ValueError):
            nunoa.validate(dict(raw,months=['2026-01']),raw)
        with self.assertRaises(ValueError):
            nunoa.validate(dict(raw,cases=raw['cases'][1:]),raw)
