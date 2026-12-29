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
 OL023:['Repeated comparison','Check whether a different column or value was intended.',"SELECT * FROM books WHERE id = 4 AND id = 4;"],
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
function predicateChecks(t,note){
 const v=t.map(x=>x.v),levels=[];
 let nesting=0;
 for(const w of v){if(w===')')nesting--; levels.push(nesting); if(w==='(')nesting++;}
 const name=x=>/^[A-Z][A-Z0-9_$#]*$/.test(x||'');
 const number=x=>/^\d+$/.test(x)&&Number.isSafeInteger(+x);
 const ops=['=','<>','!=','<','>','<=','>='];
 function constraints(a,pos){
  const bounds=new Map();
  let conflict=false,repeated=false,conflictAt,repeatAt;
  for(let i=0;i<a.length;){
   const term=i;
   let x=a[i++],op=a[i++],y=a[i++];
   if(number(x)&&name(y)){
    [x,y]=[y,x];op=({'<':'>','>':'<','<=':'>=','>=':'<='})[op]||op;
   }
   if(!name(x))return;
   const b=bounds.get(x)||{lo:-Infinity,hi:Infinity,excluded:new Set()};
   bounds.set(x,b);
   if(op==='IS'){
    if(y==='NOT'&&a[i++]==='NULL')b.present=true;
    else if(y==='NULL'){if(b.absent)repeated=true;b.absent=true}
    else return;
   }else{
    if(!number(y))return;
    b.present=true;
    const n=+y;
    if(op==='BETWEEN'){
     if(a[i++]!=='AND'||!number(a[i]))return;
     b.lo=Math.max(n,b.lo);b.hi=Math.min(+a[i++],b.hi);
    }else if(op==='='){
     if(b.equal===n)repeated=true;
     b.equal=n;b.lo=Math.max(n,b.lo);b.hi=Math.min(n,b.hi);
    }else if(op==='!='||op==='<>')b.excluded.add(n);
    else if(ops.includes(op)){
     const lower=op.startsWith('>'),side=lower?'lo':'hi';
     if(b[side]!== (lower?-Infinity:Infinity))repeated=true;
     b[side]=lower?Math.max(n,b.lo):Math.min(n,b.hi);
     if(op.length===1)b.excluded.add(n);
    }else return;
   }
   if((b.absent&&b.present)||b.lo>b.hi||(b.lo===b.hi&&b.excluded.has(b.lo)))conflict=true;
   if(conflict&&conflictAt===undefined)conflictAt=term;
   if(repeated&&repeatAt===undefined)repeatAt=term;
   if(i<a.length&&a[i++]!=='AND')return;
  }
  if(conflict||repeated)note(conflict?'OL022':'OL023',pos+1+(conflict?conflictAt:repeatAt));
 }
 function rejects(a,alias,depth=0){
  if(depth>32)return false;
  let level=0,start=0,between=false,group=false;
  for(let i=0;i<=a.length;i++){
   if(a[i]==='(')level++;
   if(a[i]===')')level--;
   if(level)continue;
   if(a[i]==='BETWEEN')between=true;
   if(a[i]==='AND'&&between){between=false;continue}
   if(i<a.length&&!['AND','OR'].includes(a[i]))continue;
   const p=a.slice(start,i);start=i+1;
   if(p[0]==='('&&p.at(-1)===')')group ||= rejects(p.slice(1,-1),alias,depth+1);
   else if(p[0]===alias&&p[1]==='.'&&name(p[2])){
    const rhs=p.slice(4);
    group ||= (p[3]==='IS'&&rhs.join(' ')==='NOT NULL')||
      ((ops.includes(p[3])||p[3]==='LIKE')&&((rhs.length===1&&(number(rhs[0])||rhs[0]==='STRING_LITERAL'))||
       (rhs.length===2&&rhs[0]===':'&&name(rhs[1]))))||
      (p[3]==='BETWEEN'&&number(p[4])&&p[5]==='AND'&&number(p[6])&&p.length===7)||
      (p[3]==='IN'&&p[4]==='('&&p.at(-1)===')'&&p.slice(5,-1).every(x=>number(x)||x===','||x==='STRING_LITERAL'));
   }
   if(a[i]==='OR'){if(!group)return false;group=false}
  }
  return group;
 }
 for(let i=0;i<v.length;i++){
  if(!['WHERE','WHEN'].includes(v[i]))continue;
  let j=i+1;
  while(j<v.length&&j-i<=512&&levels[j]>=levels[i]&&!(levels[j]===levels[i]&&[';','GROUP','ORDER','THEN','RETURNING','UNION','HAVING'].includes(v[j])))j++;
  if(j-i>512)continue;
  const a=v.slice(i+1,j);
  constraints(a,i+1);
  if(v[i]!=='WHERE')continue;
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
  for(let n=0;n<a.length;n++){
   if(levels[i+1+n]===levels[i]&&a[n+1]==='.'&&a[n+3]==='('&&a[n+4]==='+'&&a[n+5]===')')nullable.add(a[n]);
  }
  for(const alias of nullable)if(rejects(a,alias)){
   let nestedQuery=0; const frames=[];
   const at=a.findIndex((x,n)=>{
    if(x==='('){const q=['SELECT','WITH'].includes(a[n+1]);frames.push(q);if(q)nestedQuery++;}
    if(x===')'&&frames.pop())nestedQuery--;
    return !nestedQuery&&x===alias&&a[n+1]==='.'&&a[n+3]!=='(';
   });
   note('OL004',i+1+(at<0?a.indexOf(alias):at));
  }
  if(tables.includes(',')&&!nullable.size&&!a.includes('OR')&&!a.includes('SELECT')){
   const aliases=tables.join(' ').split(' , ').map(s=>s.match(/^\w+(?: \. \w+)? (\w+)$/)?.[1]);
   if(aliases.includes(undefined)||new Set(aliases).size!==aliases.length)continue;
   const connected=new Set();
   let simple=true;
   for(const term of a.join(' ').split(' AND ')){
    const match=term.match(/^(\w+) \. \w+ (=|<>|!=|>=|<=|>|<) (\w+) \. \w+$/);
    if(match&&match[1]!==match[3]){connected.add(match[1]);connected.add(match[3])}
    else if(!/^\w+ \. \w+ (?:IS (?:NOT )?NULL|(?:=|<>|!=|>=|<=|>|<) (?:\d+|STRING_LITERAL|: \w+))$/.test(term))simple=false;
   }
   if(simple&&aliases.some(x=>!connected.has(x))){
    const missing=aliases.findIndex((x,n)=>n>0&&!connected.has(x));
    const separators=tables.flatMap((x,n)=>x===','?[n]:[]);
    note('OL025',k+2+separators[Math.max(0,missing-1)]);
   }
  }
 }
}

function extra(t,note,source){
 predicateChecks(t,note);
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
   const reverse=op.includes(prev)&&direct&&boundary(word(close+1));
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
  if(frame.filter&&['=','!=','<>','^=','<','>','<=','>=','LIKE'].includes(w)&&(literalNull(t,i+1,1)||literalNull(t,i-1,-1)))note('OL005',i);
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
 extra(t,note,s);return findings.sort((a,b)=>a.at-b.at);
}
