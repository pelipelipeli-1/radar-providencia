import csv
import io
import json
from datetime import date
from unittest import TestCase
from scripts import santiago as st
from scripts.refresh import ROOT, mark_seen

TODAY = date(2026, 12, 20)
STREETS = {'FRANKLIN': [['741', -33.47269, -70.64317]],
           'CATEDRAL': [['1462', -33.43827, -70.65771]]}


def table(*rows):
    out = io.StringIO()
    writer = csv.writer(out, delimiter=';')
    writer.writerow(['Año', 'Mes', '', 'Tipo', 'Denominación', 'Número del acto', 'Fecha',
                     'Fecha de publicación', '', '', '', 'Breve descripción del objeto del acto', 'Vínculo'])
    for number, day, description in rows:
        year = '2026' if number == 6 and day == '24/07/2025' else day[-4:]
        link = f"https://transparencia.munistgo.cl/web2/file/tei/INFORMATICA%202014/DECRETOS%202DA/{year}/{number}.pdf"
        writer.writerow([year, '', '', 'Decreto', 'DECRETO SECCIÓN 2DA.', number, day,
                         '19/12/2026', '', '', '', description, f"<a href='{link}'>Enlace</a>"])
    return out.getvalue().encode('latin1'), len(rows)


def data(*rows):
    return st.parse({2026: table(*rows)}, TODAY, STREETS)


class SantiagoTest(TestCase):
    def test_rolling_anniversary(self):
        self.assertEqual(st.start_day(date(2028, 2, 29)), date(2027, 2, 28))
        db = st.parse({2013: table((5, '20/12/2013', 'CLAUSURA')),
                       2025: table((1, '19/12/2025', 'CLAUSURA'), (2, '20/12/2025', 'CLAUSURA')),
                       2026: table((3, '20/12/2026', 'CLAUSURA'), (4, '21/12/2026', 'CLAUSURA'),
                                   (6, '24/07/2025', 'CLAUSURA'))}, TODAY, STREETS)
        self.assertEqual([e['number'] for e in db['cases']], ['3', '2'])
        st.trim(db, date(2026, 12, 21))
        self.assertEqual(db['count'], 1)

    def test_pending(self):
        order = (9678, '28/10/2026', 'CLAUSURA')
        db = data(order, order, (111, '25/11/2026', 'CLAuSURA TITULAR PRIVADO N°123'))
        self.assertEqual(db['count'], 2)
        self.assertNotIn('PRIVADO', str(db))
        self.assertTrue(all(not c['point'] for c in db['cases']))
        self.assertTrue(db['cases'][-1]['url'].endswith('/2026/9678.pdf'))

    def test_scope(self):
        db = data((100, '09/11/2026', 'RECHAZA ALZA CLAUSURA'),
                  (101, '09/11/2026', 'DEJA SIN EFECTO Y CLAUSURA'),
                  (102, '09/11/2026', 'ALZA CLAUSURA 2DA.N°1643/2013, FRANKLIN N°741'),
                  (103, '09/11/2026', 'MODIFICA CLAUSURA'),
                  (104, '09/11/2026', 'SUSPENDE CLAUSURA'),
                  (105, '09/11/2026', 'DEJA SIN EFECTO CLAUSURA'))
        self.assertEqual(len(db['other']), 6)
        self.assertFalse(db['cases'])

    def test_address_only_from_explicit_order_or_confirmed_reference(self):
        db = data((5, '01/02/2026', 'CLAUSURA'),
                  (6, '02/02/2026', 'ALZA CLAUSURA 2DA.N°5/26, FRANKLIN N°741, LOCAL B-42'),
                  (7, '03/02/2026', 'CLAUSURA CATEDRAL N|1462, FOOD TRUCK N°11'),
                  (8, '04/02/2026', 'SUSPENDE CLAUSURA 2DA.N°7/2026, CATEDRAL N°1462'))
        a, b = db['cases']
        self.assertEqual((a['address'],a['unit']), ('Catedral 1462', 'Food truck 11'))
        self.assertEqual(a['history'][0]['kind'], 'Suspensión')
        self.assertEqual((b['address'],b['unit'],b['addressFrom']), ('Franklin 741','Local B-42','6'))
        self.assertEqual(b['history'][0]['kind'], 'Alzamiento')
        prev = data((5, '01/02/2026', 'CLAUSURA'))
        prev['checked'] = '2026-02-01'
        mark_seen(db, prev)
        self.assertEqual(b['detected'], '2026-02-01')

    def test_ambiguous_reference(self):
        db = data((10, '10/02/2026', 'CLAUSURA'),
                  (11, '14/02/2026', 'SUSPENDE CLAUSURA 2DA.N°10/26, FRANKLIN N°741'),
                  (12, '19/02/2026', 'ALZA CLAUSURA 2DA.N°10/26, CATEDRAL N°1462'))
        self.assertFalse(db['cases'][0]['address'])

    def test_reject_incomplete_or_unknown_format(self):
        raw, _ = table((5, '10/02/2026', 'CLAUSURA'))
        for rawfile, expected in [(raw, 2), (b'<html>',1), (raw,0)]:
            with self.assertRaises(ValueError):
                st.parse({2026:(rawfile,expected)}, TODAY, STREETS)
        db = st.parse({2026: (raw.replace(b'transparencia.munistgo.cl', b'example.org'),1)},TODAY,STREETS)
        self.assertFalse(db['cases'][0]['url'])

    def test_published_data(self):
        raw = (ROOT/'docs/santiago.js').read_text(encoding='utf-8')
        db = json.loads(raw.removeprefix('window.SANTIAGO=').strip().rstrip(';'))
        st.validate(db, date.fromisoformat(db['checked']))
        ids = {(c['date'][:4], c['number']) for c in db['cases']}
        self.assertEqual(len(ids), len(db['cases']))
        for c in db['cases']:
            if c['point']:
                self.assertTrue(c['address'])
            if 'addressFrom' in c:
                self.assertIn(c['addressFrom'], [a['number'] for a in c['history']])
            self.assertLessEqual(c['detected'], db['checked'])


