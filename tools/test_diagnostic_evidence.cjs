'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const root=path.join(__dirname,'..');
const code=['sql-tokenizer','review-engine','error-diagnostics','diagnostic-evidence'].map(n=>fs.readFileSync(path.join(root,'web',n+'.js'),'utf8')).join('\n');
const {inspectStatement,rankedEvidence,tokenize,readErrors,errorChecks}=vm.runInNewContext(code+'\n;({inspectStatement,rankedEvidence,tokenize,readErrors,errorChecks})');
const scan=s=>inspectStatement(s,tokenize(s));
const cases=[
 ["begin execute immediate 'delete from t where id=:x or id=:x' using 1; end;",'binds'],
 ["begin execute immediate 'delete from t where id=:x or id=:x' using 1,2; end;",null],
 ["begin execute immediate 'begin p(:x,:x); end;' using 1; end;",null],
 ["begin execute immediate 'begin p(:x,:y); end;' using 1; end;",'binds'],
 ["begin execute immediate q'[select a, from t]'; end;",'dynamic-syntax'],
 ["begin execute immediate 'select a, '||'from t'; end;",'dynamic-syntax'],
 ["begin execute immediate v_sql using 1; end;",'dynamic-unknown'],
 ["begin execute immediate 'select x from t where id=:x' into n using 1; end;",null],
 ["begin execute immediate 'update t set x=1 returning id into :x' returning into n; end;",null],
 ["begin execute immediate 'delete from t where x='':ignored''' ; end;",null],
 ['insert into t(a,b) select nvl(a,b) from src;','insert'],
 ['insert into app.t(a,b) select a from src;','insert'],
 ['insert into t(a,b) values(1);','insert'],
 ['insert into t(a,b) select * from src;',null],
 ['insert into t(a,b) select q.* from src q;',null],
 ['insert into t(a,b) select a*b,c from src;',null],
 ['insert into t(a,b) select case when x=1 then a else b end,c from src;',null],
 ['select a,b into x from t;','into'],
 ['select a,b into x,y from t;',null],
 ['select a,b bulk collect into x,y from t;',null],
 ['procedure p(a number, b number default 0) is begin p(); end;','args'],
 ['procedure p(a number, b number default 0) is begin p(1); end;',null],
 ['procedure p(a number, b number) is begin p(b=>2,a=>1); end;',null],
 ['procedure p(a number, b number) is begin p(a=>1,c=>2); end;','args'],
 ['procedure p(a number) is begin p(1,2); end;','args'],
 ['procedure p(a number) is begin other.p(1,2); end;',null],
 ["procedure p(a number) is begin p('abc'); end;",'args-type'],
 ["procedure p(a out number) is begin p(1); end;",'args-out'],
 ["procedure p(a out varchar2) is begin p('x'); end;",'args-out'],
 ['procedure p(a out number) is begin p(v); end;',null],
 ["select case when x=1 then 1 else 'a' end from t;",'mixed'],
 ["select nvl(1,'x') from t;",'mixed'],
 ["select coalesce(null,2,'x') from t;",'mixed'],
 ["select nvl2(x,'a','b') from t;",null],
 ["select nvl(1,null) from t;",null],
 ["select to_number('A123') from dual;",'number'],
 ["select to_number('1E3') from dual;",null],
 ["select to_number(code) from t;",'number'],
 ["select * from t where '001' = 1;",'conversion'],
 ["select * from t where code=123;",'conversion-unknown'],
 ["select to_date('29.02.2025','dd.mm.yyyy') from dual;",'date'],
 ["select to_date('29.02.2024','dd.mm.yyyy') from dual;",null],
 ["select to_date('2024-01-01 24:10:00','yyyy-mm-dd hh24:mi:ss') from dual;",'date'],
 ["select to_timestamp('2024-01-01 23:59:59','yyyy-mm-dd hh24:mi:ss') from dual;",null],
 ["select to_date(x) from t;",'date-nls'],
 ["select to_date('','dd.mm.yyyy') from dual;",null],
 ["select to_date('01.02.24','dd.mm.rr') from dual;",null],
 ["select to_date('31.02.2024','dd.mm.rrrr') from dual;",'date'],
 ["select to_date('29.02.00','dd.mm.rr') from dual;",null],
 ["select date '2025-02-29' from dual;",'date'],
 ["select date '2024-02-29' from dual;",null],
 ["update t set x='1' where id=:p;",null],
 ["update t set x=1 where id=:p;",null],
 ['begin null; exception when others then null; end;','exception'],
 ['begin null; exception when others then raise; end;',null],
 ["begin raise_application_error(-20001,'demo'); end;",'exception-stack'],
 ["begin raise_application_error(-20001,'demo',true); end;",null],
 ["begin raise_application_error(-20001,'demo',false); end;",'exception-stack']
,
 ["begin execute immediate 'with function f return number is begin return 1; end; select f() from dual' into v; end;",null],
 ['select from books','missing-expression'],
 ['select distinct from books','missing-expression'],
 ['grant select, insert, update on books to demo_user',null],
 ['revoke select, delete on books from demo_user',null],
 ['select , insert, update',null],
 ['select id, from books','missing-expression'],
 ['select id from books where','missing-expression'],
 ['select id from books where id=','missing-expression'],
 ['select id from books where id in ()','missing-expression'],
 ['select id from books where id=1 and','missing-expression'],
 ['select id from books group by','missing-expression'],
 ['select id from books order by','missing-expression'],
 ['select id from books limit 10','unexpected-clause'],
 ['select limit from books',null],
 ['select id from books fetch first 10 rows only',null],
 ["select 'SELECT FROM' from dual",null],
 ['select coalesce(id,0) from books',null],
 ["select to_number('???') from dual",'number'],
 ["select to_number('1e-3') from dual",null],
 ["select nvl(1,'') from dual",null],
 ["select * from books where (1) = ('abc')",'conversion'],
 ["select * from books where 1 = b.book_id",'conversion-unknown'],
 ["select * from books where :p=1",null],
 ["select * from books where 'abc'||title=1",null],
 ["select * from books where title=1+2",null],
 ["select * from books where title=1e2",'conversion-unknown'],
 ["begin execute immediate 'select id from books;'; end;",'dynamic-syntax'],
 ["begin execute immediate 'begin null; end;'; end;",null],
 ["begin execute immediate 'select id from books where id=:p' into n;",'binds'],
 ["begin execute immediate 'select id from books where id=:p' into n using 1;",null],
 ["begin open c for 'select id from books where id=:p'; end;",'binds'],
 ["begin open c for 'select id from books where id=:p' using 1; end;",null],
 ["begin open c for v_sql using 1; end;",'dynamic-unknown'],
 ["begin open c for select id from books; end;",null],
 ["begin execute immediate 'select id from t where x=:x' bulk collect into ids using 1; end;",null],
 ["begin execute immediate 'select id from t where x=:x' bulk collect into ids; end;",'binds'],
 ["begin execute immediate 'select id from t where x=:x and y=:y' bulk collect into ids using nvl(a,b); end;",'binds'],
 ["begin execute immediate 'update t set x=:a returning id into :b' using 1 returning into v; end;",null],
 ["begin execute immediate 'update t set x=:a returning id into :b' returning into v; end;",'binds'],
 ["begin execute immediate 'delete from t where id=:a returning id,x into :b,:c' using 1 returning into v; end;",'binds-out'],
 ["begin execute immediate 'delete from t where id=:a returning id,x into :b,:c' using 1 returning bulk collect into ids,xs; end;",null],
 ["begin execute immediate 'insert into t(x) values(:a) returning id into :b' using nvl(a,b) returning into v; end;",null],
 ["begin execute immediate 'update t set x=:a returning id into :b' using 1 returning into rec.id; end;",null],
 ["begin execute immediate 'begin p(:x,:x); end;' using v; end;",null],
 ["begin execute immediate 'delete from t where a=:a; delete from t where b=:b;' using v; end;",'dynamic-syntax'],
 ['update t set x=1 returning id,x into :a','returning-width'],
 ['delete from t returning id into :a,:b','returning-width'],
 ['insert into t(x) values(1) returning id,x into r.id,r.x',null],
 ['delete from t returning id,x into rec',null],
 ['update t set x=1 returning nvl(x,0),id into a,b',null],
 ['update t set x=1 returning id,x bulk collect into a,b;',null],
 ['delete from t returning id,x,y bulk collect into a,b;','returning-width'],
 ['delete from t returning id,x into a(1);',null],
 ['begin update t set x=1 returning id into a,b; end;','returning-width'],
 ["begin execute immediate 'update t set x=1 returning id,x into :a' returning into r.id; end;",'returning-width'],
 ["begin execute immediate 'delete from t returning id,x into :a,:b' returning into r.id; end;",'binds-out'],
 ["begin execute immediate 'delete from t returning id,x into :a,:b' returning into r.id,r.x; end;",null],
 ["begin execute immediate 'begin p(:x,:x); return; end;'; end;",'binds'],
 ["begin execute immediate 'begin p(:x,:x); return; end;' using v; end;",null],
 ['select a,b,c bulk collect into xs,ys from t;', 'into'],
 ['select a,b bulk collect into records from t;', null],
 ['select * bulk collect into xs,ys from t;', null],
 ['select t.* bulk collect into xs,ys from t;', null],
 ['select nvl(a,b),c bulk collect into xs,ys from t;', null],
 ['select a,b into x(1) from t;', null],
 ['declare cursor c is select id from t; begin fetch c into a,b; end;', 'fetch-width'],
 ['declare cursor c is select id,x from t; begin fetch c into a,b; end;', null],
 ['declare cursor c is select id,x from t; begin fetch c into rec; end;', null],
 ['declare cursor c is select * from t; begin fetch c into a,b; end;', null],
 ['declare cursor c is select id,x,y from t; begin fetch c bulk collect into a,b limit 10; end;', 'fetch-width'],
 ['declare cursor c is select id,x from t; begin fetch c bulk collect into a,b limit n; end;', null],
 ['declare cursor c is select id,x from t; begin fetch c bulk collect into rows_tab limit n; end;', null],
 ['declare cursor c(p number) is select nvl(id,p) from t; begin fetch c into a,b; end;', 'fetch-width'],
 ['declare cursor c is select id,x from t; begin fetch c into r.a; end;', 'fetch-width'],
 ['declare cursor c is select id from t; begin fetch other_cursor into a,b; end;', null],
 ['declare cursor c is select id from t; begin null; end; begin fetch c into a,b; end;', null],
 ['declare cursor c is select id from t; begin fetch c into a(1),b; end;', null],
 ['select id from t fetch first 10 rows only',null],
 ...[
  ['open c;', 'cursor-args'],
  ['open c(1);',null],
  ['open c(1,2);',null],
  ['open c(1,2,3);','cursor-args'],
  ['open c(b=>2,a=>1);',null],
  ['open c(b=>2);','cursor-args'],
  ['open c(a=>1,2);','cursor-args'],
  ['open c(1,a=>2);','cursor-args'],
  ['open c(a=>1,z=>2);','cursor-args'],
  ['open c(nvl(x,1));',null],
  ['open c(1); open c(2);','cursor-reopen'],
  ['open c(1); close c; open c(2);',null],
  ['open c(1); close c; fetch c into x;','cursor-closed'],
  ['open c(1); close c; close c;','cursor-closed'],
  ['open c(1); if ok then close c; end if; open c(2);',null],
  ['open c(1); cleanup; open c(2);',null],
  ['open c(1); fetch c into x; close c;',null],
  ['open other(1,2,3);',null]
 ].map(([body,k])=>['declare cursor c(a number,b number default 0) is select id from t; begin '+body+' end;',k]),
 ['declare cursor c is select id from t; begin open c(1); end;', 'cursor-args'],
 ['declare cursor c(a number := 1) is select id from t; begin open c; end;',null],
 ...[
  ["'select a from t' into x,y",'dynamic-width'],
  ["'select nvl(a,b),c,d from t' bulk collect into xs,ys",'dynamic-width'],
  ["'select a,b from t' into rec",null],
  ["'select a,b from t' bulk collect into records",null],
  ["'select t.* from t' into x,y",null],
  ["'select distinct nvl(a,b),c from t' into x,y",null],
  ["'select a from t where id=:1' using v into x",'dynamic-order'],
  ["'select a from t where id=:1' using v bulk collect into xs",'dynamic-order'],
  ["'select a from t' into",'dynamic-empty'],
  ["'select a from t where id=:1' into using v",'dynamic-empty'],
  ["'update t set x=:x' using",'dynamic-empty'],
  ["'update t set x=:x' using null",'dynamic-null'],
  ["'update t set x=:x' using in null",'dynamic-null'],
  ["'update t set x=:x' using in v",null],
  ["'update t set x=:x' using nvl(v,null)",null],
  ["'update t set x=:x' using out v",'dynamic-mode'],
  ["'select a from t where id=:1' into x using in out v",'dynamic-mode'],
  ["'begin p(:v); end;' using out v",null],
  ["'begin p(:v); end;' using in out v",null],
  ["'delete from t' returning into r",'dynamic-return'],
  ["'update t set x=:x' using v returning bulk collect into ids",'dynamic-return'],
  ["'delete from t returning id into :r'", 'dynamic-return'],
  ["'update t set x=:x returning id into :r' using v",'dynamic-return'],
  ["'update t set x=:x returning id into :r' using v returning into r",null]
 ].map(([body,k])=>['begin execute immediate '+body+'; end;',k]),
 ["begin open c for 'select a from t where id=:1' using null; end;",'dynamic-null'],
 ["begin open c for 'select a from t where id=:1' using v; end;",null]
];
for(const [sql,expected] of cases){
 const hits=scan(sql);
 if(expected)assert.ok(hits.some(h=>h.k===expected),sql+' -> '+JSON.stringify(hits));
 else assert.ok(!hits.some(h=>!['conversion-unknown','dynamic-rule'].includes(h.k)),sql+' -> '+JSON.stringify(hits));
 assert.ok(hits.every(x=>x.token.at>=0&&x.token.end<=sql.length&&x.token.at<x.token.end));
}
assert.equal(scan('select a,b into rec from t;').find(h=>h.k==='into').level,'candidate');
assert.equal(scan('select a,b,c into x,y from t;').find(h=>h.k==='into').level,'strong');
assert.ok(!scan(`begin execute immediate 'delete from t where id=:"x"' using 1; end;`).some(h=>h.k==='binds'));
for(const sql of ["select * from books where :p=1","select * from books where title=1+2","select * from books where 'abc'||title=1"]){
 assert.ok(!scan(sql).some(h=>h.k.startsWith('conversion')),sql);
}
assert.ok(!scan("select id from books fetch first 10 rows only").some(h=>h.k==='unexpected-clause'));
assert.ok(!scan('begin if x=1 then null; ===== if x=2 then null; end if; end if; end;').some(h=>h.k==='missing-expression'));
const syntaxSource='select id, from books';
assert.ok(rankedEvidence(syntaxSource,readErrors('ORA-00936: missing expression'),tokenize(syntaxSource)).findings[0].relevant);
const source="select nvl(1,'a'),to_number(code) from t;";
let ranking=rankedEvidence(source,readErrors('ORA-01722: invalid number'),tokenize(source));
assert.ok(ranking.findings[0].relevant);
const sql="create or replace procedure app.q is\nbegin\n  p(1);\nend;";
assert.equal(rankedEvidence(sql,readErrors('ORA-06502: failure\nORA-06512: at "APP.P", line 3'),tokenize(sql)).unverified,true);
assert.equal(rankedEvidence(sql,readErrors('ORA-06502: failure\nORA-06512: at "APP.Q", line 3'),tokenize(sql)).unverified,false);
console.log('Diagnostic evidence: '+cases.length+' synthetic source cases and ranking controls passed');

