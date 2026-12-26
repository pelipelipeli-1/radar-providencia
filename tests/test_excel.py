"""Prueba del botón y del XLSX real con datos ficticios y sin dependencias de red."""
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

DOCS = Path(__file__).resolve().parents[1] / "docs"

# Node ejecuta los mismos scripts que la página. Se reemplazan solo los controles,
# el reloj, la distancia de Leaflet y el destino de la descarga.
PAGE = r"""
const noop=()=>{}, nodes=new Map();
const node=()=>({value:'', setAttribute:noop, append:noop, remove:noop, replaceChildren:noop,
  classList:{toggle:noop,add:noop},click(){if(!this.download.endsWith('.xlsx'))throw Error('Extensión')}});
const element=id=>{if(!nodes.has(id))nodes.set(id,node());return nodes.get(id)};
const document={getElementById:element,querySelector:element,querySelectorAll:()=>[],body:node(),
  createElement:node,addEventListener:noop};
const location={protocol:'file:',hash:'#santiago'}, matchMedia=()=>({matches:false});
const fitGroups=noop,showPins=noop,setInterval=noop,setTimeout=noop;
const map={distance:()=>1250},baquedano=[];
const Date=class extends globalThis.Date {
  constructor(...args){super(...(args.length?args:['2026-12-20T18:00:00Z']))}
};
const URL={createObjectURL(blob){blob.arrayBuffer().then(data=>process.stdout.write(Buffer.from(data)));
  return 'blob:prueba'}};
const base={date:'2026-12-18',number:'17',address:'Café & Sol 4',point:[-33.44,-70.65],
  unit:'Local 1',trade:'=2+1',reason:'Obras <pendientes>',precision:'numeración',
  history:[],url:'https://transparencia.munistgo.cl/17.pdf'};
const db={checked:'2026-12-20',cases:[],other:[]};
const window={addEventListener:noop,NUNOA:{...db,months:['2026-11']},CONDES:db,REGISTRO:{...db,cases:[{...base,number:'4'}]},
  SANTIAGO:{...db,cases:[{...base,addressProof:{number:'17',page:2,method:'ocr'}},{...base,number:'18',unit:'Local 2',date:'2026-12-19',
    history:[{kind:'Alzamiento',number:'27',date:'2026-12-20',url:'https://transparencia.munistgo.cl/27.pdf'}]},
    {...base,number:'8',point:null,address:'',url:'javascript:void(0)',date:'2025-12-20'},
    {...base,number:'7',date:'2025-12-19'},{...base,number:'9',date:'2026-12-21'}]}};
"""