class CatalogueTest(TestCase):
    def test_range_search_excludes_unrelated_rows_and_preserves_split_lines(self):
        from unittest.mock import patch

        def line(org, page_id):
            fields = [str(page_id), '1', 'Página', 'Organismo', org] + ['dato'] * 15
            return (';'.join(fields) + '\r\n').encode('latin1')

        raw = (line('AA001', 1) * 8500 + line('MU307', 2) * 12000 +
               line('MU308', 62076743) * 900 + line('MU308', 61172851) +
               line('MU308', 60446600) + line('MU309', 1) * 5000)

        class File:
            total = len(raw)
            def read(self, start, size):
                return raw[start:start+size]

        with patch.object(st.portal, 'CHUNK', 65536):
            rows = list(st.portal.municipality(File()))
        self.assertEqual(len(rows), 901)
        self.assertEqual(set(r[4] for r in rows), {'MU308'})
        self.assertEqual(rows[-1][0], '61172851')

    def test_matching_original_and_annual_csv(self):
        sample = ['62076743','58656102','Pagina Actos/Decretos Sección 2da Municipal/Decretos Sección 2da 2026',
                  'Municipalidad de Santiago','MU308','2026/12/16','2026','Noviembre',
                  'Otros','Decreto','DECRETO SECCIÓN 2DA.','10627','2026/11/20 00:00:00.000',
                  '2026/12/14 00:00:00.000','','No','','CLAUSURA VICTORIA N10161020 LOCAL 31',
                  'a href=https://transparencia.munistgo.cl/web2/file/tei/INFORMATICA%202014/DECRETOS%202DA/2026/10627.pdf target=_blankEnlace/a','SÍ']
        next_year = date(2027,1,15)
        tables,pages = st.portal.extract([sample, sample[:-1]+['NO']],next_year)
        self.assertEqual(tables[2026][1],1)
        index = {'VICTORIA': [['1016',-33.46,-70.65]]}
        actual = st.parse(tables,next_year,index,pages)
        expected = st.parse({2026:table((10627,'20/11/2026','CLAUSURA VICTORIA N°1016-1020, LOCAL 31'))},
                            next_year,index)
        a,b = actual['cases'][0], expected['cases'][0]
        for key in ('date','url','address','point','number','unit','source'):
            self.assertEqual(a[key],b[key])
        self.assertEqual(a['published'],'2026-12-14')
        self.assertEqual(st.portal.restore('CLAUSURA VICTORIA N1234',2026,'10627'),'CLAUSURA VICTORIA N1234')

    def test_unchanged_catalogue_still_expires_old_decrees(self):
        from unittest.mock import patch
        today=date(2026,12,21)
        db=st.parse({2025:table((3,'20/12/2025','CLAUSURA'))},TODAY,STREETS)
        db.update(catalogVersion='stable')
        with patch.object(st.portal, 'Catalogue') as catalog:
            catalog.return_value.version='stable'
            fresh=st.fetch(today,{},db)
            self.assertEqual(fresh['cases'],[])
            self.assertEqual(fresh['checked'],'2026-12-21')
            catalog.return_value.read.assert_not_called()