const twoSides=scan("begin execute immediate 'update t set x=:x returning id,y into :a,:b' returning into v; end;");
assert.equal(twoSides.filter(h=>h.k==='binds').length,1);
assert.equal(twoSides.filter(h=>h.k==='binds-out').length,1);
assert.ok(!scan("begin execute immediate 'delete from t where a=:a; delete from t where b=:b;' using v; end;").some(h=>h.k==='binds'));

const widthSql='delete from t returning id,x into :a';
const widthHit=rankedEvidence(widthSql,readErrors('ORA-00947: not enough values'),tokenize(widthSql)).findings[0];
assert.ok(widthHit.relevant);
assert.equal(widthHit.detail,'2 ≠ 1');
assert.equal(widthHit.token.at,widthSql.indexOf('returning'));

const fetchSql='declare cursor c is select id from t; begin fetch c into x,y; end;';
const fetchHit=rankedEvidence(fetchSql,readErrors('PLS-00394: wrong number of values'),tokenize(fetchSql)).findings[0];
assert.ok(fetchHit.relevant);
assert.equal(fetchHit.detail,'1 ≠ 2');
assert.equal(fetchHit.token.at,fetchSql.indexOf('fetch'));

for(const [body,code,key] of [['open c; open c;','ORA-06511','cursor-reopen'],['close c; fetch c into x;','ORA-01001','cursor-closed']]){
 const src='declare cursor c is select id from t; begin '+body+' end;';
 const hit=rankedEvidence(src,readErrors(code+': cursor'),tokenize(src)).findings[0];
 assert.equal(hit.k,key);
 assert.ok(hit.relevant);
}

