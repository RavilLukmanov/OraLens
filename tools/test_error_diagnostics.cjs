'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const script=fs.readFileSync(path.join(__dirname,'../web/error-diagnostics.js'),'utf8');
const {readErrors,errorLocation,errorExtra,errorChecks}=vm.runInNewContext(script+'\n;({readErrors,errorLocation,errorExtra,errorChecks})');
const plain=x=>JSON.parse(JSON.stringify(x));
const cases=[
 ['ORA-06550: line 2, column 3:\nPLS-00103: unexpected token',['ORA-06550','PLS-00103'],2,3],
 ['ORA-06550: line 2, column 3: PLS-00103: unexpected token',['ORA-06550','PLS-00103'],2,3],
 ['ORA-06550: line 6, column 8:\nPL/SQL: ORA-00904: invalid identifier',['ORA-06550','ORA-00904'],6,8],
 ['Error: PL/SQL: ORA-00904: invalid identifier\r\nLine: 10\r\nColumn: 9\r\nText: example',['ORA-00904'],10,9],
 ['Compilation errors for PROCEDURE APP.P\nError: PLS-396: wrong count\nLine: 11\nColumn: 2',['PLS-00396'],11,2],
 ['(1, 8) ORA-00904: invalid identifier',['ORA-00904'],1,8],
 ['PLS-396: строка 1, столбец 3',['PLS-00396'],1,3],
 ['Error: PLS-00306: wrong arguments\nLine: 5\nError: PL/SQL: Statement ignored\nLine: 99\nError: PLS-00103: token',['PLS-00306','PLS-00103'],undefined,undefined],
 ['ORA-01722: invalid number\nORA-03302: (ORA-01722 details) invalid string value: ORA-12345',['ORA-01722','ORA-03302'],undefined,undefined],
 ['ORA-20001: message containing PLS-00103',['ORA-20001'],undefined,undefined],
 ['ORA-06502: character to number conversion error\rORA-06512: at "APP.P", line 3',['ORA-06502','ORA-06512'],3,1],
 ['ORA-06512: at line 7',['ORA-06512'],7,1],
 ['ORA-04088: error during execution of trigger \'APP.TRG\'',['ORA-04088'],undefined,undefined],
 ['ORA-00904: invalid identifier\nLine: 0\nColumn: 999999999999999999999',['ORA-00904'],undefined,undefined],
 ['SQL text: SELECT \'ORA-01722\' FROM dual',[],undefined,undefined],
];
for(const [log,codes,line,col] of cases){
 const result=readErrors(log);
 assert.deepEqual(plain(result.map(e=>e.code)),codes,log);
 assert.equal(result.at(-1)?.line,line,log);assert.equal(result.at(-1)?.col,col,log);
}
const e=readErrors('ORA-06502: buffer too small\nORA-06512: at "APP.P", line 3');
assert.equal(e[0].role,'cause');assert.equal(e[1].role,'frame');assert.equal(e[1].object,'APP.P');
assert.match(errorExtra(e[0])[1],/OUT parameter/);
assert.match(errorExtra(readErrors('ORA-20001: example')[0])[1],/RAISE_APPLICATION_ERROR/);
assert.equal(errorExtra(readErrors('ORA-06502: generic')[0]),null);
assert.equal(readErrors('ORA-01722: invalid number\nORA-03302: ORA-01722 details')[1].role,'detail');
const source='create or replace procedure app.p is\nbegin\n  null;\nend;\n/';
assert.equal(errorLocation(e[1],source).line,2);
assert.equal(errorLocation(e[1],source.replace('app.p','app.q')).reason,'object');
assert.equal(errorLocation(e[1],source.replace('app.p','p')).reason,'object');
assert.equal(errorLocation(e[1],source.replace('procedure','package')).reason,'object');
assert.equal(errorLocation({...e[1],line:7},source).reason,'outside');
assert.equal(errorLocation(e[1],'\n'+source).line,3);
assert.equal(errorLocation(readErrors('ORA-06512: at line 3')[0],source).reason,'anonymous');
assert.equal(errorLocation(readErrors('(1, 3) ORA-00904: test')[0],'😀xy').at,3);
assert.equal(errorLocation(readErrors('(1, 999) ORA-00904: test')[0],'select x').reason,'outside');
assert.equal(readErrors(Array(105).fill('ORA-00904: test').join('\n')).length,100);
assert.match(errorChecks(e[1])[0],/FROM all_source/);
assert.doesNotMatch(errorChecks(e[1])[0],/APP\.P/);
assert.match(errorChecks(readErrors('PLS-00306: example')[0])[0],/subprogram_id/);
for(const [kind,name] of [['PACKAGE BODY','APP.PKG'],['FUNCTION','APP.F'],['PROCEDURE','APP.P']]){
 const error=readErrors('Compilation errors for '+kind+' '+name+'\nError: PLS-00306: wrong arguments\nLine: 3\nColumn: 2')[0];
 assert.equal(error.kind,kind);assert.equal(error.object,name);
 assert.ok(errorChecks(error).some(q=>q.includes('FROM all_errors')));
}
assert.ok(errorChecks(readErrors('ORA-01861: date mismatch')[0]).some(q=>q.includes('NLS_CALENDAR')));
assert.match(errorExtra(readErrors('ORA-01008: not all variables bound')[0])[1],/Repeated names/);
console.log('Error diagnostics: log formats, roles, metadata templates and source mapping passed');

assert.ok(errorChecks(readErrors('ORA-01722: invalid number')[0]).some(q=>q.includes('all_tab_columns')));
