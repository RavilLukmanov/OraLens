// Optional DOM test for a trusted checkout. See CONTRIBUTING.md.
const {JSDOM}=require('jsdom'),assert=require('node:assert/strict')
const {execFileSync}=require('node:child_process'),fs=require('node:fs')
const html=fs.readFileSync('desktop.html','utf8')
let saved
const app=new JSDOM(html,{url:'http://127.0.0.1/',runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){
 w.HTMLElement.prototype.scrollIntoView=()=>{}
 w.Range.prototype.getBoundingClientRect=()=>({top:0,left:0})
 w.ResizeObserver=class{observe(){}}
 w.fetch=async(_,o)=>({json:async()=>JSON.parse(execFileSync(process.env.PYTHON||'python3',['-c','import desktop,json,sys; print(json.dumps(desktop.review(json.load(sys.stdin))))'],{input:o.body,encoding:'utf8'}))})
 w.URL.createObjectURL=blob=>{saved=blob;return 'blob:test'}
 w.HTMLAnchorElement.prototype.click=()=>{}
}})
const w=app.window,$=s=>w.document.querySelector(s),tick=()=>new Promise(r=>setTimeout(r,15))
async function run(sql){
 $('#sql').value=sql;$('#sql').dispatchEvent(new w.Event('input'))
 assert.equal($('#export').disabled,true)
 $('#run').click();await tick()
}
;(async()=>{
 await tick()
 assert.equal($('#items').children.length,2)
 await run('delete from t;\n'+'select 1 from t where x>5 and x>1;\n'.repeat(103))
 $('[data-level=review]').click()
 assert.equal($('#items').children.length,100)
 $('#findingForward').click()
 assert.equal($('#items').children.length,3)
 $('[data-level=warning]').click()
 assert.equal($('#items').children.length,1)
 $('.issue').click()
 assert.equal($('#sql').selectionStart,0)
 console.log('Severity, pagination and selection passed')
 assert.equal($('#count').textContent,'1 of 104')
 assert.equal($('#ruleFilter').options[1].value,'OL023')
 $('#ruleFilter').value='OL023';$('#ruleFilter').dispatchEvent(new w.Event('change'))
 assert.equal($('#items').children.length,0)
 $('[data-level=all]').click()
 assert.equal($('#count').textContent,'103 of 104')
 assert.equal($('.healthMeta').children[0].textContent,'1 warning')
 await run('select 1 from dual;')
 assert.equal($('#count').textContent,'0 of 0')
 assert.equal($('#ruleFilter').disabled,true)
 console.log('Dashboard, filter intersection and empty state passed')
 await run('delete from private_table; -- confidential_text\n'+'select 1 from t where x>5 and x>1;\n'.repeat(103))
 $('[data-level=warning]').click()
 $('#exportHtml').click()
 const text=await new Promise(resolve=>{const reader=new w.FileReader();reader.onload=()=>resolve(reader.result);reader.readAsText(saved)})
 assert(!text.includes('private_table')&&!text.includes('confidential_text')&&!text.includes('oralens-session'))
 assert(text.includes("default-src 'none'"))
 assert(!text.includes('Unrestricted data change. Every target row'))
 const output=new JSDOM(text,{runScripts:'dangerously',beforeParse(win){win.HTMLElement.prototype.scrollIntoView=()=>{}}})
 const report=output.window.document
 assert.equal(report.querySelectorAll('article').length,100)
 report.querySelector('#next').click()
 assert.equal(report.querySelectorAll('article').length,4)
 const level=report.querySelector('#level');level.value='1';level.onchange()
 assert.equal(report.querySelectorAll('article').length,1)
 assert(report.querySelector('article').textContent.includes('OL026'))
 const rule=report.querySelector('#rule');rule.value='OL023';rule.onchange()
 assert.equal(report.querySelectorAll('article').length,0)
 output.window.close()
 $('#sql').dispatchEvent(new w.Event('input'))
 assert($('#exportHtml').disabled)
 console.log('Offline report, privacy, pagination and stale report invalidation passed')
 w.HTMLDialogElement.prototype.showModal=function(){this.open=true}
 w.HTMLDialogElement.prototype.close=function(){this.open=false}
 const input=(id,value)=>{const node=$(id);node.value=value;node.dispatchEvent(new w.Event('input'))}
 input('#sql','😀 a.b A.B axb')
 $('#findOpen').click();input('#needle','a.b');$('#nextHit').click()
 assert.equal($('#searchStatus').textContent,'1 of 2')
 assert.equal($('#sql').selectionStart,3)
 $('#prevHit').click();assert.equal($('#sql').selectionStart,7)
 input('#substitute','$1');$('#allChanges').click()
 assert.equal($('#sql').value,'😀 $1 $1 axb')
 assert($('#oneChange').disabled)
 $('#useRegex').click()
 w.URL.revokeObjectURL=()=>{}
 w.Worker=class{
  postMessage(data){
   const reader=new w.FileReader()
   reader.onload=()=>{
    if(this.closed)return
    this.thread=new (require('node:worker_threads').Worker)(
     "const {parentPort}=require('node:worker_threads');global.self={postMessage:m=>parentPort.postMessage(m)};parentPort.on('message',data=>self.onmessage({data}));"+reader.result,{eval:true})
    this.thread.on('message',data=>this.onmessage({data}))
    this.thread.postMessage(data)
   }
   reader.readAsText(saved)
  }
  terminate(){this.closed=true;this.thread?.terminate()}
 }
 async function search(pattern,status){
  input('#needle',pattern);$('#nextHit').click()
  for(let i=0;i<120&&$('#searchStatus').textContent==='Searching…';i++)await tick()
  assert.equal($('#searchStatus').textContent,status)
 }
 await search('[','Invalid regular expression.')
 await search('^','Zero-length matches are unsupported.')
 await search('a.b','1 of 1')
 $('#oneChange').click();assert.equal($('#sql').value,'😀 $1 $1 $1')
 input('#sql','a'.repeat(60)+'!')
 await search('(a+)+$','Regex timed out.')
 $('#hideFind').click()
 console.log('Search, literal replacements, worker errors and timeout passed')
 input('#sql','select old from dual')
 $('#sql').setSelectionRange(7,10)
 $('#snippetsOpen').click()
 assert($('#removeSnippet').disabled)
 input('#snippetSQL','42');input('#snippetName','Answer');$('#saveSnippet').click()
 assert.equal($('#snippetPick').options.length,5)
 $('#insertSnippet').click();assert.equal($('#sql').value,'select 42 from dual')
 $('#snippetsOpen').click();$('#exportSnippets').click()
 const json=await new Promise(resolve=>{const r=new w.FileReader();r.onload=()=>resolve(r.result);r.readAsText(saved)})
 assert.deepEqual(JSON.parse(json),[{name:'Answer',sql:'42'}])
 w.confirm=()=>true;$('#removeSnippet').click()
 const load=()=>$('#importSnippets').onchange({target:{files:[{size:json.length,text:async()=>json}]}})
 await load();await load()
 assert.equal($('#snippetPick').options.length,5)
 assert.match($('#snippetMessage').textContent,/rejected/)
 $('#tabSnippet').click();assert.equal($('#sql').value,'42')
 console.log('Snippet selection, export, removal, import and duplicate rejection passed')
 $('#completeSQL').click();assert.match($('#choiceStatus').textContent,/Import Data/);$('#editorCancel').click()
 w.changeCatalog({name:'Demo',rows:[['DEMO','BOOKS','TITLE','VARCHAR2','Y'],['DEMO','AUTHORS','ID','NUMBER','N']]})
 input('#sql','select demo.books.ti from dual');$('#sql').setSelectionRange(20,20)
 $('#completeSQL').click();assert.equal($('#editorChoices').children.length,1)
 $('#editorChoices button').click();assert.equal($('#sql').value,'select demo.books.TITLE from dual')
 input('#sql','from demo.bo');$('#completeSQL').click();$('#editorChoices button').click()
 assert.equal($('#sql').value,'from demo.BOOKS')
 w.changeCatalog(null)
 console.log('Schema completion passed')
})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>w.close())
