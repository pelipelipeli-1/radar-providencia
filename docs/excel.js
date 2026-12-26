'use strict';
// Una foto de las fichas del período seleccionado. Los filtros solo marcan las filas seleccionadas.
function exportSheets(rows,visible,day,archive=false){
  const selected=new Set(visible.flatMap(g=>g.rows));
  const mark=selected.size!==rows.length;
  const selection=mark?[['En selección',18]]:[];
  const matches=items=>mark?[items.some(r=>selected.has(r))?'Sí':'No']:[];
  const maps=c=>({label:'Abrir mapa',href:mapsLink(c.address,c.src.city)});
  const register=(event,src)=>({label:'Ver registro',href:officialLink(event.source)?event.source:src.url});
  const documentLink=(event,src)=>officialLink(event.url)?{label:'Ver decreto',href:event.url}:register(event,src);
  const series=(items,get)=>[...new Set(items.map(get).filter(Boolean))].join(', ');
  const history=c=>c.history.map(h=>h.kind+' N.º '+h.number).join(', ');
  const geoColumns=[['Latitud',16,'coord'],['Longitud',16,'coord'],['Precisión',27],['A Baquedano (m)',22,'int']];
  const accuracy={'numeración':'Numeración de OSM',interpolada:'Interpolada (aprox.)',aproximada:'Referencia cercana',
    municipal:'Visor de Providencia',predio:'Predio de Las Condes'};
  const geo=c=>[...c.point,c.geoReference||accuracy[c.precision]||'Aproximada',Math.round(c.dist)];
  const sourceDate=c=>c.src.db.checked;
  const annual=groupCases(rows).filter(g=>g.xy);
  const located=rows.filter(c=>c.point), missing=rows.filter(c=>!c.point);
  const period=archive?'Ñuñoa desde enero de 2026 y demás comunas del último año':fmt(yearStart(day))+' al '+fmt(day);
  const note=mark?'La selección refleja los filtros de la web.':'La prioridad no confirma que el local siga cerrado.';
  const locations={
    name:'Ubicaciones', title:'Direcciones con decretos de clausura',
    note:period+'. '+note,
    credit:{label:'© OpenStreetMap y colaboradores (ODbL) · Visores municipales de Providencia y Las Condes',href:'https://www.openstreetmap.org/copyright'},
    columns:[['Dirección',39],['Comuna',19],['Prioridad del mapa',24],['Última clausura',22,'date'],
      ['Decretos',15,'int'],['Google Maps',19],...selection,['Unidades',31],['Giros',48],['Motivos',46],
      ['Números de decreto',38],['Actos vinculados',42],['Observaciones',52],...geoColumns,['Consulta',18,'date'],['Fuente',19]],
    rows:annual.map(g=>{
      const c=g.latest;
      return [g.addr,c.src.city,priorityFor(g.priority),c.date,g.rows.length,maps(c),...matches(g.rows),
        series(g.rows,r=>r.unit),series(g.rows,r=>r.trade),series(g.rows,r=>r.reason),
        series(g.rows,r=>r.number),series(g.rows.flatMap(r=>r.history),h=>h.kind+' N.º '+h.number),
        series(g.rows,r=>r.notice),...geo(c),sourceDate(c),register(c,c.src)];
    })
  };
  const dates=[['Publicación',19,'date'],['Detección',18,'date'],['Consulta',18,'date']];
  function decrees(placed,items){
    return {
      name:placed?'Clausuras':'Sin ubicar',
      title:placed?'Decretos con ubicación en el mapa':'Decretos sin ubicación confirmada',
      note:placed?'Cada fila corresponde a un decreto. Las distancias se miden en línea recta desde el metro Baquedano.':
        'Revisa el documento municipal para confirmar la dirección. Estos decretos no tienen un punto en el mapa.',
      columns:[...(placed?[['Dirección',39],['Comuna',19],['Unidad',26],['Decreto N.º',18]]:
        [['Comuna',22],['Decreto N.º',18]]),
        ['Fecha del decreto',22,'date'],['Prioridad',24],['Documento',18],...selection,
        ['Antigüedad (días)',22,'int'],...(placed?[]:[['Dirección informada',34],['Unidad',26]]),
        ['Giro',48],['Motivo',46],['Actos vinculados',44],['Observaciones',52],...dates,['Registro oficial',20],
        ...(placed?[['Google Maps',19],...geoColumns]:[]),['Origen de la dirección',38],['Dirección en el PDF',46],['Revisión del PDF',23]],
      rows:items.map(c=>[
        ...(placed?[c.address,c.src.city,c.unit,c.number]:[c.src.city,c.number]),
        c.date,priorityFor(c),documentLink(c,c.src),...matches([c]),elapsed(c.date),
        ...(placed?[]:[c.address,c.unit]),c.trade,c.reason,history(c),c.notice,
        c.published,c.detected||sourceDate(c),sourceDate(c),register(c,c.src),
        ...(placed?[maps(c),...geo(c)]:[]),
        addressSource(c)||(c.addressFrom?'Acto vinculado N.º '+c.addressFrom:c.address?'Registro municipal':''),
        c.addressProof?(c.addressProof.fullAddress||c.address):'',
        ({manual:'Manual',texto:'Texto automático',ocr:'OCR automático'})[c.addressProof?.method]||''
      ])
    };
  }
  const acts={
    name:'Actos vinculados',title:'Actos posteriores a cada clausura',
    note:'El número y la fecha de la clausura identifican el decreto original dentro de cada comuna.',
    columns:[['Dirección',39],['Comuna',19],['Unidad',26],['Clausura N.º',18],['Fecha de clausura',22,'date'],
      ['Tipo de acto',31],['Acto N.º',16],['Fecha del acto',20,'date'],['Publicación',19,'date'],
      ['Documento',18],['Registro oficial',20],...selection],
    rows:rows.flatMap(c=>c.history.map(h=>[c.address,c.src.city,c.unit,c.number,c.date,h.kind,h.number,
      h.date,h.published,documentLink(h,c.src),register(h,c.src),...matches([c])]))
  };
  return [locations,decrees(true,located),decrees(false,missing),acts];
}

let exportTimer;
function downloadExcel(rows,visible,day,archive=false){
  const button=$('excel'),status=$('exportStatus');
  clearTimeout(exportTimer);
  button.disabled=true;
  status.textContent='Preparando Excel…';
  try{
    const sheets=exportSheets(rows,visible,day,archive);
    const blob=makeXlsx(sheets),a=document.createElement('a');
    const url=URL.createObjectURL(blob);
    a.href=url;
    a.download='Radar_Urbano_'+day+'.xlsx';
    document.body.append(a);
    try{a.click()}finally{
      a.remove();
      setTimeout(()=>URL.revokeObjectURL(url),60000);
    }
    status.textContent='Excel de todas las comunas con '+qty(sheets[0].rows.length,'dirección','direcciones')+'.'+
      (sheets[0].columns.some(([name])=>name==='En selección')?' Usa la columna «En selección» para ver las coincidencias con tus filtros.':'');
  }catch(error){
    console.error(error);
    status.textContent='No se pudo generar el Excel. Recarga la página e inténtalo de nuevo.';
  }finally{
    button.disabled=false;
    exportTimer=setTimeout(()=>{status.textContent=''},5500);
  }
}