for(const [key,code] of [['dynamic-width','ORA-01007'],['dynamic-mode','ORA-06537'],['dynamic-order','PLS-00103'],['dynamic-return','ORA-01008']]){
 const src=cases.find(([,k])=>k===key)[0];
 const hit=rankedEvidence(src,readErrors(code+': dynamic SQL'),tokenize(src)).findings[0];
 assert.equal(hit.k,key);
 assert.ok(hit.relevant);
}

const metadata=[['DEMO','ITEMS','CODE','VARCHAR2(20)','Y'],['DEMO','ITEMS','QTY','NUMBER(9)','N'],['DEMO','ITEMS','TAG','NVARCHAR2','Y']];
const ambiguous=[...metadata,['OTHER','ITEMS','CODE','NUMBER','N']];
const joined=[...metadata,['DEMO','TAGS','CODE','NUMBER','N'],['DEMO','TAGS','LABEL','VARCHAR2','Y']];
const schemaCases=[
 ['with x as (select code from items), y as (select code tag from x) select * from y where tag=1','tag'],
 ['with x(a,b) as (select code,qty from items) select * from x where a=b','a'],
 ['with x(a) as (select code,qty from items) select * from x where a=1',null],
 ['with x(a,a) as (select code,qty from items) select * from x where a=1',null],
 ['with items as (select code from items) select * from items where code=1',null],
 ['with x as (select cast(qty as varchar2(20)) as label from items) select * from x where label=1','label'],
 ['with x as (select to_number(code) n from items) select * from x where n=1',null],
 ['with x as (select custom(code) tag from items) select * from x where tag=1',null],
 ['select * from (select code from items) d where d.code=1','d.code'],
 ['select * from (select distinct code from items) d where d.code=1','d.code'],
 ['select * from (select upper(code) label from items) d where d.label=1','d.label'],
 ['select * from (select d.code from (select code from items) d) x where x.code=1','x.code'],
 ['select * from items i join (select code from tags) t on i.code=t.code','i.code',joined],
 ['select * from items i join (select code from tags) t on i.qty=t.code',null,joined],
 ['select * from items i join (select code from tags) t on i.qty=t.code where code=7',null,joined],
 ['select * from (select * from items) d where d.code=1',null],
 ['select * from (select code from items i where i.code=1) i where i.code=2','i.code'],
 ['select qty from items where qty=1 union all select code from items where code=2','code'],
 ['select * from (select code from items union all select qty from items) d where d.code=1',null],
 ['select * from items i left outer join tags t on i.code=t.code','i.code',joined],
 ['select * from items i inner join tags t on t.code=i.code where i.qty=1','i.code',joined],
 ['select * from items i join tags t on i.qty=t.code join items k on k.code=t.code','k.code',joined],
 ['select * from items i cross join tags t where label=1','label',joined],
 ['select * from items i, tags t where i.code=t.code','i.code',joined],
 ['select * from items i join tags t using(code) where code=1',null,joined],
 ['select * from items i join tags t on i.qty=t.code where code=1',null,joined],
 ['select * from items i join tags i on i.code=i.qty',null,joined],
 ['select * from items i join absent t on i.code=t.code where i.code=1',null],
 ['select * from items i join tags t on i.qty=t.code where i.qty=7',null,joined],
 ['with x as (select code from items) select * from x where code=1','code'],
 ['with x as (select i.code as label from items i) select * from x a where a.label=1','a.label'],
 ['with x as (select code label from items) select * from x join tags t on x.label=t.code','x.label',joined],
 ['with x as (select qty from items where code=1) select * from x where qty=1',null],
 ['with x as (select * from items) select * from x where code=1',null],
 ['with x as (select upper(code) code from items) select * from x where code=1','code'],
 ['with x as (select code,qty code from items) select * from x where code=1',null],
 ['select nvl(qty,code) from items','code'],
 ["select nvl(qty,'bad') from items",'qty'],
 ['select nvl(qty,0) from items',null],
 ['select nvl2(code,qty,tag) from items','tag'],
 ['select coalesce(code,qty) from items','code'],
 ['select case when qty=1 then code else qty end from items','code'],
 ['select case when qty=1 then code else tag end from items',null],
 ['select decode(code,1,qty,0) from items','code'],
 ['select decode(qty,1,code,0) from items','code'],
 ['select decode(qty,1,code,2,tag) from items',null],
 ['select decode(qty,1,code,null) from items',null],
 ['select decode(qty,1,code,2,tag,3) from items','code'],
 ['select nvl(i.code,t.code) from items i join tags t on i.qty=t.code','i.code',joined],
 ['select * from items where code=7','code'],
 ['select * from demo.items i where 7=i.code','i.code'],
 ['select * from items i where i.qty=i.code','i.code'],
 ['select * from items i where i.code=i.qty','i.code'],
 ['select * from items where tag>=3','tag'],
 ["select * from items where qty='bad'",'qty'],
 ["select * from items where 'x'=qty",'qty'],
 ['select to_number(i.code) from items i','i.code'],
 ['select to_number(qty) from items',null,metadata,'number',false],
 ['select * from items where qty=1',null,metadata,'conversion-unknown',false],
 ['select * from items where code=7',null,ambiguous,'conversion-unknown'],
 ['select * from demo.items where code=7','code',ambiguous],
 ['select * from items where code=7',null,[],'conversion-unknown'],
 ['select * from items where code=7',null,null,'conversion-unknown'],
 ['select * from items i where j.code=7',null],
 ['select * from items i join items j on i.code=j.qty','i.code'],
 ['select * from items i,items j where i.code=1','i.code'],
 ['select * from items where code=7 and exists(select 1 from dual)',null],
 ['select * from items where code=7; select 1 from dual',null],
 ['select * from items where "CODE"=7',null],
 ["select * from items where code='7'",null],
 ['select * from items where missing=7',null,metadata,'conversion-unknown'],
 ['select * from items where code=:p',null],
 ['select * from items@remote where code=7',null]
];
for(const [sql,span,rows=metadata,expected,present=true] of schemaCases){
 for(const code of ['ORA-01722','ORA-06502']){
  const hits=rankedEvidence(sql,readErrors(code+': conversion'),tokenize(sql),rows).findings;
  const hit=hits.find(h=>h.k==='schema-number');
  assert.equal(hit?sql.slice(hit.token.at,hit.token.end):null,span,sql);
  if(sql.includes('i.code=2'))assert.equal(hit.token.at,sql.lastIndexOf('i.code'));
  if(hit)assert.ok(hit.relevant&&hit.level==='candidate'&&hit.detail.includes(' · '));
  if(expected)assert.equal(hits.some(h=>h.k===expected),present,sql);
 }
}
console.log('Schema conversion cases: '+schemaCases.length+' passed for both error codes');

