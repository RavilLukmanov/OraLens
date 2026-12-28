const el=id=>document.getElementById(id),sql=el('sql'),state=el('state'),results=el('results'),sample=el('sample');
const ids=Object.keys(rules).sort();
let ru=false,previous=null,ran=false;
const tr=(a,b)=>ru?b:a;
const info=id=>ru?ruRules[id]:rules[id];
const words=new Set('SELECT DISTINCT FROM JOIN ON LEFT RIGHT FULL OUTER INNER CROSS AS WITH UNION ALL WHERE ORDER GROUP BY HAVING AND OR NOT NULL LIKE IN IS BETWEEN CASE WHEN THEN ELSE END BEGIN DECLARE RETURN LOOP FOR WHILE IF EXCEPTION OTHERS COMMIT ROLLBACK DELETE UPDATE INSERT INTO VALUES SET EXECUTE IMMEDIATE USING CREATE REPLACE FUNCTION PROCEDURE NUMBER VARCHAR2 MERGE FETCH FIRST ROWS ONLY CONNECT START LEVEL OVER PARTITION ASC DESC'.split(' '));
let starts=[0],marks=new Map(),lengths=[],hits=[],hit=-1;
const height=()=>parseFloat(getComputedStyle(sql).lineHeight);
function jump(line,at=starts[line],end=at){
 closeReader();sql.focus();sql.setSelectionRange(at,end);
 sql.scrollTop=Math.max(0,(line-3)*height());
 sql.scrollLeft=Math.max(0,(at-starts[line]-10)*parseFloat(getComputedStyle(sql).fontSize)*.6);sync();
}
function gutters(){
 const h=height(),top=sql.scrollTop,first=Math.floor(top/h),count=Math.ceil(sql.clientHeight/h)+2;
 const g=el('gutter'),shade=el('shade');
 g.replaceChildren();shade.replaceChildren();
 for(let i=first;i<Math.min(starts.length,first+count);i++){
  const y=16+i*h-top,num=document.createElement('span');
  num.style.top=y+'px';num.textContent=i+1;g.append(num);
  if(marks.has(i)||fault===i){
   const band=document.createElement('div');band.className=num.className=fault===i?"fault":marks.get(i);band.style.top=y+'px';band.style.height=h+'px';shade.append(band);
  }
 }
 const view=el('viewbox'),full=Math.max(sql.scrollHeight,1);
 view.style.height=100*sql.clientHeight/full+'%';view.style.top=100*top/full+'%';
}
function mini(){
 const c=el('mini'),ctx=c.getContext('2d'),scale=c.height/starts.length;
 ctx.clearRect(0,0,c.width,c.height);ctx.fillStyle='#618096';
 for(let i=0;i<lengths.length;i++)if(lengths[i])ctx.fillRect(2,Math.floor(i*scale),Math.min(54,lengths[i]),Math.max(1,Math.min(5,scale*.65)));
 for(const [i,k] of marks){ctx.fillStyle=k==='warning'?'#ff9870':'#81e0d1';ctx.fillRect(0,Math.floor(i*scale),60,4)}
 gutters();
}
el('mini').onclick=e=>jump(Math.min(starts.length-1,Math.floor(e.offsetY/el('mini').clientHeight*starts.length)));
new ResizeObserver(gutters).observe(sql);
function indexText(){
 closeReader();marks.clear();el('quality').replaceChildren();el('found').textContent='';hits=[];hit=-1;
 const s=sql.value;starts=[0];lengths=[];
 for(let i=0;i<s.length;i++)if(s[i]==='\n'){lengths.push(i-starts[starts.length-1]);starts.push(i+1)}
 lengths.push(s.length-starts[starts.length-1]);mini();
}
function dashboard(visible,p){
 for(const {i} of visible){
  const n=report.findings[i],line=n.line-1;
  if(marks.get(line)!=='warning')marks.set(line,n.severity);
 }
 mini();
 for(const [name,n] of [[tr('Warnings','Предупреждения'),report.summary.warning],[tr('Review','Проверить'),report.summary.review],[tr('Affected lines','Строк по фильтру'),marks.size],[tr('Tuning tips','Рекомендации'),p.tips.length]]){
  const cell=document.createElement('div'),value=document.createElement('b');value.textContent=n;cell.append(value,name);el('quality').append(cell);
 }
}
function findText(step){
 const input=el('needle'),s=sql.value;
 if(!input.value)return;
 if(!hits.length){
  const pattern=new RegExp(input.value.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),'gi');
  let m;while((m=pattern.exec(s)))hits.push(m.index);
 }
 if(!hits.length){el('found').textContent='0 / 0';return}
 hit=hit<0?(step>0?0:hits.length-1):(hit+step+hits.length)%hits.length;
 const at=hits[hit];let lo=0,hi=starts.length;
 while(lo+1<hi){const mid=(lo+hi)>>1;if(starts[mid]<=at)lo=mid;else hi=mid}
 jump(lo,at,at+input.value.length);el('found').textContent=(hit+1)+' / '+hits.length;
}
el('needle').oninput=()=>{hits=[];hit=-1;el('found').textContent=''};
el('needle').onkeydown=e=>{if(e.key==='Enter')findText(e.shiftKey?-1:1)};
el('earlier').onclick=()=>findText(-1);el('later').onclick=()=>findText(1);
function closeReader(){
 el('reader').hidden=true;el('reader').replaceChildren();el('fold').setAttribute('aria-pressed','false');
}
el('fold').onclick=()=>{
 const root=el('reader');if(!root.hidden){closeReader();return}
 const s=sql.value;
 let tokens;try{tokens=tokenize(s)}catch(e){el('status').textContent=errorText(e);return}
 const stack=[],ranges=new Map();let line=0;
 tokens.forEach(({v,at},i)=>{
  while(starts[line+1]<=at)line++;
  if(v==='BEGIN'||v==='CASE'&&tokens[i-1]?.v!=='END')stack.push({line,v});
  if(v==='END'&&!['LOOP','IF'].includes(tokens[i+1]?.v)){
   const start=stack.pop();if(start?.v==='BEGIN'&&line>start.line)ranges.set(start.line,line);
  }
 });
 root.hidden=false;el('fold').setAttribute('aria-pressed','true');
 if(!ranges.size){root.textContent=tr('No multiline BEGIN blocks.','Многострочные блоки BEGIN не найдены.');return}
 const parents=[{node:root,end:Infinity}];
 for(const [first,last] of [...ranges].sort((a,b)=>a[0]-b[0])){
  while(first>=parents[parents.length-1].end)parents.pop();
  const d=document.createElement('details'),label=document.createElement('summary'),body=document.createElement('button');
  label.textContent=(first+1)+'–'+(last+1)+' · BEGIN … END';d.append(label);
  body.textContent=tr('Open source','К исходнику');body.onclick=()=>jump(first);d.append(body);
  d.ontoggle=()=>{
   if(!d.open||d.querySelector(':scope > pre'))return;
   const pre=document.createElement('pre');pre.textContent=s.slice(starts[first],starts[last+1]).split('\n').map((x,i)=>(first+i+1)+'  '+x).slice(0,last-first+1).join('\n');
   pre.onclick=e=>jump(Math.min(last,first+Math.floor(e.offsetY/24)));d.append(pre);
  };
  parents[parents.length-1].node.append(d);parents.push({node:d,end:last});
 }
};
el('theme').onclick=()=>el('theme').setAttribute('aria-pressed',document.body.classList.toggle('dark'));
el('wide').onclick=()=>el('wide').setAttribute('aria-pressed',document.body.classList.toggle('wide'));
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&document.body.classList.contains('wide'))el('wide').click()});
el('split').oninput=e=>document.body.style.setProperty('--width',e.target.value+'%');

