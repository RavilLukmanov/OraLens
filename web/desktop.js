const launchKey=location.hash.slice(1)
if(location.hash) history.replaceState(null,'','/')
let sessionKey=launchKey
try {
 if(launchKey) sessionStorage.setItem('oralens-session',launchKey)
 else sessionKey=sessionStorage.getItem('oralens-session')||''
} catch {}
function localPost(body){
 return fetch('/',{method:'POST',headers:{'Content-Type':'application/json','X-OraLens':sessionKey},body})
}
const $=id=>document.getElementById(id), q=$('sql'), paint=$('paint'), nums=$('nums'), items=$('items')
const names={OL001:'Mixed AND / OR',OL002:'Nullable NOT IN',OL003:'Midnight cutoff',OL004:'Filtered outer join',OL005:'Comparison with NULL',OL006:'Column missing from catalog',OL007:'Ambiguous column',OL008:'Unknown table alias',
 OL009:'Function on filtered column',OL010:'Possible implicit conversion',OL011:'Leading LIKE wildcard',
 OL012:'Cartesian product',OL013:'DISTINCT on single aggregate',
 OL014:'Unreferenced local variable',OL015:'Silent WHEN OTHERS handler',OL016:'COMMIT inside loop',
 OL017:'SQL inside loop',OL018:'Literal zero divisor',OL019:'Unreferenced input parameter',
 OL020:'Potential multi-row SELECT INTO',OL021:'Concatenated dynamic SQL',
 OL022:'Conflicting conditions',OL023:'Redundant condition',OL024:'NULL in NOT IN list',OL025:'Disconnected FROM sources',OL026:'Unrestricted data change',OL027:'Possible zero aggregate divisor',OL028:'Nullable aggregate in NOT IN',OL029:'Duplicate removal across tagged branches',OL030:'Correlated scalar aggregate',OL031:'DISTINCT over complete grouping keys',OL032:'Fixed status in WHEN OTHERS',OL033:'Explicit cursor without a visible CLOSE',OL034:'Review SELECT INTO exceptions',OL035:'Repeated SELECT expression'}
let version=0,catalog=null,active,docs=[],size=14,serial=0
function el(tag,text,cls=''){const node=document.createElement(tag);node.textContent=text;node.className=cls;return node}
function tabs(){
 $('tabs').replaceChildren()
 for(const d of docs){
  const btn=el('button',(d.dirty?'●  ':'')+d.name,'tab'+(d===active?' active':''))
  btn.title=d.name;btn.onclick=()=>selectDoc(d);$('tabs').append(btn)
  if(d===active)btn.scrollIntoView({block:'nearest',inline:'nearest'})
 }
}
function selectDoc(d){
 if(active===d)return
 if(active)Object.assign(active,{text:q.value,top:q.scrollTop,left:q.scrollLeft,cursor:q.selectionStart})
 active=d;q.value=d.text;q.setSelectionRange(d.cursor||0,d.cursor||0)
 tabs();render();q.scrollTop=d.top||0;q.scrollLeft=d.left||0;sync()
 if(d.report)show(d.report)
}
function addDoc(name,text,format={}){
 const d={name,text,original:text,format,marks:new Set()};docs.push(d);selectDoc(d)
}
$('add').onclick=()=>{addDoc('Query-'+(++serial)+'.sql','');q.focus()}
$('close').onclick=()=>{
 if(active.dirty&&!confirm('Discard edits to '+active.name+'?'))return
 const i=docs.indexOf(active);docs.splice(i,1)
 if(docs.length)selectDoc(docs[Math.min(i,docs.length-1)])
 else $('add').click()
}
window.onbeforeunload=e=>{if(docs.some(d=>d.dirty)){e.preventDefault();e.returnValue=''}}
function download(name,text,type='application/octet-stream'){
 const a=el('a','');a.href=URL.createObjectURL(new Blob([text],{type}))
 a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
$('save').onclick=()=>{
 const {bom,eol,raw}=active.format
 const copy=raw!==undefined&&q.value===active.original?raw:q.value.replace(/\n/g,eol||'\n')
 download(active.name,(bom?'\uFEFF':'')+copy)
}
$('export').onclick=()=>{if(active.report){
 const {columns,overview,rules,findings,complexity}=active.report
 const report={columns,overview,rules,findings,complexity}
 download('oralens-report.json',JSON.stringify(report,null,2))
}}
// Only static labels, rule IDs and numeric positions enter the offline document.
function offlineReport(data){
 const rows=data.findings.map(f=>[f.code,f.line,f.column,f.severity==='warning'?1:0])
 const labels=Object.fromEntries(data.rules.map(code=>[code,names[code]]))
 const payload=JSON.stringify({rows,labels}).replace(/</g,'\\u003c')
 const total=rows.length,warnings=rows.reduce((n,r)=>n+r[3],0)
 const nonce=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('')
 return `<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'nonce-${nonce}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>OraLens · SQL review</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6fb;color:#142743;font:15px/1.5 system-ui}
header{background:#102039;color:white;padding:20px 5%;font-weight:700;font-size:21px}
header span{color:#7ee1cf}main{max-width:970px;margin:auto;padding:28px 5%}
h1{font-size:26px;margin:0}p,small{color:#50627a}small{font-size:13px}
.metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:20px 0}
.metrics div,article{background:white;border:1px solid #dbe3ee;border-radius:10px;padding:14px}
.metrics b{display:block;font-size:24px}nav,footer{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:15px 0}
select,button{font:inherit;background:white;color:#174eae;border:1px solid #b8c6dc;border-radius:6px;padding:7px;max-width:100%}
button:disabled{opacity:.5}button{cursor:pointer}label{max-width:100%;display:grid;gap:4px;font-size:13px}
article{margin:9px 0;border-left:4px solid #235cc3}article.warn{border-left-color:#a95200}
article b{color:#1950ad}article.warn b{color:#964400}article strong{display:block;margin-top:4px}
footer{justify-content:space-between}@media(max-width:600px){.metrics{grid-template-columns:1fr 1fr}}
</style></head><body><header>Ora<span>Lens</span> · Offline report</header><main>
<h1>SQL review</h1><small>Generated ${new Date().toISOString().slice(0,16).replace('T',' ')} UTC</small>
<div class="metrics"><div><b>${total}</b>Findings</div><div><b>${warnings}</b>Warnings</div><div><b>${total-warnings}</b>For review</div><div><b>${data.rules.length}</b>Rules run</div></div>
<p>Static analysis only. SQL text, file names and object names are omitted. Positions refer to the original editor tab.</p>
<nav><label>Severity<select id="level"><option value="">All levels</option><option value="1">Warnings</option><option value="0">Review</option></select></label>
<label>Rule<select id="rule"><option value="">All rules</option></select></label></nav>
<noscript>Enable JavaScript to filter and read individual findings.</noscript>
<div id="range" aria-live="polite"></div><div id="rows"></div>
<footer><button id="back">Previous</button><button id="next">Next</button></footer>
</main><script nonce="${nonce}">(${reportViewer.toString()})(${payload})<\/script></body></html>`
}
function reportViewer({rows,labels}){
 const get=id=>document.getElementById(id),level=get('level'),rule=get('rule'),list=get('rows')
 const counts=new Map()
 for(const [code] of rows)counts.set(code,(counts.get(code)||0)+1)
 for(const code of [...counts.keys()].sort())rule.add(new Option(code+' · '+labels[code]+' ('+counts.get(code)+')',code))
 let start=0
 function render(){
  const found=rows.filter(([c,l,p,w])=>(!rule.value||rule.value===c)&&(!level.value||level.value===String(w)))
  get('range').textContent=found.length?(start+1)+'–'+Math.min(start+100,found.length)+' of '+found.length:'No matching findings.'
  get('back').disabled=!start;get('next').disabled=start+100>=found.length
  list.replaceChildren()
  for(const [code,line,column,warning] of found.slice(start,start+100)){
   const card=document.createElement('article'),tag=document.createElement('b'),title=document.createElement('strong')
   if(warning)card.className='warn'
   tag.textContent=code+' · '+(warning?'Warning':'Review')
   title.textContent=labels[code]
   card.append(tag,' · Line '+line+', column '+column,title);list.append(card)
  }
 }
 level.onchange=rule.onchange=()=>{start=0;render()}
 for(const [id,delta] of [['back',-100],['next',100]])get(id).onclick=()=>{
  start+=delta;render();get('range').scrollIntoView()
 }
 render()
}
$('exportHtml').onclick=()=>{
 if(active.report)download('oralens-report.html',offlineReport(active.report),'text/html;charset=utf-8')
}

function position(){
 const before=q.value.slice(0,q.selectionStart).split('\n')
 $('pos').textContent='Ln '+before.length+'   Col '+(Array.from(before[before.length-1]).length+1)
}
function sync(){paint.scrollTop=nums.scrollTop=q.scrollTop;paint.scrollLeft=q.scrollLeft}
q.onscroll=sync;q.onkeyup=q.onclick=q.onselect=position
function reset(){
 if($('matchPlan').checked){clearPlanReport();$('planInput').open=true;$('matchPlan').checked=false}
 $('levels').hidden=true;$('ruleRow').hidden=true;$('ruleFilter').replaceChildren()
 $('findingPages').hidden=true
 clearDependencies()
 version++;items.textContent='Analyze SQL to refresh findings.';$('count').textContent='';$('summary').replaceChildren();$('exportHtml').disabled=$('export').disabled=true
 $('status').textContent=catalog?'Schema loaded · 35 rules available':'30 rules available · Import Data enables OL002, OL006–OL008 and OL010'
}
function layout(){
 paint.style.width=q.clientWidth+'px';paint.style.height=nums.style.height=q.clientHeight+'px'
 const rows=q.value.split('\n')
 if(document.body.classList.contains('wrap')){
  const probe=el('pre','','');probe.id='measure'
  Object.assign(probe.style,{position:'absolute',visibility:'hidden',whiteSpace:'pre-wrap',overflowWrap:'anywhere',width:q.clientWidth+'px',height:'auto',bottom:'auto',paddingBlock:'0'})
  q.parentElement.append(probe)
  const lh=parseFloat(getComputedStyle(q).lineHeight)
  const blocks=rows.map(row=>el('div',row||' '))
  for(const block of blocks)probe.append(block)
  nums.textContent=blocks.map((block,i)=>{
   const lines=Math.max(1,Math.round(block.getBoundingClientRect().height/lh))
   return lineLabel(i)+'\n'.repeat(lines)
  }).join('')+' '
  probe.remove()
 }else nums.textContent=rows.map((_,i)=>lineLabel(i)).join('\n')+'\n '
 sync();position()
}
function render(){
 $('undoLocal').disabled=!active.renameUndo||active.renameUndo.after!==q.value
 $('backBtn').disabled=!active.locations?.length
 markSelection()
 clearSearch()
 reset()
 const s=q.value
 const re=/--[^\n]*|\/\*[\s\S]*?\*\/|'(?:''|[^'])*'|"[^"]*"|\b(?:create|replace|function|procedure|package|body|trigger|return|declare|begin|exception|others|raise|loop|while|for|exit|if|elsif|cursor|open|close|fetch|bulk|collect|execute|immediate|commit|rollback|default|constant|out|type|record|merge|using|over|partition|distinct|view|table|varchar2|varchar|number|timestamp|clob|blob|boolean|integer|sys_refcursor|select|from|left|right|outer|inner|join|on|where|with|as|and|or|not|in|is|null|like|between|date|order|by|group|having|case|when|then|else|end|distinct|union|all|exists|update|set|insert|into|delete|values)\b/gi
 let pos=0;paint.replaceChildren()
 for(const m of s.matchAll(re)){
  paint.append(s.slice(pos,m.index))
  const el=document.createElement('span')
  el.className=/^[-/]/.test(m[0])?'comment':/^['"]/.test(m[0])?'lit':/^(varchar2?|number|timestamp|clob|blob|boolean|integer|date|sys_refcursor)$/i.test(m[0])?'type':'kw'
  el.textContent=m[0];paint.append(el);pos=m.index+m[0].length
 }
 paint.append(s.slice(pos)+'\n ');layout()
}
q.oninput=()=>{active.renameUndo=null;active.locations=[];adjustMarks();active.report=null;if(!active.dirty){active.dirty=true;tabs()}render()}
$('theme').onclick=()=>{$('theme').textContent=document.body.classList.toggle('dark')?'Light mode':'Dark mode'}
$('wrap').onclick=()=>{$('wrap').setAttribute('aria-pressed',document.body.classList.toggle('wrap'));layout()}
function zoom(delta){size=Math.max(11,Math.min(24,size+delta));document.body.style.setProperty('--font',size+'px');layout()}
$('larger').onclick=()=>zoom(1);$('smaller').onclick=()=>zoom(-1)
const bar=$('divider')
bar.onpointerdown=e=>bar.setPointerCapture(e.pointerId)
function resize(x){document.body.style.setProperty('--side',Math.max(300,Math.min(innerWidth*.58,innerWidth-x))+'px')}
bar.onpointermove=e=>{if(bar.hasPointerCapture(e.pointerId))resize(e.clientX)}
bar.onkeydown=e=>{if(['ArrowLeft','ArrowRight'].includes(e.key))resize(bar.offsetLeft+(e.key==='ArrowLeft'?-24:24))}
new ResizeObserver(layout).observe(q)
$('openSql').onclick=()=>$('file').click()

