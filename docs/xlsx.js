'use strict';
// Adaptador de la plantilla de Radar Urbano. No requiere red, macros ni fórmulas.
// Los textos de las municipalidades son cadenas literales, incluso si empiezan por "=".
const makeXlsx=(()=>{
  const mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
  const ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main';
  const rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships';
  const xml=value=>String(value).replace(/[\x00-\x08\x0B\x0C\x0E-\x1F\uFFFE\uFFFF]/g,'')
    .replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
  const text=value=>xml(value).replace(/_x([0-9a-f]{4})_/gi,'_x005F_x$1_');

  // Paquete ZIP sin compresión. Los nombres de archivo son fijos y los XML usan UTF-8.
  const crcTable=Uint32Array.from({length:256},(_,n)=>{
    for(let i=0;i<8;i++)n=(n>>>1)^((n&1)?0xedb88320:0);
    return n;
  });
  function zip(files){
    const encoder=new TextEncoder(), data=[], directory=[];
    const u16=n=>[n&255,(n>>>8)&255], u32=n=>[...u16(n),...u16(n>>>16)];
    let offset=0, size=0;
    for(const [path,content] of Object.entries(files)){
      const name=encoder.encode(path), bytes=encoder.encode(content);
      let hash=-1;
      for(const byte of bytes)hash=(hash>>>8)^crcTable[(hash^byte)&255];
      const fields=[...u16(20),...u16(0),...u16(0),...u16(0),...u16(33),...u32(~hash),
        ...u32(bytes.length),...u32(bytes.length),...u16(name.length),...u16(0)];
      const local=new Uint8Array([...u32(0x04034b50),...fields,...name]);
      const entry=new Uint8Array([...u32(0x02014b50),...u16(20),...fields,...u16(0),...u16(0),
        ...u16(0),...u32(0),...u32(offset),...name]);
      data.push(local,bytes);
      directory.push(entry);
      offset+=local.length+bytes.length;
      size+=entry.length;
    }
    const end=new Uint8Array([...u32(0x06054b50),...u32(0),...u16(directory.length),
      ...u16(directory.length),...u32(size),...u32(offset),...u16(0)]);
    return new Blob([...data,...directory,end],{type:mime});
  }
  function col(index){
    let name='';
    for(let n=index+1;n>0;n=Math.floor((n-1)/26))name=String.fromCharCode(65+(n-1)%26)+name;
    return name;
  }
  const relationships=items=>'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+
    items.map(([type,target],i)=>`<Relationship Id="rId${i+1}" Type="${rel}/${type}" Target="${xml(target)}"${type==='hyperlink'?' TargetMode="External"':''}/>`).join('')+'</Relationships>';
  const formats={text:[14,28],date:[16,30],int:[17,31],coord:[18,32],link:[19,33],
    hot:[21,21],warm:[23,23],amber:[38,38],cold:[25,25],follow:[39,39],verify:[40,40],lift:[27,27]};
  function cell(ref,s,value){
    const attrs=`r="${ref}" s="${s}"`;
    if(value==null||value==='')return `<c ${attrs}/>`;
    if(typeof value==='number'){
      if(!Number.isFinite(value))throw new Error('Número inválido en '+ref);
      return `<c ${attrs}><v>${value}</v></c>`;
    }
    return `<c ${attrs} t="inlineStr"><is><t xml:space="preserve">${text(value)}</t></is></c>`;
  }
  function lineCount(value,width){
    const limit=Math.floor((width-2)*.95);
    let lines=1,used=0;
    for(const word of String(value).split(/\s+/)){
      if(used&&used+1+word.length>limit){lines++;used=0}
      used+=word.length+(used?1:0);
      while(used>limit){lines++;used-=limit}
    }
    return lines;
  }
  function sheet({name,title,note,credit,columns,rows},number,files){
    const n=columns.length, end=col(n), links=[], refs=[];
    function addLink(ref,href){
      if(!/^https:\/\//i.test(href)&&!nunoaPdf(href))throw new Error('Enlace no válido');
      refs.push(['hyperlink',href]);
      links.push(`<hyperlink ref="${ref}" r:id="rId${refs.length}"/>`);
    }
    if(credit)addLink('K3',credit.href);
    const row=(r,ht,cells)=>`<row r="${r}" ht="${ht}" customHeight="1">${cells.join('')}</row>`;
    const table=[
      row(2,22,columns.map((_,i)=>cell(col(i+1)+'2',4,i?'':title))),
      row(3,14,[cell('B3',5,name),cell('D3',6,note),credit?cell('K3',6,credit.label):'']),
      row(5,14,columns.map(([label],i)=>cell(col(i+1)+'5',i===0?10:i===n-1?12:11,label)))
    ];
    rows.forEach((values,j)=>{
      if(values.length!==n)throw new Error('Faltan columnas en '+name);
      const r=j+6;
      let lines=1;
      const cells=values.map((item,i)=>{
        const [,width,type='text']=columns[i], ref=col(i+1)+r;
        const rich=item!=null&&typeof item==='object';
        let value=rich?item.label:item, format=rich?(item.tone||'text'):type;
        if(rich&&item.href){
          format='link';
          addLink(ref,item.href);
        }
        if(format==='date'&&value)value=Date.parse(value+'T00:00:00Z')/86400000+25569;
        if(typeof value==='string')lines=Math.max(lines,lineCount(value,width));
        return cell(ref,formats[format][j%2],value);
      });
      table.push(row(r,Math.min(405,14*lines),cells));
    });
    const widths=columns.map(([,width],i)=>`<col min="${i+2}" max="${i+2}" width="${width}" customWidth="1"/>`);
    const range='B5:'+end+(rows.length+5);
    files[`xl/worksheets/sheet${number}.xml`]=`<worksheet xmlns="${ns}" xmlns:r="${rel}">
      <sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>
      <dimension ref="B2:${end}${rows.length+5}"/>
      <sheetViews><sheetView showGridLines="0" workbookViewId="0"><pane xSplit="3" ySplit="5" topLeftCell="D6" activePane="bottomRight" state="frozen"/></sheetView></sheetViews>
      <sheetFormatPr defaultRowHeight="15"/>
      <cols><col min="1" max="1" width="2.83203125" customWidth="1"/>${widths.join('')}</cols>
      <sheetData>${table.join('')}</sheetData>
      ${rows.length?`<autoFilter ref="${range}"/>`:''}
      ${links.length?'<hyperlinks>'+links.join('')+'</hyperlinks>':''}
      <pageMargins left="0.25" right="0.25" top="0.25" bottom="0.25" header="0" footer="0"/>
      <pageSetup orientation="landscape" fitToWidth="1" fitToHeight="0"/>
    </worksheet>`;
    if(refs.length)files[`xl/worksheets/_rels/sheet${number}.xml.rels`]=relationships(refs);
  }
  function build(sheets){
    const files={}, types=[], pages=[], titles=[], parts=[];
    const type=(path,kind)=>types.push(`<Override PartName="/xl/${path}" ContentType="${kind}"/>`);
    sheets.forEach((s,i)=>{
      const path=`worksheets/sheet${i+1}.xml`;
      sheet(s,i+1,files);
      pages.push(`<sheet name="${xml(s.name)}" sheetId="${i+1}" r:id="rId${i+1}"/>`);
      titles.push(`<definedName name="_xlnm.Print_Titles" localSheetId="${i}">'${xml(s.name)}'!$1:$5</definedName>`);
      parts.push(['worksheet',path]);
      type(path,'application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml');
    });
    type('workbook.xml',mime+'.main+xml');
    type('styles.xml','application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml');
    type('theme/theme1.xml','application/vnd.openxmlformats-officedocument.theme+xml');
    files['[Content_Types].xml']=`<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>${types.join('')}</Types>`;
    files['_rels/.rels']=relationships([['officeDocument','xl/workbook.xml']]);
    files['xl/workbook.xml']=`<workbook xmlns="${ns}" xmlns:r="${rel}"><bookViews><workbookView activeTab="0"/></bookViews><sheets>${pages.join('')}</sheets><definedNames>${titles.join('')}</definedNames><calcPr calcMode="autoNoTable" iterate="1" iterateCount="100" iterateDelta="0.001"/></workbook>`;
    files['xl/_rels/workbook.xml.rels']=relationships([...parts,['styles','styles.xml'],['theme','theme/theme1.xml']]);
    files['xl/styles.xml']=styles;
    files['xl/theme/theme1.xml']=theme;
    return zip(files);
  }

  // Formatos y tema de la plantilla de Excel, compartidos por todas las hojas.
  const styles=`<?xml version='1.0' encoding='UTF-8'?>
<x:styleSheet xmlns:x="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<x:numFmts count="3"><x:numFmt numFmtId="200" formatCode="dd/mm/yyyy"/><x:numFmt numFmtId="201" formatCode="#,##0"/><x:numFmt numFmtId="202" formatCode="0.000000"/></x:numFmts>
<x:fonts count="14">
<x:font><x:sz val="11"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:sz val="10"/><x:color rgb="FF182D2B"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:b/><x:sz val="14"/><x:color rgb="FF103F38"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:b/><x:sz val="10"/><x:color rgb="FF104B40"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:i/><x:sz val="10"/><x:color rgb="FF49615C"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:b/><x:sz val="10"/><x:color rgb="FFFFFFFF"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:u val="single"/><x:sz val="10"/><x:color rgb="FF08635A"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:b/><x:sz val="10"/><x:color rgb="FFA92C1A"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:b/><x:sz val="10"/><x:color rgb="FF914000"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:b/><x:sz val="10"/><x:color rgb="FF12633E"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:b/><x:sz val="10"/><x:color rgb="FF4F5B61"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:b/><x:sz val="10"/><x:color rgb="FF735A00"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:b/><x:sz val="10"/><x:color rgb="FF1D519D"/><x:name val="Helvetica Neue"/></x:font>
<x:font><x:b/><x:sz val="10"/><x:color rgb="FF364558"/><x:name val="Helvetica Neue"/></x:font></x:fonts>
<x:fills count="11">
<x:fill><x:patternFill patternType="none"/></x:fill>
<x:fill><x:patternFill patternType="gray125"/></x:fill>
<x:fill><x:patternFill patternType="solid"><x:fgColor rgb="FF104B40"/></x:patternFill></x:fill>
<x:fill><x:patternFill patternType="solid"><x:fgColor rgb="FFFFEDE7"/></x:patternFill></x:fill>
<x:fill><x:patternFill patternType="solid"><x:fgColor rgb="FFFFF1E0"/></x:patternFill></x:fill>
<x:fill><x:patternFill patternType="solid"><x:fgColor rgb="FFE1F1EA"/></x:patternFill></x:fill>
<x:fill><x:patternFill patternType="solid"><x:fgColor rgb="FFE7EDF0"/></x:patternFill></x:fill>
<x:fill><x:patternFill patternType="solid"><x:fgColor rgb="FFF1F6F4"/></x:patternFill></x:fill>
<x:fill><x:patternFill patternType="solid"><x:fgColor rgb="FFFFF8CD"/></x:patternFill></x:fill>
<x:fill><x:patternFill patternType="solid"><x:fgColor rgb="FFE9F2FF"/></x:patternFill></x:fill>
<x:fill><x:patternFill patternType="solid"><x:fgColor rgb="FFFFFFFF"/></x:patternFill></x:fill></x:fills>
<x:borders count="5">
<x:border><x:left/><x:right/><x:top/><x:bottom/><x:diagonal/></x:border>
<x:border><x:left/><x:right/><x:top/><x:bottom style="thin"><x:color rgb="FF7DA49A"/></x:bottom><x:diagonal/></x:border>
<x:border><x:left/><x:right style="thin"><x:color rgb="FFFFFFFF"/></x:right><x:top/><x:bottom/><x:diagonal/></x:border>
<x:border><x:left style="thin"><x:color rgb="FFFFFFFF"/></x:left><x:right style="thin"><x:color rgb="FFFFFFFF"/></x:right><x:top/><x:bottom/><x:diagonal/></x:border>
<x:border><x:left style="thin"><x:color rgb="FFFFFFFF"/></x:left><x:right/><x:top/><x:bottom/><x:diagonal/></x:border></x:borders>
<x:cellStyleXfs count="1">
<x:xf numFmtId="0" fontId="0" fillId="0" borderId="0" applyAlignment="1"><x:alignment vertical="center"/></x:xf></x:cellStyleXfs>
<x:cellXfs count="41">
<x:xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><x:alignment vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><x:alignment vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="2" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="4" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="5" fillId="2" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="5" fillId="2" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="center" vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="5" fillId="2" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="center" vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="5" fillId="2" borderId="3" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="center" vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="5" fillId="2" borderId="4" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="center" vertical="center"/></x:xf>
<x:xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="right" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="200" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="right" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="201" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="right" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="202" fontId="1" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="right" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="6" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="7" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="7" fillId="3" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="8" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="8" fillId="4" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="9" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="9" fillId="5" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="10" fillId="0" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="10" fillId="6" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="1" fillId="7" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="1" fillId="7" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="right" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="200" fontId="1" fillId="7" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="right" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="201" fontId="1" fillId="7" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="right" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="202" fontId="1" fillId="7" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="right" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="6" fillId="7" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="7" fillId="7" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="8" fillId="7" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="9" fillId="7" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="10" fillId="7" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="11" fillId="8" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="12" fillId="9" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf>
<x:xf numFmtId="0" fontId="13" fillId="10" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><x:alignment horizontal="left" vertical="center" wrapText="1"/></x:xf></x:cellXfs><x:cellStyles count="1"><x:cellStyle name="Normal" xfId="0"/></x:cellStyles></x:styleSheet>`;
  const theme=`<?xml version="1.0" encoding="utf-8"?><a:theme name="Radar urbano" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
<a:themeElements><a:clrScheme name="Radar urbano"><a:dk1><a:sysClr val="windowText" lastClr="000000" /></a:dk1><a:lt1><a:sysClr val="window" lastClr="FFFFFF" /></a:lt1><a:dk2><a:srgbClr val="0E2841" /></a:dk2><a:lt2><a:srgbClr val="E8E8E8" /></a:lt2><a:accent1><a:srgbClr val="156082" /></a:accent1><a:accent2><a:srgbClr val="E97132" /></a:accent2><a:accent3><a:srgbClr val="196B24" /></a:accent3><a:accent4><a:srgbClr val="0F9ED5" /></a:accent4><a:accent5><a:srgbClr val="A02B93" /></a:accent5><a:accent6><a:srgbClr val="4EA72E" /></a:accent6><a:hlink><a:srgbClr val="467886" /></a:hlink><a:folHlink><a:srgbClr val="96607D" /></a:folHlink></a:clrScheme>
<a:fontScheme name="Office"><a:majorFont><a:latin typeface="Helvetica Neue" /><a:ea typeface="Calibri Light" /><a:cs typeface="Calibri Light" /></a:majorFont><a:minorFont><a:latin typeface="Helvetica Neue" /><a:ea typeface="Calibri" /><a:cs typeface="Calibri" /></a:minorFont></a:fontScheme>
<a:fmtScheme name="Radar urbano"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr" /></a:solidFill><a:gradFill><a:gsLst><a:gs pos="0"><a:schemeClr val="phClr"><a:tint val="67000" /><a:lumMod val="110000" /><a:satMod val="105000" /></a:schemeClr></a:gs><a:gs pos="50000"><a:schemeClr val="phClr"><a:tint val="73000" /><a:lumMod val="105000" /><a:satMod val="103000" /></a:schemeClr></a:gs><a:gs pos="100000"><a:schemeClr val="phClr"><a:tint val="81000" /><a:lumMod val="105000" /><a:satMod val="109000" /></a:schemeClr></a:gs></a:gsLst><a:lin ang="5400000" scaled="0" /></a:gradFill><a:gradFill><a:gsLst><a:gs pos="0"><a:schemeClr val="phClr"><a:tint val="94000" /><a:lumMod val="102000" /><a:satMod val="103000" /></a:schemeClr></a:gs><a:gs pos="50000"><a:schemeClr val="phClr"><a:shade val="100000" /><a:lumMod val="100000" /><a:satMod val="110000" /></a:schemeClr></a:gs><a:gs pos="100000"><a:schemeClr val="phClr"><a:shade val="78000" /><a:lumMod val="99000" /><a:satMod val="120000" /></a:schemeClr></a:gs></a:gsLst><a:lin ang="5400000" scaled="0" /></a:gradFill></a:fillStyleLst><a:lnStyleLst><a:ln w="12700"><a:solidFill><a:schemeClr val="phClr" /></a:solidFill><a:prstDash val="solid" /></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr" /></a:solidFill><a:prstDash val="solid" /></a:ln><a:ln w="25400"><a:solidFill><a:schemeClr val="phClr" /></a:solidFill><a:prstDash val="solid" /></a:ln></a:lnStyleLst><a:effectStyleLst><a:effectStyle><a:effectLst /></a:effectStyle><a:effectStyle><a:effectLst /></a:effectStyle><a:effectStyle><a:effectLst><a:outerShdw blurRad="57150" dist="19050" dir="5400000"><a:srgbClr val="000000"><a:alpha val="63000" /></a:srgbClr></a:outerShdw></a:effectLst></a:effectStyle></a:effectStyleLst><a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr" /></a:solidFill><a:solidFill><a:schemeClr val="phClr"><a:tint val="95000" /><a:satMod val="170000" /></a:schemeClr></a:solidFill><a:gradFill><a:gsLst><a:gs pos="0"><a:schemeClr val="phClr"><a:tint val="93000" /><a:shade val="98000" /><a:lumMod val="102000" /><a:satMod val="150000" /></a:schemeClr></a:gs><a:gs pos="50000"><a:schemeClr val="phClr"><a:tint val="98000" /><a:shade val="90000" /><a:lumMod val="103000" /><a:satMod val="130000" /></a:schemeClr></a:gs><a:gs pos="100000"><a:schemeClr val="phClr"><a:shade val="63000" /><a:satMod val="120000" /></a:schemeClr></a:gs></a:gsLst><a:lin ang="5400000" scaled="0" /></a:gradFill></a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>`;
  return build;
})();