function sync(){gutters();el('paint').scrollTop=sql.scrollTop;el('paint').scrollLeft=sql.scrollLeft}
function highlight(){
 const s=sql.value,p=el('paint');p.replaceChildren();sql.classList.remove('lit');
 if(s.length>50000){el('size').textContent+=tr(' · Plain text for large input',' · Большой текст без подсветки');return}
 if(!s)return;
 let tokens;
 try{tokens=tokenize(s,true)}catch{return}
 const frag=document.createDocumentFragment();let pos=0;
 for(const {v,at,end} of tokens){
  const cls=v==='COMMENT_TEXT'?'comment':v==='STRING_LITERAL'?'str':words.has(v)?'kw':/^\d+$/.test(v)?'num':/^(UPPER|LOWER|COUNT|MAX|MIN|AVG|SUM|TRUNC|NULLIF|TO_CHAR|TRIM|SYSDATE)$/.test(v)?'fn':/^(=|<>|!=|\|\||:=)$/.test(v)?'op':'';
  if(!cls)continue;
  const span=document.createElement('span');span.className=cls;span.textContent=s.slice(at,end);
  frag.append(s.slice(pos,at),span);pos=end;
 }
 frag.append(s.slice(pos)+'\n');p.append(frag);sql.classList.add('lit');sync();
}
function formatSQL(s){
 if(s.length>500000)throw Error('Limit exceeded.');
 const tokens=tokenize(s,true);
 let out='',pos=0,depth=0,prev='',between=false;
 for(const {at,end,v} of tokens){
  const gap=s.slice(pos,at),raw=s.slice(at,end);
  if(v===')')depth--;
  if(depth<0)throw Error('Unexpected closing parenthesis.');
  const major=['SELECT','FROM','WHERE','HAVING','UNION','SET','VALUES','LEFT','RIGHT','INNER','CROSS','FULL','JOIN','GROUP','ORDER','ON'].includes(v);
  const continuation=(v==='AND'&&!between)||v==='OR';
  const keepJoin=v==='JOIN'&&['LEFT','RIGHT','INNER','OUTER','CROSS','FULL'].includes(prev);
  if(gap&&!gap.includes('\n')&&prev&&prev!=='COMMENT_TEXT'&&v!=='COMMENT_TEXT'&&((major&&!keepJoin)||continuation||prev===';')){
   out+='\n'+'  '.repeat(Math.min(8,depth+(continuation?1:0)));
  }else out+=gap;
  out+=raw;pos=end;
  if(v==='(')depth++;
  if(v==='BETWEEN')between=true;
  if(v==='AND'||v===';')between=false;
  prev=v;
 }
 if(depth)throw Error('Unclosed parenthesis.');
 return out+s.slice(pos);
}
function errorText(e){
 if(e.kind==='vb')return tr('Visual Basic block detected. Extract the SQL text before review.','Обнаружен блок Visual Basic. Для проверки выделите только текст SQL.');
 if(e.kind==='trace')return tr('Execution log detected. Separate the query from the plan and timestamps.','Обнаружен журнал выполнения. Отделите запрос от плана и отметок времени.');
 if(e.sourceLine)return tr('Line ','Строка ')+e.sourceLine+' · '+errorText({message:e.message});
 if(!ru)return e.message;
 if(e.message.startsWith('Limit'))return 'Лимит — 500 000 символов.';
 return {'Unclosed quoted text.':'Не закрыты кавычки.','Unclosed alternative string.':'Не закрыт литерал с альтернативными кавычками.','Unclosed block comment.':'Не закрыт комментарий.','Unclosed parenthesis.':'Не закрыта скобка.','Unclosed procedural CASE. Expected END CASE.':'Не закрыт оператор CASE. Ожидается END CASE.','Unclosed CASE expression. Expected END.':'Не закрыто выражение CASE. Ожидается END.','Unexpected closing parenthesis.':'Лишняя закрывающая скобка.'}[e.message]||'Проверьте скобки и разделители запросов.';
}
const severity=code=>['OL004','OL005','OL015','OL018','OL022','OL024','OL026'].includes(code)?'warning':'review';
const level=k=>k==='warning'?tr('Warning','Предупреждение'):tr('Review','Проверить');
function stats(container,counts){
 container.replaceChildren();
 const total=counts.warning+counts.review;
 for(const k of ['warning','review']){
  const label=document.createElement('label'),bar=document.createElement('progress');
  label.textContent=level(k)+' · '+counts[k];bar.max=total||1;bar.value=counts[k];bar.className=k;
  label.append(bar);container.append(label);
 }
}
function tally(notes){
 const counts={warning:0,review:0};
 for(const n of notes)counts[severity(n.code)]++;
 return counts;
}
let batch=[],generation=0,busy=false;
let position=-1,links=[],opened=null;
function matches(note){return !el('filter').value||severity(note.code)===el('filter').value}
function rebuild(){
 position=-1;links=[];
 batch.forEach((item,index)=>item.notes?.forEach(note=>{if(matches(note))links.push({item,index,note})}));
 el('cursor').textContent=String(links.length);
 el('back').disabled=el('forward').disabled=!links.length;
 el('excel').disabled=busy||!batch.length;
}
function move(step){
 if(!links.length)return;
 const i=position<0?(step>0?0:links.length-1):(position+step+links.length)%links.length;
 const {item,index,note}=links[i];
 if(sql.value!==item.source){
  if(sql.value.trim()&&sql.value!==opened&&!confirm(tr('Replace current SQL?','Заменить текущий SQL?')))return;
  sql.value=opened=item.source;previous=null;sample.value='';analyze();
 }
 position=i;
 el('cursor').textContent=(i+1)+' / '+links.length+' · #'+(index+1)+' · '+item.name+' · '+note.code+' · '+info(note.code)[0];
 sql.focus();sql.setSelectionRange(note.at,note.end);
 sql.scrollTop=Math.max(0,(note.line-4)*parseFloat(getComputedStyle(sql).lineHeight));sql.scrollLeft=Math.max(0,(note.col-15)*parseFloat(getComputedStyle(sql).fontSize)*.6);sync();
}
el('forward').onclick=()=>move(1);el('back').onclick=()=>move(-1);
el('filter').onchange=()=>{rebuild();if(ran)analyze()};
el('excel').onclick=()=>{
 const rows=[['File #','Status','Rule','Priority','Line','Finding']],summary=[['File #','Status','Warnings','Review','SELECT','JOIN','Depth','Set ops']],advice=[['File #','Check','Recommendation']];
 let total=0,warnings=0,reviews=0;
 batch.forEach((item,i)=>{
  const status=item.error?'Skipped':item.partial?'Extracted':'Reviewed';
  const p=item.profile,c=item.counts;
  if(p){total++;warnings+=c.warning;reviews+=c.review;for(const t of p.tips)advice.push([i+1,'P'+t.priority+' '+t.key,certainty(t.key)+' · '+tr(t.en,t.ru)])}
  summary.push([i+1,status,c?.warning??'',c?.review??'',p?.selects??'',p?.joins??'',p?.depth??'',p?.branches??'']);
  if(!item.notes?.length)rows.push([i+1,status,'','','',item.error?'Check input':'No matches']);
  else for(const n of item.notes)rows.push([i+1,status,n.code,severity(n.code),n.line,certainty(n.code)+' · '+info(n.code)[1]]);
 });
 summary.push(['Total',total+' / '+batch.length,warnings,reviews,'','','','']);
 if(Math.max(rows.length,summary.length,advice.length)>1048576){alert(tr('Select fewer files.','Выберите меньше файлов.'));return}
 const a=document.createElement('a');a.href=URL.createObjectURL(workbook(rows,summary,advice));a.download='OraLens.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
};

