'use strict';
const rules={
 OL035:["Repeated function in SELECT", "A repeated expression can be accidental. Remove the duplicate if the output contract permits.", "SELECT UPPER(title), UPPER(title) FROM books;"],
 OL033:["Cursor without CLOSE", "Check ownership and exception paths. Close an explicit cursor when its work is complete.", "BEGIN OPEN c_books; FETCH c_books INTO r; END;"],
 OL031:["Redundant DISTINCT on group keys", "Remove DISTINCT when the output includes every simple grouping key.", "SELECT DISTINCT author_id, SUM(price) FROM books GROUP BY author_id;"],
 OL028:["Nullable aggregate in NOT IN", "MAX on empty input returns NULL. Exclude the NULL group if an empty exclusion list should keep all IDs.", "SELECT id FROM books WHERE id NOT IN (SELECT MAX(book_id) FROM loans);"],
 OL027:["Division by an aggregate", "A zero total can raise ORA-01476. NULLIF returns NULL instead if that fits the report.", "SELECT SUM(price) / SUM(quantity) FROM books;"],
 OL025:["Disconnected tables", "Without a join condition each author is paired with every book. Specify the relationship.", "SELECT * FROM authors, books;"],
 OL022:["Contradictory equalities", "One numeric ID cannot equal both values. Use IN if either value is acceptable.", "SELECT title FROM books WHERE id=2 AND id=3;"],
 OL020:["Grouped SELECT INTO", "Several groups can raise TOO_MANY_ROWS. Use a cursor to process every group.", "SELECT COUNT(*) INTO n FROM books GROUP BY author_id;"],
 OL004:["LEFT JOIN filtered in WHERE", "Move the filter into ON if authors without matching books should remain.", "SELECT a.id FROM authors a LEFT JOIN books b ON b.author_id=a.id WHERE b.active=1;"],
 OL003:["End date at midnight", "For timestamps throughout April, use a half-open range ending on May 1. Check the column type first.", "SELECT id FROM books WHERE created BETWEEN DATE '2026-04-01' AND DATE '2026-04-30';"],
 OL009:['Function on filtered column','Check the access path. A range predicate or a matching function-based index may help.',"SELECT * FROM books WHERE UPPER(title) = 'SQL';"],
 OL012:['Explicit cross join','Confirm that every combination of rows is intended.',"SELECT * FROM books CROSS JOIN authors;"],
 OL013:['DISTINCT on one aggregate','A single ungrouped aggregate already returns at most one row.',"SELECT DISTINCT COUNT(*) FROM books;"],
 OL016:['COMMIT inside a loop','Check whether a failure should leave earlier iterations committed.',"BEGIN FOR i IN 1..5 LOOP COMMIT; END LOOP; END;"],
 OL017:['SQL inside a loop','Check the iteration count and whether one set operation could replace repeated work.',"BEGIN FOR i IN 1..5 LOOP INSERT INTO books(id) VALUES(i); END LOOP; END;"],
 OL021:['Concatenated dynamic SQL','Bind values and validate any identifiers assembled into the statement.',"BEGIN EXECUTE IMMEDIATE 'DELETE FROM books WHERE id=' || book_id; END;"],
 OL023:['Repeated comparison','One condition in this AND branch implies another. Check both before removing either.',"SELECT * FROM books WHERE id = 4 AND id = 4;"],
 OL032:['Fixed exception status','A fixed return value can hide the original failure. Check the caller contract.',"BEGIN RETURN read_total(); EXCEPTION WHEN OTHERS THEN RETURN 0; END;"],
 OL001:['Mixed AND and OR','AND binds first. Add parentheses to show which branches share the filter.',"SELECT title FROM books\nWHERE category = 'History'\n   OR category = 'Science'\n  AND available = 1;"],
 OL005:['Comparison with NULL','Use IS NULL or IS NOT NULL for a missing-value test.',"SELECT title FROM books WHERE author_id = NULL;"],
 OL011:['Leading LIKE wildcard','A leading wildcard can limit index range scans. Check the plan and the required match.',"SELECT title FROM books WHERE title LIKE '%Oracle%';"],
 OL015:['Silent exception','WHEN OTHERS discards the error. Check whether to record or propagate it.',"BEGIN\n  refresh_books();\nEXCEPTION\n  WHEN OTHERS THEN NULL;\nEND;"],
 OL018:['Literal zero divisor','Define the expected result for a zero denominator.',"SELECT price / 0 FROM books;"],
 OL024:['NULL in NOT IN','NULL makes unmatched comparisons unknown. Check the list and the intended result for missing IDs.',"SELECT title FROM books WHERE author_id NOT IN (2, 5, NULL);"],
 OL026:['Unfiltered change','The outer WHERE is missing or always true. Confirm the intended row scope before executing. Full-table cleanup can be intentional; names and later refills do not prove safety.',"UPDATE books SET available = 0;"]
};
// Only reason about complete, simple predicate groups. Unknown forms stay unclassified.
function predicateChecks(t,note,source,flat){
 const v=t.map(x=>x.v),levels=[],scopeIds=[],scopeStack=[0],compound=new Set();
 let nextScope=1;
 for(const w of v){
  if(w===')'&&scopeStack.length>1)scopeStack.pop();
  levels.push(scopeStack.length-1);scopeIds.push(scopeStack.at(-1));
  if(['UNION','INTERSECT','MINUS'].includes(w))compound.add(scopeStack.at(-1));
  if(w==='(')scopeStack.push(nextScope++);
  if(w===';'&&scopeStack.length===1)scopeStack[0]=nextScope++;
 }
 const name=x=>/^[A-Z][A-Z0-9_$#]*$/.test(x||'');
 const number=x=>/^\d+$/.test(x)&&Number.isSafeInteger(+x);
 const ops=['=','<>','!=','<','>','<=','>='];
 // Exact decimal model for the same bounded numeric subset as Python.
 // Do not infer bounds from arbitrary expressions, dates, or floating overflow.
 function constraints(a,pos){
  const enclosed=p=>{
   if(p[0]!=='('||p.at(-1)!==')')return false;
   let depth=0;for(let i=0;i<p.length;i++){if(p[i]==='(')depth++;else if(p[i]===')')depth--;if(!depth&&i+1<p.length)return false;}
   return depth===0;
  };
  function split(p,op,base){
   let depth=0,between=false,start=0;const out=[];
   for(let i=0;i<p.length;i++){
    const w=p[i];if(w==='('){depth++;continue}if(w===')'){depth--;continue}if(depth)continue;
    if(w==='BETWEEN')between=true;if(w==='AND'&&between){between=false;continue}
    if(w===op){out.push([p.slice(start,i),base+start]);start=i+1}
   }
   if(out.length)out.push([p.slice(start),base+start]);return out;
  }
  function parse(p,base,depth=0){
   if(!p.length||depth>64)return {kind:'opaque'};
   while(enclosed(p)){p=p.slice(1,-1);base++;if(++depth>64)return {kind:'opaque'}}
   for(const op of ['OR','AND']){
    const groups=split(p,op,base);if(!groups.length)continue;
    let root=parse(...groups[0],depth+1);
    for(const g of groups.slice(1))root={kind:op,offset:g[1]-1,children:[root,parse(...g,depth+1)]};
    return root;
   }
   if(p[0]==='NOT')return {kind:'opaque'};
   let level=0;
   for(let i=0;i<p.length;i++){
    const op=p[i];if(op==='('){level++;continue}if(op===')'){level--;continue}if(level||i===0)continue;
    if(!ops.includes(op)&&!['IS','BETWEEN','IN'].includes(op))continue;
    if(!p[i+1]||ops.includes(p[i+1])||['IS','BETWEEN','IN'].includes(p[i+1])||p[i-1]==='NOT')return {kind:'opaque'};
    const lhs=p.slice(0,i),rhs=p.slice(i+1);
    if(op==='BETWEEN'){
     let d=0,j=0;
     for(;j<rhs.length;j++){if(rhs[j]==='(')d++;else if(rhs[j]===')')d--;if(!d&&rhs[j]==='AND')break}
     if(!j||j===rhs.length-1||j===rhs.length)return {kind:'opaque'};
     return {kind:op,offset:base+i,args:[lhs,rhs.slice(0,j),rhs.slice(j+1)]};
    }
    return {kind:op==='IS'&&rhs[0]==='NOT'?'IS NOT':op,offset:base+i,args:[lhs,op==='IS'&&rhs[0]==='NOT'?rhs.slice(1):rhs]};
   }
   return {kind:'opaque'};
  }
  function unwrap(p){while(enclosed(p))p=p.slice(1,-1);return p}
  function field(p){
   p=unwrap(p);
   if(!((p.length===1&&name(p[0]))||(p.length===3&&name(p[0])&&p[1]==='.'&&name(p[2])))||['NULL','NEXTVAL','CURRVAL','SYSDATE','SYSTIMESTAMP','CASE','QUERY','GROUP'].includes(p.at(-1)))return null;
   return p.join('');
  }
  function value(p){
   p=unwrap(p);const text=p.join('');
   if(p.length>4||text.length>38||!/^[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)$/.test(text))return null;
   const sign=text[0]==='-'?-1n:1n,[whole,fraction='']=text.replace(/^[-+]/,'').split('.');
   return sign*BigInt((whole||'0')+fraction.padEnd(38,'0'));
  }
  function list(p){
   if(!enclosed(p))return null;
   p=p.slice(1,-1);const values=new Set();let start=0;
   for(let i=0;i<=p.length;i++){
    if(i<p.length&&p[i]!==',')continue;
    const n=value(p.slice(start,i));if(n===null)return null;values.add(n);if(values.size>64)return null;start=i+1;
   }
   return values;
  }
  const compare=(a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:Number(a[1])-Number(b[1]);
  const max=(a,b)=>!a||compare(a,b)<0?b:a;
  function add(s,op,v,paired){
   if(s.failed)return null;
   let redundant=false;
   if(op==='IN'){
    s.present=true;s.candidates=s.candidates?new Set([...s.candidates].filter(x=>v.has(x))):v;
   }else if(op==='IS'){redundant=s.absent;s.absent=true}
   else if(op==='IS NOT'){redundant=s.present;s.present=true}
   else{
    s.present=true;
    if(op==='<>'){redundant=s.excluded.has(v);s.excluded.add(v)}
    if(['=','>','>='].includes(op)){
     const b=[v,op==='>'];redundant=!!s.simpleLow||(!!s.low&&compare(s.low,b)>=0&&op!=='=');s.low=max(s.low,b);s.simpleLow||=!paired;
    }
    if(['=','<','<='].includes(op)){
     const b=[-v,op==='<'];redundant||=!!s.simpleHigh||(!!s.high&&compare(s.high,b)>=0&&op!=='=');s.high=max(s.high,b);s.simpleHigh||=!paired;
    }
   }
   s.failed=s.absent&&s.present;
   if(s.low&&s.high){const hi=-s.high[0];if(s.low[0]>hi||(s.low[0]===hi&&(s.low[1]||s.high[1]||s.excluded.has(hi))))s.failed=true}
   if(s.candidates){
    s.candidates=new Set([...s.candidates].filter(x=>!s.excluded.has(x)&&(!s.low||compare([x,false],s.low)>=0)&&(!s.high||compare([-x,false],s.high)>=0)));
    if(!s.candidates.size)s.failed=true;
   }
   return s.failed?'OL022':redundant?'OL023':null;
  }
  function check(n,states){
   if(!n.args)return null;
   let op=n.kind,[left,right]=n.args,key=field(left),tests;
   if(op==='IN'){const items=list(right);if(!items)return null;tests=[[op,items]]}
   else if(op==='IS'||op==='IS NOT'){if(unwrap(right).join(' ')!=='NULL')return null;tests=[[op,null]]}
   else if(op==='BETWEEN'){const lo=value(right),hi=value(n.args[2]);if(lo===null||hi===null)return null;tests=[['>=',lo],['<=',hi]]}
   else{
    if(!key){key=field(right);[left,right]=[right,left];op=({'<':'>','>':'<','<=':'>=','>=':'<='})[op]||op}
    const v=value(right);if(v===null)return null;tests=[[op==='!='?'<>':op,v]];
   }
   if(!key)return null;
   const s=states.get(key)||{absent:false,present:false,failed:false,reported:false,excluded:new Set()};states.set(key,s);
   const between=n.kind==='BETWEEN';
   const implied=between&&s.low&&s.high&&s.low[0]>=tests[0][1]&&-s.high[0]<=tests[1][1];
   const codes=tests.map(([test,v])=>add(s,test,v,between));
   if(codes.includes('OL022'))return 'OL022';
   if(!s.reported&&(implied||(!between&&codes.includes('OL023')))){s.reported=true;return 'OL023'}
   return null;
  }
  const root=parse(a,pos);
  if(!['AND','OR','BETWEEN'].includes(root.kind))return;
  const pending=[[root,new Map(),null]],groups=new Map();
  while(pending.length){
   let [n,states,conj]=pending.pop();
   if(n.kind==='AND'){
    conj??=n;for(const child of [...n.children].reverse())pending.push([child,states,conj]);
   }else if(n.kind==='OR'){
    if(conj)groups.set(conj.offset,[conj,states]);
    for(const child of [...n.children].reverse())pending.push([child,new Map(),null]);
   }else{const code=check(n,states);if(code)note(code,n.offset)}
  }
  let budget=2048;
  for(const [root,direct] of groups.values()){
   if([...direct.values()].some(s=>s.failed))continue;
   const paths=[[[root],[]]];let alternatives=1,allFail=true;
   while(paths.length){
    const [todo,atoms]=paths.pop();let exhausted=false;
    while(todo.length){
     if(--budget<0)return;
     const n=todo.pop();
     if(n.kind==='AND')todo.push(...[...n.children].reverse());
     else if(n.kind==='OR'){
      if(++alternatives>64){exhausted=true;break}
      paths.push([[...todo,n.children[1]],[...atoms]]);todo.push(n.children[0]);
     }else atoms.push(n);
    }
    if(exhausted){allFail=false;break}
    budget-=atoms.length;if(budget<0)return;
    const states=new Map();if(!atoms.some(n=>check(n,states)==='OL022')){allFail=false;break}
   }
   if(allFail)note('OL022',root.offset);
  }
 }
 // Return a precise proof location for one nullable alias, not merely a match.
 // Unknown subqueries/functions stay opaque, and NOT applies three-valued logic.
 function rejects(a,alias,base=0,negative=false,depth=0){
  if(depth>64||!a.length)return null;
  const split=(op)=>{
   let level=0,between=false,start=0;const out=[];
   for(let i=0;i<a.length;i++){
    const w=a[i];if(w==='('){level++;continue}if(w===')'){level--;continue}if(level)continue;
    if(w==='BETWEEN')between=true;
    if(w==='AND'&&between){between=false;continue}
    if(w===op){out.push([a.slice(start,i),base+start]);start=i+1}
   }
   if(out.length)out.push([a.slice(start),base+start]);return out;
  };
  for(const op of ['OR','AND']){
   const groups=split(op);if(!groups.length)continue;
   const proof=groups.map(([p,pos])=>rejects(p,alias,pos,negative,depth+1));
   if((op==='AND')!==negative)return proof.find(x=>x!==null)??null;
   return proof.every(x=>x!==null)?proof[0]:null;
  }
  if(a[0]==='NOT')return rejects(a.slice(1),alias,base+1,!negative,depth+1);
  function enclosed(p){
   if(p[0]!=='('||p.at(-1)!==')')return false;
   let level=0;
   for(let i=0;i<p.length;i++){
    if(p[i]==='(')level++;else if(p[i]===')')level--;
    if(!level&&i+1<p.length)return false;
   }
   return level===0;
  }
  if(enclosed(a))return rejects(a.slice(1,-1),alias,base+1,negative,depth+1);
  if(['SELECT','WITH','EXISTS','CASE'].includes(a[0])||a.some((w,i)=>w==='('&&a[i+1]==='+'&&a[i+2]===')'))return null;
  function col(p,pos){
   while(enclosed(p)){p=p.slice(1,-1);pos++}
   return p.length===3&&p[0]===alias&&p[1]==='.'&&name(p[2])?pos:null;
  }
  function plainNull(p){while(enclosed(p))p=p.slice(1,-1);return p.length===1&&p[0]==='NULL'}
  let level=0;
  for(let i=1;i<a.length;i++){
   // Track a leading parenthesis as well as subsequent expression groups.
   if(i===1&&a[0]==='(')level=1;
   const op=a[i];if(op==='('){level++;continue}if(op===')'){level--;continue}if(level)continue;
   if(!ops.includes(op)&&!['LIKE','IS','BETWEEN','IN'].includes(op))continue;
   const infix=['LIKE','BETWEEN','IN'].includes(op)&&a[i-1]==='NOT';
   const lhs=a.slice(0,i-(infix?1:0)),rhs=a.slice(i+1);
   if(!lhs.length||!rhs.length||ops.includes(rhs[0]))return null;
   const l=col(lhs,base),r=col(rhs,base+i+1);
   if(op==='IS'){
    const not=rhs[0]==='NOT';
    return plainNull(not?rhs.slice(1):rhs)&&not!==negative?l:null;
   }
   if(op==='BETWEEN'||op==='IN'){
    // NULL NOT IN an empty subquery is not a proof of rejection.
    if(op==='IN'&&((negative!==infix)&&rhs.some(w=>w==='SELECT'||w==='WITH')||rhs.join(' ')==='( )'))return null;
    return l;
   }
   if(plainNull(lhs)||plainNull(rhs))return null;
   return l??r;
  }
  return null;
 }

 for(let i=0;i<v.length;i++){
  if(!['WHERE','WHEN'].includes(v[i]))continue;
  let j=i+1;
  while(j<v.length&&j-i<=512&&levels[j]>=levels[i]&&!(levels[j]===levels[i]&&[';','GROUP','ORDER','THEN','RETURNING','UNION','INTERSECT','MINUS','HAVING','FETCH','OFFSET','FOR','CONNECT','START'].includes(v[j])))j++;
  if(j-i>512)continue;
  const a=v.slice(i+1,j);
  constraints(a,i+1);
  if(v[i]!=='WHERE'||compound.has(scopeIds[i]))continue;
  let k=i-1;
  while(k>=0&&i-k<256&&levels[k]>=levels[i]&&!(levels[k]===levels[i]&&['FROM',';','WHERE','SELECT','UNION','INTERSECT','MINUS'].includes(v[k])))k--;
  if(v[k]!=='FROM')continue;
  const tables=v.slice(k+1,i).filter((_,n)=>levels[k+1+n]===levels[i]),nullable=new Set();
  for(let n=0;n<tables.length;n++){
   if(tables[n]!=='LEFT')continue;
   const m=n+(tables[n+1]==='OUTER'?2:1);
   if(tables[m]!=='JOIN'||!name(tables[m+1]))continue;
   let x=m+1; if(tables[x+1]==='.'&&name(tables[x+2]))x+=2;
   if(tables[x+1]==='ON')nullable.add(tables[x]);
   else if(name(tables[x+1])&&tables[x+2]==='ON')nullable.add(tables[x+1]);
  }
  // Legacy marked columns may be nested within parentheses, but never
  // borrow markers from nested subqueries (including a shadowing alias).
  let queryDepth=0;const queryFrames=[];
  for(let n=0;n<a.length;n++){
   const w=a[n];
   if(w==='('){const q=['SELECT','WITH'].includes(a[n+1]);queryFrames.push(q);if(q)queryDepth++}
   if(w===')'&&queryFrames.pop())queryDepth--;
   if(!queryDepth&&a[n+1]==='.'&&a[n+3]==='('&&a[n+4]==='+'&&a[n+5]===')')nullable.add(a[n]);
  }
  for(const alias of nullable){
   const at=rejects(a,alias);
   if(at!==null)note('OL004',i+1+at);
  }
  if(flat[i]&&tables.includes(',')&&!a.includes('OR')&&!a.includes('SELECT')){
   // Match the flat direct-field grammar, then walk all source components.
   const rel=v.slice(k+1,i),positions=new Map();let start=0,simple=true;
   for(let n=0;n<=rel.length;n++){
    if(n<rel.length&&rel[n]!==',')continue;
    const m=/^(?:([A-Z][A-Z0-9_$#]*) \. )?([A-Z][A-Z0-9_$#]*)(?: ([A-Z][A-Z0-9_$#]*))?$/.exec(rel.slice(start,n).join(' '));
    if(!m||positions.has(m[3]||m[2])){simple=false;break}
    positions.set(m[3]||m[2],k+1+start);start=n+1;
   }
   if(!simple)continue;
   const graph=new Map([...positions.keys()].map(x=>[x,new Set()]));
   function operand(parts,at){
    const m=/^([A-Z][A-Z0-9_$#]*) \. [A-Z][A-Z0-9_$#]*( \( \+ \))?$/.exec(parts.join(' '));
    if(m)return graph.has(m[1])?{alias:m[1],legacy:!!m[2]}:null;
    if(parts.length===1&&parts[0]==='STRING_LITERAL')return source[t[at].at]==="'"?{}:null;
    const raw=parts.length?source.slice(t[at].at,t[at+parts.length-1].end):'';
    if(parts.length===2&&parts[0]===':'&&/^:[\w$#]+$/.test(raw))return {};
    if(/^[+-]?\d+(?:\.\d+)?$/.test(raw))return {};
    return null;
   }
   start=0;
   for(let n=0;n<=a.length;n++){
    if(n<a.length&&a[n]!=='AND')continue;
    const term=a.slice(start,n),at=i+1+start;start=n+1;
    const op=term.findIndex(x=>ops.includes(x)||x==='IS');
    if(op<1){simple=false;break}
    const lhs=operand(term.slice(0,op),at),tail=term.slice(op+1),is=term[op]==='IS';
    const rhs=is?(tail.join(' ')==='NULL'||tail.join(' ')==='NOT NULL'?{}:null):operand(tail,at+op+1);
    if(!lhs||!rhs||(lhs.legacy&&rhs.legacy)){simple=false;break}
    if(lhs.alias&&rhs.alias){graph.get(lhs.alias).add(rhs.alias);graph.get(rhs.alias).add(lhs.alias)}
   }
   if(simple){
    const seen=new Set(),pending=[[...positions.keys()][0]];
    while(pending.length){const x=pending.pop();if(!seen.has(x)){seen.add(x);pending.push(...graph.get(x))}}
    const missing=[...positions].find(([x])=>!seen.has(x));if(missing)note('OL025',missing[1]);
   }
  }

 }
}

function extra(t,note,source,flat){
 predicateChecks(t,note,source,flat);
 const w=i=>t[i]?.v, id=x=>/^[A-Z][A-Z0-9_$#]*$/.test(x||''), num=x=>/^\d+$/.test(x);
 const boundary=x=>[undefined,';',')','AND','OR','ORDER','GROUP','HAVING'].includes(x);
 function dateEnd(i){
  if(w(i)==='DATE'&&w(i+1)==='STRING_LITERAL')return i+2;
  if(w(i)==='TO_DATE'&&w(i+1)==='('&&w(i+2)==='STRING_LITERAL'&&w(i+3)===','&&w(i+4)==='STRING_LITERAL'&&w(i+5)===')'){
   const mask=source.slice(t[i+4].at,t[i+4].end);
   if(/^'(?:DD[./-]MM[./-](?:YYYY|RRRR)|YYYY[./-]MM[./-]DD)'$/i.test(mask))return i+6;
  }
 }
 const cursors=new Map();
 let selectAt=0,into=false,select=false,keys=new Set(),calls=new Set(),depth=0,star=false;
 for(let i=0;i<t.length;i++){
  const a=w(i),b=w(i+1),c=w(i+2),d=w(i+3),e=w(i+4),f=w(i+5),g=w(i+6);
  if(a==='BETWEEN'||a==='<='){
   const start=dateEnd(i+1),end=a==='BETWEEN'?(start&&w(start)==='AND'&&dateEnd(start+1)):start;
   if(end&&boundary(w(end)))note('OL003',i);
  }
  if(a==='NOT'&&b==='IN'&&c==='('&&d==='SELECT'&&['SUM','AVG','MAX','MIN'].includes(e)&&f==='('){
   let j=i+6;
   if(w(j)==='DISTINCT')j++;
   if(id(w(j))&&w(j+1)==='.')j+=2;
   if(id(w(j))&&w(j+1)===')'&&w(j+2)==='FROM'){
    j+=3;
    while(j<i+128&&w(j)&&!['(',')',';','GROUP','HAVING','UNION','MINUS','INTERSECT'].includes(w(j)))j++;
    if(w(j)===')')note('OL028',i);
   }
  }
  if(a==='/'&&['SUM','COUNT','AVG','MAX','MIN'].includes(b)&&c==='(')note('OL027',i);
  if(a==='(')depth++;
  if(a===')')depth--;
  if(depth)continue;
  if(a===';'){into=select=false;keys.clear();calls.clear();star=false}
  if(a==='OPEN'&&id(b)&&[';','('].includes(c))cursors.set(b,i);
  if(a==='CLOSE')cursors.delete(b);
  if(a==='SELECT'){selectAt=i;select=true;keys.clear();calls.clear();}
  if(select&&a==='INTO'){into=true;select=false}
  if(select&&a==='FROM'){
   select=false;
   if(id(b)&&c===','&&id(d)&&[undefined,';','ORDER','GROUP'].includes(e))note('OL025',i+3);
  }
  if(select&&a==='*')star=true;
  if(select&&id(a)){
   keys.add(a);
   if(['UPPER','LOWER','TRIM','TRUNC','LENGTH','ABS','ROUND'].includes(a)&&b==='('&&id(c)&&!['STRING_LITERAL','QUOTED_ID'].includes(c)&&(d===')'||(d==='.'&&id(e)&&f===')'))){
    const key=a+'.'+c+(d==='.'?'.'+e:'');
    if(calls.has(key))note('OL035',i);
    calls.add(key);
   }
  }

  if(a==='GROUP'&&b==='BY'){
   if(into)note('OL020',selectAt);
   else if(keys.has('DISTINCT')&&!star){
    const projected=new Set();
    let j=i-1;
    while(j>=0&&!['SELECT',';'].includes(w(j)))j--;
    if(w(j+1)!=='DISTINCT')continue;
    for(j+=2;j<i&&w(j)!=='FROM';j++){
     if([',','DISTINCT'].includes(w(j-1))&&id(w(j))&&[',','FROM'].includes(w(j+1)))projected.add(w(j));
    }
    j=i+2;
    while(projected.has(w(j))&&w(j+1)===',')j+=2;
    if(projected.has(w(j))&&[undefined,';','ORDER','HAVING'].includes(w(j+1)))note('OL031',selectAt+1);
   }
  }
 }
 for(const i of cursors.values())note('OL033',i);
}

// Prove truth only on complete predicate groups of bounded size.
function alwaysTrue(words){
 if(words.length>256||words.some(x=>['CASE','SELECT','BETWEEN','WHEN',','].includes(x)))return false;
 function outer(a){
  while(a[0]==='('&&a.at(-1)===')'){
   let depth=0,wrapped=true;
   for(let i=0;i<a.length-1;i++){
    if(a[i]==='(')depth++;
    if(a[i]===')')depth--;
    if(depth===0){wrapped=false;break}
   }
   if(!wrapped)break;
   a=a.slice(1,-1);
  }
  return a;
 }
 function parts(a,op){
  let depth=0,start=0,out=[];
  for(let i=0;i<a.length;i++){
   if(a[i]==='(')depth++;
   if(a[i]===')')depth--;
   if(!depth&&a[i]===op){out.push(a.slice(start,i));start=i+1}
  }
  out.push(a.slice(start));return out;
 }
 function integer(a){
  const text=outer(a).join('');
  const tokens=outer(a);
  return /^[+-]?\d{1,15}$/.test(text)&&(tokens.length===1||(tokens.length===2&&['+','-'].includes(tokens[0])))?Number(text):null;
 }
 function prove(a,depth=0){
  if(depth>32||!a.length)return false;
  a=outer(a);
  for(const op of ['OR','AND']){
   const groups=parts(a,op);
   if(groups.length>1)return op==='OR'?groups.some(g=>prove(g,depth+1)):groups.every(g=>prove(g,depth+1));
  }
  for(const op of ['=','<>','!=','<','>','<=','>=']){
   const pair=parts(a,op);
   if(pair.length!==2)continue;
   const x=integer(pair[0]),y=integer(pair[1]);
   if(x===null||y===null)return false;
   return {'=':x===y,'<>':x!==y,'!=':x!==y,'<':x<y,'>':x>y,'<=':x<=y,'>=':x>=y}[op];
  }
  return false;
 }
 return prove(words);
}
function scriptSeparator(s, token){
 if(token?.v!=='/')return false;
 const a=s.lastIndexOf('\n',token.at-1)+1;
 const b=s.indexOf('\n',token.end);
 return /^[ \t]*\/[ \t]*\r?$/.test(s.slice(a,b<0?s.length:b));
}
function forallPrefix(t,begin,index,s){
 if(begin<0||t[begin].v!=='FORALL'||(begin>0&&!['BEGIN','THEN','ELSE','LOOP',';'].includes(t[begin-1].v)&&!scriptSeparator(s,t[begin-1])))return false;
 const a=t.slice(begin,index).map(x=>x.v);
 return a.length>=5&&/^[A-Z][A-Z0-9_$#]*$/.test(a[1])&&a[2]==='IN'&&((['INDICES','VALUES'].includes(a[3])&&a[4]==='OF')||a.some((x,i)=>i>=3&&x==='.'&&a[i+1]==='.'));
}
function unfilteredDml(t,start,s){
 const words=[],positions=[];
 let depth=0,end=start+1;
 for(let j=start;j<t.length&&t[j].v!==';'&&!scriptSeparator(s,t[j]);j++){
  const w=t[j].v;
  if(w==='('){
   if(!depth){words.push('()');positions.push(j)}
   depth++;
  }else if(w===')'){if(--depth<0)return false}
  else if(!depth){words.push(w);positions.push(j)}
  end=j+1;
 }
 if(depth)return false;
 const verb=words[0],name=k=>{
  const x=words[k],tok=t[positions[k]];
  if(!tok)return false;
  const raw=s.slice(tok.at,tok.end);
  if(raw.startsWith('"'))return /^"(?:[^"]|"")+"$/.test(raw);
  return /^[A-Z][A-Z0-9_$#]*$/i.test(raw)&&!['FROM','WHERE','SET','INTO','RETURNING','RETURN','LOG','ERRORS','END','LOOP','THEN'].includes(x);
 };
 let stop=words.findIndex((w,i)=>w==='RETURNING'||w==='RETURN'||(w==='LOG'&&words[i+1]==='ERRORS'));
 if(stop<0)stop=words.length;
 let where=words.indexOf('WHERE');
 if(where<0||where>=stop)where=stop;
 let i=verb==='DELETE'&&words[1]==='FROM'?2:1;
 if(!name(i++))return false;
 if(words[i]==='.') {i++;if(!name(i++))return false}
 if(i<where&&name(i))i++;
 if(verb==='DELETE'&&i!==where)return false;
 if(verb==='UPDATE'&&(words[i]!=='SET'||!words.slice(i+1,where-1).includes('=')))return false;
 if(where===stop)return true;
 return alwaysTrue(t.slice(positions[where]+1,positions[stop]??end).map(x=>x.v));
}
// Detect only a standalone zero literal, excluding exponent and power expressions.
function zeroDivisor(t,i){
 let j=i+1;
 const wrapped=t[j]?.v==='(';
 if(wrapped)j++;
 if(['+','-'].includes(t[j]?.v))j++;
 if(!/^0+$/.test(t[j]?.v||''))return false;
 j++;
 if(t[j]?.v==='.'){
  if(!/^0+$/.test(t[j+1]?.v||''))return false;
  j+=2;
 }
 if(wrapped&&t[j++]?.v!==')')return false;
 return t[j]?.v!=='.'&&!(t[j]?.v==='*'&&t[j+1]?.v==='*');
}
function literalNull(t,index,direction){
 let j=index,groups=0;
 const before=direction===1?'(':')',after=direction===1?')':'(';
 while(t[j]?.v===before){groups++;j+=direction}
 if(t[j]?.v!=='NULL'||t[j-1]?.v===':')return false;
 j+=direction;
 while(groups&&t[j]?.v===after){groups--;j+=direction}
 if(groups)return false;
 if(direction===-1&&t[index]?.v===')'&&/^[A-Z][A-Z0-9_$#]*$/.test(t[j]?.v||'')&&!['WHERE','AND','OR','IF','ELSIF','WHEN','ON','HAVING','NOT'].includes(t[j].v))return false;
 return !['+','-','*','/','||','.'].includes(t[j]?.v);
}
// Python performance.hints limits these three rules to simple SELECTs.
// Keep broader token matches visible as separate browser suggestions.
function review(s,supplemental=null){
 if(s.length>500000)throw Error('Limit exceeded. Review up to 500,000 characters at a time.');
 let loops=0,dynamic=false,aggregate=-1,forall=-1;
 const t=tokenize(s),findings=[],stack=[{}],word=i=>t[i]?.v;
 const flat=new Uint8Array(t.length);
 let start=0,complex=false;
 for(let j=0;j<=t.length;j++){
  const v=word(j);
  if(j===t.length||v===';'){
   if(word(start)==='SELECT'&&!complex)flat.fill(1,start,j);
   start=j+1; complex=false;
  }else if(j>start&&['SELECT','UNION','MINUS','INTERSECT','CONNECT','MODEL','MATCH_RECOGNIZE'].includes(v))complex=true;
 }
 function note(code,i){
  const hit={code,at:t[i].at,end:t[i].end};
  if(!flat[i]&&['OL009','OL011','OL012'].includes(code)){
   if(supplemental)supplemental.push(hit);
  }else findings.push(hit);
 }
 function inputError(message,i){
  const err=Error(message);
  const line=t[i]?s.slice(0,t[i].at).split('\n').length:null;
  if(/plan hash value|predicate information|explain plan/i.test(s)&&(/^[ \t]*\d+[.:]\d+[.:]/m.test(s)||/^\s*end select\b/im.test(s)))err.kind='trace';
  else if(/^\s*end select\b/im.test(s)&&/^\s*end (function|sub)\b/im.test(s))err.kind='vb';
  if(line)err.sourceLine=line;
  throw err;
 }
 if(t.some((x,i)=>x.v==='END'&&word(i+1)==='SELECT')&&
    t.some((x,i)=>x.v==='END'&&['SUB','FUNCTION'].includes(word(i+1)))&&
    /^\s*end select\b/im.test(s)&&/^\s*end (function|sub)\b/im.test(s))
  inputError('Extract SQL from Visual Basic before review.',0);
 for(let i=0;i<t.length;i++){
  const w=word(i),next=word(i+1),prev=word(i-1),frame=stack[stack.length-1];
  const statementLevel=stack.every((f,k)=>k===0||f.caseStmt);
  if(statementLevel){
   if(w==='FORALL')forall=i;
   else if([';','BEGIN','THEN','ELSE','LOOP'].includes(w))forall=-1;
   if(w==='LOOP')loops=prev==='END'?Math.max(0,loops-1):loops+1;
   if(loops&&w==='COMMIT')note('OL016',i);
   if(loops&&['SELECT','UPDATE','INSERT','DELETE','MERGE'].includes(w)&&['LOOP',';','THEN','BEGIN','ELSE'].includes(prev))note('OL017',i);
   if(w==='EXECUTE'&&next==='IMMEDIATE')dynamic=i+1;
   if(['INTO','USING','RETURNING',';'].includes(w))dynamic=false;
   if(dynamic&&w==='||'){note('OL021',dynamic-1);dynamic=false}
   if(w==='SELECT'&&next==='DISTINCT'&&['COUNT','MAX','MIN','AVG','SUM'].includes(word(i+2))&&word(i+3)==='(')aggregate=i+1;
   if(aggregate>=0&&[',','GROUP','OVER','UNION','INTERSECT','MINUS','+','-','*','/'].includes(w))aggregate=-1;
   if(aggregate>=0&&(w===';'||i===t.length-1)){note('OL013',aggregate);aggregate=-1}
  }
  if(w==='CASE'&&prev!=='END'){
   const caseStmt=statementLevel&&['BEGIN',';','LOOP','THEN','ELSE'].includes(prev);
   stack.push({caseExpr:true,caseStmt,at:i});
  }
  if(frame.caseExpr&&['WHEN','THEN','ELSE'].includes(w)){
   frame.filter=w==='WHEN';frame.logic=null;frame.reported=false;frame.between=false;
  }
  if(frame.caseExpr&&w==='END'&&(!frame.caseStmt||next==='CASE'))stack.pop();
  if(w==='CROSS'&&next==='JOIN')note('OL012',i);
  if(w==='WHEN'&&next==='OTHERS'&&word(i+2)==='THEN'){
   const k=i+(word(i+3)==='RETURN'?4:word(i+4)===':='?5:0);
   if(k>i&&((/^(?:[0-9]+|FALSE|TRUE|STRING_LITERAL|NULL)$/.test(word(k))&&word(k+1)===';')||
     (word(k)==='-'&&/^\d+$/.test(word(k+1))&&word(k+2)===';')))note('OL032',i);
  }
  if(frame.filter&&['UPPER','LOWER','TRUNC','TO_CHAR','TRIM','LTRIM','RTRIM','TO_NUMBER','ABS','ROUND','SUBSTR','NVL'].includes(w)&&next==='('&&/^[A-Z][A-Z0-9_$#]*$/.test(word(i+2)||'')&&!['STRING_LITERAL','SYSDATE','CURRENT_DATE','SYSTIMESTAMP','NULL'].includes(word(i+2))&&word(i-1)!==':'){
   let close=i+(word(i+3)==='.'?5:3);
   for(let arg=0;arg<2&&word(close)===',';arg++){
    let n=close+1;
    if(word(n)==='STRING_LITERAL')n++;
    else if(word(n)===':'&&/^[A-Z][A-Z0-9_$#]*$/.test(word(n+1)||''))n+=2;
    else {
     if(['+','-'].includes(word(n)))n++;
     if(!/^\d+$/.test(word(n)||''))break; n++;
     if(word(n)==='.'&&/^\d+$/.test(word(n+1)||''))n+=2;
    }
    close=n;
   }
   const op=['=','<>','!=','<','>','<=','>='];
   const boundary=x=>!x||['WHERE','ON','HAVING','AND','OR','(',';',')','GROUP','ORDER','THEN','ELSE','END'].includes(x);
   let left=i-2;
   while(left>=0&&i-left<=10&&!boundary(word(left)))left--;
   const parts=t.slice(left+1,i-1);
   const lhs=parts.map(x=>s.slice(x.at,x.end)).join('');
   const direct=parts.length===1&&parts[0].v==='STRING_LITERAL'||
     /^(?:[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:E[+-]?\d+)?|:[\w$#]+|[A-Z][A-Z0-9_$#]*(?:\.[A-Z][A-Z0-9_$#]*)?)$/i.test(lhs)&&boundary(word(left))&&parts.length>0;
   let reverse=op.includes(prev)&&direct&&boundary(word(close+1));
   if(reverse&&w==='NVL'){
    let where=i-1;while(where>=0&&!['WHERE',';','SELECT'].includes(word(where)))where--;
    let from=where-1;while(from>=0&&!['FROM',';','SELECT'].includes(word(from)))from--;
    const relation=word(from)==='FROM'&&word(where)==='WHERE'?t.slice(from+1,where).map(x=>x.v).join(' '):'';
    const m=/^(?:[A-Z][A-Z0-9_$#]* \. )?([A-Z][A-Z0-9_$#]*)(?: ([A-Z][A-Z0-9_$#]*))?$/.exec(relation);
    reverse=!!m&&word(i+3)==='.'&&word(i+2)===(m[2]||m[1]);
   }
   const forward=op.concat(['LIKE','IN','BETWEEN']).includes(word(close+1))||
     word(close+1)==='IS'&&(word(close+2)==='NULL'||word(close+2)==='NOT'&&word(close+3)==='NULL');
   if(word(close)===')'&&(forward||reverse))note('OL009',i);
  }
  if(w==='('){stack.push({filter:frame.filter,list:prev==='IN'&&word(i-2)==='NOT'});continue}
  if(w===')'){if(stack.length===1)inputError('Unexpected closing parenthesis.',i);stack.pop();continue}
  if(w===';'){
   while(stack.at(-1)?.caseExpr&&!stack.at(-1)?.caseStmt)stack.pop();
   if(stack.some((f,k)=>k>0&&!f.caseStmt))throw Error('Check parentheses before the semicolon.');
   if(stack.length===1)stack[0]={};
   else Object.assign(stack.at(-1),{filter:false,logic:null,reported:false,between:false});
   continue
  }
  if(['SELECT','WHERE','ON','HAVING','GROUP','ORDER','UNION','MINUS','INTERSECT','JOIN','RETURNING','IF','ELSIF','THEN','ELSE','LOOP','FROM','SET'].includes(w)){
   frame.filter=['WHERE','ON','HAVING','IF','ELSIF'].includes(w)&&prev!=='END';frame.between=false;frame.logic=null;frame.reported=false;
  }
  if(frame.filter){
   if(w==='BETWEEN')frame.between=true;
   if(w==='AND'&&frame.between)frame.between=false;
   else if(w==='AND'||w==='OR'){
    if(frame.logic&&frame.logic!==w&&!frame.reported){note('OL001',i);frame.reported=true}
    frame.logic=w;
   }
  }
  const comparisons=['=','!=','<>','^=','<','>','<=','>=','LIKE'];
  if(frame.filter&&comparisons.includes(w)&&!comparisons.includes(prev)&&!comparisons.includes(next)&&(literalNull(t,i+1,1)||literalNull(t,i-1,-1)))note('OL005',i);
  if(w==='LIKE'&&next==='STRING_LITERAL'&&['%','_'].includes(t[i+1].first))note('OL011',i);
  if(w==='WHEN'&&next==='OTHERS'&&word(i+2)==='THEN'&&word(i+3)==='NULL'&&word(i+4)===';')note('OL015',i);
  if(w==='/'&&prev&&prev!==';'&&zeroDivisor(t,i))note('OL018',i);
  if(frame.list&&w==='NULL'&&['(',','].includes(prev)&&[')',','].includes(next))note('OL024',i);
  if(statementLevel&&['UPDATE','DELETE'].includes(w)&&(!prev||prev===';'||prev==='BEGIN'||prev==='THEN'||prev==='ELSE'||prev==='LOOP'||scriptSeparator(s,t[i-1])||forallPrefix(t,forall,i,s))){
   if(unfilteredDml(t,i,s))note('OL026',i);
  }
  if(statementLevel&&['UPDATE','DELETE','INSERT','MERGE'].includes(w))forall=-1;
 }
 if(stack.some((f,k)=>k>0&&!f.caseExpr))throw Error('Unclosed parenthesis.');
 if(stack.at(-1)?.caseStmt)throw Error('Unclosed procedural CASE. Expected END CASE.');
 if(stack.at(-1)?.caseExpr)inputError('Unclosed CASE expression. Expected END.',stack.at(-1).at);
 extra(t,note,s,flat);return findings.sort((a,b)=>a.at-b.at);
}
