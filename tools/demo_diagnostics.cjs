'use strict';
// Use the shipped rule sources with fixed, public examples. Never run SQL.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const src=['sql-tokenizer','review-engine','error-diagnostics','diagnostic-evidence']
 .map(n=>fs.readFileSync(path.join(__dirname,'..','web',n+'.js'),'utf8')).join('\n');
const {rankedEvidence,tokenize,readErrors}=vm.runInNewContext(src+'\n;({rankedEvidence,tokenize,readErrors})');
const examples=[
 ['ORA-01722','number',"select to_number('A12') from dual","select to_number('12') from dual"],
 ['ORA-06502','assign-length',"declare v varchar2(2); begin v:='ABC'; end;","declare v varchar2(3); begin v:='ABC'; end;"],
 ['ORA-01790','union-type',"select 1 from dual union all select 'X' from dual","select '1' from dual union all select 'X' from dual"],
 ['ORA-01008','binds',"declare n number; begin execute immediate 'select :x from dual' into n; end;","declare n number; begin execute immediate 'select :x from dual' into n using 1; end;"]
];
for(const [code,key,before,after] of examples){
 const hits=sql=>rankedEvidence(sql,readErrors(code+': example'),tokenize(sql)).findings.filter(h=>h.relevant&&h.k===key);
 const [hit]=hits(before);
 assert.ok(hit,code);
 assert.equal(hits(after).length,0,code);
 console.log('\n'+code+'  '+before+'\n'+' '.repeat(code.length+2+hit.token.at)+'^ '+hit.en+' '+hit.detail+'\nControl  '+after);
}