function renderBatch(){
 rebuild();
 const list=el('fileList'),sum={warning:0,review:0};list.replaceChildren();
 let ok=0;
 for(const item of batch){
  const b=document.createElement('button');
  b.textContent='#'+(list.children.length+1)+' · '+(item.partial?tr('Extracted · ','Фрагменты · '):'')+item.name+' · ';
  if(item.error){
   b.textContent+=item.error==='none'?tr('No SQL recognized','SQL не распознан'):item.error==='extension'?tr('Unsupported extension','Расширение не поддерживается'):item.error==='empty'?tr('Empty','Пустой файл'):item.error==='read'?tr('Cannot read text','Не удалось прочитать текст'):errorText(item.error);
  }else{
   ok++;
   for(const k of ['warning','review'])sum[k]+=item.counts[k];
   b.textContent+=level('warning')+' '+item.counts.warning+' · '+level('review')+' '+item.counts.review;
  }
  b.disabled=!item.source;
  b.onclick=()=>{
   if(sql.value.trim()&&sql.value!==item.source&&!confirm(tr('Replace current SQL?','Заменить текущий SQL?')))return;
   sql.value=opened=item.source;previous=null;sample.value='';analyze();sql.focus();
  };
  list.append(b);
 }
 el('dropBatch').hidden=!busy&&!batch.length;
 el('batchState').textContent=busy?tr('Reading files…','Чтение файлов…'):batch.length?tr('Reviewed ','Проверено ')+ok+' / '+batch.length+tr(' · Select a file to open it.',' · Нажмите на файл, чтобы открыть.'):'';
 if(ok)stats(el('batchStats'),sum);else el('batchStats').replaceChildren();
}
el('dropBatch').onclick=()=>{opened=null;generation++;busy=false;batch=[];renderBatch()};
el('pick').onclick=()=>el('files').click();
el('files').onchange=async e=>{
 const files=Array.from(e.target.files);e.target.value='';
 if(!files.length)return;
 const token=++generation;batch=[];busy=true;renderBatch();
 for(const file of files){
  const item={name:file.name};
  try{
   if(!/\.(sql|pls|txt|pkb|pks|plsql)$/i.test(file.name))throw 'extension';
   if(file.size>2000003)throw Error('Limit exceeded.');
   const bytes=new Uint8Array(await file.arrayBuffer());
   if(token!==generation)return;
   let source;
   try{source=new TextDecoder('utf-8',{fatal:true}).decode(bytes)}
   catch{source=new TextDecoder('windows-1251').decode(bytes)}
   if(source.includes('\0'))throw 'read';
   if(source.length>500000)throw Error('Limit exceeded.');
   if(!source.trim())throw 'empty';
   item.source=source.replace(/\r\n?/g,'\n');
   if(/\.txt$/i.test(file.name)){
    const extracted=extractSQL(item.source);
    item.partial=true;item.source=extracted.source;
    if(!extracted.count){item.source='';throw 'none'}
   }
   item.notes=review(item.source);item.profile=profile(item.source,item.notes);
   let pos=0,line=1,col=1;
   for(const n of item.notes){
    while(pos<n.at){if(item.source[pos++]==='\n'){line++;col=1}else col++}
    n.line=line;n.col=col;
   }
   item.counts=tally(item.notes);
  }catch(err){item.error=typeof err==='string'||item.source||err.message.startsWith('Limit')?err:'read'}
  if(token!==generation)return;
  batch.push(item);
  await new Promise(resolve=>setTimeout(resolve,0));
  if(token!==generation)return;
 }
 busy=false;renderBatch();
};

