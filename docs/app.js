'use strict';
const $=id=>document.getElementById(id), db=window.REGISTRO;
const paths={
pin:'M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0 M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
out:'M14 4h6v6m0-6L10 14m0-9H5a1 1 0 0 0-1 1v13a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1v-5',
info:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 11v6m0-10v.3',
search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6',
sliders:'M3 7h4m4 0h10M3 17h10m4 0h4M11 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0m6 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
sort:'M4 6h15m-15 5h10m-10 5h6m8-5v10m-3-3 3 3 3-3',
target:'M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0M12 1v5m0 12v5M1 12h5m12 0h5m-9 0a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
fit:'M3 9V4h5m8 0h5v5M3 15v5h5m8 0h5v-5M9 12h6m-3-3v6',
minus:'M5 12h14',plus:'M5 12h14M12 5v14',x:'M5 5l14 14m0-14L5 19',
file:'M5 3h9l5 5v13H5ZM14 3v6h5M9 13h6m-6 4h4',
arrow:'M6 12h12m-5-5 5 5-5 5',back:'M18 12H5m6-6-6 6 6 6',
map:'M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2ZM9 3v16m6-14v16',
list:'M8 6h12M8 12h12M8 18h12M4 6h.1M4 12h.1M4 18h.1'
};
const icon=n=>'<svg class="ico ico-'+n+'" viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[n]+'"/></svg>';
document.querySelectorAll('[data-i]').forEach(e=>e.innerHTML=icon(e.dataset.i));
const escapeText=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').trim();
const qty=(n,one,many)=>n+' '+(n===1?one:many);
const localDay=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'America/Santiago',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
const elapsed=iso=>Math.round((Date.parse(localDay())-Date.parse(iso))/86400000);
const fmt=iso=>new Intl.DateTimeFormat('es-CL',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(iso)).replaceAll('.','');
const time=iso=>'<time datetime="'+iso+'">'+fmt(iso)+'</time>';
function ageText(c){
 const n=elapsed(c.date);return n<0?'Revisar fecha':n===0?'Hoy':n===1?'Ayer':'Hace '+n+' días';
}
const lifted=c=>c.history.some(h=>h.kind==='Alzamiento');
const partial=c=>c.history.some(h=>/parcial|temporal/.test(h.kind));
function tone(c){
 const age=elapsed(c.date);
 return lifted(c)||age<0?'lift':age<7?'hot':age<30?'warm':'cold';
}
function tag(c){
 const t=tone(c);
 const label=lifted(c)?'Con alzamiento':partial(c)?'Alzamiento limitado':t==='hot'?'Prioridad alta':t==='warm'?'Reciente':elapsed(c.date)<0?'Revisar fecha':'Anterior';
 return '<span class="tag '+t+'">'+label+'</span>';
}
function pdf(c){
 const url=/^https:\/\/(firma|www|transparencia)\.providencia\.cl\//.test(c.url)?c.url:$('source').href;
 return '<a class="pdf" target="_blank" rel="noopener noreferrer" href="'+escapeText(url)+'">'+(url===c.url?'Decreto N.º ':'Buscar N.º ')+escapeText(c.number)+icon('out')+'</a>';
}
function distance(m){return !Number.isFinite(m)?'Sin ubicación':m<1000?Math.round(m/10)*10+' m':(m/1000).toFixed(1).replace('.',',')+' km'}
const mobile=matchMedia('(max-width: 740px)');
let groups=[],current=null,which='list',priorView=null;
const settings={period:0,near:false,state:'all',reason:''};
const cases=db.cases.map(c=>({...c,id:c.address||c.date+'-'+c.number,
  dist:c.point?map.distance(c.point,baquedano):Infinity,
  text:norm([c.address,c.unit,c.trade,c.number,c.reason,c.date,...c.history.map(h=>h.number+' '+h.kind)].join(' '))}));
