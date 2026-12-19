// Plano local vectorial. Cada unidad equivale a 0,00001 grados.
// Los marcadores se proyectan siempre con Leaflet, incluidos los acercamientos.
const baquedano=[-33.4372174,-70.6334109];
const map=L.map('map',{zoomControl:false,attributionControl:false,zoomSnap:.1,zoomDelta:.75,
  minZoom:13,maxZoom:18,zoomAnimation:false,markerZoomAnimation:false,
  maxBounds:[[-33.475,-70.67],[-33.391,-70.555]],maxBoundsViscosity:.8});
map.setView([-33.432,-70.619],14);
const plane=L.DomUtil.create('canvas','leaflet-layer leaflet-zoom-hide',map.getPane('tilePane'));
plane.style.pointerEvents='none';
const roadShapes={};
for(const [key,rows] of Object.entries({...BASE.shapes,boundary:[BASE.boundary]})){
  const path=new Path2D();
  for (const r of rows) {
    path.moveTo(r[0],r[1]); for(let i=2;i<r.length;i+=2)path.lineTo(r[i],r[i+1]);
  }
  roadShapes[key]=path;
}
const landmarks=[
 ['CERRO SAN CRISTÓBAL',-33.4222,-70.632,'park'],['Parque Metropolitano',-33.4179,-70.624,'park'],
 ['BELLAVISTA',-33.4315,-70.6402],['LASTARRIA',-33.4393,-70.6414],['BARRIO ITALIA',-33.4487,-70.6243],
 ['PROVIDENCIA',-33.4356,-70.6103],['EL GOLF',-33.4153,-70.5942],['ÑUÑOA',-33.4587,-70.6102],
 ['P. DE VALDIVIA NORTE',-33.419,-70.6215],['PARQUE BUSTAMANTE',-33.4435,-70.6317,'park'],
 ['Plaza Inés de Suárez',-33.4389,-70.6062,'park'],['Parque Balmaceda',-33.4335,-70.6277,'park'],
 ['Parque Forestal',-33.4347,-70.6427,'park'],['Parque de las Esculturas',-33.4196,-70.6118,'park'],
 ['Plaza Las Lilas',-33.4336,-70.5917,'park'],['Río Mapocho',-33.4295,-70.6264,'water'],
 ['Río Mapocho',-33.4234,-70.6172,'water'],['Río Mapocho',-33.4336,-70.645,'water']
];
function draw(){
 const z=map.getZoom(),s=map.getSize(),dpr=Math.min(devicePixelRatio||1,2),pad=95;
 const w=s.x+pad*2,h=s.y+pad*2,p0=map.containerPointToLayerPoint([-pad,-pad]);
 L.DomUtil.setPosition(plane,p0);
 plane.width=w*dpr;plane.height=h*dpr;plane.style.width=w+'px';plane.style.height=h+'px';
 const ctx=plane.getContext('2d'),center=map.getCenter();
 const sx=256*2**z/360/1e5,sy=sx/Math.cos(center.lat*Math.PI/180);
 const X=x=>w/2+sx*(x-(center.lng+70.6)*1e5),Y=y=>h/2+sy*(y+(center.lat+33.4)*1e5);
 ctx.scale(dpr,dpr);
 ctx.fillStyle='#eef0eb';ctx.fillRect(0,0,w,h);
 ctx.save();ctx.translate(X(0),Y(0));ctx.scale(sx,sy);ctx.lineCap='round';ctx.lineJoin='round';
 const factor=2**((z-14)*.65);
 function stroke(key,col,px){ctx.lineWidth=px*factor/sy;ctx.strokeStyle=col;ctx.stroke(roadShapes[key])}
 function fill(key,col){ctx.fillStyle=col;ctx.fill(roadShapes[key])}
 fill('park','#cde4cd');fill('water','#abd9e9');

 for(let i=0;i<3;i++)stroke(i,'#dfe4de',[4,6.8,9.6][i]);
 for(let i=0;i<3;i++)stroke(i,i===2?'#fffdf5':'#fff',[3,5.4,7.7][i]);
 stroke('river','#9acfe3',8.5);
 if(roadShapes.bridge)stroke('bridge','#fff',5.5);
 ctx.setLineDash([5/sy,5/sy]);stroke('boundary','#628d795c',1.15);ctx.restore();
 const used=[];
 function label(t,x,y,size,color,angle=0,bold=540,metro=false){
   if(x<0||x>w||y<0||y>h)return;
   ctx.font=bold+' '+size+'px DM, sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';
   const tw=ctx.measureText(t).width/2,rx=Math.abs(Math.cos(angle))*tw+9,ry=Math.abs(Math.sin(angle))*tw+10;
   if(used.some(([a,b,u,v])=>Math.abs(x-a)<rx+u&&Math.abs(y-b)<ry+v))return;
   used.push([x,y,rx,ry]);ctx.save();ctx.translate(x,y);ctx.rotate(angle);
   ctx.lineJoin='round';ctx.strokeStyle='#ffffffde';ctx.lineWidth=3;ctx.strokeText(t,0,0);
   ctx.fillStyle=color;ctx.fillText(t,0,0);
   if(metro){ctx.fillStyle='#697da1';ctx.beginPath();ctx.arc(-tw-9,0,6.4,0,Math.PI*2);ctx.fill();ctx.fillStyle='white';ctx.font='bold 8px Arial';ctx.fillText('M',-tw-9,.5)}
   ctx.restore();
 }
 if(z<16)for(const [t,y,x,k] of landmarks){
   if((t==='PARQUE BUSTAMANTE'||t==='Plaza Inés de Suárez'||t==='Parque de las Esculturas')&&z<14.8)continue;
   label(t,X((x+70.6)*1e5),Y((-y-33.4)*1e5),k?11:t==='PROVIDENCIA'?16:12,k==='park'?'#579069':k==='water'?'#3882a9':'#81908b',k==='water'?-.45:0,700)
 }
 for(const [t,x,y] of BASE.metros)if(t==='Baquedano'||z>=14.45)label(t,X(x)+25,Y(y),11,'#526988',0,700,true);
 for(const [k,n,x1,y1,x2,y2] of BASE.names){
   if(k===0&&z<15.25||k===1&&z<13.9)continue;
   const dx=(x2-x1)*sx,dy=(y2-y1)*sy;
   if(Math.hypot(dx,dy)<Math.min(n.length*4.6,78))continue;
   const angle=Math.atan2(dy,dx);
   label(n,X((x1+x2)/2),Y((y1+y2)/2),z>15?11.5:10.5,k===0?'#899691':'#64736f',angle>Math.PI/2?angle-Math.PI:angle< -Math.PI/2?angle+Math.PI:angle,550);
 }
}
map.on('moveend resize',draw);
let lastDraw=0;
map.on('move',()=>{if(performance.now()-lastDraw>110){draw();lastDraw=performance.now()}});
document.fonts.ready.then(draw);draw();
const pins=L.layerGroup().addTo(map),leaders=L.layerGroup().addTo(map);
const area=L.circle(baquedano,{radius:2000,fillColor:'#3a9569',fillOpacity:.06,dashArray:'5,5',color:'#286e58',weight:1.5,interactive:false});
const anchor=L.circleMarker(baquedano,{radius:5,weight:2,color:'#fff',fillColor:'#2a5c88',fillOpacity:1,interactive:false});
function fitGroups(items){
 const pos=items.filter(g=>g.xy).map(g=>g.xy);
 if(!pos.length){map.setView([-33.432,-70.619],14,{animate:false});return}
 const mobile=map.getSize().x<520;
 map.fitBounds(pos,{paddingTopLeft:[mobile?42:84,108],paddingBottomRight:[mobile?40:80,mobile?107:72],maxZoom:16,animate:false});
}
function placePins(){
 // Desplaza iconos que se superponen. Siempre conserva un conector al punto original.
 leaders.clearLayers();
 const used=[];
 for(const g of pinGroups){
   const original=map.latLngToLayerPoint(g.xy);
   let point=original;
   const radius=['hot','warm'].includes(g.tone)?19:14;
   for(let i=0;i<96&&used.some(([p,r])=>p.distanceTo(point)<r+radius+1);i++){
     const angle=i*Math.PI/4+Math.PI/6, dist=31+Math.floor(i/8)*9;
     point=original.add([Math.cos(angle)*dist,Math.sin(angle)*dist]);
   }
   used.push([point,radius]);
   const ll=map.layerPointToLatLng(point);
   g.marker.setLatLng(ll);
   if(point!==original){
      L.polyline([g.xy,ll],{weight:1,color:'#44685f',interactive:false}).addTo(leaders);
      L.circleMarker(g.xy,{radius:2,weight:0,fillColor:'#44685f',fillOpacity:1,interactive:false}).addTo(leaders)
   }
 }
}
let pinGroups=[];
map.on('zoomend',placePins);
function showPins(groups,selected,near){
 pins.clearLayers();leaders.clearLayers();
 [area,anchor].forEach(l=>near?l.addTo(map):l.remove());
 pinGroups=groups.filter(g=>g.xy).sort((a,b)=>b.latest.date.localeCompare(a.latest.date));
 pinGroups.forEach((g,i)=>{
   const isHot=g.tone==='hot',focus=g.id===selected;
   const icon=L.divIcon({className:'point',iconSize:[36,36],iconAnchor:[18,35],
     html:'<div class="marker '+g.tone+(focus?' chosen':'')+'"><span>'+(g.rows.length>1?g.rows.length:'')+'</span></div>'+
      (isHot&&i===0&&!selected?'<div class="pinText hot">'+ageText(g.priority)+'</div>':'')});
   const desc=g.addr+' · '+qty(g.rows.length,'clausura','clausuras');
   g.marker=L.marker(g.xy,{icon,keyboard:true,zIndexOffset:focus?7000:isHot?5000:g.tone==='warm'?3000:1000-i,alt:desc})
    .addTo(pins).on('click',()=>openDetail(g.id,true));
   const el=g.marker.getElement();el.setAttribute('aria-label',desc);
   const tip=document.createElement('div');tip.textContent=desc;
   g.marker.bindTooltip(tip,{direction:'top',offset:[0,-37],className:'popup'});
   g.marker.on('mouseover',()=>g.button.classList.add('over')).on('mouseout',()=>g.button.classList.remove('over'));
 });
 placePins();
}