const unions=[
 ["select 1 from dual union all select 'abc' from dual",'union-type',"'abc'"],
 ["select 1 from dual union select 2,3 from dual",'union-width','select'],
 ["select 1,2 from dual union all select 1,'x' from dual",'union-type',"'x'"],
 ["select null from dual union all select 2 from dual union all select 'x' from dual",'union-type',"'x'"],
 ["select 1 from dual union all select null from dual",null],
 ["select 1 from dual union all select 2 from dual",null],
 ["select 1 from dual union all select cast(2 as varchar2(5)) from dual",'union-type','cast'],
 ["select 1 from dual union all select date '2026-01-01' from dual",'union-type','date'],
 ['select qty from items union all select code from items','union-type','code',metadata],
 ['select qty from items union all select code from items',null],
 ['select * from items union all select code from items',null,metadata],
 ['select i.* from items i union all select code from items',null,metadata],
 ['select qty from items union all select mystery(code) from items',null,metadata],
 ['select qty from items union all select count(*) from items',null,metadata],
 ['with x as (select code from items) select qty from items union all select code from x','union-type','code',metadata],
 ['select qty from items union all select qty from items union all select code from items','union-type','code',metadata]
];
for(const [sql,key,span,rows] of unions){
 const code=key==='union-width'?'ORA-01789':'ORA-01790';
 const hits=rankedEvidence(sql,readErrors(code+': union'),tokenize(sql),rows).findings.filter(h=>h.k.startsWith('union-'));
 assert.equal(hits.length,key?1:0,sql);
 if(key){
  const [hit]=hits;
  assert.ok(hit.relevant&&hit.k===key,sql);
  assert.equal(sql.slice(hit.token.at,hit.token.end),span,sql);
  assert.ok(hit.token.at>sql.lastIndexOf('union'),sql);
  if(sql.startsWith('select 1,2'))assert.ok(hit.en.includes('branch 2, column 2')&&hit.ru.includes('ветвь 2, столбец 2'));
 }
}
console.log('Union cases: '+unions.length+' passed');

