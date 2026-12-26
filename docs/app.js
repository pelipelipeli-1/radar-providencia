'use strict';
const $=id=>document.getElementById(id);
const sources=[
 {slug:'santiago',city:'Santiago',db:window.SANTIAGO,url:'https://www.portaltransparencia.cl/PortalPdT/buscador-es?search_org=MU308&search_usr=clausura',title:'Portal de Transparencia · MU308'},
 {slug:'providencia',city:'Providencia',db:window.REGISTRO,url:'https://transparencia.providencia.cl/Carpeta/VerTabla/10402/1',title:'Registro municipal de clausuras'},
 {slug:'nunoa',city:'Ñuñoa',db:window.NUNOA,url:'https://www.portaltransparencia.cl/PortalPdT/directorio-de-organismos-regulados/?org=MU186',title:'Decretos Histórico · MU186'},
 {slug:'las-condes',city:'Las Condes',db:window.CONDES,url:'https://transparencia.lascondes.cl/transparencia/actos_permisos_comerciales.html',title:'Decretos de patentes municipales'}
];
const paths={
download:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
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
let lastDay=localDay();
function yearStart(day){
 const [y,m,d]=day.split('-').map(Number);
 return new Date(Date.UTC(y-1,m-1,Math.min(d,new Date(Date.UTC(y-1,m,0)).getUTCDate()))).toISOString().slice(0,10);
}
const nunoaStart='2026-01-01';
function inRange(row,slug,archive=false){
 const start=slug==='nunoa'&&archive?nunoaStart:yearStart(lastDay);
 return row.date>=start&&row.date<=lastDay&&(slug!=='nunoa'||row.date>=nunoaStart)
}
const monthLabel=m=>new Intl.DateTimeFormat('es-CL',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(m+'-01'));
const elapsed=iso=>Math.round((Date.parse(lastDay)-Date.parse(iso))/86400000);
const fmt=iso=>new Intl.DateTimeFormat('es-CL',{day:'numeric',month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(iso)).replaceAll('.','');
const time=iso=>'<time datetime="'+iso+'">'+fmt(iso)+'</time>';
function ageText(c){
 const n=elapsed(c.date);return n<0?'Revisar fecha':n===0?'Hoy':n===1?'Ayer':'Hace '+n+' días';
}
const lifted=c=>c.history.some(h=>h.kind==='Alzamiento');
const suspended=c=>c.history.some(h=>h.kind==='Suspensión');
const restricted=c=>lifted(c)||suspended(c)||!!c.replacedBy;
const partial=c=>c.history.some(h=>/parcial|temporal/.test(h.kind));
// Orden de mayor a menor prioridad. El día del decreto es el día cero.
const priorities=[
 {tone:'hot',label:'Muy alta',max:15},
 {tone:'warm',label:'Alta',max:30},
 {tone:'amber',label:'Media-alta',max:60},
 {tone:'cold',label:'Media',max:90},
 {tone:'follow',label:'Seguimiento',max:180},
 {tone:'verify',label:'Verificar situación',max:Infinity}
].map((p,i,all)=>{
 const min=i?all[i-1].max+1:0;
 const range=Number.isFinite(p.max)?min+'–'+p.max+' días':'Más de '+(min-1)+' días';
 return {...p,range,description:p.label+' · '+range};
});
function priorityFor(c){
 if(c.replacedBy)return {tone:'lift',label:'Orden reemplazada'};
 if(lifted(c))return {tone:'lift',label:c.reviewLift?'Revisar alzamiento':'Con alzamiento'};
 if(suspended(c))return {tone:'lift',label:'Con suspensión'};
 const age=elapsed(c.date);
 if(!Number.isFinite(age)||age<0)return {tone:'lift',label:'Revisar fecha'};
 return priorities.find(p=>age<=p.max);
}
const topPriority=items=>priorities.find(p=>items.some(g=>g.tone===p.tone));
function tag(c){
 const p=priorityFor(c);
 const note=partial(c)&&!restricted(c)?'<span class="limited">Alzamiento limitado</span>':'';
 return '<span class="badges"><span class="tag '+p.tone+'" title="'+(p.description||p.label)+'">'+p.label+'</span>'+note+'</span>';
}
const nunoaPdf=url=>/^https?:\/\/sidi\.nunoa\.cl\/(?:Decretos|transparencia\/(?:admun\/)?)20\d{2}\/(?:Decreto_)?\d{1,6}\.pdf(?:#page=\d+)?$/.test(url);
const officialLink=url=>nunoaPdf(url)||/^https:\/\/(?:(?:firma|www|transparencia)\.providencia|(?:archivos|transparencia|www)\.lascondes|transparencia\.munistgo|www\.portaltransparencia)\.cl\//i.test(url);
const mapsLink=(addr,city)=>'https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(addr+', '+city+', Chile');
function pdf(c,source){
 const url=officialLink(c.url)?c.url:officialLink(c.source)?c.source:source.url;
 return '<a class="pdf" target="_blank" rel="noopener noreferrer" href="'+escapeText(url)+'">'+(url===c.url?'Decreto N.º ':'Buscar N.º ')+escapeText(c.number)+icon('out')+'</a>';
}
function addressSource(c){
 const p=c.addressProof;
 if(!p||!Number.isInteger(p.page)||p.page<1)return null;
 const event=p.number===c.number?c:c.history.find(h=>h.number===p.number);
 if(!event||!officialLink(event.url))return null;
 return {label:(event===c?'Decreto':'Acto vinculado')+' N.º '+event.number+' · pág. '+p.page,
   href:event.url.split('#')[0]+'#page='+p.page};
}
const precisionLabels={'numeración':'Numeración en OpenStreetMap',municipal:'Número en el visor de Providencia',
 predio:'Referencia del predio en Las Condes',interpolada:'Posición estimada entre dos números',
 aproximada:'Posición aproximada por un número cercano'};
function distance(m){return !Number.isFinite(m)?'Sin ubicación':m<1000?Math.round(m/10)*10+' m':(m/1000).toFixed(1).replace('.',',')+' km'}
const mobile=matchMedia('(max-width: 740px)');
let groups=[],current=null,which='list',priorView=null;
const defaults={period:0,near:false,state:'all',reason:'',priority:''};
const settings={...defaults};
const priorityOptions=priorities.map(p=>[p.tone,p.description]);
priorityOptions.push(['lift','Sin prioridad comercial']);
$('legendRows').innerHTML=priorities.map(p=>
 '<button type="button" class="'+p.tone+'" data-priority="'+p.tone+'"><em></em>'+p.label+'<small>'+p.range+'</small></button>'
).join('')+'<button type="button" class="lift" data-priority="lift"><em></em>Alzamiento total, suspensión o reemplazo</button>';
$('legend').open=!matchMedia('(max-width: 1080px), (max-height: 600px)').matches;
function setPriority(key){
 if(key&&key!==settings.priority&&settings.period>0)settings.period=0;
 settings.priority=key;
}
document.querySelectorAll('[data-priority]').forEach(b=>b.onclick=()=>{
 setPriority(settings.priority===b.dataset.priority?'':b.dataset.priority);
 if(mobile.matches)$('legend').open=false;
 render();
});
const archiveMode=()=>$('city').value==='nunoa'&&settings.period===-1;
function activeCases(){return sources.flatMap(src=>src.db.cases.filter(c=>inRange(c,src.slug,true)).map(c=>({...c,src,
  id:src.slug+'|'+(c.address||c.date+'-'+c.number),
  dist:c.point?map.distance(c.point,baquedano):Infinity,
  text:norm([src.city,c.address,c.addressProof?.fullAddress,c.unit,c.trade,c.number,c.reason,c.date,...c.history.map(h=>h.number+' '+h.kind)].join(' '))}))).sort((a,b)=>b.date.localeCompare(a.date)||Number(b.number)-Number(a.number))}
let cases=activeCases();
function header(){
 const nunoa=$('city').value==='nunoa';
 $('since2026').hidden=!nunoa;
 $('nunoaCoverage').hidden=!nunoa;
 if(nunoa)$('nunoaCoverage').textContent='Ñuñoa · Decretos publicados hasta '+monthLabel(window.NUNOA.months.at(-1));
 $('excel').title=archiveMode()?'Descargar el último año de todas las comunas y Ñuñoa desde 2026':'Descargar Excel de todas las comunas del último año, incluso con filtros activos';
 const relevant=sources.filter(src=>$('city').value==='all'||src.slug===$('city').value);
 const late=relevant.filter(s=>s.db.stale||elapsed(s.db.checked)>2);
 const day=relevant.map(s=>s.db.checked).sort()[0];
 $('checked').classList.toggle('stale',late.length>0);
 $('checked').textContent=(late.length?'Datos del ':'Consulta del ')+fmt(day);
 $('checked').title=relevant.map(s=>s.city+' · '+fmt(s.db.checked)).join(' / ');
 $('dataAlert').hidden=!late.length;
 $('dataAlert').textContent=late.map(s=>s.city+' muestra la última consulta disponible del '+fmt(s.db.checked)+'.').join(' ');
}
function changeCity(slug){
 $('city').value=sources.some(src=>src.slug===slug)?slug:'all';
 if($('city').value==='las-condes')settings.near=false;
 if($('city').value!=='nunoa'&&settings.period===-1)settings.period=0;
 if(/^https?:$/.test(location.protocol))history.replaceState(null,'',location.pathname+location.search+($('city').value==='all'?'':'#'+$('city').value)+(archiveMode()?'/desde-2026':''));
}
function sortDate(g){
 const key=$('sort').value;
 if(key==='old')return g.rows.at(-1).date;
 if(key==='detected'||key==='published')return g.rows.map(r=>r[key]||'').sort().at(-1);
 return g.latest.date;
}
function groupCases(rows){
 const found=new Map();
 for(const c of rows){
   if(!found.has(c.id))found.set(c.id,{id:c.id,addr:c.address||'Decreto N.º '+c.number,xy:c.point,dist:c.dist,rows:[]});
   found.get(c.id).rows.push(c)
 }
 for(const g of found.values()){
    g.latest=g.rows[0];g.priority=g.rows.find(c=>!restricted(c))||g.latest;g.tone=priorityFor(g.priority).tone;
 }
 return Array.from(found.values());
}
const worksReason='Permisos de obra y recepción definitiva';
function matchesReason(c){
 if(settings.reason===worksReason)return !c.replacedBy&&/permiso de (?:obras?|edificación)|recepción definitiva/i.test(c.reason);
 return !settings.reason||c.reason===settings.reason;
}
function filtered(){
 const words=norm($('query').value).split(' ').filter(Boolean);
 const selected=cases.filter(c=>{
   if($('city').value!=='all'&&c.src.slug!==$('city').value)return false;
   if(!inRange(c,c.src.slug,archiveMode()))return false;
   if(settings.priority&&priorityFor(c).tone!==settings.priority)return false;
   const age=elapsed(c.date);
   return !(settings.period>0&&(age<0||age>=settings.period)||settings.near&&c.dist>2000||!matchesReason(c)||
     settings.state==='open'&&restricted(c)||settings.state==='replaced'&&!c.replacedBy||settings.state==='suspended'&&!suspended(c)||settings.state==='lifted'&&!lifted(c)||settings.state==='partial'&&(!partial(c)||lifted(c)))&&
     words.every(w=>c.text.includes(w));
 });
 const sort=$('sort').value;
 return groupCases(selected).sort((a,b)=>{
   if(sort==='near')return a.dist-b.dist;
   return (sort==='old'?1:-1)*sortDate(a).localeCompare(sortDate(b))||b.latest.date.localeCompare(a.latest.date);
 });
}
function mode(name){
 which=name;
 document.body.classList.toggle('mapping',name==='map');
 $('switch').innerHTML=name==='map'?icon('list')+(current?'Ver ficha':'Ver lista'):icon('map')+'Ver mapa';
 if(name==='map')map.invalidateSize({animate:false});
}
function reset(keepCity=false){
 Object.assign(settings,defaults);
 changeCity(keepCity?$('city').value:'all');$('query').value='';$('sort').value='new';render()
}
const stateNames={all:'Todos los decretos',open:'Sin alzamiento total, suspensión ni reemplazo',suspended:'Con suspensión',lifted:'Con alzamiento',partial:'Alzamiento temporal o parcial',replaced:'Orden reemplazada'};
function render(){
 current=null;priorView=null;header();
 $('near').hidden=$('city').value==='las-condes';
 $('detail').hidden=true;$('list').inert=false;document.querySelector('.tools').inert=false;
 groups=filtered();
 const placed=groups.filter(g=>g.xy),missing=groups.filter(g=>!g.xy);
 $('clearMap').hidden=!!placed.length;
 $('clearMap').textContent=groups.length?'Sin puntos · Ver decretos':'Sin resultados · Limpiar filtros';const list=$('list');
 list.replaceChildren();list.scrollTop=0;
 $('count').textContent=groups.reduce((sum,g)=>sum+g.rows.length,0);
 $('count').title='Decretos de clausura que coinciden';
 $('summary').textContent=qty(placed.length,'dirección en mapa','direcciones en mapa');
 $('near').setAttribute('aria-pressed',settings.near);
 $('filters').classList.toggle('active',!!(settings.priority||settings.reason||settings.near||settings.state!=='all'));
 const priorityText=priorityOptions.find(([key])=>key===settings.priority)?.[1];
 $('legendTitle').textContent=priorityText||'Prioridad comercial';
 document.querySelectorAll('[data-priority]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.priority===settings.priority));
 document.querySelectorAll('[data-days]').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.days===settings.period));
 $('applied').replaceChildren();
 for(const [label,key,v] of [[priorityText,'priority',''],[settings.near?'Baquedano · 2 km':'','near',false],[settings.reason,'reason',''],[settings.state==='all'?'':stateNames[settings.state],'state','all']]){
   if(!label)continue;const x=document.createElement('button');x.textContent=label+' ×';x.onclick=()=>{settings[key]=v;render()};$('applied').append(x);
 }
 const pending=document.createElement('details');
 if(missing.length){
   pending.className='pending';
   pending.open=!placed.length;
   const n=missing.reduce((sum,g)=>sum+g.rows.length,0);
   pending.innerHTML='<summary>'+qty(n,'decreto sin ubicar','decretos sin ubicar')+'</summary><p>Aún no se ha podido confirmar la ubicación de estos locales. El PDF puede incluir la dirección aunque falte en la tabla municipal.</p>';
   list.append(pending);
 }
 for(const g of groups){
   const b=document.createElement('button');b.className='row';g.button=b;
   const c=g.latest,trade=c.trade||(['santiago','nunoa'].includes(c.src.slug)?(c.unit&&g.rows.length===1?c.unit:g.xy?'Decreto N.º '+c.number:'Dirección pendiente'):'Giro no indicado'),extra=new Set(g.rows.map(r=>r.trade)).size-1;
   const dateLabel={published:'Publ. ',detected:'Det. '}[$('sort').value]||'';
   const stamp=sortDate(g);
   b.innerHTML='<span class="between" style="display:flex;align-items:center">'+tag(g.priority)+'<span class="stamp">'+dateLabel+(stamp?time(stamp):'s/f')+'</span>'+'</span><strong>'+escapeText(g.addr)+'</strong>'+
   '<span class="trade">'+escapeText(trade)+(extra?' · +'+extra:'')+'</span><span class="meta">'+icon('pin')+c.src.city+'<span class="sep"></span>'+qty(g.rows.length,'decreto','decretos')+
   ($('sort').value==='near'||settings.near||!g.xy?'<span class="sep"></span>'+(g.xy?distance(g.dist):'Sin ubicar'):'')+icon('arrow')+'</span>';
   b.onclick=()=>openDetail(g.id,false);
   b.onmouseenter=()=>g.marker?.getElement()?.classList.add('over');
   b.onmouseleave=()=>g.marker?.getElement()?.classList.remove('over');
   (g.xy?list:pending).append(b);
 }
 if(!groups.length){
    list.innerHTML='<div class="empty"><strong>Sin resultados para estos filtros</strong><button class="btn">Limpiar búsqueda y filtros</button></div>';
    list.querySelector('button').onclick=()=>reset(true)
 }
 fitGroups(groups);showPins(groups,current,settings.near);mode(which)
}
function eventCard(c){
 const evidence=addressSource(c);
 const origin=evidence?'<dt>Dirección</dt><dd>'+(c.addressProof.fullAddress?escapeText(c.addressProof.fullAddress)+'<br>':'')+
   (c.addressProof.method==='manual'?'Revisada en el PDF':'Lectura automática del PDF')+'<br><a class="pdf" target="_blank" rel="noopener noreferrer" href="'+escapeText(evidence.href)+'">'+escapeText(evidence.label)+icon('out')+'</a></dd>':
   c.addressFrom?'<dt>Dirección</dt><dd>Según acto vinculado N.º '+escapeText(c.addressFrom)+'</dd>':'';
 const doc=evidence&&c.number===c.addressProof.number?'':'<dt>Documento</dt><dd>'+pdf(c,c.src)+'</dd>';
 const table=c.url&&c.source?.startsWith('https://www.portaltransparencia.cl/PortalPdT/')?
   '<dt>Registro</dt><dd><a class="pdf" target="_blank" rel="noopener noreferrer" href="'+escapeText(c.source)+'">Tabla municipal '+c.date.slice(0,4)+icon('out')+'</a></dd>':'';
 let last=c.history.length?'<div class="history"><strong>Actos vinculados</strong>'+c.history.map(h=>'<p>'+escapeText(h.kind)+time(h.date)+pdf(h,c.src)+'</p>').join('')+'</div>':'';
 return '<article class="case"><div class="between" style="display:flex;align-items:center">'+tag(c)+time(c.date)+'</div>'+
 (c.notice?'<div class="notice caution">'+escapeText(c.notice)+'</div>':'')+
 '<h3>'+escapeText(c.trade||(['santiago','nunoa'].includes(c.src.slug)?'Clausura · N.º '+c.number:'Giro no indicado'))+'</h3><dl>'+(c.unit?'<dt>Unidad</dt><dd>'+escapeText(c.unit)+'</dd>':'')+
 origin+'<dt>Motivo</dt><dd>'+escapeText(c.reason)+'</dd><dt>Decreto</dt><dd>'+fmt(c.date)+' · '+ageText(c)+'</dd>'+
 '<dt>Publicación</dt><dd>'+(c.published?fmt(c.published):'Sin fecha informada')+'</dd>'+
 '<dt>Detección</dt><dd>'+fmt(c.detected||c.src.db.checked)+'</dd>'+doc+table+'</dl>'+last+'</article>';
}
function openDetail(id,fromMap){
 const g=groups.find(v=>v.id===id);if(!g)return;
 if(!current)priorView=[map.getCenter(),map.getZoom()];
 current=id;
 const c=g.latest,all=cases.filter(r=>r.id===id&&inRange(r,r.src.slug,archiveMode()));
 const where=!g.xy?'Sin ubicación cartográfica':escapeText(c.geoReference||precisionLabels[c.precision]||'Ubicación aproximada')+' · '+distance(g.dist)+' del metro Baquedano';
 const maps=mapsLink(g.addr,c.src.city);
 const box=$('detail');box.hidden=false;
 $('list').inert=true;document.querySelector('.tools').inert=true;
 const matching=new Set(g.rows);
 box.innerHTML='<div class="detailHead between" style="display:flex;align-items:center"><button class="back" id="back">'+icon('back')+' Volver a la lista</button><button class="back" id="dismiss" aria-label="Cerrar ficha">'+icon('x')+'</button></div>'+
 '<div class="detailBody"><h2>'+escapeText(g.addr)+'</h2><p class="subtitle">'+c.src.city+', RM · '+qty(all.length,'decreto de clausura','decretos de clausura')+'<br>'+where+'</p>'+
 (c.address?'<a class="btn mapslink" href="'+maps+'" target="_blank" rel="noopener noreferrer">'+icon('map')+'Abrir en Google Maps'+icon('out')+'</a>':'')+
 '<div class="notice">La prioridad depende de la fecha del decreto. Verifica si la clausura sigue vigente antes de ir.</div>'+
 g.rows.map(eventCard).join('')+(all.length!==g.rows.length?'<details><summary>Otros decretos de la dirección ('+(all.length-g.rows.length)+')</summary>'+all.filter(r=>!matching.has(r)).map(eventCard).join('')+'</details>':'')+'</div>';
 box.scrollTop=0;$('back').onclick=()=>closeDetail(false);$('dismiss').onclick=()=>closeDetail(fromMap);
 if(g.xy)map.setView(g.xy,Math.max(map.getZoom(),16),{animate:false});
 showPins(groups,current,settings.near);mode('list');$('back').focus({preventScroll:true})
}
function closeDetail(keepMap){
 const group=groups.find(g=>g.id===current);
 if(location.hash.includes('/'))changeCity($('city').value);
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
 const motives=[...new Set(cases.filter(c=>$('city').value==='all'||c.src.slug===$('city').value||settings.reason===c.reason).map(c=>c.reason))].sort().map(x=>[x,x]);
 modal('Filtros','<form id="form">'+($('city').value==='las-condes'?'':'<label>Zona<select id="zone">'+options([['all','Toda la zona seleccionada'],['near','A 2 km del metro Baquedano']],settings.near?'near':'all')+'</select></label>')+
 '<label>Prioridad comercial<select id="priority">'+options([['','Todas las prioridades'],...priorityOptions],settings.priority)+'</select></label>'+
 '<label>Actos posteriores<select id="state">'+options(Object.entries(stateNames),settings.state)+'</select></label>'+
 '<label>Motivo<select id="reason">'+options([['','Todos los motivos'],[worksReason,worksReason],...motives],settings.reason)+'</select></label>'+
 '<button class="btn green">Aplicar filtros</button><button class="btn" type="button" id="reset">Restablecer todo</button></form>');
 $('form').onsubmit=e=>{e.preventDefault();setPriority($('priority').value);settings.near=$('zone')?.value==='near';settings.state=$('state').value;settings.reason=$('reason').value;$('dialog').close();render()};
 $('reset').onclick=()=>{$('dialog').close();reset()};
};
function sourceList(){
 return sources.map(src=>{
    const db=src.db;
    const last=db.months?.at(-1);
    const coverage=last?' · Hasta '+monthLabel(last):'';
    const catalog=['santiago','nunoa'].includes(src.slug)?'<br><a href="https://opendata.portaltransparencia.cl/dataset/ta-actos-terceros-reservados" target="_blank" rel="noopener noreferrer">Datos abiertos del Consejo para la Transparencia ↗</a><br>La descarga nacional puede tener rezago respecto del buscador.':'';
    return '<p><b>'+src.city+' · '+qty(db.cases.filter(c=>inRange(c,src.slug,archiveMode())).length,'clausura','clausuras')+'</b><br>Consulta del '+fmt(db.checked)+coverage+'<br><a href="'+src.url+'" target="_blank" rel="noopener noreferrer">'+src.title+' ↗</a>'+catalog+'</p>';
 }).join('');
}
$('source').onclick=()=>modal('Fuentes oficiales',sourceList()+'<p>La vista inicial muestra los últimos doce meses según la fecha del decreto. Providencia, Las Condes y Ñuñoa tienen cobertura desde enero de 2026. Selecciona Ñuñoa y «Desde 2026» para ver su histórico. Los enlaces de sus PDF usan el servidor HTTP del municipio. Santiago usa los decretos de Segunda Sección. La municipalidad puede publicar un decreto días o semanas después de emitirlo. Se incluyen órdenes explícitas de clausura y se excluyen las simples suspensiones de patente.</p>');
$('info').onclick=()=>{
 const other=sources.flatMap(src=>src.db.other.filter(c=>inRange(c,src.slug,archiveMode())).map(e=>({...e,src})));
 modal('Sobre el registro',sourceList()+
 '<p><b>Período</b><br>El último año abarca del '+fmt(yearStart(lastDay))+' al '+fmt(lastDay)+'. Ñuñoa incluye «Decretos Histórico» de MU186 con la opción «Desde 2026». Si una orden y su alzamiento difieren en la dirección o la fecha, revisa la advertencia en la ficha. Santiago usa los decretos de Segunda Sección (MU308). Se revisan las tablas, los actos vinculados y los PDF disponibles. Cuando falta una ubicación comprobable, la orden sigue en «Decretos sin ubicar».</p>'+
 '<p><b>Tres fechas distintas</b><br>El decreto ordena la medida. La publicación es la fecha informada por el municipio. La detección indica cuándo la encontró Radar Urbano por primera vez en su historial. Puedes ordenar por cualquiera de estas fechas. Los filtros de 7 y 30 días siempre usan el decreto.</p>'+
 '<p><b>Prioridad comercial por fecha del decreto</b><br>'+priorities.map(p=>p.description).join('<br>')+'</p>'+
 '<p>El día del decreto cuenta como día 0 en hora de Santiago. El gris indica alzamiento total, suspensión o reemplazo de la orden. La prioridad es una guía para el seguimiento y no confirma que el local siga cerrado. Toca una categoría en la leyenda para filtrarla y vuelve a tocarla para quitar el filtro.</p>'+
 '<p><b>Cómo leer el mapa</b><br>Los círculos agrupan direcciones cercanas. Tócalos para acercarte. El número de cada pin indica cuántas clausuras coinciden en esa dirección. El color prioriza la más reciente sin alzamiento total, suspensión ni reemplazo vinculados. Los alzamientos temporales y parciales se distinguen en la ficha. El filtro de Baquedano usa distancia en línea recta desde el metro.</p>'+
 '<p><b>Dirección y posición del pin</b><br>Hay '+cases.filter(c=>c.point).length+' decretos en el mapa. En '+cases.filter(c=>c.point&&["interpolada","aproximada","referencia"].includes(c.precision)).length+' casos el pin se estima con números vecinos, cruces o accesos. La ficha enlaza la página del PDF cuando se pudo comprobar la dirección. Una dirección correcta puede tener una posición estimada.</p>'+
 '<p>También se usan el <a href="https://dac.providencia.cl/Mapa/?key=V87v8IgAfJk%3D" target="_blank" rel="noopener">visor de Providencia</a> y el <a href="https://arcgismlc.lascondes.cl/visorterritorial/" target="_blank" rel="noopener">visor predial de Las Condes</a>. El punto del predio puede estar lejos del acceso al local.</p>'+
 '<p>Mapa e índice de direcciones © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap y colaboradores</a> (ODbL), extracto de <a href="https://download.bbbike.org/osm/bbbike/Santiago/" target="_blank" rel="noopener">BBBike</a>. Proyecto independiente.</p>'+
 '<details><summary>Otros actos sin vincular ('+other.length+')</summary><p>Incluyen referencias a años anteriores y documentos sin un vínculo inequívoco. No se presentan como nuevas clausuras.</p>'+other.map(e=>'<div class="other">'+e.src.city+' · '+escapeText(e.kind)+' · '+time(e.date)+'<br>'+pdf(e,e.src)+'</div>').join('')+'</details>')
};
$('close').onclick=()=>$('dialog').close();
$('excel').onclick=()=>{
 renew();
 downloadExcel(cases.filter(c=>inRange(c,c.src.slug,archiveMode())),groups,lastDay,archiveMode());
};
$('dialog').onclick=e=>{if(e.target===$('dialog'))$('dialog').close()};
$('fit').onclick=()=>{if(current)closeDetail(true);fitGroups(groups)};
$('plus').onclick=()=>map.zoomIn();$('minus').onclick=()=>map.zoomOut();
$('clearMap').onclick=()=>{if(groups.length){mode('list');$('list').querySelector('.pending').open=true}else reset(true)};
$('city').onchange=()=>{changeCity($('city').value);render()};
function openRoute(){
 const hash=location.hash.slice(1),[city,year,number]=hash.split('/');
 if(city==='nunoa'&&year==='desde-2026'){
   Object.assign(settings,defaults,{period:-1});
   $('query').value='';$('sort').value='new';changeCity(city);render();return;
 }
 if(settings.period===-1)settings.period=0;
 changeCity(city);
 if(year==='obras'){
   Object.assign(settings,defaults,{reason:worksReason});
   $('query').value='';$('sort').value='new';render();return;
 }
 if(!year||!number){render();return}
 reset(true);
 const c=cases.find(c=>c.src.slug===city&&c.date.slice(0,4)===year&&c.number===number);
 if(c){
   if(city==='nunoa'&&!inRange(c,city)){settings.period=-1;render()}
   openDetail(c.id,false);
   if(/^https?:$/.test(location.protocol))history.replaceState(null,'',location.pathname+location.search+'#'+city+'/'+year+'/'+number);
 }
}
window.addEventListener('hashchange',openRoute);
$('query').oninput=render;$('sort').onchange=render;
document.querySelectorAll('[data-days]').forEach(b=>b.onclick=()=>{
 setPriority('');settings.period=+b.dataset.days;changeCity($('city').value);render()
});
$('near').onclick=()=>{settings.near=!settings.near;render()};
$('switch').onclick=()=>mode(which==='map'?'list':'map');
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&current&&!$('dialog').open)closeDetail(false)});
window.addEventListener('resize',()=>{map.invalidateSize({animate:false});if(!current)fitGroups(groups);draw()});
function renew(){
 const day=localDay();
 if(lastDay!==day){
   lastDay=day;cases=activeCases();
   if($('dialog').open)$('dialog').close();
   $('detail').replaceChildren();render();
 }
}
document.addEventListener('visibilitychange',renew);
setInterval(renew,60000);
openRoute();