function header(){
 const late=elapsed(db.checked)>2;
 $('checked').classList.toggle('stale',late);
 $('checked').textContent=(late?'Datos del ':'Consulta del ')+fmt(db.checked);
 $('checked').title=late?'Sin actualización reciente. Revisa la fuente oficial.':'Última consulta al portal de Providencia';
}
function filtered(){
 const words=norm($('query').value).split(' ').filter(Boolean), found=new Map();
 for(const c of cases){
   const age=elapsed(c.date);
   if(settings.period&&(age<0||age>=settings.period)||settings.near&&c.dist>2000||settings.reason&&c.reason!==settings.reason||
     settings.state==='open'&&lifted(c)||settings.state==='lifted'&&!lifted(c)||settings.state==='partial'&&(!partial(c)||lifted(c))||
     !words.every(w=>c.text.includes(w)))continue;
   if(!found.has(c.id))found.set(c.id,{id:c.id,addr:c.address||'Dirección pendiente',xy:c.point,dist:c.dist,rows:[]});
   found.get(c.id).rows.push(c)
 }
 for(const g of found.values()){
    g.latest=g.rows[0];g.priority=g.rows.find(c=>!lifted(c))||g.latest;g.tone=tone(g.priority);
 }
 const sort=$('sort').value;
 return Array.from(found.values()).sort((a,b)=>sort==='near'?a.dist-b.dist:sort==='old'?a.rows.at(-1).date.localeCompare(b.rows.at(-1).date):b.latest.date.localeCompare(a.latest.date));
}
function mode(name){
 which=name;
 document.body.classList.toggle('mapping',name==='map');
 $('switch').innerHTML=name==='map'?icon('list')+(current?'Ver ficha':'Ver lista'):icon('map')+'Ver mapa';
 if(name==='map')map.invalidateSize({animate:false});
}
function reset(){
 Object.assign(settings,{period:0,near:false,state:'all',reason:''});
 $('query').value='';$('sort').value='new';render()
}
const stateNames={all:'Todos los decretos',open:'Sin alzamiento total vinculado',lifted:'Con alzamiento',partial:'Alzamiento temporal o parcial'};
function render(){
 current=null;priorView=null;
 $('detail').hidden=true;$('list').inert=false;document.querySelector('.tools').inert=false;
 groups=filtered();const list=$('list');
 list.replaceChildren();list.scrollTop=0;
 $('count').textContent=groups.reduce((sum,g)=>sum+g.rows.length,0);
 $('count').title='Decretos de clausura que coinciden';
 $('summary').textContent=qty(groups.length,'dirección','direcciones');
 $('near').setAttribute('aria-pressed',settings.near);
 $('filters').classList.toggle('active',!!(settings.reason||settings.near||settings.state!=='all'));
 document.querySelectorAll('[data-days]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.days===settings.period));
 $('applied').replaceChildren();
 for(const [label,key,v] of [[settings.near?'Baquedano · 2 km':'','near',false],[settings.reason,'reason',''],[settings.state==='all'?'':stateNames[settings.state],'state','all']]){
   if(!label)continue;const x=document.createElement('button');x.textContent=label+' ×';x.onclick=()=>{settings[key]=v;render()};$('applied').append(x);
 }
 for(const g of groups){
   const b=document.createElement('button');b.className='row';g.button=b;
   const c=g.latest,trade=c.trade||'Giro no indicado',extra=new Set(g.rows.map(r=>r.trade)).size-1;
   b.innerHTML='<span class="between" style="display:flex;align-items:center">'+tag(g.priority)+time(c.date)+'</span><strong>'+escapeText(g.addr)+'</strong>'+
   '<span class="trade">'+escapeText(trade)+(extra?' · +'+extra:'')+'</span><span class="meta">'+icon('file')+qty(g.rows.length,'decreto','decretos')+
   '<span class="sep"></span>'+icon('pin')+(g.xy?distance(g.dist)+' de Baquedano':'Sin ubicar')+icon('arrow')+'</span>';
   b.onclick=()=>openDetail(g.id,false);
   b.onmouseenter=()=>g.marker?.getElement()?.classList.add('over');
   b.onmouseleave=()=>g.marker?.getElement()?.classList.remove('over');
   list.append(b);
 }
 if(!groups.length){
    list.innerHTML='<div class="empty"><strong>Sin resultados para estos filtros</strong><button class="btn">Limpiar búsqueda y filtros</button></div>';
    list.querySelector('button').onclick=reset
 }
 fitGroups(groups);showPins(groups,current,settings.near);mode(which)
}
function eventCard(c){
 let last=c.history.length?'<div class="history"><strong>Actos vinculados</strong>'+c.history.map(h=>'<p>'+escapeText(h.kind)+time(h.date)+pdf(h)+'</p>').join('')+'</div>':'';
 return '<article class="case"><div class="between" style="display:flex;align-items:center">'+tag(c)+time(c.date)+'</div>'+
 '<h3>'+escapeText(c.trade||'Giro no indicado')+'</h3><dl>'+(c.unit?'<dt>Unidad</dt><dd>'+escapeText(c.unit)+'</dd>':'')+
 '<dt>Motivo</dt><dd>'+escapeText(c.reason)+'</dd><dt>Antigüedad</dt><dd>'+ageText(c)+'</dd><dt>Documento</dt><dd>'+pdf(c)+'</dd></dl>'+last+'</article>';
}
function openDetail(id,fromMap){
 const g=groups.find(v=>v.id===id);if(!g)return;
 if(!current)priorView=[map.getCenter(),map.getZoom()];
 current=id;
 const c=g.latest,all=cases.filter(r=>r.id===id);
 const where=!g.xy?'Sin ubicación cartográfica':(c.precision==='numeración'?'Numeración en OpenStreetMap':'Ubicación aproximada')+' · '+distance(g.dist)+' del metro Baquedano';
 const maps='https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(g.addr+', Providencia, Chile');
 const box=$('detail');box.hidden=false;
 $('list').inert=true;document.querySelector('.tools').inert=true;
 const matching=new Set(g.rows);
 box.innerHTML='<div class="detailHead between" style="display:flex;align-items:center"><button class="back" id="back">'+icon('back')+' Volver a la lista</button><button class="back" id="dismiss" aria-label="Cerrar ficha">'+icon('x')+'</button></div>'+
 '<div class="detailBody"><h2>'+escapeText(g.addr)+'</h2><p class="subtitle">Providencia, RM · '+qty(all.length,'decreto de clausura','decretos de clausura')+'<br>'+where+'</p>'+
 (c.address?'<a class="btn mapslink" href="'+maps+'" target="_blank" rel="noopener noreferrer">'+icon('map')+'Abrir en Google Maps'+icon('out')+'</a>':'')+
 '<div class="notice">La fecha es la del decreto. Verifica la situación actual del local en la fuente municipal antes de visitarlo.</div>'+
 g.rows.map(eventCard).join('')+(all.length!==g.rows.length?'<details><summary>Otros decretos de la dirección ('+(all.length-g.rows.length)+')</summary>'+all.filter(r=>!matching.has(r)).map(eventCard).join('')+'</details>':'')+'</div>';
 box.scrollTop=0;$('back').onclick=()=>closeDetail(false);$('dismiss').onclick=()=>closeDetail(fromMap);
 if(g.xy)map.setView(g.xy,Math.max(map.getZoom(),16),{animate:false});
 showPins(groups,current,settings.near);mode('list');$('back').focus({preventScroll:true})
}
function closeDetail(keepMap){
 const group=groups.find(g=>g.id===current);
 current=null;$('detail').hidden=true;$('list').inert=false;document.querySelector('.tools').inert=false;
 if(priorView)map.setView(...priorView,{animate:false});priorView=null;
 showPins(groups,current,settings.near);
 mode(keepMap?'map':'list');if(!keepMap)group?.button.focus({preventScroll:true})
}
function modal(title,html){
 $('dialog').querySelector('h2').textContent=title;$('dialogBody').innerHTML=html;$('dialog').showModal();$('dialog').scrollTop=0
}
$('filters').onclick=()=>{
 const options=(entries,v)=>entries.map(([key,label])=>'<option value="'+escapeText(key)+'" '+(v===key?'selected':'')+'>'+escapeText(label)+'</option>').join('');
 const motives=[...new Set(cases.map(c=>c.reason))].sort().map(x=>[x,x]);
 modal('Filtros','<form id="form"><label>Zona<select id="zone">'+options([['all','Toda Providencia'],['near','A 2 km del metro Baquedano']],settings.near?'near':'all')+'</select></label>'+
 '<label>Actos posteriores<select id="state">'+options(Object.entries(stateNames),settings.state)+'</select></label>'+
 '<label>Motivo<select id="reason">'+options([['','Todos los motivos'],...motives],settings.reason)+'</select></label>'+
 '<button class="btn green">Aplicar filtros</button><button class="btn" type="button" id="reset">Restablecer todo</button></form>');
 $('form').onsubmit=e=>{e.preventDefault();settings.near=$('zone').value==='near';settings.state=$('state').value;settings.reason=$('reason').value;$('dialog').close();render()};
 $('reset').onclick=()=>{$('dialog').close();reset()};
};
$('info').onclick=()=>{
 modal('Sobre el registro','<p><b>Providencia, Región Metropolitana</b><br>Consulta del '+fmt(db.checked)+'. Desde enero de 2026 se leyeron '+db.count+' actos, incluidos '+cases.length+' decretos de clausura. <a href="'+$('source').href+'" target="_blank" rel="noopener">Abrir registro municipal</a>.</p>'+
 '<p><b>Prioridad por fecha del decreto</b><br>Rojo para hoy y los seis días anteriores, naranja para los 23 anteriores y verde para los más antiguos. El gris indica un alzamiento vinculado. La antigüedad se calcula en hora de Chile. No indica gravedad ni confirma el cierre actual.</p>'+
 '<p><b>Cómo leer el mapa</b><br>El número de cada pin indica cuántas clausuras coinciden en esa dirección. El color prioriza la más reciente sin alzamiento total vinculado. Los alzamientos temporales y parciales se distinguen en la ficha. El filtro de Baquedano usa distancia en línea recta desde el metro.</p>'+
 '<p><b>Precisión</b><br>Se localizaron '+cases.filter(c=>c.point).length+' decretos, '+cases.filter(c=>c.point&&c.precision!=='numeración').length+' de ellos por aproximación. Las direcciones sin coordenadas permanecen en la lista. Los trazos finos unen pines cercanos con su posición. Los giros y motivos son resúmenes. Consulta los PDF para ver el texto íntegro.</p>'+
 '<p>Mapa e índice de direcciones © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap y colaboradores</a> (ODbL), extracto de <a href="https://download.bbbike.org/osm/bbbike/Santiago/" target="_blank" rel="noopener">BBBike</a>. Proyecto independiente.</p>'+
 '<details><summary>Otros actos sin vincular ('+db.other.length+')</summary><p>Incluyen referencias a años anteriores y documentos sin un vínculo inequívoco. No se presentan como nuevas clausuras.</p>'+db.other.map(e=>'<div class="other">'+escapeText(e.kind)+' · '+time(e.date)+'<br>'+pdf(e)+'</div>').join('')+'</details>')
};
$('close').onclick=()=>$('dialog').close();
$('dialog').onclick=e=>{if(e.target===$('dialog'))$('dialog').close()};
$('fit').onclick=()=>{if(current)closeDetail(true);fitGroups(groups)};
$('plus').onclick=()=>map.zoomIn();$('minus').onclick=()=>map.zoomOut();
$('query').oninput=render;$('sort').onchange=render;
document.querySelectorAll('[data-days]').forEach(b=>b.onclick=()=>{settings.period=+b.dataset.days;render()});
$('near').onclick=()=>{settings.near=!settings.near;render()};
$('switch').onclick=()=>mode(which==='map'?'list':'map');
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&current&&!$('dialog').open)closeDetail(false)});
window.addEventListener('resize',()=>{map.invalidateSize({animate:false});if(!current)fitGroups(groups);draw()});
let lastDay=localDay();
setInterval(()=>{if(lastDay!==localDay()){lastDay=localDay();header();render()}},60000);
header();render();