const plsqlCases=[
 ["v varchar2(2);","v := 'abc';",'assign-length'],
 ["v varchar2(2 char);","v := 'я😀';",null],
 ["v varchar2(2 byte);","v := 'яя';",null],
 ["v varchar2(2);","v := 'a'||'bc';",'assign-length'],
 ["v varchar2(3);","v := 'a''b';",null],
 ["v nvarchar2(2) default 'abc';","null;",'assign-length'],
 ["v constant char(2) := 'abc';","null;",'assign-length'],
 ["v varchar2(3);","v := f('abcd');",null],
 ["v varchar2(2);","v := 'a'||x;",null],
 ["v number(4,2);","v := 99.994;",null],
 ["v number(4,2);","v := -99.995;",'assign-precision'],
 ["v number(2,-1);","v := 994;",null],
 ["v number(2,-1);","v := 995;",'assign-precision'],
 ["v number(2,3);","v := .0995;",'assign-precision'],
 ["v number(2,3);","v := .0994;",null],
 ["v number(20);","v := 99999999999999999999;",null],
 ["v number(20);","v := 100000000000000000000;",'assign-precision'],
 ["v number;","v := 123456;",null],
 ["v number;","v := 'bad';",'assign-number'],
 ["v number;","v := '1E3';",null],
 ["v number;","v := '1,2';",null],
 ["v pls_integer;","v := 2147483648;",'assign-integer'],
 ["v pls_integer;","v := -2147483648;",null],
 ["v binary_integer;","v := -2147483649;",'assign-integer'],
 ["v number not null := 1;","v := null;",'assign-null'],
 ["v varchar2(1) not null := 'x';","v := '';",'assign-null'],
 ["v varchar2(1);","v := null;",null],
 ["v varchar2(2);","select 'abc' into v from dual;",'assign-length'],
 ["v number(2); x varchar2(2);","select 1,'abc' into v,x from dual;",'assign-length'],
 ["type rt is record(a number,b varchar2(2)); r rt;","select 1,'xy' into r from dual;",null],
 ["type rt is record(a number,b varchar2(2)); r rt;","select 1,'xyz' into r from dual;",'assign-length'],
 ["type rt is record(a number,b varchar2(2)); r rt;","select 1 into r from dual;",'record-width'],
 ["type rt is record(a number,b varchar2(2)); r rt;","r.b := 'xyz';",'assign-length'],
 ["type rt is record(a number,b varchar2(2)); r rt;","select * into r from t;",null],
 ["v varchar2(1);","declare v varchar2(5); begin v := 'abc'; end;",null]
];
for(const [decl,body,key] of plsqlCases){
 const sql='declare '+decl+' begin '+body+' end;';
 assert.deepEqual(Array.from(scan(sql),h=>h.k),key?[key]:[],sql);
}
const localSql="create or replace procedure app.demo is v varchar2(1); begin\nv := 'ab';\nv := 'abc';\nend;";
const localHit=rankedEvidence(localSql,readErrors('ORA-06502: value error\nORA-06512: at "APP.DEMO", line 3'),tokenize(localSql)).findings[0];
assert.ok(localHit.nearby&&localHit.relevant);
assert.ok(!rankedEvidence(localSql,readErrors('ORA-06512: at line 3'),tokenize(localSql)).findings.some(h=>h.nearby));
assert.equal(localHit.token.at,localSql.lastIndexOf('v :='));
const callSql="declare procedure p(n number) is begin null; end; begin p(n=>'abc'); end;";
const argHit=scan(callSql).find(h=>h.k==='args-type');
assert.equal(argHit.token.at,callSql.indexOf("'abc'"));
assert.match(argHit.detail,/N · text → number/);
console.log('PL/SQL assignments: '+plsqlCases.length+' passed plus stack and argument controls');

