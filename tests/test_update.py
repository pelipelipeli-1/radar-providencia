import unittest,datetime,csv,io,gzip,json
from scripts.update import parse, ROOT, locate, write

def act(num,day,text,link='https://firma.providencia.cl/test'):
    return ['2026','Enero','Decreto','Exento',num,day,'','','','',text,link,'']

def data(rows):
    f=io.StringIO()
    csv.writer(f,delimiter=';').writerows(rows)
    return parse(f.getvalue().encode(),datetime.date(2026,12,19),{'PIO NONO':[['79',-33.43367,-70.63557],['99',-33.43343,-70.63572]]})

class Tests(unittest.TestCase):
    def test_link(self):
        d=data([act(91,'01-01-2026','Clausúrese el establecimiento comercial cuyo giro es CAFÉ, de propiedad de don EJEMPLO, ubicado en calle PIO NONO N°93, LOCAL 102, por funcionar sin autorización municipal.'),
                act(93,'02-01-2026','Autorízase el alzamiento temporal de la clausura dispuesta por el Decreto Alcaldicio EX.N°91 de 1 de enero de 2026.'),
                act(102,'03-01-2026','Álzase la clausura dispuesta por el Decreto Alcaldicio EX.N°91 de 1 de enero de 2025.'),
                act(201,'04-01-2026','Álzase la clausura dispuesta por el Decreto Alcaldicio EX.N°91 de 1 de enero de 2026.')])
        c=d['cases'][0]
        self.assertEqual(c['trade'],'Café')
        self.assertEqual(c['unit'],'Local 102')
        self.assertEqual(c['address'],'Pío Nono 93')
        self.assertEqual(c['precision'],'interpolada')
        self.assertNotIn('EJEMPLO',str(d))
        self.assertEqual([h['kind'] for h in c['history']],['Alzamiento','Alzamiento temporal'])
        self.assertEqual(d['other'][0]['ref'],'2025-91')
    def test_ambiguous(self):
        d=data([act(1,'01-01-2026','Clausúrase el establecimiento.','javascript:alert(1)'),
                act(1,'01-01-2026','Clausúrese el establecimiento.'),
                act(2,'03-01-2026','Álzase la clausura dispuesta por el Decreto Alcaldicio EX.N°1 de 1 de enero de 2026.')])
        self.assertEqual(len(d['other']),1)
        self.assertIsNone(d['cases'][0]['point'])
        self.assertFalse(d['cases'][0]['url'])
    def test_new_year(self):
        d=data([act(93,'29-12-2026','Clausúrese el establecimiento comercial ubicado en calle Pío Nono N°93.'),
                act(5,'02-01-2027','Álzase la clausura dispuesta por Decreto Alcaldicio EX.N°93 de 29 de diciembre de 2026.')])
        self.assertEqual(d['cases'][0]['history'][0]['number'],'5')
    def test_invalid_export(self):
        with self.assertRaises(ValueError):write(data([]))
    def test_street_index(self):
        with gzip.open(ROOT/'scripts/calles.json.gz','rt') as f:idx=json.load(f)
        self.assertEqual(locate(idx,'ANTONIO BELLET','126')[1],'numeración')
        self.assertIsNone(locate(idx,'PIO NONO','9999')[0])
    def test_snapshot(self):
        db=json.loads((ROOT/'docs/datos.js').read_text().split('=',1)[1].strip().rstrip(';'))
        self.assertEqual(db['count'],len(db['cases'])+len(db['other'])+sum(len(c['history']) for c in db['cases']))
        for c in db['cases']:
            if c['point']:
                y,x=c['point']
                self.assertTrue(-33.48<y<-33.39 and -70.67<x<-70.55)
