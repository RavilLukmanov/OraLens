const assert = require('node:assert/strict');
const {offset,review}=require('../vscode/bridge');
assert.equal(offset('😀x',2),2);
assert.throws(()=>review('x','./python',()=>{}));
assert.throws(()=>review('x'.repeat(1000001),'',()=>{}));
for(const [sql,expected] of [['SELECT 1 FROM dual WHERE 1 = NULL;',true],['SELECT 1 FROM dual WHERE 1 IS NULL;',false]]){
 review(sql,process.env.ORALENS_PYTHON,(err,rows)=>{
   assert.ifError(err);
   assert.equal(rows.some(r=>r.code==='OL005'),expected);
   console.log('Passed',expected);
 });
}