assert.match(scan("declare type rt is record(a number,b varchar2(2)); r rt; begin select 1,'abc' into r from dual; end;").find(h=>h.k==='assign-length').detail,/^B · /);

const scopes=[
 ["declare v varchar2(2); begin begin v:='abc'; end; end;",1],
 ["declare v varchar2(2); begin declare v varchar2(5); begin v:='abc'; end; v:='xyz'; end;",1],
 ["declare v varchar2(1); begin declare v t.code%type; begin v:='abc'; end; end;",0],
 ["begin declare v number(2); begin v:=100; end; end;",1],
 ["declare v varchar2(1); begin if 1=1 then null; end if; v:='ab'; end;",1],
 ["declare v varchar2(1); begin loop exit; end loop; v:='ab'; end;",1],
 ["declare procedure p is v varchar2(2); begin v:='abc'; end; begin null; end;",1],
 ["create or replace package body app.demo as procedure p is v varchar2(2); begin v:='abc'; end; procedure q is v varchar2(4); begin v:='abc'; end; end;",1],
 ["declare a varchar2(2); b a%type; begin b:='abc'; end;",1],
 ["declare a number(2); b a%type; begin b:=123; end;",1],
 ["declare a number not null := 1; b a%type; begin b:=null; end;",0],
 ["declare a varchar2(10):='abc'; b varchar2(2); begin b:=a; end;",1],
 ["declare a varchar2(10); b varchar2(3); begin a:='ab'; b:=a||'cd'; end;",1],
 ["declare a varchar2(10); b varchar2(3); begin a:='ab'; b:=a||'c'; end;",0],
 ["declare a varchar2(10); b varchar2(2); begin a:='abc'; a:=f(); b:=a; end;",0],
 ["declare a varchar2(10); b varchar2(2); begin a:='abc'; p(a); b:=a; end;",0],
 ["declare a varchar2(10); b varchar2(2); begin a:='abc'; if ok then a:='z'; end if; b:=a; end;",0],
 ["declare a varchar2(10); b varchar2(2); begin a:='abc'; a:='a'; b:=a; end;",0],
 ["declare a items.code%type; begin a:='123456789012345678901'; end;",1,metadata],
 ["declare a demo.items.qty%type; begin a:=1234567890; end;",1,ambiguous],
 ["declare a items.code%type; begin a:='123456789012345678901'; end;",0,ambiguous],
 ["declare a items%rowtype; begin a.qty:='bad'; end;",1,metadata],
 ["declare a demo.items%rowtype; begin a.qty:=1234567890; end;",1,metadata],
 ["declare a items%rowtype; begin a.qty:='bad'; end;",0],
 ["declare a items%rowtype; begin a.missing:='bad'; end;",0,metadata]
];
for(const [sql,n,rows] of scopes){
 const hits=rankedEvidence(sql,readErrors('ORA-06502: value error'),tokenize(sql),rows).findings.filter(h=>h.k.startsWith('assign-'));
 assert.equal(hits.length,n,sql);
}
for(const code of ['ORA-01403','ORA-01422']){
 for(const [sql,n] of [['begin select id into x from t; end;',1],['begin select id bulk collect into xs from t; end;',0],['select id from t',0],['begin select count(*) into x from t; end;',0],['begin select count(*) into x from t group by id; end;',1]]){
  const hits=rankedEvidence(sql,readErrors(code+': error'),tokenize(sql)).findings.filter(h=>h.k==='exact-fetch'&&h.relevant);
  assert.equal(hits.length,n,sql);
 }
}
console.log('Scope and assignment cases: '+scopes.length+' plus 10 exact-fetch controls passed');