let report=null;
el('export').onclick=()=>{
 if(!report)return;
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));
 a.download='oralens-review.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
};
function reset(){updateExampleButton();fault=-1;el("diagnosis").replaceChildren();el('diff').replaceChildren();indexText();
 el('pl').replaceChildren();el('map').replaceChildren();el('profile').replaceChildren();el('stats').replaceChildren();report=null;el("export").disabled=true;ran=false;results.replaceChildren();el('status').textContent='';el('size').textContent=sql.value.length+' / 500000';
 el('undo').disabled=previous===null;
 state.textContent=sql.value.trim()?tr('Ready to analyze.','Можно запускать проверку.'):tr('Paste SQL or load an example.','Вставьте SQL или загрузите пример.');
 highlight();
}
function analyze(){
 reset();const s=sql.value;if(!s.trim())return;ran=true;
 try{
  const supplemental=[],notes=review(s,supplemental),lines=[0],columns=new Uint32Array(s.length+1);
  for(let j=0;j<s.length;j++){if(s[j]==='\n')lines.push(j+1);else columns[j+1]=columns[j]+(s.codePointAt(j)>65535?0:1)}
  let row=0;
  const p=profile(s,notes,true),panel=el('profile');
  panel.textContent='SELECT · '+p.selects+' / JOIN · '+p.joins+tr(' / Nested levels · ',' / Вложенность · ')+p.depth+tr(' / Set operators · ',' / Операторы множеств · ')+p.branches;
  const details=document.createElement('details'),head=document.createElement('summary');
  head.textContent=tr('Performance checks · ','Проверки производительности · ')+p.tips.length;
  details.append(head,tr('P1 first, P3 last. Static hints only. Compare actual rows and buffer reads in Oracle before changing SQL.','Сначала P1, затем P2 и P3. Статические подсказки. Перед изменениями сравните фактические строки и чтения буферов в Oracle.'));
  for(const tip of p.tips){const line=document.createElement('p');line.textContent='P'+tip.priority+' · '+tip.key+' · '+certainty(tip.key)+' · '+tr(tip.en,tip.ru);details.append(line)}
  panel.append(details);
  if(supplemental.length){
   const more=document.createElement('details'),label=document.createElement('summary');
   label.textContent=tr('Additional browser hints','Дополнительные подсказки браузера')+' · '+supplemental.length;
   more.append(label,tr('Outside flat SELECT scope. Excluded from rule totals and exports.','Вне простых SELECT. Не включены в счётчик правил и экспорт.'));
   let index=0;
   for(const hit of supplemental.slice(0,100)){
    while(lines[index+1]<=hit.at)index++;
    const link=document.createElement('button');
    link.textContent=hit.code+' · '+info(hit.code)[0]+tr(' · Line ',' · Строка ')+(index+1);
    link.onclick=()=>{sql.focus();sql.setSelectionRange(hit.at,hit.end)};
    more.append(link);
   }
   if(supplemental.length>100)more.append(tr('Showing the first 100.','Показаны первые 100.'));
   panel.append(more);
  }
  report={profile:p,checks:25,summary:tally(notes),findings:notes.map(({code,at})=>{
   while(lines[row+1]<=at)row++;
   return {code,severity:severity(code),confidence:confidence(code),line:row+1,column:columns[at]+1,message:info(code)[1]};
  })};
  stats(el('stats'),report.summary);el('export').disabled=false;
  state.textContent=notes.length?tr(notes.length+' found · Click to navigate.','Найдено '+notes.length+' · Нажмите для перехода.'):tr('No matches in 25 checks. SQL validity was not checked.','Совпадений по 25 правилам нет. Синтаксис не проверялся.');
  if(supplemental.length)state.textContent+=tr(' Additional browser hints: ',' Дополнительные подсказки браузера: ')+supplemental.length;
  const visible=notes.map((n,i)=>({...n,i})).filter(matches);
  dashboard(visible,p);
  if(notes.length!==visible.length)state.textContent+=tr(' Visible: ',' По фильтру: ')+visible.length;
  if(visible.length>100)state.textContent+=tr(' Showing the first 100.',' Показаны первые 100.');
  for(const {i,code,at,end} of visible.slice(0,100)){
   const {line,column:col}=report.findings[i];
   const b=document.createElement('button'),title=document.createElement('strong');
   title.textContent=code+' · '+level(severity(code))+' · '+certainty(code)+' · '+info(code)[0]+tr(' · L',' · Стр. ')+line+tr(' C',' поз. ')+col;
   b.className=severity(code);b.append(title,info(code)[1]);results.append(b);
   b.onclick=()=>{sql.focus();sql.setSelectionRange(at,end);sql.scrollTop=Math.max(0,(line-4)*parseFloat(getComputedStyle(sql).lineHeight));sql.scrollLeft=Math.max(0,(col-15)*parseFloat(getComputedStyle(sql).fontSize)*.6);sync()};
  }
 }catch(e){state.textContent=errorText(e)}
}
function exampleSide(id){
 if(!id||previous!==null)return '';
 if(sql.value===rules[id][2])return 'before';
 if(sql.value===controls[id])return 'after';
 return '';
}
function updateExampleButton(){
 const side=exampleSide(sample.value);
 el('load').textContent=side==='before'?tr('Show after','Показать после'):
  side==='after'?tr('Show before','Показать до'):
  !sample.value&&!sql.value?tr('Try a NULL mistake','Пример ошибки с NULL'):
  tr('Load example','Загрузить пример');
}
function loadExample(id,control=false,swap=false){
 if(!id){sample.focus();return}
 if(!(swap&&exampleSide(id))&&sql.value.trim()&&!confirm(tr('Replace current SQL?','Заменить текущий SQL?')))return;
 sql.value=control?controls[id]:rules[id][2];sample.value=id;previous=null;analyze();sql.focus();sql.scrollIntoView({block:'center'});
}
function guide(){
 const list=el('rules'),term=el('search').value.trim().toLowerCase();list.replaceChildren();
 for(const id of ids){
  const [title,detail]=info(id);
  if(![id,...rules[id],...ruRules[id]].join(' ').toLowerCase().includes(term))continue;
  const row=document.createElement('li'),head=document.createElement('strong'),pre=document.createElement('pre');
  head.textContent=id+' · '+title;pre.textContent=rules[id][2];const after=document.createElement('pre'),beforeLabel=document.createElement('b'),afterLabel=document.createElement('b');
  beforeLabel.textContent=tr('Before','До');afterLabel.textContent=tr('After · check intent','После · проверьте смысл');after.textContent=controls[id];
  row.append(head,detail,beforeLabel,pre,afterLabel,after);
  for(const control of [false,true]){
   const b=document.createElement('button');b.textContent=control?tr('Try comparison','Сравнить'):tr('Try example','Проверить пример');
   b.onclick=()=>loadExample(id,control);row.append(b);
  }
  const share=document.createElement('a');
  share.href='https://ravillukmanov.github.io/OraLens/review.html#'+id;
  share.textContent=tr('Share example','Поделиться примером');
  share.style.display='block';
  share.onclick=async event=>{
   event.preventDefault();
   try{await navigator.clipboard.writeText(share.href);share.textContent=tr('Example link copied','Ссылка на пример скопирована')}
   catch{prompt(tr('Copy example link','Скопируйте ссылку'),share.href)}
  };
  row.append(share);
  list.append(row);
 }
 el('matches').textContent=list.children.length+' / '+ids.length;
}
const sheets=[{id:1,text:''}];let activeSheet=0,serial=1,planRows=[],reading=0;
function tabs(){
 const bar=el('tabs'),base=el('baseline'),old=base.value;
 bar.replaceChildren();base.replaceChildren();
 sheets.forEach((v,i)=>{
  const label='SQL '+v.id,b=document.createElement('button');b.textContent=label;b.setAttribute('aria-pressed',String(i===activeSheet));
  b.onclick=()=>switchTo(i);bar.append(b);
  if(i!==activeSheet)base.add(new Option(label,String(i)));
 });
 if([...base.options].some(o=>o.value===old))base.value=old;
 el('compare').disabled=el('removeTab').disabled=base.disabled=sheets.length===1;
}
function switchTo(i){
 Object.assign(sheets[activeSheet],{text:sql.value,previous,ran,top:sql.scrollTop,left:sql.scrollLeft,choice:sample.value});
 activeSheet=i;const v=sheets[i];sql.value=v.text;sample.value=v.choice||'';previous=v.previous??null;opened=null;
 tabs();if(v.ran)analyze();else reset();sql.scrollTop=v.top||0;sql.scrollLeft=v.left||0;sync();
}
for(const id of ['newTab','cloneTab'])el(id).onclick=()=>{sheets.push({id:++serial,text:id==='cloneTab'?sql.value:''});switchTo(sheets.length-1)};
el('removeTab').onclick=()=>{
 if(sheets.length<2||sql.value&&!confirm(tr('Close this SQL tab?','Закрыть вкладку SQL?')))return;
 const old=activeSheet;switchTo(old?old-1:1);sheets.splice(old,1);if(!old)activeSheet=0;tabs();
};
el('baseline').onchange=()=>el('diff').replaceChildren();
el('compare').onclick=()=>{
 const panel=el('diff'),v=sheets[+el('baseline').value],a=v.text,b=sql.value;panel.replaceChildren();
 if(Math.max(a.length,b.length)>500000){panel.textContent=errorText(Error('Limit exceeded.'));return}
 const {out,coarse}=differences(a,b);
 panel.textContent='SQL '+v.id+' → SQL '+sheets[activeSheet].id+' · '+tr('Changed lines','Изменённые строки')+' '+out.length+(coarse?tr(' · Large block comparison',' · Сравнение крупными блоками'):'');
 try{
  const counts=s=>{const r=new Map();for(const n of review(s))r.set(n.code,(r.get(n.code)||0)+1);return r};
  const from=counts(a),to=counts(b),codes=new Set([...from.keys(),...to.keys()]);
  const p=document.createElement('p');p.textContent=tr('Findings','Замечания')+' · '+([...codes].map(k=>k+' '+(from.get(k)||0)+' → '+(to.get(k)||0)).join(' | ')||'0 → 0');panel.append(p);
 }catch(e){panel.append(' · '+errorText(e))}
 for(const [sign,no,line] of out.slice(0,1000)){
  const r=document.createElement('div');r.className=sign==='+'?'plus':'minus';r.textContent=sign+' '+no+'  '+line;panel.append(r);
 }
 if(out.length>1000)panel.append(tr('First 1,000 changes shown','Показаны первые 1000 изменений'));
};
const planHelp={
 FULL:['Full scan. Check selectivity, partitions and buffers. Reading most rows can justify a scan.','Полное сканирование. Сверьте долю строк, секции и Buffers. При большой выборке сканирование может быть оправдано.'],
 NL:['Nested loops. Inspect outer rows and inner Starts and buffers.','Nested Loops. Сверьте строки внешнего источника, Starts и Buffers внутреннего.'],
 HASH:['Hash join. Check build input and TEMP spills.','Hash Join. Проверьте объём входа для хеш-таблицы и выгрузки в TEMP.'],
 MERGE:['Merge join. Inspect input ordering and sort costs.','Merge Join. Проверьте порядок входов и затраты на сортировки.'],
 COST:['Top three non-root estimates. Costs include subtrees. Do not sum them.','Одна из трёх наибольших оценок без корня. Cost включает поддерево, складывать значения нельзя.'],
 ROWS:['Rows per start differ from the estimate by at least 10×. Check statistics and filter selectivity.','Строки на запуск отличаются от оценки минимум в 10 раз. Проверьте статистику и селективность.']
};
function drawPlan(){
 const tree=el('tree');tree.replaceChildren();el('planBook').disabled=!planRows.length;
 if(!planRows.length)return;
 const stack=[];
 for(const n of planRows){
  const box=document.createElement('details'),head=document.createElement('summary');box.open=true;
  head.textContent='#'+n.id+' · '+n.op+' '+n.name+' · Cost '+(n.cost??'—')+' · E-Rows '+(n.est??'—')+' · A-Rows '+(n.actual??'—')+' · Starts '+(n.starts??'—')+' · Buffers '+(n.buffers??'—');
  box.append(head);
  for(const key of n.flags){const p=document.createElement('p');p.textContent=tr(...planHelp[key]);box.append(p)}
  const depth=Math.min(n.depth,12);(stack[depth-1]||tree).append(box);stack[depth]=box;
 }
}
function invalidatePlan(){reading++;planRows=[];drawPlan();el('planState').textContent=''}
el('planText').oninput=invalidatePlan;
el('planRun').onclick=()=>{
 invalidatePlan();const value=el('planText').value;
 if(value.length>500000){el('planState').textContent=errorText(Error('Limit exceeded.'));return}
 planRows=parsePlan(value);
 el('planState').textContent=planRows.length?tr('Operations · ','Операций · ')+planRows.length:tr('No DBMS_XPLAN table detected.','Таблица DBMS_XPLAN не найдена.');
 drawPlan();
};
el('planFile').onchange=async e=>{
 const file=e.target.files[0];if(!file)return;
 e.target.value='';invalidatePlan();const seq=reading;
 try{
  if(file.size>2000003)throw Error('Limit exceeded.');
  const value=await file.text();if(seq!==reading)return;
  el('planText').value=value;el('planRun').click();
 }catch{if(seq===reading)el('planState').textContent=tr('Check file size and encoding','Проверьте размер и кодировку')}
};
el('planBook').onclick=()=>{
 const rows=[['ID','Parent','Operation','Cost','Buffers','Signals']],summary=[['ID','Parent','E-Rows','A-Rows','Starts','Buffers','Depth','Cost']],advice=[['ID','Check','Recommendation']];
 for(const n of planRows){
  const op=/^(SELECT STATEMENT|TABLE ACCESS FULL|INDEX (UNIQUE|RANGE|FULL) SCAN|SORT ORDER BY|HASH JOIN|NESTED LOOPS|MERGE JOIN|FILTER|VIEW)$/.test(n.op)?n.op:n.kind||'OTHER';
  rows.push([n.id,n.parent,op,n.cost??'',n.buffers??'',n.flags.join(', ')]);
  summary.push([n.id,n.parent,n.est??'',n.actual??'',n.starts??'',n.buffers??'',n.depth,n.cost??'']);
  for(const key of n.flags)advice.push([n.id,key,tr(...planHelp[key])]);
 }
 const a=document.createElement('a');a.href=URL.createObjectURL(workbook(rows,summary,advice));a.download='OraLens-plan.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
};

