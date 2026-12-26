"""Regenera los datos geográficos a partir del extracto Santiago.osm.pbf de BBBike.
Solo para mantenimiento de cartografía. El proceso diario usa los archivos ya preparados.
"""
import osmium as o, json, sys, gzip, re
from pathlib import Path
from collections import defaultdict
from update import streetkey
ROOT=Path(__file__).resolve().parents[1]

def make(roads,areas,points,metros,poly,extension=False,centro=False,nunoa=False):
    from PIL import Image,ImageDraw
    def pos(x,y):return round((x+70.7)*50000),round((y+33.5)*50000)
    m=Image.new('1',(14000,8500))
    ImageDraw.Draw(m).polygon([pos(x,y) for x,y in poly],fill=1)
    addresses=defaultdict(list)
    for s,n,y,x in points:
        if not inzone(x,y) or not m.getpixel(pos(x,y)) or not n.isdigit() or ';' in s:continue
        key=streetkey(s)
        addresses[key].append([n,y,x])
    filename = ('calles_nunoa.json.gz' if nunoa else 'calles_stgo.json.gz' if centro
                else 'calles_lc.json.gz' if extension else 'calles.json.gz')
    with gzip.open(ROOT/'scripts'/filename,'wt',encoding='utf8') as f:json.dump(addresses,f,separators=(',',':'),ensure_ascii=False)
    def xy(x,y):return [round((x+70.6)*1e5),round((-y-33.4)*1e5)]
    def flat(c):return [v for p in c for v in xy(*p)]
    if nunoa:
        # El plano base cubre toda Ñuñoa. Solo falta su límite, sin duplicar vías.
        (ROOT/'docs'/'limite_nunoa.js').write_text(
            'window.LIMITE_NUNOA='+json.dumps(flat(poly),separators=(',',':'))+';\n', encoding='utf8')
        return
    shapes=defaultdict(list)
    names={}
    for k,n,c in roads:
        kind=next((i for i,group in enumerate([('residential','road','pedestrian','unclassified','living_street'),('tertiary','secondary','trunk_link','primary_link','motorway_link'),('primary','trunk','motorway')]) if k in group),None)
        if kind is None or len(c)<2:continue
        shapes[str(kind)].append(flat(c))
        if n and len(n)<52:
            a,b=c[0],c[-1]
            l=((a[0]-b[0])**2*.7+(a[1]-b[1])**2)**.5
            idx=(n,round(a[0]*95),round(a[1]*95))
            if idx not in names or names[idx][0]<l:names[idx]=[l,kind,n.replace('Avenida ','Av. '),*xy(*a),*xy(*b)]
    for k,n,c in areas:
        if len(c)<2:continue
        if k=='bridge':shapes['bridge'].append(flat(c))
        elif k=='water' and c[0]!=c[-1]:
            if 'Mapocho' in n:shapes['river'].append(flat(c))
        elif c[0]==c[-1] and (max(x for x,y in c)-min(x for x,y in c))>.00013:shapes[k].append(flat(c))
    out={'shapes':shapes,'names':[r[1:] for r in sorted(names.values(),key=lambda r: (-r[1],-r[0])) if r[0]>.00058], 'metros':[[n,*xy(x,y)] for n,y,x in metros if n not in ('Cumbre','Pío Nono')],'boundary':flat(poly)}
    fname,variable=('centro.js','CENTRO') if centro else ('oriente.js','ORIENTE') if extension else ('base.js','BASE')
    (ROOT/'docs'/fname).write_text('window.'+variable+'='+json.dumps(out,separators=(',',':'),ensure_ascii=False)+';\n',encoding='utf8')
roads=[];points=[];metros=[];areas=[]
def original(x,y):return -70.673<x<-70.555 and -33.476<y<-33.39
def east(x,y):return -70.673<x<-70.45 and -33.476<y<-33.34
def inzone(x,y):return east(x,y) or (-70.699<x<-70.615 and -33.493<y<-33.41)
def node(t,x,y):
 if t.get('addr:housenumber') and t.get('addr:street'):points.append([t['addr:street'],t['addr:housenumber'], round(y,6),round(x,6)])
 if t.get('railway')=='station' and t.get('name'):metros.append([t['name'],y,x])
class Geo(o.SimpleHandler):
 def node(self,n):
  if inzone(n.location.lon,n.location.lat):node(n.tags,n.location.lon,n.location.lat)
 def way(self,w):
  if not w.nodes or not w.nodes[0].location.valid() or not inzone(w.nodes[0].lon,w.nodes[0].lat):return
  t=w.tags;coords=[(round(n.lon,5),round(n.lat,5)) for n in w.nodes if n.location.valid()]
  if t.get('addr:housenumber'):node(t,*[sum(a)/len(a) for a in zip(*coords)])
  if 'highway' in t:
   if t.get('tunnel')!='yes':
    roads.append([t['highway'],t.get('name',''),coords])
    if t.get('bridge')=='yes' and t['highway'] in ('primary','tertiary','secondary','residential','trunk'):areas.append(['bridge','',coords])
  elif t.get('waterway')=='river' or t.get('natural')=='water':areas.append(['water',t.get('name',''),coords])
  elif t.get('leisure') in ['park','garden','golf_course','pitch'] or t.get('natural') in ['wood','scrub','grassland'] or t.get('landuse') in ['forest','grass','recreation_ground','village_green']:areas.append(['park',t.get('name',''),coords])
def boundary(file,relation):
    ids=next({a.ref for a in r.members if a.type=='w'} for r in o.FileProcessor(file,o.osm.RELATION) if r.id==relation)
    parts=[[(n.lon,n.lat) for n in w.nodes] for w in o.FileProcessor(file).with_locations().with_filter(o.filter.IdFilter(ids)).with_filter(o.filter.EntityFilter(o.osm.WAY))]
    poly=parts.pop()
    while parts:
        for i,e in enumerate(parts):
            if poly[-1] in (e[0],e[-1]):
                poly+=(e if poly[-1]==e[0] else e[::-1])[1:]
            elif poly[0] in (e[0],e[-1]):
                poly=(e if poly[0]==e[-1] else e[::-1])[:-1]+poly
            else:continue
            parts.pop(i)
            break
        else:raise ValueError('Revisar el límite comunal en OSM')
    # El extracto puede terminar antes del límite cordillerano. La máscara
    # queda abierta solo fuera del plano urbano. No dibujamos el tramo faltante.
    if poly[0]!=poly[-1] and not (relation==162991 and max(-poly[0][0],-poly[-1][0])<70.45):
        raise ValueError('Límite comunal incompleto en la zona de interés')
    return poly

if __name__=='__main__':
    file=sys.argv[1]
    Geo().apply_file(file,locations=True)
    make([],[],points,[],boundary(file,162993),nunoa=True)
    if '--nunoa' in sys.argv:
        sys.exit(0)
    if '--centro' not in sys.argv:
        for ext,relation in [(False,162983),(True,162991)]:
            def belongs(x,y):return east(x,y) and original(x,y)!=ext
            make([r for r in roads if belongs(*r[2][0])],
                 [a for a in areas if belongs(*a[2][0])],
                 [p for p in points if ext or original(p[3],p[2])],
                 [m for m in metros if belongs(m[2],m[1])],boundary(file,relation),ext)

    make([r for r in roads if not east(*r[2][0])],
         [a for a in areas if not east(*a[2][0])],points,
         [m for m in metros if not east(m[2],m[1])],boundary(file,164609),centro=True)