const pkg="create or replace package body app.demo as\nprocedure p is v varchar2(1); begin v:='ab'; end;\nprocedure q is v varchar2(1); begin v:='cd'; end;\nend;";
const pkgHit=rankedEvidence(pkg,readErrors('ORA-06502: value error\nORA-06512: at "APP.DEMO", line 3'),tokenize(pkg)).findings[0];
assert.ok(pkgHit.nearby&&pkgHit.relevant);
assert.equal(pkgHit.token.at,pkg.lastIndexOf('v:='));

const checkScope=vm.runInNewContext(code+'\n;review');
for(const [sql,rule] of [
 ["begin select x into v from t where upper(x)='A'; end;",'OL009'],
 ["select * from (select x from t where x like '%x')",'OL011'],
 ["with x as (select * from a cross join b) select * from x",'OL012']
]){
 const hints=[];
 assert.ok(!checkScope(sql,hints).some(h=>h.code===rule));
 assert.equal(hints.length,1);
 assert.equal(hints[0].code,rule);
}
assert.throws(()=>checkScope('Function Demo()\nSelect Case n\nEnd Select\nEnd Function'),e=>e.kind==='vb');
assert.throws(()=>checkScope('12:01:00 Plan hash value: 42\n)'),e=>e.kind==='trace');
assert.throws(()=>checkScope('select 1\n) from dual'),e=>e.sourceLine===2);
console.log('Supplemental checks and non-SQL input diagnostics passed');