$('file').onchange=async e=>{
 const files=Array.from(e.target.files);e.target.value=''
 const errors=[]
 for(const f of files){
  try{
   const bytes=new Uint8Array(await f.arrayBuffer())
   const raw=new TextDecoder('utf-8',{fatal:true}).decode(bytes)
   if(raw.includes('\0'))throw Error('Binary input')
   const bom=bytes[0]===239&&bytes[1]===187&&bytes[2]===191
   const eol=(raw.match(/\r\n|\r|\n/)||['\n'])[0]
   addDoc(f.name,raw.replace(/\r\n?/g,'\n'),{bom,eol,raw})
  }catch{errors.push(f.name)}
 }
 if(errors.length){
  $('fileReason').textContent='Check that these files are readable UTF-8 text without NUL characters: '+errors.join(', ')
  $('fileProblem').showModal()
 }
}
const modal=$('imports')
let page=0, pending=0
function feedback(message,error=false){
 $('feedback').textContent=message
 $('feedback').className=error?'error':''
}
function pane(id){
 for(const name of ['loadPane','sqlPane','browsePane'])$(name).hidden=name!==id
 for(const [key,value] of Object.entries({pick:'loadPane',generate:'sqlPane',explore:'browsePane'}))
  $(key).setAttribute('aria-pressed',String(value===id))
 feedback('')
}
function changeCatalog(value){
 catalog=value
 $('firstHint').hidden=!!value
 $('schema').textContent=value?value.name+' · '+value.rows.length+' columns':'No schema loaded'
 $('explore').disabled=$('remove').disabled=!value
 docs.forEach(d=>d.report=null);reset()
 $('filter').value='';page=0
 $('results').replaceChildren();$('info').textContent=''
 if(value)browse()
 else pane('loadPane')
}
function browse(){
 if(!catalog)return
 pane('browsePane')
 const tables=new Set(catalog.rows.map(r=>JSON.stringify(r.slice(0,2))))
 $('info').textContent=catalog.name+' · '+tables.size+' tables/views · '+catalog.rows.length+' columns'
 $('tryDemo').hidden=!catalog.example
 listRows()
}
function listRows(){
 if(!catalog)return
 const term=$('filter').value.trim().toUpperCase()
 const rows=term?catalog.rows.filter(r=>r.slice(0,3).join('.').toUpperCase().includes(term)):catalog.rows
 const offset=page*50
 $('results').replaceChildren()
 for(const row of rows.slice(offset,offset+50)){
  const tr=el('tr','')
  for(const field of row)tr.append(el('td',field))
  $('results').append(tr)
 }
 $('range').textContent=rows.length?(offset+1)+'–'+Math.min(offset+50,rows.length)+' of '+rows.length:'No matches'
 $('prev').disabled=!page;$('next').disabled=offset+50>=rows.length
 $('results').closest('.tableBox').scrollTop=0
}
async function inspect(file){
 const id=++pending
 feedback('Checking column definitions…')
 try{
  const payload=file?{file:file.name}:{sample:true}
  if(file){
   if(file.size>8900000)throw Error('Choose a file smaller than 8.9 MB.')
   payload.body=await new Promise((ok,fail)=>{
    const reader=new FileReader()
    reader.onload=()=>ok(reader.result.split(',')[1])
    reader.onerror=()=>fail(Error('Cannot read this file.'))
    reader.readAsDataURL(file)
   })
  }
  const res=await localPost(JSON.stringify({...payload,action:'inspect'}))
  const data=await res.json()
  if(id!==pending)return
  if(data.error)throw Error(data.error)
  changeCatalog({...data,payload,name:file?file.name:'DEMO'})
  feedback('Schema loaded for all tabs. Run Analyze SQL to refresh the review.')
 }catch(err){if(id===pending)feedback(err.message,true)}
}
$('importMeta').onclick=()=>{
 $('explore').disabled=$('remove').disabled=!catalog
 if(catalog)browse();else pane('loadPane')
 modal.showModal()
}
$('dismiss').onclick=()=>modal.close()
modal.onclose=()=>{pending++;hideTip()}
$('pick').onclick=()=>{pane('loadPane');$('meta').click()}
$('choose').onclick=()=>$('meta').click()
$('meta').onchange=e=>{if(e.target.files[0])inspect(e.target.files[0]);e.target.value=''}
$('sample').onclick=()=>inspect(null)
$('explore').onclick=browse
$('remove').onclick=()=>{pending++;changeCatalog(null);feedback('Schema removed. Your SQL tabs are unchanged.')}
$('tryDemo').onclick=()=>{addDoc('not_in.sql',catalog.example);modal.close();run()}
$('filter').oninput=()=>{page=0;listRows()}
$('prev').onclick=()=>{page--;listRows()}
$('next').onclick=()=>{page++;listRows()}
function exportSQL(name){
 const owner=name.trim()
 if(!/^[a-zA-Z][a-zA-Z0-9_$#]{0,127}$/.test(owner))return ''
 return [
 'SELECT owner, table_name, column_name,',
 '       data_type, nullable',
 '  FROM all_tab_columns',
 " WHERE owner = '"+owner.toUpperCase()+"'",
 ' ORDER BY table_name, column_id;'
 ].join('\n')
}
function generate(){
 const sql=exportSQL($('owner').value)
 $('exportQuery').value=sql
 $('copySQL').disabled=$('saveSQL').disabled=!sql
 feedback(sql?'':'Enter an unquoted schema name starting with a letter. Use letters, digits, _, $ or #.',!sql)
}
$('generate').onclick=()=>{pane('sqlPane');generate();$('owner').select()}
$('owner').oninput=generate
$('copySQL').onclick=async()=>{
 try{await navigator.clipboard.writeText($('exportQuery').value);feedback('SQL copied.')}
 catch{$('exportQuery').focus();$('exportQuery').select();feedback('SQL selected. Press Command+C or Ctrl+C.')}
}
$('saveSQL').onclick=()=>download('oracle_columns.sql',$('exportQuery').value)
const diff=$('diff')
let requestId=0,versions=[],comparison=null
function linesOf(text){return text?text.replace(/\r\n?/g,'\n').split('\n'):[]}
function lineCell(source,index,style){
 if(index===null)return el('div','','cell gap')
 const cell=el(source.original?'div':'button','','cell '+style)
 const sign=style==='minus'?'−':style==='plus'?'+':' '
 cell.append(el('small',(index+1)+' '+sign),el('span',source.lines[index]||' '))
 if(!source.original)cell.onclick=()=>{
  diff.close();selectDoc(source.doc);jump(index+1,1)
 }
 return cell
}
function drawBlock(){
 const patch=$('patch'),idx=$('block').selectedIndex
 patch.replaceChildren()
 const enabled=comparison&&idx>=0
 $('backDiff').disabled=!enabled||idx===0
 $('nextDiff').disabled=!enabled||idx===comparison.changes.length-1
 $('block').disabled=!enabled
 if(!enabled)return
 const {a,b,changes}=comparison
 const [i,j,k,m]=changes[idx]
 const prior=changes[idx-1],next=changes[idx+1]
 const above=Math.min(3,i-(prior?prior[1]:0))
 const below=Math.min(3,(next?next[0]:a.lines.length)-j)
 const fragment=document.createDocumentFragment()
 function row(x,y,changed){
  const pair=el('div','','diffRow')
  pair.append(lineCell(a,x,changed?'minus':''),lineCell(b,y,changed?'plus':''))
  fragment.append(pair)
 }
 for(let n=above;n>0;n--)row(i-n,k-n,false)
 for(let n=0;n<Math.max(j-i,m-k);n++)row(i+n<j?i+n:null,k+n<m?k+n:null,true)
 for(let n=0;n<below;n++)row(j+n,m+n,false)
 patch.append(fragment);patch.scrollTop=0
}
async function compareNow(){
 const id=++requestId,a=versions[$('before').value],b=versions[$('after').value]
 comparison=null;$('block').replaceChildren();drawBlock()
 $('totals').textContent='Comparing…'
 try{
  const payload=JSON.stringify({action:'compare',before:a.text,after:b.text})
  if(new Blob([payload]).size>12000000)throw Error('Choose smaller files. Combined request limit is 12 MB.')
  const response=await localPost(payload)
  const data=await response.json()
  if(id!==requestId)return
  if(data.error)throw Error(data.error)
  a.lines=linesOf(a.text);b.lines=linesOf(b.text)
  comparison={...data,a,b}
  $('totals').textContent=data.changes.length?
   data.added+' added  ·  '+data.removed+' removed  ·  '+data.modified+' modified':'No line differences.'
  data.changes.forEach((_,n)=>$('block').add(new Option('Change '+(n+1)+' of '+data.changes.length,n)))
  drawBlock()
 }catch(err){if(id===requestId)$('totals').textContent=err.message}
}
$('compare').onclick=()=>{
 versions=docs.map((doc,i)=>({doc,text:doc===active?q.value:doc.text,label:(i+1)+' · '+doc.name}))
 versions.push({original:true,text:active.original,label:'As opened · '+active.name})
 for(const field of ['before','after']){
  $(field).replaceChildren()
  versions.forEach((v,i)=>$(field).add(new Option(v.label,i)))
  $(field).onchange=compareNow
 }
 const idx=docs.indexOf(active)
 $('after').value=idx
 $('before').value=active.dirty||docs.length===1?docs.length:(idx>0?idx-1:1)
 diff.showModal();compareNow()
}
$('block').onchange=drawBlock
$('nextDiff').onclick=()=>{$('block').selectedIndex++;drawBlock()}
$('backDiff').onclick=()=>{$('block').selectedIndex--;drawBlock()}
$('swapDiff').onclick=()=>{
 const tmp=$('before').value;$('before').value=$('after').value;$('after').value=tmp;compareNow()
}
$('exitDiff').onclick=()=>diff.close()
diff.onclose=()=>{requestId++;comparison=null;versions=[];$('patch').replaceChildren()}
let formatId=0,formatSession=null,replacement=null
const formatButtons=['fmtApply','fmtCopy','fmtNew']
function invalidatePreview(){
 replacement=null
 for(const key of formatButtons)$(key).disabled=true
 $('fmtPreview').textContent=''
}
async function previewFormat(){
 const id=++formatId,session=formatSession
 invalidatePreview()
 $('fmtStatus').className=''
 $('fmtStatus').textContent='Preparing preview…'
 try{
  const scope=$('fmtMode').value
  const start=scope==='current'?session.cursor:session.start
  const data={action:'format',sql:session.text,scope,start,end:scope==='current'?start:session.end,
    case:$('fmtCase').value,comma:$('fmtComma').value,indent:Number($('fmtIndent').value),align:$('fmtAlign').checked}
  const response=await localPost(JSON.stringify(data))
  const result=await response.json()
  if(id!==formatId)return
  if(result.error)throw Error(result.error)
  if(!Number.isInteger(result.count))throw Error('Restart OraLens to update the formatter.')
  // Python offsets count code points. Textarea offsets count UTF-16 code units.
  const chars=Array.from(session.text)
  const lo=chars.slice(0,result.start).join('').length
  const hi=chars.slice(0,result.end).join('').length
  replacement={lo,hi,text:result.formatted}
  $('fmtPreview').textContent=result.formatted
  const same=result.formatted===session.text.slice(lo,hi)
  $('fmtStatus').textContent=result.count+' statement'+(result.count===1?'':'s')+' · '+(same?'Already formatted.':'Preview ready. Apply edits only the chosen scope.')
  $('fmtCopy').disabled=$('fmtNew').disabled=false
  $('fmtApply').disabled=same
 }catch(err){
  if(id!==formatId)return
  $('fmtStatus').className='error'
  $('fmtStatus').textContent=err.message
 }
}
$('format').onclick=()=>{
 const pos=i=>Array.from(q.value.slice(0,i)).length
 const start=pos(q.selectionStart),end=pos(q.selectionEnd)
 formatSession={text:q.value,doc:active,start,end,cursor:q.selectionDirection==='backward'?start:end}
 $('fmtSelection').disabled=start===end
 $('fmtMode').value=start===end?'file':'selection'
 $('fmtScope').textContent=active.name+' · '+(start===end?'Select text in the editor to enable Format Selection.':'Selection available.')
 $('formatter').showModal()
 previewFormat()
}
for(const option of ['fmtMode','fmtCase','fmtIndent','fmtComma','fmtAlign'])$(option).onchange=previewFormat
$('fmtClose').onclick=()=>$('formatter').close()
$('formatter').onclose=()=>{formatId++;formatSession=null;invalidatePreview()}
$('fmtReset').onclick=()=>{
 $('fmtCase').value='lower';$('fmtComma').value='trailing';$('fmtIndent').value='2';$('fmtAlign').checked=true
 previewFormat()
}
$('fmtNew').onclick=()=>{
 if(!replacement)return
 const text=replacement.text
 $('formatter').close()
 addDoc(active.name.replace(/\.sql$/i,'')+'.formatted.sql',text)
 active.dirty=true;tabs();q.focus()
}
$('fmtApply').onclick=()=>{
 if(!replacement)return
 if(active!==formatSession.doc||q.value!==formatSession.text){
  invalidatePreview();$('fmtStatus').textContent='The editor changed. Reopen Format SQL.';return
 }
 const {lo,hi,text}=replacement
 $('formatter').close()
 q.setRangeText(text,lo,hi,'end')
 q.focus();q.oninput()
}
$('fmtCopy').onclick=async()=>{
 if(!replacement)return
 const id=formatId
 try{
  await navigator.clipboard.writeText(replacement.text)
  if(id===formatId)$('fmtStatus').textContent='Preview copied.'
 }catch{
  if(id!==formatId)return
  const range=document.createRange(),selection=window.getSelection()
  range.selectNodeContents($('fmtPreview'));selection.removeAllRanges();selection.addRange(range)
  $('fmtStatus').textContent='Preview selected. Press Command+C or Ctrl+C.'
 }
}
const tips={
 planOpen:'Inspect one DBMS_XPLAN table or compare two locally.',
 planDemo:'Load two synthetic plans with execution statistics.',
 format:'Preview the whole SQL file, current query or selected queries before applying changes.',
 compare:'Compare two tabs or check the current buffer against the text you opened.',
 openSql:'Open SQL or PL/SQL source code in a new editor tab. No query is executed.',
 importMeta:'Import a database schema from CSV or Excel, not table records. Enables the nullable NOT IN check.',
 save:'Download a copy of the active editor without changing the original file.',
 run:'Review the current tab locally. Press Command or Ctrl + Enter.',
 exportHtml:'Download all findings as an offline HTML report. SQL and object names are omitted.',
 export:'Download findings as JSON. Names of database objects may appear in the report.',
 theme:'Switch between light and dark themes.',wrap:'Wrap long lines without editing SQL.',
 pick:'Choose a UTF-8 CSV or XLSX file with Oracle column definitions.',
 generate:'Create a read-only query for the schema owner you specify.',
 sample:'Use the built-in DEMO schema instead of your current schema.',
 explore:'Search imported tables and columns, including type and nullability.',
 remove:'Clear the schema for every tab. Original files are unchanged.'
}
const tip=el('div','','hint');tip.id='helpTip';tip.setAttribute('role','tooltip')
let target,timer
function hideTip(){clearTimeout(timer);tip.remove();if(target)target.removeAttribute('aria-describedby');target=null}
function showTip(btn,text){
 hideTip();target=btn
 timer=setTimeout(()=>{
  const box=btn.getBoundingClientRect()
  tip.textContent=text
  const host=$('plans').open?$('plans'):modal.open?modal:document.body
  host.append(tip);btn.setAttribute('aria-describedby',tip.id)
  tip.style.left=Math.max(6,Math.min(box.left,innerWidth-tip.offsetWidth-8))+'px'
  tip.style.top=(box.bottom+tip.offsetHeight+12<innerHeight?box.bottom+6:box.top-tip.offsetHeight-6)+'px'
 },350)
}
for(const btn of document.querySelectorAll('button')){
 const help=tips[btn.id]||btn.title
 if(!help)continue
 if(btn.title&&!tips[btn.id])btn.setAttribute('aria-label',btn.title)
 btn.removeAttribute('title')
 for(const event of ['mouseenter','focus'])btn.addEventListener(event,()=>showTip(btn,help))
 for(const event of ['mouseleave','blur','click'])btn.addEventListener(event,hideTip)
}
document.addEventListener('keydown',e=>{if(e.key==='Escape')hideTip()})
let planVersion=0
// The shared offline error parser never sends log contents via localPost.
function renderOracleDiagnosis(){
 const box=$('oracleDiagnosis'),log=$('oracleLog').value,source=q.value,doc=active;
 box.replaceChildren()
 if(log.length>2000000){box.textContent='Limit 2 million characters. Paste one error stack.';return}
 const errors=readErrors(log),first=errors.find(e=>e.role==='cause')
 if(!errors.length){box.textContent='Paste a message beginning with an ORA or PLS code.';return}
 box.append(el('b',first?'Likely first cause · '+first.code:'Only context messages. Include the underlying error.'))
 if(errors.length===100)box.append(el('p','First 100 error records shown.'))
 let ranked={findings:[],unverified:false}
 if(source.length<=500000)try{ranked=rankedEvidence(source,errors,tokenize(source),catalog?.rows)}catch{
  box.append(el('p','Source could not be tokenized completely. Inspect quotes and comments.'))
 }
 else box.append(el('p','Source evidence limit: 500,000 characters.'))
 if(ranked.unverified)box.append(el('p','Source diagnostics skipped: no named frame matches the open SQL.'))
 if(ranked.findings.length){
  const block=el('section','')
  block.append(el('b','Source evidence · verify relevance'))
  for(const hit of ranked.findings){
   const line=source.slice(0,hit.token.at).split('\n').length
   const label=hit.en+' '+hit.detail+' · '+(hit.level==='strong'?'Explicit structure':'Candidate')+' · '+(hit.relevant?(hit.nearby?'Code and line match':'Code match'):(hit.nearby?'Reported line':'Independent check'))+' · '+line
   const button=el('button',label)
   button.onclick=()=>{
    if(doc!==active||source!==q.value){renderOracleDiagnosis();return}
    $('oracleErrors').close()
    revealOffset(hit.token.at,hit.token.end)
   }
   const row=el('p','');row.append(button);block.append(row)
  }
  box.append(block)
 }

 for(const error of errors){
  const card=el('article',''),info=errorCatalog[error.code],extra=errorExtra(error)
  const role=({cause:'Possible cause',frame:'Stack frame',compile:'Compilation context',context:'Execution context',detail:'Additional detail'})[error.role]
  card.append(el('strong',error.code+(error.line?' · '+error.line+':'+error.col:'')),el('small',' · '+role+(error.object?' · '+error.object:'')))
  if(error.message)card.append(el('pre',error.message))
  card.append(el('p',info?.[1]||extra?.[1]||'Code not in the local reference. Inspect the complete Oracle message.'))
  if(info&&extra)card.append(el('p',extra[1]))
  const location=errorLocation(error,source),reason=errorReason(location.reason)
  if(reason)card.append(el('p',reason[1]))
  if(!location.reason){
   const label='Reported line · '+(location.line+1),button=el('button',label)
   const row=source.split('\n')[location.line]
   card.append(el('pre',row.slice(0,1000)),button)
   button.onclick=()=>{
    if(doc!==active||source!==q.value){renderOracleDiagnosis();return}
    const size=(source.slice(location.at).match(/^[\w$#]+|^<>|^!=/)||[' '])[0].length
    $('oracleErrors').close()
    revealOffset(location.at,Math.min(location.end,location.at+size))
   }
  }
  const templates=errorChecks(error)
  if(templates.length){
   card.append(el('p','Read-only checks · supply bind values and verify object permissions.'))
   for(const query of templates)card.append(el('pre',query))
  }
  box.append(card)
 }
}
$('errorsOpen').onclick=()=>{$('oracleDiagnosis').replaceChildren();$('oracleErrors').showModal()}
$('errorsClose').onclick=()=>$('oracleErrors').close()
$('oracleDiagnose').onclick=renderOracleDiagnosis
$('oracleLog').oninput=()=>$('oracleDiagnosis').replaceChildren()
$('oracleClear').onclick=()=>{$('oracleLog').value='';$('oracleDiagnosis').replaceChildren();$('oracleLog').focus()}
$('planOpen').onclick=()=>$('plans').showModal()
$('planClose').onclick=()=>$('plans').close()
function clearPlanReport(){
 $('planDemo').disabled=!!($('planA').value.trim()||$('planB').value.trim())
 planVersion++;$('planReport').replaceChildren();$('planMessage').textContent=''
}
$('planA').oninput=$('planB').oninput=clearPlanReport
$('matchPlan').onchange=clearPlanReport
for(const key of ['A','B']){
 const file=$('filePlan'+key),input=$('plan'+key)
 file.onchange=async()=>{
  const selected=file.files[0];file.value=''
  if(!selected)return
  const previous=input.value
  clearPlanReport()
  const id=planVersion
  try{
   if(selected.size>4000000)throw Error('Choose a smaller UTF-8 plan file.')
   const text=new TextDecoder('utf-8',{fatal:true}).decode(await selected.arrayBuffer())
   if(id!==planVersion||input.value!==previous)return
   if(!text.trim()||text.length>1000000||text.includes('\0'))throw Error('Use a nonempty plain-text plan up to one million characters.')
   input.value=text;clearPlanReport()
  }catch(e){if(id===planVersion)$('planMessage').textContent='Plan '+key+' · '+e.message}
 }
}
$('planClear').onclick=()=>{$('planA').value=$('planB').value='';$('matchPlan').checked=false;clearPlanReport();$('planA').focus()}
function planTable(labels,left){
 const box=el('div','','planGrid'),table=el('table',''),head=table.createTHead().insertRow()
 labels.forEach((s,i)=>head.append(el('th',s,left.includes(i)?'left':'')))
 box.append(table)
 return [box,table.createTBody()]
}
function planInsights(plan,host,focus){
 const d=plan.diagnostics,steps=new Map(plan.rows.map(r=>[r.id,r]))
 const fmt=n=>n==null?'—':Number(n.toPrecision(4)).toLocaleString('en-US',{maximumSignificantDigits:4})
 function group(title,open=false){
  const block=el('details','');block.open=open
  block.append(el('summary',title));host.append(block);return block
 }
 function stepLink(id){
  const r=steps.get(id),b=el('button','#'+id+' '+r.op+(r.name?' · '+r.name:''))
  b.onclick=()=>focus(id);return b
 }
 function grid(block,labels,records,cells){
  const [box,body]=planTable(['Step',...labels],[0])
  for(const item of records){
   const tr=body.insertRow();tr.insertCell().append(stepLink(item.id))
   for(const v of cells(item,steps.get(item.id)))tr.insertCell().textContent=v
  }
  block.append(box)
 }
 if(!d.actuals)host.append(el('p','No active A-Rows supplied. Row estimate comparisons need runtime statistics.','note'))
 if(d.gaps.length){
  const block=group('Row estimate gaps · '+d.gaps.length,true)
  grid(block,['Estimate','Expected total','Actual total','Actual / start','Actual / expected'],d.gaps,
   (x,r)=>[x.direction,fmt(r.expected),r.actual,fmt(r.per_start),r.ratio==null?'—':fmt(r.ratio)+'×'])
  block.append(el('p','Check predicates, data skew and statistics. The estimate is per start. A partial fetch can also explain fewer rows.','note'))
 }
 if(d.repeats.length){
  const block=group('Repeated starts · '+d.repeats.length)
  grid(block,['Starts','Per parent start','Rows / start','Buffers / start'],d.repeats,
   (x,r)=>[r.starts,fmt(x.per_parent),fmt(r.per_start),fmt(x.buffers_per_start)])
  block.append(el('p','Nested loops may start a child once per outer row. Compare starts with work per start before changing the join.','note'))
 }
 const labels={buffers:'Buffers',reads:'Reads',writes:'Writes',elapsed:'A-Time'}
 if(Object.keys(d.metrics).length){
  const block=group('Resource leaders · top 5 per metric')
  block.append(el('p','Excludes the root and inactive or zero-start steps. Branch totals can overlap. Do not sum parent and child values.','note'))
  for(const [key,ids] of Object.entries(d.metrics)){
   const line=el('div','');line.append(el('b',labels[key]))
   for(const id of ids){
    const button=stepLink(id);button.textContent='#'+id+' · '+steps.get(id)[key];button.title=steps.get(id).op
    line.append(button)
   }
   block.append(line)
  }
 }
 if(plan.links){
  const block=group('Advisor matches · '+plan.links.length,true)
  block.append(el('p','Candidate matches by object name only. Check the statement and predicates. A match does not establish a cause.','note'))
  if(!plan.links.length)block.append(el('p','No matching table access for the supported suggestions.','note'))
  for(const match of plan.links){
   const row=el('div',''),b=el('button',match.code+' · '+match.title+' · SQL L'+match.line)
   b.onclick=()=>{$('plans').close();jump(match.line,match.column)}
   row.append(b)
   for(const id of match.steps)row.append(stepLink(id))
   if(match.total>match.steps.length)row.append('First 20 of '+match.total)
   block.append(row)
  }
 }
}
function planTree(p,container){
 const extra=[['reads','Reads'],['writes','Writes'],['memory','Used-Mem'],['temp','Used-Tmp']].filter(([key])=>p.rows.some(r=>r[key]))
 const [box,body]=planTable(['Id','Operation','Object','Starts','E-Rows','A-Rows','A / expected','Buffers','A-Time','Cost',...extra.map(x=>x[1])],[1,2])
 const hidden=new Set(), parents=new Set(p.rows.map(r=>r.parent))
 function draw(){
  const blocked=new Set()
  body.replaceChildren()
  p.rows.forEach(r=>{
   if(blocked.has(r.parent)){blocked.add(r.id);return}
   if(hidden.has(r.id))blocked.add(r.id)
   const tr=body.insertRow()
   tr.dataset.operation=r.id
   if(r.inactive)tr.className='inactive'
   tr.insertCell().textContent=r.id
   const op=tr.insertCell();op.className='left'
   op.style.paddingLeft=(8+Math.min(30,r.depth)*17)+'px'
   const expandable=parents.has(r.id)
   const label=(r.inactive?'Inactive · ':'')+r.op
   const step=el(expandable?'button':'span',(expandable?(hidden.has(r.id)?'▸ ':'▾ '):'· ')+label,'stepToggle')
   if(r.category)step.classList.add(r.category==='Full scan'?'scan':'join')
   if(expandable){
    step.setAttribute('aria-expanded',String(!hidden.has(r.id)))
    step.onclick=()=>{if(hidden.has(r.id))hidden.delete(r.id);else hidden.add(r.id);draw();body.querySelector('[data-step="'+r.id+'"]').focus({preventScroll:true})}
    step.dataset.step=r.id
   }
   op.append(step)
   if(r.change){
    const tag=el('span',operationChange(r),'changeMark'+(r.change==='Removed'?' removed':''))
    op.append(tag)
   }
   const name=tr.insertCell();name.className='left';name.textContent=r.name||'—'
   for(const v of [r.starts,r.estimate,r.actual])tr.insertCell().textContent=v||'—'
   const ratio=tr.insertCell()
   ratio.textContent=r.ratio===null?'—':Number(r.ratio.toPrecision(3))+'×'
   if(r.expected!==null)ratio.title='Estimated total rows: '+r.expected.toLocaleString('en-US')
   if(r.ratio!==null&&(r.ratio>=10||r.ratio<=0.1))ratio.className='gap'
   for(const v of [r.buffers,r.elapsed,r.cost,...extra.map(([key])=>r[key])])tr.insertCell().textContent=v||'—'
  })
 }
 draw();container.replaceChildren()
 const insights=el('div','');insights.id='planInsights';container.append(insights)
 planInsights(p,insights,id=>{
  hidden.clear();draw()
  const row=body.querySelector('[data-operation="'+id+'"]')
  row.classList.add('focused');row.scrollIntoView({block:'center',inline:'nearest'})
 })
 if(p.flat)container.append(el('p','Indentation is missing or inconsistent. Showing a flat list.','note notice'))
 container.append(box,el('p','Amber marks full table scans. Blue marks joins. A / expected = A-Rows ÷ (E-Rows × Starts). Highlighted ratios are at least 10× or at most 0.1×. Missing or zero denominators show —. Rounded counts, parallel plans and partial fetches need extra context.','note'))
}
const planMetrics={elapsed:'A-Time (s)',buffers:'Buffers',reads:'Reads',writes:'Writes',actual:'A-Rows',starts:'Starts'}
function operationChange(row){
 const fields=(row.fields||[]).map(k=>{
  const pair=row.counters?.[k]
  return pair?planMetrics[k]+' '+planNumber(pair[0])+' → '+planNumber(pair[1]):k
 })
 return row.change+(row.peer==null?'':' · peer #'+row.peer)+(fields.length?' · '+fields.join(', '):'')
}
function planNumber(n,signed=false){
 if(!Number.isFinite(n))return '—'
 return (signed&&n>0?'+':'')+n.toLocaleString('en-US',{maximumSignificantDigits:9})
}
function planPercent(n){
 if(!Number.isFinite(n))return '—'
 if(n!==0&&Math.abs(n)<0.01)return n<0?'under 0.01% decrease':'under +0.01%'
 return (n>0?'+':'')+n.toLocaleString('en-US',{maximumFractionDigits:2})+'%'
}
function comparisonRows(comparison){
 return Object.entries(planMetrics).map(([field,label])=>{
  const m=comparison.metrics[field]
  return [label,planNumber(m.a),planNumber(m.b),planNumber(m.delta,true),planPercent(m.percent)]
 })
}
function planVerdict(comparison,threshold){
 if(comparison.reason)return 'Inconclusive · '+comparison.reason
 const change=comparison.metrics.elapsed.percent
 if(change>=threshold)return 'Possible regression · A-Time '+planPercent(change)
 if(change<=-threshold)return 'Lower observed A-Time · '+planPercent(change)
 return 'A-Time within the '+threshold+'% threshold · '+planPercent(change)
}
function comparisonHtml(data,threshold){
 const escape=value=>String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
 const row=(cells,tag='td')=>'<tr>'+cells.map(c=>'<'+tag+'>'+escape(c)+'</'+tag+'>').join('')+'</tr>'
 const table=(labels,rows)=>'<table><thead>'+row(labels,'th')+'</thead><tbody>'+rows.map(r=>row(r)).join('')+'</tbody></table>'
 const changes=[]
 for(const key of ['a','b'])for(const r of data[key].rows){
  if(!r.change)continue
  changes.push([key.toUpperCase(),r.id,r.category||'Other',operationChange(r)])
 }
 const summary=table(['Metric','Plan A','Plan B','B − A','Change'],comparisonRows(data.comparison))
 const detail=changes.length?table(['Plan','Step','Category','Comparison'],changes):'<p>No marked changes.</p>'
 return `<!doctype html><html lang="en"><head><meta charset="utf-8">
 <meta name="viewport" content="width=device-width, initial-scale=1">
 <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
 <title>OraLens · Execution plan comparison</title><style>
 body{font:15px/1.5 system-ui;color:#162946;max-width:880px;margin:auto;padding:4%}
 h1{font-size:26px}h2{font-size:19px;margin-top:28px}strong{color:#1654ad}
 table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
 th,td{padding:8px;border-bottom:1px solid #d6deea;text-align:right}th{background:#edf4ff}
 th:first-child,td:first-child{text-align:left}p{color:#425774}tr{break-inside:avoid}
 @media print{body{padding:0;font-size:11px}}</style></head>
 <body><strong>OraLens</strong><h1>Execution plan comparison</h1>
 <h2>${escape(planVerdict(data.comparison,threshold))}</h2>
 <p>Plan A is the baseline. Review threshold ${threshold}%. Verify equivalent inputs, execution counts, fetch depth and cache conditions. A single observation cannot establish a trend.</p>
 ${summary}<p>Statement root only. A dash means unavailable or undefined, including percentage change from zero.</p>
 <h2>Operation changes</h2>${detail}
 <p>Values run from A to B. Unique operation and object pairs are compared across plans. Repeated pairs may be ambiguous. Step numbers belong to their own plan. SQL, object names, hashes and predicates are omitted.</p></body></html>`
}
function renderComparison(data,report){
 const host=el('section','');host.id='planComparison'
 const actions=el('div','','planActions'),threshold=el('select','')
 threshold.setAttribute('aria-label','A-Time review threshold')
 for(const n of [5,10,20,25,50])threshold.add(new Option(n+'%',String(n)))
 threshold.value='10'
 const label=el('label','A-Time threshold ');label.append(threshold)
 const save=el('button','Export comparison HTML','push')
 save.onclick=()=>download('oralens-plan-comparison.html',comparisonHtml(data,Number(threshold.value)),'text/html;charset=utf-8')
 actions.append(label,save)
 const decision=el('div','');decision.setAttribute('role','status')
 threshold.onchange=()=>{
  const n=Number(threshold.value)
  decision.textContent=planVerdict(data.comparison,n)
  decision.className='verdict'+(!data.comparison.reason&&data.comparison.metrics.elapsed.percent>=n?' check':'')
 }
 threshold.onchange()
 const [box,body]=planTable(['Root metric','Plan A','Plan B','B − A','Change'],[0])
 comparisonRows(data.comparison).forEach((cells,i)=>{
  const tr=body.insertRow(),delta=data.comparison.metrics[Object.keys(planMetrics)[i]].delta
  cells.forEach((value,k)=>{
   const td=tr.insertCell();td.textContent=value
   if(!k)td.className='left'
   if(k>=3&&i<4&&delta)td.className=delta>0?'more':'less'
  })
 })
 host.append(actions,decision,box,el('p','Compare equivalent inputs, fetch depth and cache conditions. A dash means missing data or a zero baseline for percentages. Export omits SQL and object names.','note'))
 report.append(host)
}
function planResult(data){
 const report=$('planReport'),cards=el('div','','planPair'),tree=el('div','')
 report.replaceChildren(cards)
 if(data.b)renderComparison(data,report)
 report.append(tree)
 for(const key of ['a','b']){
  const p=data[key];if(!p)continue
  const root=p.rows[0],card=el('button','','planCard')
  card.append(el('b','Plan '+key.toUpperCase()+(p.hash?' · '+p.hash:'')),
    el('span','Operations '+p.rows.length+' · Full scans '+p.scans+' · Joins '+p.joins),
    el('small','Root buffers '+(root.buffers||'—')+' · A-Time '+(root.elapsed||'—')+' · Cost '+(root.cost||'—')))
  card.onclick=()=>{
   for(const option of cards.children)option.setAttribute('aria-pressed',String(card===option))
   planTree(p,tree)
  }
  cards.append(card)
 }
 cards.firstElementChild.click()
 if(data.b){
  const [box,body]=planTable(['Operation','Object','Plan A','Plan B'],[0,1])
  report.append(el('b','Operation counts · A → B'))
  for(const item of data.changes){
   const row=body.insertRow()
   for(const v of [item.op,item.name||'—',item.a,item.b])row.insertCell().textContent=v
   row.cells[0].className=row.cells[1].className='left'
  }
  report.append(data.changes.length?box:el('p','No changes in operation counts.','note'),
   el('p','Counts use operation and object names, excluding inactive steps. Changed marks a different parent or runtime counter. Values always run from A to B. Ambiguous pairs are not matched individually. Equal counts can hide different tree shapes. Compare timings only for equivalent runs. Cost is an estimate, not elapsed time.','note'))
 }
}
async function loadPlans(sample){
 clearPlanReport()
 const id=planVersion
 try{
  const request=async payload=>{
   const res=await localPost(JSON.stringify({action:'plans',...payload}))
   const data=await res.json();if(data.error)throw Error(data.error);return data
  }
  if(sample){
   const examples=await request({sample:true});if(id!==planVersion)return
   $('planA').value=examples.a;$('planB').value=examples.b;$('planDemo').disabled=true
  }
  const payload={a:$('planA').value,b:$('planB').value}
  if($('matchPlan').checked&&!sample)payload.match_sql=q.value
  if(sample)$('matchPlan').checked=false
  const result=await request(payload)
  if(id!==planVersion)return
  $('planInput').open=false
  planResult(result)
  $('plans').scrollTop=0
 }catch(e){if(id===planVersion){$('planInput').open=true;$('planMessage').textContent=e.message}}
}
$('planAnalyze').onclick=()=>loadPlans(false)
$('planDemo').onclick=()=>loadPlans(true)

let depData=null,depFocus='',depPage=0,depRequest=0
const depSize=40
for(const op of ['SELECT','INSERT','UPDATE','DELETE','MERGE','CALL'])$('depOp').add(new Option(op,op))
let perfData=null,perfRequest=0
function panel(deps,performanceView=false){
 $('perfPanel').hidden=!performanceView
 $('perfTab').setAttribute('aria-pressed',String(performanceView))
 $('reviewPanel').hidden=deps||performanceView;$('depPanel').hidden=!deps;$('exportHtml').hidden=$('export').hidden=deps||performanceView
 $('reviewTab').setAttribute('aria-pressed',String(!deps&&!performanceView))
 $('depTab').setAttribute('aria-pressed',String(deps))
 $('sideHead').parentElement.scrollTop=0
}
function clearDependencies(){
 perfData=null;perfRequest++;$('perfRows').replaceChildren();$('perfPriority').value='';$('perfStatus').textContent=''
 $('routineReview').replaceChildren();$('callPanel').hidden=true;$('callTree').replaceChildren();$('callRoot').replaceChildren();$('callRoot').onchange=null
 $('depExample').disabled=true;depRequest++;depData=null;depFocus='';depPage=0
 $('depOp').value='';$('depSearch').value=''
 $('depRows').replaceChildren();$('depGraph').replaceChildren()
 panel(false)
}
function depNode(r){
 return (r.kind==='CTE'?'scope:':r.operation==='CALL'?'call:':'object:')+r.name
}
function depScope(r){return 'scope:'+r.context}
function depName(key){return key.slice(key.indexOf(':')+1)}
function drawMap(rows){
 const graph=$('depGraph');graph.replaceChildren()
 const focus=depFocus||depScope(rows.find(r=>!r.context.includes(' · CTE '))||rows[0])
 const incoming=new Set(),outgoing=new Set(),calls=new Set()
 for(const r of rows){
  const scope=depScope(r),node=depNode(r)
  if(r.operation==='CALL'){
   if(scope===focus)calls.add(node)
   if(node===focus)incoming.add(scope)
   continue
  }
  const [a,b]=r.operation==='SELECT'?[node,scope]:[scope,node]
  if(a===focus)outgoing.add(b)
  if(b===focus)incoming.add(a)
 }
 function group(nodes){
  const box=el('div','')
  for(const key of [...nodes].slice(0,12)){
   const btn=el('button',depName(key),'node')
   btn.title='Focus references for '+depName(key)
   btn.onclick=()=>{depFocus=key;depPage=0;drawDependencies()}
   box.append(btn)
  }
  if(nodes.size>12)box.append(el('div','+'+(nodes.size-12)+' more · use search'))
  graph.append(box)
 }
 if(incoming.size){group(incoming);graph.append(el('div',focus.startsWith('call:')?'↓ CALLS':'↓ INPUT','edge'))}
 graph.append(el('div',depName(focus),'hub'))
 if(outgoing.size){graph.append(el('div','↓ OUTPUT','edge'));group(outgoing)}
 if(calls.size){graph.append(el('div','↓ CALLS','edge'));group(calls)}
 if(depFocus){
  const all=el('button','Show all references')
  all.onclick=()=>{depFocus='';depPage=0;drawDependencies()};graph.append(all)
 }
}
function routineIndex(data){
 const incoming=data.routines.map(()=>[]),outgoing=data.routines.map(()=>[])
 for(const row of data.rows){
  if(row.operation!=='CALL'||row.target==null)continue
  incoming[row.target].push(row)
  if(row.caller!=null)outgoing[row.caller].push(row)
 }
 return {incoming,outgoing}
}
function routineReach(root,index,data){
 const distances=new Map([[root,0]]),queue=[root],impact=[],scripts=[]
 for(let i=0;i<queue.length;i++){
  const id=queue[i],depth=distances.get(id)+1
  for(const row of index.incoming[id]){
   if(row.caller==null){scripts.push({row,depth});continue}
   if(distances.has(row.caller))continue
   distances.set(row.caller,depth);queue.push(row.caller)
   impact.push({row,depth})
  }
 }
 const down=new Map([[root,0]]),work=[root]
 for(let i=0;i<work.length;i++){
  const id=work[i]
  for(const row of index.outgoing[id]){
   if(down.has(row.target))continue
   down.set(row.target,down.get(id)+1);work.push(row.target)
  }
 }
 const access=[],reads=new Set(),writes=new Set()
 let unknown=0
 for(const row of data.rows){
  if(row.operation==='CALL'){
   if(row.target==null&&down.has(row.caller))unknown++
  }else if(row.kind==='Table / view'&&down.has(row.owner)){
   const depth=down.get(row.owner)
   access.push({row,depth})
   ;(row.operation==='SELECT'?reads:writes).add(row.name)
  }
 }
 access.sort((a,b)=>a.depth-b.depth||a.row.line-b.row.line)
 return {impact,scripts,access,reads:reads.size,writes:writes.size,unknown}
}
function showRoutineReview(root,index,data,select){
 const host=$('routineReview'),nodes=data.routines,n=nodes[root]
 const {impact,scripts,access,reads,writes,unknown}=routineReach(root,index,data)
 host.replaceChildren()
 const metrics=el('div','Estimated complexity '+n.complexity+' · '+n.callers+' callers · '+n.callees+' callees','metrics')
 metrics.title='Base 1 plus IF, ELSIF, LOOP and WHEN tokens in this routine.'
 host.append(metrics)
 function section(label){
  const box=el('details',''),body=el('div','','scrollList')
  box.append(el('summary',label),body);host.append(box)
  return body
 }
 function location(body,text,row){
  const button=el('button',text+' · L'+row.line)
  button.onclick=()=>jump(row.line,row.column);body.append(button)
 }
 const upstream=section('Change impact · '+impact.length+' routines · '+scripts.length+' script calls')
 upstream.append(el('div','Active document only. One shortest route per caller. Select a line to inspect the call.','note'))
 for(const {row,depth} of [...impact,...scripts]){
  const who=row.caller==null?'Script':nodes[row.caller].name
  location(upstream,(depth===1?'Direct':depth+' hops')+' · '+who+' → '+nodes[row.target].name,row)
 }
 const tables=section('Data access · '+reads+' read · '+writes+' written')
 tables.append(el('div','Distinct objects across linked calls · '+unknown+' unverified calls excluded.','note'))
 for(const {row,depth} of access){
  location(tables,row.operation+' '+row.name+' · '+(depth?nodes[row.owner].name+' ('+depth+' hops)':'direct'),row)
 }
 const unused=nodes.filter(x=>x.unused_candidate)
 const list=section('Routine summary · '+unused.length+' possibly unused')
 list.append(el('div','Sorted by estimated complexity. R/W counts direct references. Check unused hints manually.','note'))
 const order=[...nodes.keys()].sort((a,b)=>nodes[b].complexity-nodes[a].complexity||a-b)
 const filter=el('input','')
 filter.type='search';filter.placeholder='Filter by routine name'
 filter.setAttribute('aria-label','Filter routine summary')
 const results=el('div','')
 function populate(){
  results.replaceChildren()
  for(const id of order){
   const item=nodes[id]
   if(!item.name.includes(filter.value.trim().toUpperCase()))continue
   const b=el('button',item.name+' · L'+item.line+' · CC '+item.complexity+' · R/W '+item.reads+'/'+item.writes+(item.unused_candidate?' · Possibly unused':''))
   b.onclick=()=>{select.value=String(id);select.onchange()}
   results.append(b)
  }
 }
 filter.oninput=populate;list.append(filter,results);populate()
}
function buildCallTree(data){
 const panel=$('callPanel'),select=$('callRoot'),tree=$('callTree')
 const nodes=data.routines,cycles=data.cycles
 $('routineReview').replaceChildren()
 panel.hidden=!nodes.length
 if(panel.hidden)return
 panel.open=cycles.length>0
 select.replaceChildren();tree.replaceChildren()
 const calls=nodes.map(()=>[]),groups=new Map()
 cycles.forEach((group,i)=>group.forEach(id=>groups.set(id,i+1)))
 for(const row of data.rows)if(row.operation==='CALL'&&row.caller!=null)calls[row.caller].push(row)
 $('callSummary').textContent='PL/SQL call tree · '+nodes.length+' routines'+(data.truncated?' · incomplete':' · '+cycles.length+' cycle groups')
 $('callNote').textContent=data.truncated?'Reference limit reached. Links and cycles unavailable.':
  'Whole document · Choose a root. Select a line to jump to source. '+(cycles.length?'A cycle can terminate at runtime.':'Only unique static matches are linked.')
 select.hidden=data.truncated
 if(data.truncated)return
 const index=routineIndex(data)
 const order=[...nodes.keys()].sort((a,b)=>(groups.get(a)||Infinity)-(groups.get(b)||Infinity))
 for(const id of order){
  const n=nodes[id],option=el('option',(groups.has(id)?'Cycle '+groups.get(id)+' · ':'')+n.name+' · L'+n.line)
  option.value=String(id);select.append(option)
 }
 function render(){
  tree.replaceChildren()
  const root=Number(select.value),seen=new Set()
  showRoutineReview(root,index,data,select)
  let remaining=300
  function link(parent,item,text,style){
   const b=el('button',text+' · L'+item.line,style||'')
   b.onclick=()=>jump(item.line,item.column);parent.append(b)
  }
  function visit(parent,id,path){
   seen.add(id)
   const next=new Set(path);next.add(id)
   for(const row of calls[id]){
    if(remaining<=0)return
    remaining--
    const target=row.target,box=el('div','','branch')
    parent.append(box)
    if(target==null){link(box,row,row.name+' · unverified');continue}
    const node=nodes[target]
    if(next.has(target)){
     link(box,row,node.name+(target===id?' · self call':' · cycle back'),'loop')
     link(box,node,'Definition')
    }else if(!calls[target].length||seen.has(target)||next.size>=12){
     link(box,row,node.name+(seen.has(target)?' · already shown':next.size>=12&&calls[target].length?' · depth limit':''))
     link(box,node,'Definition')
    }else{
     const d=el('details',''),summary=el('summary',node.name)
     d.open=next.size<3;d.append(summary);box.append(d)
     link(d,row,'Call');link(d,node,'Definition')
     visit(d,target,next)
    }
   }
  }
  link(tree,nodes[root],'Definition · '+nodes[root].name)
  if(!calls[root].length)tree.append(el('div','No static calls found.','note'))
  visit(tree,root,new Set())
  if(remaining===0)tree.append(el('div','Display limit: 300 calls. Select another root to explore.','note'))
 }
 select.onchange=render;render()
}
function drawDependencies(){
 if(!depData)return
 const term=$('depSearch').value.trim().toUpperCase(),op=$('depOp').value
 const rows=depData.rows.filter(r=>(!op||op===r.operation)&&
  (!term||[r.name,r.context,r.kind].some(s=>s.toUpperCase().includes(term)))&&
  (!depFocus||depNode(r)===depFocus||depScope(r)===depFocus))
 const count=rows.length,start=depPage*depSize
 $('depStatus').textContent=(count?count+' references · '+new Set(rows.map(depNode)).size+' targets':'No matching references')+
  (depData.truncated?' · Limited to the first '+depData.rows.length+' references':'')
 $('depMap').hidden=!count
 if(count)drawMap(rows)
 $('depPrev').disabled=!start;$('depNext').disabled=start+depSize>=count
 $('depPage').textContent=count?(start+1)+'–'+Math.min(start+depSize,count):'0'
 const list=$('depRows');list.replaceChildren()
 for(const r of rows.slice(start,start+depSize)){
  const btn=el('button','')
  btn.append(el('b',r.operation,r.operation==='CALL'?'':r.operation==='SELECT'?'read':'write'),
   r.name,el('small','Ln '+r.line+' · Col '+r.column+' · '+r.kind+' · '+r.context))
  btn.onclick=()=>jump(r.line,r.column);list.append(btn)
 }
}
$('cycleExample').onclick=()=>{
 addDoc('calls.sql',`create or replace package body demo_walk as
  procedure visit_node(n number);
  procedure visit_child(n number) is
  begin
    update demo_steps set visits=visits+1 where step_no=n;
    if n > 0 then visit_node(n - 1); end if;
  end;
  procedure visit_node(n number) is
  begin
    if n > 0 then visit_child(n - 1); end if;
  end;
end demo_walk;
/
`)
 $('depTab').click()
}
$('depExample').onclick=()=>{
 if(!depData)return
 addDoc('dependencies.sql',depData.example)
 $('depTab').click()
}
function drawPerformance(){
 if(!perfData)return
 const filter=$('perfPriority').value,list=$('perfRows')
 const rows=perfData.rows.filter(r=>!filter||String(r.priority)===filter)
 list.replaceChildren()
 $('perfStatus').textContent=perfData.total?rows.length+' of '+perfData.total+' suggestions'+(perfData.truncated?' · First 200 by priority':''):'No supported performance patterns found.'
 function link(row,label,line,column){
  const button=el('button',label+' · L'+line+' Col '+column)
  button.onclick=()=>jump(line,column);row.append(button)
 }
 for(const item of rows){
  const card=el('article','')
  card.append(el('b','P'+item.priority+' · '+item.title,item.priority===1?'urgent':''),el('p',item.message))
  link(card,item.code,item.line,item.column)
  if(item.first)link(card,'First occurrence',...item.first)
  if(item.rewrite){
   const details=el('details','')
   details.append(el('summary','Rewrite options and checks'),el('p',item.rewrite),el('p',item.effect,'note'))
   card.append(details)
  }
  list.append(card)
 }
}
$('perfPriority').onchange=drawPerformance
$('perfTab').onclick=async()=>{
 panel(false,true)
 if(perfData){drawPerformance();return}
 const id=++perfRequest
 $('perfStatus').textContent='Checking SQL…'
 try{
  if(!q.value.trim())throw Error('Enter SQL first.')
  const response=await localPost(JSON.stringify({...catalog?.payload,action:'performance',sql:q.value}))
  const result=await response.json()
  if(id!==perfRequest)return
  if(result.error)throw Error(result.error)
  perfData=result;drawPerformance()
 }catch(e){if(id===perfRequest)$('perfStatus').textContent=e.message}
}
$('rewriteDemo').onclick=()=>{
 addDoc('rewrite_demo.sql',`select a.id from authors a
where exists (select 1 from books b where b.author_id=a.id)
  and exists (select 1 from books c where c.author_id=a.id and c.active=1);

select a.id from authors a
left join profiles p on p.author_id=a.id;

with recent as (select id from books where active=1),
     archived as (select id from history)
select id from recent;`)
 $('perfTab').click()
}
$('perfDemo').onclick=()=>{
 addDoc('performance_demo.sql',`declare
  n number;
begin
  for r in (select id from authors) loop
    select count(*) into n from books where author_id=r.id;
  end loop;
  select count(*) into n from books;
  select count(*) into n from books;
  update books set flagged=1 where trunc(published_at)=:day;
end;
/
select demo.score(id) from books where demo.score(id)>10;`)
 $('perfTab').click()
}
$('reviewTab').onclick=()=>panel(false)
$('depTab').onclick=async()=>{
 panel(true)
 if(depData){drawDependencies();return}
 const id=++depRequest
 $('depMap').hidden=true;$('depStatus').textContent='Reading references…'
 $('depPrev').disabled=$('depNext').disabled=true;$('depPage').textContent=''
 try{
  const res=await localPost(JSON.stringify({action:'dependencies',sql:q.value}))
  const data=await res.json()
  if(id!==depRequest)return
  if(data.error)throw Error(data.error)
  depData=data;buildCallTree(data);$('depExample').disabled=false;drawDependencies()
 }catch(e){if(id===depRequest)$('depStatus').textContent=e.message}
}
$('depSearch').oninput=$('depOp').onchange=()=>{depFocus='';depPage=0;drawDependencies()}
function depTurn(delta){depPage+=delta;drawDependencies();$('depRows').scrollIntoView({block:'start'})}
$('depPrev').onclick=()=>depTurn(-1)
$('depNext').onclick=()=>depTurn(1)

function jump(line,column){
 const rows=q.value.split('\n'),row=rows[line-1],start=rows.slice(0,line-1).reduce((n,r)=>n+r.length+1,0)+Array.from(row).slice(0,column-1).join('').length
 revealOffset(start,start+((q.value.slice(start).match(/^\w+|^<>|^!=/)||[' '])[0].length))
}
function revealOffset(start,end){
 q.focus();q.setSelectionRange(start,end)
 const range=document.createRange(),walker=document.createTreeWalker(paint,NodeFilter.SHOW_TEXT)
 let n,offset=start
 while(n=walker.nextNode()){
  if(offset>=n.length){offset-=n.length;continue}
  range.setStart(n,offset);range.setEnd(n,offset+1)
  const rect=range.getBoundingClientRect(),box=q.getBoundingClientRect()
  q.scrollTop+=rect.top-box.top-q.clientHeight/3
  q.scrollLeft+=rect.left-box.left-q.clientWidth/3;break
 }
 sync();position()
}
function health(data,summary){
 const total=data.findings.length,counts=new Map()
 let warnings=0
 for(const f of data.findings){
  counts.set(f.code,(counts.get(f.code)||0)+1)
  if(f.severity==='warning')warnings++
 }
 const head=el('div','','healthHead'),bar=el('div','','healthBar'),meta=el('div','','healthMeta')
 head.append(el('b','SQL Health'),el('small',data.overview.kind==='SQL'?'Oracle SQL':'PL/SQL · '+data.overview.kind))
 bar.setAttribute('aria-hidden','true')
 for(const n of [warnings,total-warnings]){
  const segment=el('span','');segment.style.width=(total?100*n/total:0)+'%';bar.append(segment)
 }
 meta.append(el('span',warnings+' warning'+(warnings===1?'':'s')),el('span',(total-warnings)+' for review'),el('span',counts.size+' rule'+(counts.size===1?'':'s')+' matched'))
 summary.replaceChildren(head,bar,meta)
 const select=$('ruleFilter')
 select.replaceChildren(new Option('All rules',''))
 for(const [code,n] of [...counts].sort((a,b)=>b[1]-a[1]||a[0].localeCompare(b[0]))){
  select.add(new Option(code+' · '+names[code]+' ('+n+')',code))
 }
 select.value=active.rule||''
 select.disabled=!total
 select.onchange=()=>{active.rule=select.value;showFindings(0)}
 $('ruleRow').hidden=false
}
function show(data){
 active.report=data;$('exportHtml').disabled=$('export').disabled=false
 const o=data.overview,summary=$('summary'),stats=el('div','','stats'),details=el('details','')
 health(data,summary);summary.append(stats)
 for(const [key,value] of Object.entries({Lines:o.lines,SELECT:o.selects,JOIN:o.joins,Rules:data.rules.length+'/'+Object.keys(names).length})){
  const cell=el('div','');cell.append(el('b',value),el('small',key));stats.append(cell)
 }
 if(data.complexity?.rows.length){
  const panel=el('details','')
  panel.append(el('summary','SQL complexity · '+data.complexity.rows.length+(data.complexity.truncated?'+':'')+' statements'))
  panel.append(el('p','Score = SELECTs + JOINs + 2 × nesting depth + CTEs + logical connectors. Structural estimate only.','note'))
  for(const r of data.complexity.rows){
   const b=el('button','L'+r.line+' · Score '+r.score+' · SELECT '+r.selects+' · JOIN '+r.joins+' · Depth '+r.depth+' · CTE '+r.ctes+' · AND/OR '+r.connectors)
   b.style.cssText='display:block;white-space:normal;text-align:left'
   b.onclick=()=>jump(r.line,r.column)
   panel.append(b)
  }
  summary.append(panel)
 }
 if(o.kind!=='SQL')summary.append(el('p','Partial PL/SQL review covers locals, inputs, handlers, loop operations and literal zero divisors. No compilation or execution.','note notice'))
 if(data.dynamic?.length){
  const panel=el('details','')
  const reviewed=data.dynamic.filter(s=>s.status==='Reviewed').length
  panel.open=reviewed!==data.dynamic.length
  panel.append(el('summary','Dynamic SQL · '+reviewed+' of '+data.dynamic.length+' paths reviewed'+(data.dynamic_truncated?' (first 100 sites)':'')))
  panel.append(el('p','Unresolved means the complete text could not be recovered. Unsupported statements are skipped. Select a call to locate it.','note'))
  for(const [index,s] of data.dynamic.entries()){
   const b=el('button','L'+s.line+' · '+s.kind+(s.branch?' · '+s.branch:'')+' · '+s.status+(s.status==='Reviewed'?' · Findings '+s.findings:''))
   b.style.cssText='display:block;white-space:normal;text-align:left'
   b.onclick=()=>jump(s.line,s.column)
   panel.append(b)
   if(s.note)panel.append(el('div',s.note,'note'))
   if(s.previewable){
    const preview=el('button','Preview SQL')
    preview.title='Inspect recovered text locally'
    preview.onclick=()=>previewDynamic(index,s)
    panel.append(preview)
   }
  }
  summary.append(panel)
 }
 summary.append(el('p','Keyword counts exclude comments and strings. Syntax is not validated.','note'))
 details.append(el('summary',data.columns?'Rules · '+data.columns+' catalog columns':'Rules · OL002, OL006–OL008 and OL010 need a schema'))
 for(const [code,name] of Object.entries(names))details.append(el('div',(data.rules.includes(code)?'✓ ':'– ')+code+'  '+name))
 summary.append(details)
 if(data.columns){
  const lineage=el('details',''),outputs=data.lineage||[]
  lineage.append(el('summary','Column lineage · '+outputs.length+(data.lineage_truncated?'+':'')))
  lineage.append(el('p','Includes nested SELECTs. Unresolved means ambiguous or unsupported.','note'))
  for(const field of outputs){
   const button=el('button','L'+field.line+' · '+field.output+' ← '+(field.inputs.join(', ')||'Unresolved')+' · '+field.kind)
   button.style.cssText='display:block;white-space:normal;text-align:left;overflow-wrap:anywhere'
   button.onclick=()=>jump(field.line,field.column)
   lineage.append(button)
  }
  summary.append(lineage)
  const panel=el('details',''),refs=data.sources||[]
  panel.append(el('summary','Column sources · '+refs.length+(data.sources_truncated?'+':'')))
  panel.append(el('p','Direct columns include supported CTEs and inline views. Click a reference to locate it.','note'))
  if(!refs.length)panel.append(el('div','No supported column references.'))
  for(const r of refs){
   const link=el('button','Ln '+r.line+' · '+r.reference+' → '+(r.target||r.status))
   link.style.display='block';link.style.whiteSpace='normal';link.style.height='auto'
   link.title='Go to line '+r.line+', column '+r.column
   link.onclick=()=>jump(r.line,r.column);panel.append(link)
  }
  if(data.sources_truncated)panel.append(el('div','Showing 500 references.'))
  summary.append(panel)
 }
 $('status').textContent='Review complete · '+data.rules.length+' rules run'
 $('levels').hidden=false
 active.level=active.level||'all'
 for(const button of $('levels').children){
  const level=button.dataset.level
  const total=level==='all'?data.findings.length:data.findings.filter(f=>f.severity===level).length
  button.textContent=({all:'All',warning:'Warnings',review:'Review'})[level]+' '+total
  button.onclick=()=>{active.level=level;showFindings(0)}
 }
 showFindings(0)
}
const pageSize=100
let firstFinding=0
function showFindings(start){
 const data=active.report
 if(!data)return
 const rows=data.findings.filter(f=>(active.level==='all'||f.severity===active.level)&&(!active.rule||f.code===active.rule))
 for(const button of $('levels').children)button.setAttribute('aria-pressed',String(button.dataset.level===active.level))
 $('count').textContent=rows.length+' of '+data.findings.length
 firstFinding=start
 $('findingPages').hidden=rows.length<=pageSize
 $('findingRange').textContent=rows.length?(start+1)+'–'+Math.min(start+pageSize,rows.length)+' of '+rows.length:''
 $('findingBack').disabled=start===0
 $('findingForward').disabled=start+pageSize>=rows.length
 items.textContent=rows.length?'':data.findings.length?'No matches. Choose All and All rules to reset.':'No matches for the active rules.'
 for(const f of rows.slice(start,start+pageSize)){
  const review=f.severity==='review',btn=el('button','','issue'+(review?' review':''))
  btn.append(el('small','Ln '+f.line+' · Col '+f.column),el('b',f.code+' · '+(review?'Review':'Warning')),el('strong',names[f.code]),f.message)
  btn.onclick=()=>jump(f.line,f.column);items.append(btn)
 }
}
function turnFindings(direction){
 showFindings(firstFinding+direction*pageSize)
 $('sideHead').parentElement.scrollTop=0
}
$('findingBack').onclick=()=>turnFindings(-1)
$('findingForward').onclick=()=>turnFindings(1)
async function run(){
 active.rule='';active.level='all';active.report=null;reset()
 const id=++version, payload={sql:q.value}
 items.textContent='Analyzing…';$('count').textContent=''
 try{
  if(!payload.sql.trim())throw Error('Enter SQL first.')
  if(catalog)Object.assign(payload,catalog.payload)
  const res=await localPost(JSON.stringify(payload))
  const data=await res.json()
  if(id!==version)return
  if(data.error)throw Error(data.error)
  show(data)
 }catch(e){if(id===version){items.textContent=e.message;$('status').textContent='Analysis incomplete'}}
}
const searchPanel=$('searchPanel'), searchStatus=$('searchStatus')
let searchWorker=null,hits=[],hit=0
function clearSearch(message=''){
 if(searchWorker)searchWorker.terminate()
 searchWorker=null;hits=[];hit=0;searchStatus.textContent=message
 $('oneChange').disabled=$('allChanges').disabled=true
}
function scanSQL({text,needle,flags}){
 try{
  const found=[]
  for(const m of text.matchAll(new RegExp(needle,flags))){
   if(!m[0].length)return {error:'Zero-length matches are unsupported.'}
   found.push([m.index,m.index+m[0].length])
  }
  return {found}
 }catch{return {error:'Invalid regular expression.'}}
}
function navigateSearch(step){
 if(!hits.length)return
 hit=(hit+step+hits.length)%hits.length
 const [start,end]=hits[hit]
 revealOffset(start,end)
 searchStatus.textContent=(hit+1)+' of '+hits.length
}
function findSQL(step){
 if(hits.length)return navigateSearch(step)
 clearSearch()
 const text=q.value,needle=$('needle').value
 if(!needle)return clearSearch('Enter search text.')
 if(text.length>250000)return clearSearch('Search limit is 250,000 characters.')
 const finish=({found,error})=>{
  clearSearch(error||'No matches.')
  if(!found?.length)return
  hits=found
  $('oneChange').disabled=$('allChanges').disabled=false
  navigateSearch(step<0?-1:0)
 }
 const flags=$('caseMatch').checked?'gu':'giu'
 if(!$('useRegex').checked)return finish(scanSQL({text,needle:needle.replace(/[.*+?^${}()|[\]\\]/g,'\\$&'),flags}))
 const source='self.onmessage=e=>self.postMessage(('+scanSQL.toString()+')(e.data))'
 const url=URL.createObjectURL(new Blob([source],{type:'text/javascript'}))
 try{
  const worker=searchWorker=new Worker(url)
  searchStatus.textContent='Searching…'
  worker.onmessage=e=>{if(worker===searchWorker)finish(e.data)}
  worker.onerror=()=>{if(worker===searchWorker)clearSearch('Regex worker failed.')}
  setTimeout(()=>{if(worker===searchWorker)clearSearch('Regex timed out.')},1200)
  worker.postMessage({text,needle,flags})
 }catch{clearSearch('Regex unavailable.')}
 finally{URL.revokeObjectURL(url)}
}
function openGenerated(name,text){
 addDoc(name,text);active.dirty=true;tabs();q.focus()
}
function replaceMatches(all){
 if(!hits.length)return
 const value=$('substitute').value,text=q.value,targets=all?hits:[hits[hit]]
 if(targets.reduce((n,[a,b])=>n+value.length-(b-a),text.length)>250000)return clearSearch('Result too large.')
 if(!all){
  const [a,b]=targets[0]
  q.setRangeText(value,a,b,'end');q.oninput();q.focus();return
 }
 let pos=0
 const pieces=[]
 for(const [a,b] of targets){pieces.push(text.slice(pos,a),value);pos=b}
 openGenerated('Replaced.sql',pieces.join('')+text.slice(pos))
}
$('findOpen').onclick=()=>{searchPanel.hidden=false;$('needle').focus();$('needle').select();layout()}
$('hideFind').onclick=()=>{clearSearch();searchPanel.hidden=true;layout();q.focus()}
for(const id of ['needle','useRegex','caseMatch'])$(id).oninput=()=>clearSearch()
$('nextHit').onclick=()=>findSQL(1)
$('prevHit').onclick=()=>findSQL(-1)
$('oneChange').onclick=()=>replaceMatches(false)
$('allChanges').onclick=()=>replaceMatches(true)
$('needle').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();findSQL(e.shiftKey?-1:1)}}
window.addEventListener('keydown',e=>{
 if(document.querySelector('dialog[open]'))return
 if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='f'){e.preventDefault();$('findOpen').click()}
 if(e.key==='Escape'&&!searchPanel.hidden)$('hideFind').click()
})
const templates=[
 {name:'Select rows',sql:'SELECT id, title\nFROM demo.books\nWHERE author_id = :author_id;'},
 {name:'Common table expression',sql:'WITH totals AS (\n  SELECT author_id, COUNT(*) AS books\n  FROM demo.books\n  GROUP BY author_id\n)\nSELECT * FROM totals;'},
 {name:'Conditional expression',sql:"CASE WHEN available = 1 THEN 'Yes' ELSE 'No' END"},
 {name:'PL/SQL cursor loop',sql:'BEGIN\n  FOR rec IN (SELECT title FROM demo.books) LOOP\n    DBMS_OUTPUT.PUT_LINE(rec.title);\n  END LOOP;\nEND;\n/'}
]
const personal=[],picker=$('snippetPick'),bodySQL=$('snippetSQL'),snippetMessage=$('snippetMessage')
function pickSnippet(index){
 picker.replaceChildren()
 templates.concat(personal).forEach(({name},i)=>picker.add(new Option((i<templates.length?'Example · ':'Personal · ')+name,String(i))))
 picker.selectedIndex=index
 bodySQL.value=templates.concat(personal)[index].sql
 $('snippetName').value=''
 $('removeSnippet').disabled=index<templates.length
 snippetMessage.textContent=''
}
picker.onchange=()=>pickSnippet(picker.selectedIndex)
$('snippetsOpen').onclick=()=>{
 if(!picker.options.length)pickSnippet(0)
 $('snippets').showModal()
}
$('snippetClose').onclick=()=>$('snippets').close()
function appendTemplates(items){
 const names=new Set(templates.concat(personal).map(t=>t.name.toLowerCase()))
 if(!Array.isArray(items)||!items.length||personal.length+items.length>50)throw Error()
 const clean=items.map(item=>{
  if(typeof item?.name!=='string'||typeof item.sql!=='string')throw Error()
  const name=item.name.trim(),sql=item.sql.replace(/\r\n?/g,'\n')
  if(!name||name.length>60||names.has(name.toLowerCase())||!sql.trim()||sql.length>10000)throw Error()
  names.add(name.toLowerCase())
  return {name,sql}
 })
 personal.push(...clean);pickSnippet(templates.length+personal.length-1)
}
$('saveSnippet').onclick=()=>{
 try{appendTemplates([{name:$('snippetName').value,sql:bodySQL.value}])}
 catch{snippetMessage.textContent='Use a unique name and nonempty SQL. Limit 50 personal snippets.'}
}
$('removeSnippet').onclick=()=>{
 const i=picker.selectedIndex-templates.length
 if(i>=0&&confirm('Remove this personal snippet?')){personal.splice(i,1);pickSnippet(0)}
}
$('exportSnippets').onclick=()=>{
 if(!personal.length){snippetMessage.textContent='Save a personal snippet first.';return}
 download('snippets.json',JSON.stringify(personal,null,2),'application/json')
}
$('importSnippets').onchange=async e=>{
 const file=e.target.files[0];e.target.value=''
 if(!file)return
 try{
  if(file.size>4000000)throw Error()
  appendTemplates(JSON.parse(await file.text()))
 }catch{snippetMessage.textContent='Import rejected. Check JSON, duplicate names and limits.'}
}
function useSnippet(newTab){
 const text=bodySQL.value
 if(!text.trim()||text.length>10000){snippetMessage.textContent='Enter 1–10,000 characters.';return}
 if(!newTab&&q.value.length+text.length+q.selectionStart-q.selectionEnd>250000){
  snippetMessage.textContent='Result too large. Open in a new tab.';return
 }
 $('snippets').close()
 if(newTab)return openGenerated('Snippet.sql',text)
 q.setRangeText(text,q.selectionStart,q.selectionEnd,'end');q.oninput();q.focus()
}
$('insertSnippet').onclick=()=>useSnippet(false)
$('tabSnippet').onclick=()=>useSnippet(true)
function editorList(title,entries,empty){
 const box=$('editorList'),list=$('editorChoices'),filter=$('editorFilter')
 $('editorTitle').textContent=title
 filter.value=''
 function refresh(){
  const term=filter.value.toUpperCase()
  list.replaceChildren()
  for(const entry of entries){
   if(!entry.label.toUpperCase().includes(term))continue
   const button=el('button',entry.label)
   button.onclick=()=>{box.close();entry.use()}
   list.append(button)
   if(list.childElementCount===100)break
  }
  $('choiceStatus').textContent=list.childElementCount===100?'Showing up to 100. Type to narrow.':list.childElementCount?'':term?'No matches.':empty
 }
 filter.oninput=refresh
 filter.onkeydown=e=>{
  if(e.key==='Enter'||e.key==='ArrowDown'){
   e.preventDefault()
   if(e.key==='Enter')list.firstChild?.click()
   else list.firstChild?.focus()
  }
 }
 list.onkeydown=e=>{
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
   e.preventDefault()
   if(e.key==='ArrowDown')e.target.nextElementSibling?.focus()
   else (e.target.previousElementSibling||filter).focus()
  }
 }
 $('editorCancel').onclick=()=>{box.close();q.focus()}
 refresh();box.showModal();filter.focus()
}
async function completeSQL(){
 const end=q.selectionStart,head=q.value.slice(0,end)
 const token=(head.slice(-512).match(/(?:[a-z0-9_$#]+\s*\.\s*){0,2}[a-z0-9_$#]*$/i)?.[0]||'').replace(/\s/g,'')
 const relation=/\b(?:FROM|JOIN|UPDATE|INTO)\s+(?:[a-z0-9_$#]+\s*\.\s*)?[a-z0-9_$#]*$/i.test(head)
 const parts=token.toUpperCase().split('.'),prefix=parts.pop()
 const choices=new Map(),start=end-prefix.length,stop=q.selectionEnd+(q.selectionEnd===end?q.value.slice(end).match(/^[a-z0-9_$#]*/i)[0].length:0),selection=q.selectionEnd
 function offer(value,context,match=value){
  if(!match.toUpperCase().startsWith(prefix)||choices.has(value))return
  choices.set(value,{label:value+' · '+context,use:()=>{
   q.setRangeText(value,start,stop,'end');q.oninput();q.focus()
  }})
 }
 if(!relation&&parts.length===1&&catalog?.payload){
  const doc=active,sql=q.value,schema=catalog
  try{
   const dot=Array.from(head.slice(0,start).trimEnd()).length-1
   const response=await localPost(JSON.stringify({...schema.payload,action:'complete',sql,dot}))
   const data=await response.json()
   if(doc!==active||sql!==q.value||catalog!==schema||q.selectionStart!==end||q.selectionEnd!==selection||document.querySelector('dialog[open]'))return
   if(data.error)throw Error(data.error)
   for(const name of data.names)offer(name,parts[0])
   if(data.names.length)return editorList('Complete SQL',[...choices.values()],'No matching column for this alias.')
  }catch{if(doc===active)$('status').textContent='Alias lookup failed. Check the loaded schema.';return}
 }
 for(const [owner,table,column] of catalog?.rows||[]){
  if(![owner,table,column].every(x=>/^[A-Z][A-Z0-9_$#]*$/.test(x)))continue
  if(!parts.length){
   offer(owner+'.'+table,'Table / view',table)
   offer(owner+'.'+table,'Table / view')
  }
  if(parts.length===1&&parts[0]===owner)offer(table,owner)
  if(!relation&&(!parts.length||parts.join('.')===table||parts.join('.')===owner+'.'+table))offer(column,owner+'.'+table)
 }
 editorList('Complete SQL',[...choices.values()],catalog?'No matching table or column in this scope.':'Import Data → Load Sample Schema or import a schema first.')
}
$('completeSQL').onclick=completeSQL
q.addEventListener('keydown',e=>{if(e.ctrlKey&&e.code==='Space'){e.preventDefault();completeSQL()}})
function localOffsets(text,rows){
 const result=[]
 let point=0,index=0
 for(const row of rows){
  while(point<row.start&&index<text.length){index+=text.codePointAt(index)>65535?2:1;point++}
  result.push({...row,start:index,end:index+row.end-row.start})
 }
 return result
}
async function inspectName(text,start,replacement){
 const offset=Array.from(text.slice(0,start)).length
 const response=await localPost(JSON.stringify({action:'identifier',sql:text,offset,replacement}))
 const data=await response.json()
 if(data.error)throw Error(data.error)
 data.rows=localOffsets(text,data.rows)
 return data
}
let markTimer,markVersion=0
function markSelection(){
 clearTimeout(markTimer)
 const version=++markVersion
 if(!window.CSS?.highlights||!window.Highlight)return
 CSS.highlights.delete('oralens')
 const start=q.selectionStart,end=q.selectionEnd,text=q.value
 if(end<=start||end-start>128||!/^[a-z][a-z0-9_$#]*$/i.test(text.slice(start,end)))return
 markTimer=setTimeout(async()=>{
  try{
   const data=await inspectName(text,start)
   if(version!==markVersion||q.value!==text||data.name!==text.slice(start,end).toUpperCase())return
   const walker=document.createTreeWalker(paint,NodeFilter.SHOW_TEXT),marks=new Highlight()
   let node=walker.nextNode(),base=0
   for(const r of data.rows){
    while(node&&base+node.length<=r.start){base+=node.length;node=walker.nextNode()}
    if(!node||r.end>base+node.length)continue
    const range=document.createRange()
    range.setStart(node,r.start-base);range.setEnd(node,r.end-base);marks.add(range)
   }
   CSS.highlights.set('oralens',marks)
  }catch{CSS.highlights.delete('oralens')}
 },120)
}
q.addEventListener('select',markSelection)
q.addEventListener('keyup',markSelection)
q.addEventListener('click',markSelection)
function rememberPosition(){
 const stack=active.locations||(active.locations=[])
 stack.push([q.selectionStart,q.selectionEnd])
 if(stack.length>50)stack.shift()
 $('backBtn').disabled=false
}
$('backBtn').onclick=()=>{
 const location=active.locations?.pop()
 if(location)revealOffset(...location)
 $('backBtn').disabled=!active.locations?.length
}
$('referencesBtn').onclick=async()=>{
 const text=q.value,doc=active,start=q.selectionStart
 try{
  const data=await inspectName(text,start)
  if(doc!==active||text!==q.value||document.querySelector('dialog[open]'))return
  const lines=text.split('\n')
  const entries=data.rows.map(r=>({
   label:'L'+r.line+' · Col '+r.column+' · '+lines[r.line-1].trim().slice(0,130),
   use:()=>{rememberPosition();revealOffset(r.start,r.end)}
  }))
  editorList(data.name+' · '+data.total+' matches'+(data.total>entries.length?' (first 2000)':''),entries,'No matches.')
 }catch(e){$('status').textContent=e.message}
}
$('undoLocal').onclick=()=>{
 const undo=active.renameUndo
 if(!undo||q.value!==undo.after)return
 q.setRangeText(undo.before,0,q.value.length,'start')
 q.oninput();active.dirty=undo.dirty;tabs();revealOffset(undo.start,undo.start)
}
$('definitionBtn').onclick=async()=>{
 const text=q.value,doc=active,start=q.selectionStart
 try{
  const data=await inspectName(text,start)
  if(doc!==active||text!==q.value||document.querySelector('dialog[open]'))return
  const entries=data.definitions.map(d=>({label:d.kind+' · '+data.name+' · L'+d.line,use:()=>{rememberPosition();jump(d.line,d.column)}}))
  if(entries.length===1)entries[0].use()
  else editorList('Definitions',entries,'No supported declaration in this document.')
 }catch(e){$('status').textContent=e.message}
}
$('renameBtn').onclick=()=>{
 const box=$('renameBox'),preview=$('renamePreview'),input=$('newLocal'),apply=$('applyLocal')
 const doc=active,text=q.value,start=q.selectionStart
 let next=null,revision=0
 input.oninput=()=>{revision++;next=null;apply.disabled=true;preview.textContent=''}
 input.value='';input.oninput()
 $('previewLocal').onclick=async()=>{
  input.oninput()
  const id=revision
  try{
   const data=await inspectName(text,start,input.value.trim())
   if(revision!==id||!box.open)return
   const parts=[],lines=new Set()
   let pos=0
   for(const row of data.rows){
    parts.push(text.slice(pos,row.start),data.replacement);pos=row.end;lines.add(row.line)
   }
   parts.push(text.slice(pos));next=parts.join('')
   const before=text.split('\n'),after=next.split('\n')
   preview.textContent=data.total+' occurrences · '+data.name+' → '+data.replacement+'\n'+[...lines].map(i=>'L'+i+'  − '+before[i-1]+'\n    + '+after[i-1]).join('\n')
   apply.disabled=false
  }catch(e){if(id===revision)preview.textContent=e.message}
 }
 apply.onclick=()=>{
  if(next===null||doc!==active||text!==q.value)return
  const undo={before:text,after:next,dirty:doc.dirty,start}
  box.close();q.setRangeText(next,0,text.length,'start');q.oninput()
  doc.renameUndo=undo;$('undoLocal').disabled=false;q.focus()
 }
 $('cancelLocal').onclick=()=>box.close()
 box.showModal();input.focus()
}
function outlineSQL(text){
 const tokens=[],entries=[]
 const re=/--[^\n]*|\/\*[\s\S]*?(?:\*\/|$)|(?:n?q)'([^\s])|"(?:[^"]|"")*(?:"|$)|'(?:[^']|'')*(?:'|$)|[a-z0-9_$#]+|[^\s]/gi
 let m,line=1,pos=0
 while((m=re.exec(text))){
  if(m[1]){
   const end=text.indexOf(({'[':']','(':')','{':'}','<':'>'}[m[1]]||m[1])+"'",re.lastIndex)
   if(end<0)break
   re.lastIndex=end+2;continue
  }
  if(/^(--|\/\*|')/.test(m[0]))continue
  while(pos<m.index)if(text[pos++]==='\n')line++
  tokens.push({word:m[0].toUpperCase(),raw:m[0],start:m.index,line})
 }
 let depth=0
 for(let i=0;i<tokens.length;i++){
  const t=tokens[i],next=tokens[i+1],word=t.word
  if(word==='(')depth++
  if(word===')')depth=Math.max(0,depth-1)
  let label=''
  if(['SELECT','INSERT','MERGE','UPDATE','DELETE'].includes(word))label=word
  if(['FUNCTION','PROCEDURE'].includes(word)&&next&&/^[A-Z_"]/.test(next.word)){
   label=word+' '+next.raw
   if(tokens[i+2]?.word==='.')label+='.'+(tokens[i+3]?.raw||'')
  }
  if(['WITH',','].includes(tokens[i-1]?.word)&&next?.word==='AS'&&tokens[i+2]?.word==='(')label='CTE '+t.raw
  if(label)entries.push({label:'L'+t.line+' · '+(depth?'↳ '.repeat(Math.min(depth,6)):'')+label,use:()=>revealOffset(t.start,t.start+t.raw.length)})
 }
 return entries
}
$('outlineSQL').onclick=()=>editorList('SQL outline',outlineSQL(q.value),'No statements or declarations found.')
function adjustMarks(){
 const marks=active.marks
 if(marks.size){
  const old=active.text.split('\n'),now=q.value.split('\n')
  let first=0,tail=0
  while(first<old.length&&old[first]===now[first])first++
  while(tail<Math.min(old.length,now.length)-first&&old[old.length-tail-1]===now[now.length-tail-1])tail++
  const moved=new Set()
  for(const i of marks){
   if(i>=old.length-tail)moved.add(i+now.length-old.length)
   else if(i<first||i<now.length-tail)moved.add(i)
  }
  active.marks=moved
 }
 active.text=q.value
}
function lineLabel(i){return (active.marks.has(i)?'•':'')+(i+1)}
function currentLine(){return q.value.slice(0,q.selectionStart).split('\n').length-1}
function toggleMark(){
 const i=currentLine(),marks=active.marks
 if(marks.has(i))marks.delete(i)
 else marks.add(i)
 layout();q.focus()
}
$('bookmarks').onclick=()=>{
 const rows=q.value.split('\n'),i=currentLine()
 const entries=[{label:(active.marks.has(i)?'Remove':'Add')+' bookmark on line '+(i+1),use:toggleMark}]
 for(const n of [...active.marks].sort((a,b)=>a-b)){
  entries.push({label:'L'+(n+1)+' · '+rows[n].trim().slice(0,100),use:()=>jump(n+1,1)})
 }
 editorList('Bookmarks',entries,'No bookmarks.')
}
q.addEventListener('keydown',e=>{
 if(e.key!=='F2')return
 e.preventDefault()
 if(e.ctrlKey||e.metaKey)return toggleMark()
 const sorted=[...active.marks].sort((a,b)=>a-b)
 if(!sorted.length)return
 if(e.shiftKey)sorted.reverse()
 const line=currentLine()
 jump(1+(sorted.find(n=>e.shiftKey?n<line:n>line)??sorted[0]),1)
})
const dynamicDialog=$('dynamicDialog'),dynamicContent=$('dynamicContent')
let dynamicRequest=0
function clearDynamic(){
 dynamicRequest++
 $('staticBindings').replaceChildren()
 $('dynamicSimulation').hidden=true
 $('dynamicFields').replaceChildren()
 $('simulationResult').replaceChildren()
 $('simulateSQL').onclick=null
 dynamicContent.replaceChildren()
 $('dynamicNote').textContent=''
}
dynamicDialog.onclose=clearDynamic
$('dynamicClose').onclick=()=>{clearDynamic();dynamicDialog.close()}
function paintTemplate(parts){
 dynamicContent.replaceChildren()
 for(const part of parts){
  if(part.parameter)dynamicContent.append(el('mark','{{'+part.parameter+'}}'))
  else dynamicContent.append(part.text)
 }
}
function showBindings(output,bindings){
 if(!bindings)return
 for(const [label,group] of [['USING',bindings],['RETURNING INTO',bindings.returning]]){
  if(!group)continue
  const {positions,arguments:args,rows}=group
  const delta=positions-args
  const title=delta>0?'Missing arguments: '+delta:delta<0?'Extra arguments: '+(-delta):'Bind counts match'
  output.append(el('div',label+' · '+title+' · '+positions+' positions · '+args+' arguments',delta?'notice':'note'))
  if(!rows.length)continue
  const panel=el('details','')
  panel.open=delta!==0
  panel.append(el('summary','Position map · original source'+(Math.max(positions,args)>rows.length?' (first 100)':'')))
  for(const {position,name,target} of rows){
   const location=target?'L'+target[0]+' · Col '+target[1]:'missing argument'
   panel.append(el('div','#'+position+'  '+(name||'no placeholder')+' → '+location,name&&target?'note':'notice'))
  }
  output.append(panel)
 }
}
function configureSimulation(parts,index,doc,sql){
 const fields=$('dynamicFields'),names=[...new Set(parts.filter(p=>p.parameter).map(p=>p.parameter))]
 if(!names.length)return
 $('dynamicSimulation').hidden=false
 const controls=names.map(name=>{
  const label=el('label',name+' '),input=el('input','')
  input.maxLength=1024;input.autocomplete='off';input.spellcheck=false
  input.oninput=()=>{
   dynamicRequest++
   paintTemplate(parts)
   $('simulationResult').textContent=''
   $('simulateSQL').disabled=controls.some(c=>!c.input.value.length)
  }
  label.append(input);fields.append(label)
  return {name,input}
 })
 $('simulateSQL').disabled=true
 $('simulateSQL').onclick=async()=>{
  const id=++dynamicRequest,values=Object.fromEntries(controls.map(c=>[c.name,c.input.value]))
  const output=$('simulationResult')
  output.textContent='Reviewing sample…'
  try{
   const payload={...catalog?.payload,action:'dynamic_simulate',index,sql,values}
   const r=await localPost(JSON.stringify(payload)),data=await r.json()
   if(id!==dynamicRequest||!dynamicDialog.open||doc!==active||sql!==q.value)return
   if(data.error)throw Error(data.error)
   dynamicContent.textContent=data.text
   output.replaceChildren(el('strong','Simulation only · '+data.total+' findings · Positions refer to this preview'))
   showBindings(output,data.bindings)
   for(const f of data.findings)output.append(el('div','L'+f.line+' · Col '+f.column+' · '+f.code+' · '+f.message))
   if(data.total>data.findings.length)output.append(el('div','Showing first 100 findings.'))
  }catch(e){if(id===dynamicRequest)output.textContent=e.message}
 }
}
async function previewDynamic(index,site){
 clearDynamic()
 const id=dynamicRequest,doc=active,sql=q.value
 $('dynamicTitle').textContent='Dynamic SQL · '+site.kind+(site.branch?' · '+site.branch:'')+' · L'+site.line
 $('dynamicNote').textContent='Loading…'
 dynamicDialog.showModal()
 try{
  const result=await localPost(JSON.stringify({action:'dynamic_preview',index,sql}))
  const data=await result.json()
  if(id!==dynamicRequest||!dynamicDialog.open||doc!==active||sql!==q.value)return
  if(data.error)throw Error(data.error)
  paintTemplate(data.parts)
  showBindings($('staticBindings'),data.bindings)
  configureSimulation(data.parts,index,doc,sql)
  $('dynamicNote').textContent=site.status==='Partial'?'Partial template · Test values affect only this preview.':'Recovered text · No SQL execution'
 }catch(e){if(id===dynamicRequest)$('dynamicNote').textContent=e.message}
}
$('run').onclick=run
q.onkeydown=e=>{if((e.metaKey||e.ctrlKey)&&e.key==='Enter'){e.preventDefault();run()}}
addDoc('Example.sql',q.value);run()