@unittest.skipUnless(shutil.which("node"), "Requiere Node.js con Blob y TextEncoder")
class Excel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scripts = [(DOCS / f"{name}.js").read_text(encoding="utf8") for name in ("xlsx", "excel", "app")]
        code = "\n".join([PAGE, *scripts, "$('excel').onclick();"])
        result = subprocess.run(["node", "-"], input=code.encode(), capture_output=True, timeout=20)
        if result.returncode or not result.stdout:
            raise AssertionError(result.stderr.decode())
        with ZipFile(BytesIO(result.stdout)) as z:
            if z.testzip():
                raise AssertionError("ZIP dañado")
            cls.parts = {f: ET.fromstring(z.read(f)) for f in z.namelist()}
        cls.sheets = [cls.parts[f"xl/worksheets/sheet{i}.xml"] for i in range(1, 5)]

    def rows(self, i):
        table = self.sheets[i-1].find("{*}sheetData")
        raw = [["".join(c.itertext()) for c in r] for r in table if int(r.get("r")) >= 5]
        return [dict(zip(raw[0], row, strict=True)) for row in raw[1:]]

    def test_cobertura_anual_y_seleccion(self):
        places = self.rows(1)
        self.assertEqual(len(places), 2)  # Misma calle en dos comunas.
        self.assertEqual({r["Comuna"]: (r["Decretos"],r["En selección"]) for r in places},
                         {"Santiago": ("2","Sí"), "Providencia": ("1","No")})
        self.assertEqual({r["Decreto N.º"] for r in self.rows(2)}, {"17","18","4"})
        self.assertEqual([r["Decreto N.º"] for r in self.rows(3)], ["8"])
        self.assertEqual([(r["Clausura N.º"],r["Acto N.º"]) for r in self.rows(4)], [("18","27")])
        self.assertEqual(places[0]["Prioridad del mapa"], "Muy alta")
        self.assertEqual(self.rows(3)[0]["Prioridad"], "Verificar situación")

    def test_prioridad_por_dia_filtro_y_excel(self):
        scripts = [(DOCS / f"{name}.js").read_text(encoding="utf8") for name in ("xlsx", "excel", "app")]
        checks = r"""
const assert=require('node:assert/strict');
const expected=[
  [0,15,'hot','Muy alta'],[16,30,'warm','Alta'],[31,60,'amber','Media-alta'],
  [61,90,'cold','Media'],[91,180,'follow','Seguimiento'],[181,365,'verify','Verificar situación']
];
const dated=n=>({...base,number:String(n),address:'Calle '+n,
  date:new Date(Date.parse(lastDay)-n*86400000).toISOString().slice(0,10)});
window.SANTIAGO.cases=expected.flatMap(([lo,hi])=>[dated(lo),dated(hi)]);
cases=activeCases().filter(c=>c.src.slug==='santiago');
for(const [lo,hi,tone,label] of expected){
  for(let n=lo;n<=hi;n++){
    const p=priorityFor(dated(n));
    assert.equal(p.label,label);
    assert.equal(p.tone,tone);
  }
  settings.period=7;
  setPriority(tone);
  assert.equal(settings.period,0);
  assert.deepEqual(filtered().map(g=>elapsed(g.priority.date)),[lo,hi]);
  assert.ok(filtered().every(g=>g.tone===tone));
  assert.ok($('legendRows').innerHTML.includes(label));
}
for(const [change,label] of [[{replacedBy:'88'},'Orden reemplazada'],
  [{history:[{kind:'Alzamiento'}]},'Con alzamiento'],[{history:[{kind:'Suspensión'}]},'Con suspensión']]){
  const c={...cases[0],...change};
  assert.equal(priorityFor(c).label,label);
  assert.equal(priorityFor(c).tone,'lift');
}
const limited={...dated(15),history:[{kind:'Alzamiento parcial'}]};
assert.equal(priorityFor(limited).label,'Muy alta');
assert.ok(tag(limited).includes('Alzamiento limitado'));
assert.equal(topPriority([{tone:'follow'},{tone:'lift'},{tone:'amber'}]).tone,'amber');
assert.equal(topPriority([{tone:'lift'}]),undefined);
reset(true);
assert.equal(groups.length,12);
setPriority('follow'); render();
$('excel').onclick();
"""
        code = "\n".join([PAGE, *scripts, checks])
        result = subprocess.run(["node", "-"], input=code.encode(), capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        with ZipFile(BytesIO(result.stdout)) as z:
            xfs = ET.fromstring(z.read("xl/styles.xml")).find("{*}cellXfs")
            for sheet, title in [(1, "Prioridad del mapa"), (2, "Prioridad")]:
                table = ET.fromstring(z.read(f"xl/worksheets/sheet{sheet}.xml")).find("{*}sheetData")
                rows = [r for r in table if int(r.get("r")) >= 5]
                headers = ["".join(c.itertext()) for c in rows[0]]
                cells = [r[headers.index(title)] for r in rows[1:]]
                self.assertEqual(["".join(c.itertext()) for c in cells],
                                 [v for v in ["Muy alta", "Alta", "Media-alta", "Media",
                                              "Seguimiento", "Verificar situación"] for _ in range(2)])
                self.assertEqual(len({xfs[int(c.get("s"))].get("fillId") for c in cells}), 6)
                marked = ["".join(r[headers.index("En selección")].itertext()) for r in rows[1:]]
                self.assertEqual(marked, ["No"] * 8 + ["Sí"] * 2 + ["No"] * 2)

    def test_nunoa_historico_excel_y_cambio_de_comuna(self):
        scripts = [(DOCS / f"{name}.js").read_text(encoding="utf8") for name in ("xlsx", "excel", "app")]
        data = r"""
window.NUNOA.cases=['2025-12-31','2026-01-01','2027-04-15','2027-04-17'].map((date,i)=>({
 ...base,date,number:String(i+1),address:'Calle '+i,url:'http://sidi.nunoa.cl/Decretos'+date.slice(0,4)+'/'+(i+1)+'.pdf',
 addressProof:{number:String(i+1),page:1,method:'manual'},notice:'Verificar el domicilio'
}));
location.hash='#nunoa';
"""
        checks = r"""
const assert=require('node:assert/strict');
assert.deepEqual(groups.map(g=>g.latest.date),['2027-04-15']);
assert.equal($('since2026').hidden,false);
location.hash='#nunoa/desde-2026';openRoute();
assert.deepEqual(groups.map(g=>g.latest.date),['2027-04-15','2026-01-01']);
assert.equal(archiveMode(),true);
assert.ok(eventCard(groups[0].latest).includes('Verificar el domicilio'));
assert.ok(!officialLink('http://sidi.nunoa.cl.otro.cl/Decretos2027/3.pdf'));
assert.ok(!officialLink('http://sidi.nunoa.cl/Decretos2027/3.pdf?mal=1'));
$('excel').onclick();
changeCity('all');render();
assert.equal(archiveMode(),false);
assert.equal($('since2026').hidden,true);
assert.ok(groups.every(g=>g.latest.date>='2026-04-16'));
"""
        page=PAGE.replace("2026-12-20T18:00:00Z","2027-04-16T18:00:00Z")
        code = "\n".join([page,data,*scripts,checks])
        result = subprocess.run(["node","-"],input=code.encode(),capture_output=True,timeout=20)
        self.assertEqual(result.returncode,0,result.stderr.decode())
        with ZipFile(BytesIO(result.stdout)) as z:
            refs=ET.fromstring(z.read("xl/worksheets/_rels/sheet2.xml.rels"))
            targets=[ref.get("Target") for ref in refs]
            self.assertIn("http://sidi.nunoa.cl/Decretos2026/2.pdf#page=1",targets)
            self.assertIn("http://sidi.nunoa.cl/Decretos2027/3.pdf",targets)
            self.assertFalse(any("Decretos2025" in url or "Decretos2027/4" in url for url in targets))
            self.assertIn("Verificar el domicilio",z.read("xl/worksheets/sheet2.xml").decode())

    def test_datos_y_enlaces(self):
        for sheet in self.sheets:
            self.assertIsNotNone(sheet.find("{*}autoFilter"))
            self.assertIsNotNone(sheet.find(".//{*}pane"))
            self.assertIsNone(sheet.find(".//{*}f"))
        first = self.rows(2)[0]
        self.assertEqual(first["Dirección"], "Café & Sol 4")
        self.assertEqual(first["Giro"], "=2+1")
        self.assertEqual(first["Motivo"], "Obras <pendientes>")
        self.assertEqual(first["Latitud"], "-33.44")
        self.assertEqual(first["Antigüedad (días)"], "1")
        self.assertEqual(first["Prioridad"], "Con alzamiento")
        targets = [e.get("Target") for part in self.parts.values() for e in part
                   if e.get("TargetMode") == "External"]
        self.assertTrue(all(t.startswith("https://") for t in targets))
        self.assertIn("https://transparencia.munistgo.cl/27.pdf", targets)
        self.assertIn("https://transparencia.munistgo.cl/17.pdf#page=2", targets)
        scanned = next(row for row in self.rows(2) if row["Decreto N.º"]=="17")
        self.assertEqual(scanned["Revisión del PDF"],"OCR automático")
        self.assertEqual(scanned["Origen de la dirección"],"Decreto N.º 17 · pág. 2")
        self.assertTrue(any("www.google.com/maps/" in t and "%26" in t for t in targets))
