const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const source = fs.readFileSync(path.join(__dirname,'..','desktop.html'),'utf8')
const start = source.indexOf('function rememberPosition()')
const end = source.indexOf("$('definitionBtn').onclick",start)
assert(start >= 0 && end > start)
const controls = {}
const first = {}
let position
const q = {selectionStart:2, selectionEnd:4, value:'renamed',
  setRangeText(value){this.value=value},oninput(){first.renameUndo=null}}
const ctx = {active:first,q,tabs(){},revealOffset(a,b){position=[a,b]},
  $:id=>controls[id]??={}}
require('node:vm').runInNewContext(source.slice(start,end),ctx)
ctx.rememberPosition()
ctx.active={}
controls.backBtn.onclick()
assert.equal(position,undefined)
ctx.active=first
controls.backBtn.onclick()
assert.deepEqual(position,[2,4])
for(let i=0;i<60;i++)ctx.rememberPosition()
assert.equal(first.locations.length,50)
first.renameUndo={before:'original',after:'renamed',dirty:false,start:3}
ctx.active={}
controls.undoLocal.onclick()
assert.equal(q.value,'renamed')
ctx.active=first
q.value='newer'
controls.undoLocal.onclick()
assert.equal(q.value,'newer')
q.value='renamed'
controls.undoLocal.onclick()
assert.equal(q.value,'original')
assert.deepEqual(position,[3,3])