let fault=-1,logVersion=0;
function clearFaults(){fault=-1;el('diagnosis').replaceChildren();gutters()}
el('logText').oninput=e=>{
 logVersion++;clearFaults();
 if(e.inputType==='insertFromPaste' && e.target.value.length<=50000 &&
    /\b(?:ORA|PLS)-\d{3,5}\b/i.test(e.target.value))el('diagnose').click();
};
el('logFile').onchange=async e=>{
 const file=e.target.files[0];if(!file)return;
 e.target.value='';const v=++logVersion;clearFaults();
 try{
  if(file.size>2000000)throw Error();
  const bytes=await file.arrayBuffer();if(v!==logVersion)return;
  let value;try{value=new TextDecoder('utf-8',{fatal:true}).decode(bytes)}catch{value=new TextDecoder('windows-1251').decode(bytes)}
  el('logText').value=value;el('diagnose').click();
 }catch{el('diagnosis').textContent=tr('Read failed. Limit 2 MB.','Файл не прочитан. Лимит 2 МБ.')}
};
// Only complete, simple divisions. Never guess a value from a column name.
function divisionSites(tokens){
 const literal=[],possible=[];
 const name=x=>x&&/^[A-Z][A-Z0-9_$#]*$/.test(x.v)&&!['NULL','CASE','END','STRING_LITERAL','QUOTED_ID'].includes(x.v);
 for(let i=1;i<tokens.length;i++){
  if(tokens[i].v!=='/')continue;
  const left=tokens[i-1],right=tokens[i+1];
  if(!right||!(name(left)||/^\d+$/.test(left.v)))continue;
  let a=i-1,b=i+1;
  if(tokens[a-1]?.v==='.'&&name(tokens[a-2]))a-=2;
  if(!['SELECT','DISTINCT',',','(','=','RETURN','THEN','ELSE','+','-'].includes(tokens[a-1]?.v))continue;
  const zero=/^0+$/.test(right.v);
  if(!zero&&!name(right))continue;
  if(!zero&&tokens[b+1]?.v==='.'&&name(tokens[b+2]))b+=2;
  if(tokens[b+1]&&![',',';',')','FROM','AS','THEN','ELSE','END','+','-','/'].includes(tokens[b+1].v))continue;
  if(tokens[b].end-tokens[a].at>240)continue;
  const list=zero?literal:possible;
  if(list.length<5)list.push({at:tokens[a].at,end:tokens[b].end,zero});
 }
 return literal.concat(possible).slice(0,5);
}
el('diagnose').onclick=()=>{
 clearFaults();
 const list=el('diagnosis'),log=el('logText').value,s=sql.value;
 if(log.length>2000000){list.textContent=tr('Limit 2 million characters. Paste one error stack.','Лимит 2 млн символов. Вставьте один стек.');return}
 const errors=readErrors(log);
 if(!errors.length){list.textContent=tr('Paste an ORA or PLS code.','Вставьте сообщение с кодом ORA или PLS.');return}
 let t=[],syntax=[];
 if(s.length<=500000)try{
  t=tokenize(s);
  const stack=[];
  for(let i=0;i<t.length;i++){
   const a=t[i].v;
   if(a==='(')stack.push(t[i]);
   if(a===')'&&!stack.pop())syntax.push(t[i]);
   if(a===','&&['FROM','WHERE',')',','].includes(t[i+1]?.v))syntax.push(t[i]);
  }
  syntax.push(...stack.slice(0,20));
 }catch(e){list.append(errorText(e))}
 const ranked=rankedEvidence(s,errors,t);
 const divisions=!ranked.unverified&&errors.some(x=>x.code==='ORA-01476')?divisionSites(t):[];
 const numeric=ranked.unverified?{hits:[],query:null}:suspects(s,t);
 const primary=errors.find(x=>x.role==='cause');
 const checks=ranked.findings;
 const chain=document.createElement('p');
 chain.textContent=errors.map(x=>x.code).join(' → ');list.append(chain);
 if(primary){
  add(list,'b',tr('Likely first cause · ','Вероятная первопричина · ')+primary.code);
  const steps=add(list,'ol','');
  add(steps,'li',tr('Match the source and reported line. Stack frames can refer to other objects.','Сверьте объект и номер строки. Кадры стека могут относиться к другим объектам.'));
  const entry=errorCatalog[primary.code];
  add(steps,'li',entry?tr(entry[1],entry[0]):tr('Check the full Oracle message.','Проверьте полный текст сообщения Oracle.'));
  add(steps,'li',tr('Reproduce on test data, correct one cause, then recompile or rerun and check remaining errors.','Воспроизведите на тестовых данных, исправьте одну причину, повторите компиляцию или запуск и проверьте оставшиеся ошибки.'));
 }else add(list,'p',tr('Only context messages. Include the underlying error.','Только контекст. Добавьте исходную ошибку.'));
 if(errors.length===100)add(list,'p',tr('First 100 error records shown.','Показаны первые 100 записей об ошибках.'));
 if(errors.some(x=>['ORA-01756','PLS-00103'].includes(x.code)))add(list,'pre',"SELECT 'O''Brien' FROM dual");
 if(ranked.unverified)add(list,'p',tr('Source diagnostics skipped: no named frame matches the open SQL.','Проверки исходника пропущены: ни один именованный кадр не соответствует открытому SQL.'));
 if(checks.length){
  add(list,'p',tr('Source evidence · ranked by error code and reported position; verify relevance','Признаки в исходнике · приоритет по коду и позиции ошибки; подтвердите причину'));
  for(const f of checks)candidate(list,f.token,tr(f.en,f.ru)+' '+(f.detail||'')+' · '+tr(f.level==='strong'?'Explicit structure':'Candidate',f.level==='strong'?'Явная конструкция':'Предположение')+' · '+tr(
   f.relevant?(f.nearby?'Code and line match':'Code match'):(f.nearby?'Reported line':'Independent check'),
   f.relevant?(f.nearby?'Код и строка совпадают':'Совпадает код'):(f.nearby?'Строка из сообщения':'Независимая проверка')));
 }
 function add(parent,tag,text){const node=document.createElement(tag);node.textContent=text;parent.append(node);return node}
 function target(card,label,at,end,line){
  const button=add(card,'button',label+' · '+(line+1));
  button.onclick=()=>{fault=line;jump(line,at,end);sql.scrollIntoView({block:'center'})};
 }
 function candidate(card,x,label){
  let l=0,h=starts.length;
  while(l+1<h){const mid=(l+h)>>1;if(starts[mid]<=x.at)l=mid;else h=mid}
  target(card,label,x.at,x.end,l);
 }
 for(const error of errors){
  const {code,line,col,role,object,message}=error;
  const card=add(list,'article',''),entry=errorCatalog[code],extra=errorExtra(error);
  add(card,'strong',code+(line?' · '+line+':'+col:''));
  const roles={
   cause:['Possible cause','Возможная причина'],frame:['Stack frame','Кадр стека'],
   compile:['Compilation context','Контекст компиляции'],context:['Execution context','Контекст выполнения'],
   detail:['Additional detail','Дополнительные данные']
  };
  add(card,'small',' · '+tr(...roles[role])+(object?' · '+object:''));
  if(message)add(card,'pre',message);
  if(code!=='ORA-01476'||!divisions.length)add(card,'p',entry?tr(entry[1],entry[0]):extra?tr(extra[1],extra[0]):tr('No local explanation. Check the original message.','Кода нет в локальном справочнике. Сверьте исходное сообщение.'));
  if(extra&&entry)add(card,'p',tr(extra[1],extra[0]));
  if(line){
   const location=errorLocation(error,s);
   const reason=errorReason(location.reason);
   if(reason)add(card,'p',tr(reason[1],reason[0]));
   else if(!location.reason){
    const {at,line:row,end:stop}=location, start=starts[row];
    const token=t.find(x=>x.at<=at&&at<x.end);
    const end=Math.min(stop,at+100,token?.end||at+1);
    const preview=add(card,'pre',s.slice(Math.max(start,at-65),at));
    add(preview,'mark',s.slice(at,end)||'▏');
    preview.append(s.slice(end,Math.min(stop,end+65)));
    target(card,tr('Reported line','Строка из сообщения'),at,end,row);
   }
  }
  if(code==='ORA-01476'&&divisions.length){
   add(card,'p',tr('Oracle tried to divide by zero. The message alone does not identify which division ran.','Oracle попытался разделить на ноль. По одному сообщению нельзя определить, какое деление выполнялось.'));
   for(const site of divisions){
    const preview=add(card,'pre','');
    add(preview,'mark',s.slice(site.at,site.end));
    candidate(card,site,site.zero?tr('Literal zero','Явный ноль'):tr('Possible zero','Возможный ноль'));
    add(card,'p',site.zero?tr('Check what the denominator should be. Replace the literal only after verifying the formula.','Уточните, что должно стоять в знаменателе. Замените ноль после проверки формулы.'):
     tr('Check the divisor for zeros in the affected rows. Use NULLIF(divisor, 0) only if a NULL result is acceptable.','Проверьте делитель на нули в отобранных строках. Используйте NULLIF(делитель, 0), только если результат NULL допустим.'));
   }
  }
  if(['ORA-01722','ORA-00932','ORA-06502','PLS-00382'].includes(code)){
   if(code==='ORA-01722'&&numeric.hits.some(x=>x.fn&&x.col)){
    add(card,'p',tr('The highlighted calls are possible causes. Check the original values and decimal separator in the affected rows before changing the conversion.','Выделенные вызовы — возможные причины. Перед изменением формулы проверьте исходные значения и десятичный разделитель в отобранных строках.'));
   }
   for(const x of numeric.hits.slice(0,5)){
    if(code==='ORA-01722'&&x.fn&&x.col)add(add(card,'pre',''),'mark',s.slice(x.at,x.end));
    candidate(card,x,x.fn?tr('Possible TO_NUMBER','Проверить TO_NUMBER'):tr('Check comparison types','Проверить типы сравнения'));
   }
   if(code==='ORA-01722'){
    add(card,'p',tr('Read-only draft · Oracle 12.2+. Verify identifiers, filters and NLS. Counting can scan the table.','Черновик для Oracle 12.2+. Сверьте имена, фильтры и NLS. Подсчёт может прочитать всю таблицу.'));
    add(card,'pre',numeric.query||'SELECT COUNT(*) FROM your_table WHERE VALIDATE_CONVERSION(your_column AS NUMBER) = 0');
   }
  }
  if(!ranked.unverified&&['ORA-00907','ORA-00933','ORA-00936','PLS-00103'].includes(code))for(const x of syntax.slice(0,5))candidate(card,x,tr('Check punctuation','Проверить разделитель'));
  const templates=errorChecks(error);
  if(templates.length){
   add(card,'p',tr('Read-only checks · supply bind values and verify object permissions.','Проверочные SELECT · задайте значения bind-переменных и проверьте доступ к объектам.'));
   for(const query of templates)add(card,'pre',query);
  }
  if(repairs[code]){
   const [,before,after,note]=repairs[code];
   const box=add(card,'details','');
   add(box,'summary',tr('Example correction · check assumptions','Пример исправления · проверьте условия'));
   add(box,'b',tr('Before','До'));add(box,'pre',before);
   add(box,'b',tr('Possible correction','Вариант'));add(box,'pre',after);
   add(box,'p',note);
   const guide=add(box,'a',tr('Read guide (EN)','Справка (EN)'));
   guide.href=code.toLowerCase()+'.html';guide.target='_blank';guide.rel='noopener';
  }else if(entry?.[2]){add(card,'small',tr('Example · adapt before use','Пример · адаптируйте перед применением'));add(card,'pre',entry[2])}
 }
};

// Fixed examples only. Never read or replace the editor contents.
const challenges=[
 {id:'OL005',ask:['Find books with no author ID. Which condition works?','Нужны книги без ID автора. Какое условие сработает?'],
  options:['author_id <> NULL','author_id IS NULL'],answer:1,
  why:['Both = NULL and <> NULL yield UNKNOWN. WHERE keeps only TRUE. IS NULL matches missing IDs.','И = NULL, и <> NULL дают UNKNOWN. WHERE оставляет только TRUE. Для пустого ID используйте IS NULL.']},
 {id:'OL024',ask:['Keep known IDs except 2 and 5. What lets ID 7 through?','Нужны известные ID, кроме 2 и 5. Как пропустить ID 7?'],
  options:['NOT IN (2, 5)','NOT IN (2, 5, NULL)'],answer:0,
  why:['For ID 7, the last check is 7 <> NULL, which is UNKNOWN. Remove NULL from the list. Missing IDs still stay out.','Для ID 7 последняя проверка 7 <> NULL даёт UNKNOWN. Уберите NULL из списка. Строки без ID по-прежнему не попадут в результат.']},
 {id:'OL004',ask:['Keep every author, even without active books. Where should the filter go?','Нужны все авторы, даже без активных книг. Куда поместить фильтр?'],
  options:['WHERE b.active = 1','ON … AND b.active = 1'],answer:1,
  why:['WHERE drops rows with no matching book because b.active is NULL. Filtering in ON keeps those authors and joins only active books.','Если книги нет, b.active равен NULL и WHERE исключает автора. Фильтр в ON сохраняет всех авторов и присоединяет только активные книги.']}
];
let quizIndex=0,choice=null;
function renderQuiz(){
 const q=challenges[quizIndex],done=choice===q.answer;
 el('quizTitle').textContent=tr('Find the bug · 3 SQL puzzles','Найди ошибку · 3 задачи по SQL');
 el('question').textContent=(quizIndex+1)+' / '+challenges.length+' · '+tr(...q.ask);
 el('problem').textContent=rules[q.id][2];
 q.options.forEach((value,i)=>{
  const button=el('option'+i);
  button.textContent=value;
  button.setAttribute('aria-pressed',String(choice===i));
 });
 el('feedback').textContent=choice===null?'':(done?tr('Correct! ','Верно! '):tr('Try again. ','Попробуйте ещё. '))+tr(...q.why);
 el('solution').hidden=el('nextQuiz').hidden=!done;
 el('solution').textContent=done?controls[q.id]:'';
 el('nextQuiz').textContent=quizIndex===challenges.length-1?tr('Play again','Пройти ещё раз'):tr('Next question','Следующая задача');
}
for(const i of [0,1])el('option'+i).onclick=()=>{choice=i;renderQuiz()};
el('nextQuiz').onclick=()=>{
 quizIndex=(quizIndex+1)%challenges.length;choice=null;renderQuiz();el('question').focus();
};
function language(){
 renderQuiz();
 tabs();drawPlan();
 document.documentElement.lang=ru?'ru':'en';document.title=tr('OraLens · Local SQL review','OraLens · Локальная проверка SQL');
 el('needle').placeholder=tr('Find in SQL','Найти в SQL');
 const copy={
 errorTitle:['Explain Oracle errors · ORA / PLS','Разбор ошибок Oracle · ORA / PLS'],diagnose:['Explain errors','Разобрать ошибки'],
 errorHelp:['Load matching SQL and paste one error stack or open a text log. Named frames only link to an explicitly matching source. Original messages and possible causes stay local. Suggestions are never executed.','Откройте соответствующий SQL и вставьте один стек или загрузите журнал. Именованные кадры связываются только с совпадающим объектом. Исходные сообщения и возможные причины остаются локально. Запросы не выполняются.'],
 newTab:['+ New SQL','+ Новая вкладка'],cloneTab:['Duplicate','Дублировать'],removeTab:['Close tab','Закрыть вкладку'],compare:['Compare with current','Сравнить с текущей'],
 tabHint:['Tabs last until reload. Choose a baseline to compare with the current tab.','Вкладки хранятся до перезагрузки. Выберите исходную версию для сравнения с текущей.'],
 planTitle:['Oracle execution plan · DBMS_XPLAN','План выполнения Oracle · DBMS_XPLAN'],
 planHint:['Paste one pipe-delimited plan or open UTF-8 text. Preserve indentation. Cost is an estimate, not elapsed time. Excel excludes object names and predicates.','Вставьте один план с разделителями | или откройте UTF-8. Сохраните отступы. Cost — оценка оптимизатора, не время. Excel исключает имена объектов и предикаты.'],
 planRun:['Read plan','Разобрать план'],planBook:['Plan → Excel','План → Excel'],
 fold:['Fold blocks','Блоки'],theme:['Dark theme','Тёмная тема'],wide:['Full screen','На весь экран'],
 all:['All levels','Все уровни'],warn:['Warning','Предупреждения'],rev:['Review','Проверить'],back:['← Previous','← Назад'],forward:['Next →','Далее →'],excel:['Excel · all files','Excel · весь пакет'],
 hint:['TXT extraction is partial. Check the original. Excel uses file numbers and includes all levels.','Из TXT извлекаются отдельные фрагменты. Сверьте с оригиналом. В Excel включены все уровни и номера файлов.'],
 pick:['Review files','Проверить файлы'],dropBatch:['Remove list','Убрать список'],
 limits:['.sql / .pls / .txt / .pkb / .pks / .plsql · UTF-8 or Windows-1251 · 500,000 characters per file · JSON covers the editor only','.sql / .pls / .txt / .pkb / .pks / .plsql · UTF-8 или Windows-1251 · 500 000 символов на файл · JSON только для редактора'],
 export:['Export JSON without SQL','Скачать JSON без SQL'],library:['Read the rule guides →','Справочник на английском →'],
 upsell:['Need schema checks? Desktop can flag missing columns and nullable NOT IN sources. Import metadata locally or try the sample schema.','Нужна проверка схемы? Desktop находит неизвестные столбцы и проверяет допустимость NULL в источниках NOT IN. Загрузите метаданные локально или попробуйте учебную схему.'],
 lang:['Русский','English'],badge:['LOCAL REVIEW · 25 CHECKS','ЛОКАЛЬНО · 25 ПРОВЕРОК'],heading:['Check your Oracle SQL','Проверка Oracle SQL'],
 privacy:['Runs in this tab without executing, uploading or saving SQL. Use synthetic examples for sensitive work.','Проверка в этой вкладке без выполнения, отправки или сохранения SQL. Для закрытых задач используйте учебные примеры.'],
 load:['Load example','Загрузить пример'],run:['Analyze SQL','Проверить SQL'],format:['Format','Форматировать'],undo:['Undo format','Отменить форматирование'],clear:['Clear','Очистить'],
 notes:['Review notes','Замечания'],shortcut:['Ctrl / ⌘ + Enter · Separate statements with semicolons.','Ctrl / ⌘ + Enter · Разделяйте запросы точкой с запятой.'],
 summary:['Rule explorer · 25 examples','Справочник · 25 примеров'],
 scope:['Simplified checks without schema or syntax validation. Nested queries and PL/SQL need manual review. Comparison examples illustrate another pattern and may change the result.','Упрощённые правила без схемы и проверки синтаксиса. Вложенные запросы и PL/SQL требуют ручной проверки. Примеры для сравнения могут менять результат.'],
 desktop:['Get all 35 checks in OraLens Desktop','Все 35 проверок в OraLens Desktop']};
 for(const [id,pair] of Object.entries(copy))el(id).textContent=tr(...pair);
 const selected=sample.value;
 sample.replaceChildren(new Option(tr('Choose example…','Выберите пример…'),''));
 for(const id of ids)sample.add(new Option(id+' · '+info(id)[0],id));
 sample.value=selected;sample.setAttribute('aria-label',tr('Example','Пример'));
 sql.placeholder=tr('Paste SQL here','Вставьте SQL');el('search').placeholder=tr('Search by code or keyword','Поиск по коду или слову');el('search').setAttribute('aria-label',el('search').placeholder);
 renderBatch();guide();if(ran)analyze();else reset();
}
el('lang').onclick=()=>{ru=!ru;language()};
el('search').oninput=guide;
el('run').onclick=analyze;
sql.onscroll=sync;
sql.oninput=()=>{previous=null;reset()};
sql.onkeydown=e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();analyze()}};
el('clear').onclick=()=>{sql.value='';sample.value='';previous=null;reset();sql.focus()};
sample.onchange=updateExampleButton;
el('load').onclick=()=>{
 const id=sample.value||(!sql.value?'OL005':'');
 loadExample(id,exampleSide(id)==='before',true);
};
el('format').onclick=()=>{
 try{
  const formatted=formatSQL(sql.value);
  if(formatted===sql.value){el('status').textContent=tr('No layout changes.','Изменений нет.');return}
  previous=sql.value;sql.value=formatted;analyze();
  el('status').textContent=tr('Line breaks added. Check the result before use.','Добавлены переносы строк. Проверьте результат.');
 }catch(e){el('status').textContent=errorText(e)}
};
el('undo').onclick=()=>{if(previous!==null){sql.value=previous;previous=null;analyze()}};
ru=new URLSearchParams(location.search).get("lang")==="ru";
language();
if(location.hash==="#quiz")el("quiz").open=true;
if(location.hash==="#errors")el("errors").open=true;
if(ids.includes(location.hash.slice(1)))loadExample(location.hash.slice(1));
