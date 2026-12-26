/* Conservative local source evidence. No database calls or SQL execution.
   Every result points to an existing token. Unknown types/scopes remain unknown. */
function inspectStatement(source,tokens,inner=false,projection=null,rows=null,cause=null){
 const t=tokens, w=i=>t[i]?.v, out=[], pairs=new Map(), reversePairs=new Map(), stack=[], definitions=new Map(), declarations=new Set(), calls=[];
 if(t.length>100000)return out;
 for(let i=0;i<t.length;i++){
  if(w(i)==='(')stack.push(i);
  else if(w(i)===')'&&stack.length){const start=stack.pop();pairs.set(start,i);reversePairs.set(i,start)}
 }
 const id=v=>/^[A-Z][A-Z0-9_$#]*$/.test(v||'');
 const number=v=>/^\d+$/.test(v||'');
 function note(i,k,ru,en,detail='',level='candidate'){
  if(t[i]&&out.length<100)out.push({token:t[i],k,ru,en,detail,level});
 }
 function text(i){
  if(w(i)!=='STRING_LITERAL')return null;
  const raw=source.slice(t[i].at,t[i].end);
  if(/^n?q'/i.test(raw))return raw.slice(raw.toLowerCase().startsWith('nq')?4:3,-2);
  return raw.slice(/^n'/i.test(raw)?2:1,-1).replaceAll("''","'");
 }
 function split(a,b){
  if(b-a>8192)return null;
  if(a===b)return [];
  const parts=[];let start=a,caseDepth=0;
  for(let i=a;i<b;i++){
   if(w(i)==='('){const end=pairs.get(i);if(end===undefined||end>=b)return null;i=end;continue}
   if(w(i)==='CASE')caseDepth++;
   if(w(i)==='END'&&caseDepth)caseDepth--;
   if(w(i)===','&&!caseDepth){if(i===start)return null;parts.push([start,i]);start=i+1}
  }
  if(caseDepth||start===b)return null;
  parts.push([start,b]);return parts;
 }
 function until(a,stop,max=8192){
  let depth=0;
  for(let i=a;i<t.length&&i-a<max;i++){
   const v=w(i);
   if(v==='('){const end=pairs.get(i);if(end===undefined)return -1;i=end;continue}
   if(v==='CASE')depth++;
   if(v==='END'&&depth)depth--;
   if(!depth&&stop.has(v))return i;
   if(v===';'||v===')')return -1;
  }
  return -1;
 }
 function list(i){const end=pairs.get(i);return end===undefined?null:split(i+1,end)}
 function wildcard(part){const [a,b]=part;return (b===a+1&&w(a)==='*')||(w(b-1)==='*'&&w(b-2)==='.'&&b-a>=3)}
 function family(a,b){
  if(a>=b)return 'unknown';
  while(w(a)==='('&&pairs.get(a)===b-1){a++;b--}
  if(b===a+1){
   if(w(a)==='STRING_LITERAL')return text(a)===''?'null':'text';
   if(number(w(a)))return 'number';
   if(['TRUE','FALSE'].includes(w(a)))return 'boolean';
   if(w(a)==='NULL')return 'null';
  }
  const raw=source.slice(t[a]?.at,t[b-1]?.end);
  if(/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?[fFdD]?$/.test(raw))return 'number';
  if(b===a+2&&['+','-'].includes(w(a))&&number(w(a+1)))return 'number';
  if(b===a+2&&['DATE','TIMESTAMP'].includes(w(a))&&w(a+1)==='STRING_LITERAL')return 'date';
  if(b===a+3&&number(w(a))&&w(a+1)==='.'&&number(w(a+2)))return 'number';
  if(w(a+1)==='('&&pairs.get(a+1)===b-1){
   if(['TO_NUMBER','COUNT','SUM','AVG','LENGTH'].includes(w(a)))return 'number';
   if(['TO_CHAR','TO_NCHAR','UPPER','LOWER','TRIM'].includes(w(a)))return 'text';
   if(['TO_DATE','TO_TIMESTAMP'].includes(w(a)))return 'date';
  }
  return 'unknown';
 }
 const boundaries=new Set(['WHERE','ON','HAVING','WHEN','IF','ELSIF','AND','OR','THEN','ELSE','END','GROUP','ORDER','FETCH','OFFSET','RETURNING','LOOP',';',',','UNION','INTERSECT','MINUS']);
 function operand(i,dir){
  let j=i+dir,steps=0;
  while(j>=0&&j<t.length&&steps++<64){
   const v=w(j);
   if(dir<0&&v===')'&&reversePairs.has(j)){j=reversePairs.get(j)-1;continue}
   if(dir>0&&v==='('&&pairs.has(j)){j=pairs.get(j)+1;continue}
   if(boundaries.has(v)||v==='('||v===')'||(lookup&&['JOIN','INNER','LEFT','RIGHT','FULL','CROSS'].includes(v)))break;
   j+=dir;
  }
  if(steps>=64)return null;
  return dir<0?[j+1,i]:[i+1,j];
 }
 function field(a,b){
  return (b===a+1&&id(w(a))&&!['NULL','TRUE','FALSE','STRING_LITERAL','QUOTED_ID','SYSDATE','SYSTIMESTAMP','CURRENT_DATE','CURRENT_TIMESTAMP','ROWNUM','LEVEL','USER'].includes(w(a)))||
   (b===a+3&&id(w(a))&&w(a+1)==='.'&&id(w(a+2))&&!['STRING_LITERAL','QUOTED_ID'].includes(w(a+2)));
 }
 function resolveColumns(){
  if(!['WITH','SELECT'].includes(w(0))||(!rows?.length&&!t.some(x=>x.v==='UNION')))return null;
  if(t.some(({v},i)=>(v===';'&&i<t.length-1)||['QUOTED_ID','INTO','@','MINUS','INTERSECT','PIVOT','UNPIVOT','MODEL','MATCH_RECOGNIZE'].includes(v)))return null;
  const parsed=new Set(),ctes=new Map(),derived=[];
  const tables=new Map();
  for(const [owner,name,col,raw] of rows||[]){
   if(!tables.has(name))tables.set(name,new Map());
   const owners=tables.get(name);
   if(!owners.has(owner))owners.set(owner,new Map());
   const cols=owners.get(owner),type=String(raw).split('(')[0].trim().toUpperCase();
   cols.set(col,cols.has(col)?null:{type,kind:typeFamily(type),col});
  }
  const joins=new Set(['JOIN','LEFT','RIGHT','FULL','INNER','CROSS']);
  const stops=new Set([undefined,';',')','UNION','WHERE','GROUP','ORDER','HAVING','FETCH','OFFSET','FOR','CONNECT','START']);
  const separators=new Set([...joins,...stops,',','ON','USING']);
  function scope(select,end,depth){
   parsed.add(select);
   const from=until(select+1,new Set(['FROM']));
   if(from<0||from>=end)return null;
   let j=from+1;
   const sources=new Map();
   while(j<end){
    let alias,cols;
    if(w(j)==='('&&pairs.has(j)){
     const close=pairs.get(j);
     if(close>=end||derived.length>=32)return null;
     derived.push([j,close]);
     cols=projectionOf(j+1,close,depth+1);
     j=close+1;alias=w(j++);
    }else{
     const owner=w(j+1)==='.'?w(j):null;
     if(owner)j+=2;
     const table=w(j++);
     if(!id(table))return null;
     alias=separators.has(w(j))?table:w(j++);
     const owners=tables.get(table);
     cols=!owner&&ctes.has(table)?ctes.get(table):
      owner?owners?.get(owner):owners?.size===1?owners.values().next().value:null;
    }
    if(!id(alias)||sources.has(alias)||sources.size>=32)return null;
    if(!cols)return null;
    sources.set(alias,cols);
    if(w(j)==='ON'){
     const condition=j+1;
     j=until(condition,separators);
     if(j<0){
      if(end-condition>=8192)return null;
      break;
     }
     if(j===condition)return null;
    }else if(w(j)==='USING'&&pairs.has(j+1))j=pairs.get(j+1)+1;
    if(j>=end||stops.has(w(j)))break;
    if(w(j)===','){j++;continue}
    if(!joins.has(w(j)))return null;
    if(w(j)!=='JOIN')j++;
    if(w(j)==='OUTER')j++;
    if(w(j++)!=='JOIN')return null;
   }
   function find(a,b){
    if(!field(a,b))return null;
    const name=w(b-1);
    if(b===a+3)return sources.get(w(a))?.get(name);
    let match;
    for(const cols of sources.values())if(cols.has(name)){
     if(match!==undefined)return null;
     match=cols.get(name);
    }
    return match;
   }
   return {find,from};
  }
  // Preserve only visible output names. Do not infer arithmetic or user function types.
  function expression(a,b,block){
   let end=b,name;
   if(w(b-2)==='AS'){end=b-2;name=w(b-1)}
   else if(b>a+1&&id(w(b-1))&&w(b-2)!=='.'&&w(b-1)!=='STRING_LITERAL'){
    end=b-1;name=w(b-1);
   }
   const col=block?.find(a,end);
   if(col)return {...col,col:name||w(end-1)};
   let kind=family(a,end);
   if(w(a)==='CAST'&&pairs.get(a+1)===end-1){
    const as=until(a+2,new Set(['AS']));
    if(as>a+2&&as<end-2)kind=typeFamily(w(as+1));
   }
   return {kind,col:name,type:({text:'VARCHAR2',number:'NUMBER',date:'DATE'})[kind]};
  }
  function projectionOf(select,end,depth,names){
   if(depth>8||w(select)!=='SELECT'||t.slice(select,end).some(x=>x.v==='UNION'))return null;
   const block=scope(select,end,depth);
   if(!block)return null;
   const parts=columns(select,block.from);
   if(!parts||(names&&parts.length!==names.length))return null;
   const result=new Map();
   for(const [k,[a,b]] of parts.entries()){
    const col=expression(a,b,block),name=names?.[k]||col.col;
    if(!col.type||!id(name)||result.has(name))return null;
    result.set(name,{...col,col:name});
   }
   return result;
  }
  function columns(select,from){
   const parts=split(select+(['DISTINCT','UNIQUE','ALL'].includes(w(select+1))?2:1),from);
   return parts?.length&&!parts.some(wildcard)?parts:null;
  }
  let start=0;
  if(w(0)==='WITH'){
   start++;
   while(true){
    const name=w(start++);
    if(!id(name)||ctes.has(name)||ctes.size>=32)return null;
    let names;
    if(w(start)==='('){
     const fields=list(start);
     if(!fields?.length||fields.some(([a,b])=>b!==a+1||!id(w(a))))return null;
     names=fields.map(([a])=>w(a));start=pairs.get(start)+1;
    }
    if(w(start++)!=='AS'||!pairs.has(start))return null;
    const end=pairs.get(start);
    ctes.set(name,null);
    const cols=projectionOf(start+1,end,1,names);
    if(!cols)return null;
    ctes.set(name,cols);
    start=end+1;
    if(w(start)!==',')break;
    start++;
   }
  }
  const branches=[];
  while(start<t.length){
   if(w(start)!=='SELECT'||branches.length>=32)return null;
   let end=start+1;
   for(;end<t.length&&w(end)!=='UNION';end++){
    if(w(end)==='('&&pairs.has(end))end=pairs.get(end);
   }
   const block=scope(start,end,0);
   const from=block?.from??until(start+1,new Set(['FROM']));
   const parts=from>start&&from<end?columns(start,from):null;
   branches.push({start,end,block,parts});
   start=end+(w(end+1)==='ALL'?2:1);
  }
  // Reject unparsed subqueries instead of applying an outer alias to their tokens.
  if(t.some(({v},i)=>v==='SELECT'&&!parsed.has(i)))return null;
  if(branches.length>1&&branches.every(x=>x.parts)){
   const width=branches[0].parts.length,known=[];
   for(const [idx,{start,parts,block}] of branches.entries()){
    if(parts.length!==width){
     note(start,'union-width','UNION · ветвь '+(idx+1)+' · выровняйте число столбцов','UNION · branch '+(idx+1)+' · align column counts',parts.length+' ≠ '+width,'strong');
     continue;
    }
    for(const [k,[a,b]] of parts.entries()){
     const {kind}=expression(a,b,block);
     if(!['number','text','date'].includes(kind))continue;
     if(!known[k])known[k]=kind;
     else if(known[k]!==kind)
      note(a,'union-type','UNION · ветвь '+(idx+1)+', столбец '+(k+1)+' · проверьте тип перед CAST',
       'UNION · branch '+(idx+1)+', column '+(k+1)+' · check types before CAST',known[k]+' / '+kind);
    }
   }
  }
  if(!rows?.length||!branches.some(x=>x.block))return null;
  return (a,b)=>{
   if(derived.some(([lo,hi])=>lo<=a&&a<hi))return null;
   return branches.find(x=>a>x.start&&b<=x.end)?.block?.find(a,b);
  };
 }
 const lookup=resolveColumns();
 function columnHint(range,col,ru,en){
  const [a,b]=range;
  note(a,'schema-number',ru,en,col.col+' · '+col.type);
  const last=out.at(-1);
  if(last?.token===t[a]&&last.k==='schema-number')last.token={...t[a],end:t[b-1].end};
 }
 function numberText(value){
  return value.trim()===''||/^[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[Ee][+-]?\d+)?$/.test(value.trim());
 }
 function syntax(i){
  const a=w(i),b=w(i+1),c=w(i+2);
  const end=v=>v===undefined||[';',')','FROM','INTO','WHERE','GROUP','ORDER','HAVING','UNION','INTERSECT','MINUS','FETCH','OFFSET','THEN','ELSE','END'].includes(v);
  const selectStart=i===0||[';','(','BEGIN','THEN','ELSE','LOOP','AS','UNION','INTERSECT','MINUS','ALL',')'].includes(w(i-1));
  const privilegeList=b===','&&['INSERT','UPDATE','DELETE','REFERENCES','EXECUTE','ALTER','INDEX','SELECT'].includes(c);
  if(a==='SELECT'&&selectStart&&!privilegeList&&(end(b)||b===','||(['ALL','DISTINCT','UNIQUE'].includes(b)&&(end(c)||c===','))))
   note(i,'missing-expression','SELECT · нет выражения после SELECT','SELECT · missing projection','','strong');
  if(a===','&&['FROM','INTO'].includes(b))note(i,'missing-expression','Лишняя запятая перед секцией','Trailing comma before clause','','strong');
  if(['WHERE','ON','HAVING'].includes(a)&&(end(b)||['AND','OR','=',','].includes(b)))
   note(i,'missing-expression','Нет условия после секции','Missing predicate after clause','','strong');
  if(['AND','OR'].includes(a)&&(end(b)||['AND','OR'].includes(b)))note(i,'missing-expression','После AND / OR нет условия','Missing predicate after AND / OR','','strong');
  if(['GROUP','ORDER'].includes(a)&&b==='BY'&&end(c))note(i,'missing-expression','После BY нет выражения','Missing expression after BY','','strong');
  if(a==='SELECT'){
   let from=false;
   for(let j=i+1;j<t.length&&j-i<8192;j++){
    const v=w(j);
    if(v==='('&&pairs.has(j)){j=pairs.get(j);continue}
    if([';',')','UNION','INTERSECT','MINUS','SELECT'].includes(v))break;
    if(v==='FROM')from=true;
    if(from&&v==='LIMIT'&&number(w(j+1))&&w(j-1)!=='.')
     note(j,'unexpected-clause','LIMIT · проверьте диалект Oracle и FETCH FIRST','LIMIT · check Oracle row limiting syntax','','strong');
   }
  }
 }
 function typeFamily(v){
  if(['NUMBER','INTEGER','PLS_INTEGER','BINARY_INTEGER','BINARY_FLOAT','BINARY_DOUBLE','FLOAT','DECIMAL'].includes(v))return 'number';
  if(['VARCHAR2','VARCHAR','CHAR','NCHAR','NVARCHAR2','CLOB','NCLOB'].includes(v))return 'text';
  if(['DATE','TIMESTAMP'].includes(v))return 'date';
  if(v==='BOOLEAN')return 'boolean';
  return 'unknown';
 }
 const incompatible=(a,b)=>a!==b&&!['unknown','null'].includes(a)&&!['unknown','null'].includes(b);
 // A type difference may be accepted through implicit conversion; never call it a proven database error.
 function mixed(i,k,parts){
  if(lookup){
   const values=parts.map(range=>{
    const col=lookup(...range);
    return {range,col,kind:col?.kind||family(...range)};
   });
   const kinds=new Set(values.map(x=>x.kind));
   const target=values.find(x=>x.col&&x.kind==='text')||values.find(x=>x.col&&x.kind==='number');
   if(target&&kinds.has('number')&&kinds.has('text')){
    const label=w(i)==='DECODE'?(k==='search'?'DECODE search':'DECODE result'):w(i);
    columnHint(target.range,target.col,label+' · проверьте смешение текста и числа',label+' · check text and number types, align explicitly');
    return;
   }
  }
  if(k==='search'||k==='result')return;
  const types=[...new Set(parts.map(([a,b])=>family(a,b)).filter(v=>!['null','unknown'].includes(v)))];
  if(types.length>1)note(i,k,'Разные типы выражений · проверьте преобразование','Mixed expression types · verify conversion',types.join(' / '));
 }
 function calendarCheck(i,value,fmt){
  if(value===null||value===''||!fmt)return;
  const mask=fmt.replace(/^FX/,'');
  const formats={
   'YYYY-MM-DD':/^(\d{4})-(\d{2})-(\d{2})$/,
   'DD.MM.YYYY':/^(\d{2})\.(\d{2})\.(\d{4})$/,
   'DD/MM/YYYY':/^(\d{2})\/(\d{2})\/(\d{4})$/,
   'DD-MM-YYYY':/^(\d{2})-(\d{2})-(\d{4})$/,
   'DD.MM.RRRR':/^(\d{2})\.(\d{2})\.(\d{2}|\d{4})$/,
   'DD.MM.RR':/^(\d{2})\.(\d{2})\.(\d{2})$/,
   'YYYY-MM-DD HH24:MI:SS':/^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2}):(\d{2})$/,
   'DD.MM.YYYY HH24:MI:SS':/^(\d{2})\.(\d{2})\.(\d{4}) (\d{2}):(\d{2}):(\d{2})$/
  };
  if(!formats[mask])return;
  const match=value.match(formats[mask]);
  if(!match){note(i,'date','Сверьте дату и маску','Check date and mask',mask);return}
  const partsNum=match.slice(1).map(Number);
  const [y,m,d]=mask.startsWith('YYYY')?partsNum:partsNum.slice(0,3).reverse();
  const uncertainYear=mask.includes('RR')&&match[3].length===2;
  const leap=uncertainYear||y%4===0&&(y%100!==0||y%400===0);
  const days=[31,leap?29:28,31,30,31,30,31,31,30,31,30,31];
  if((!uncertainYear&&y<1)||m<1||m>12||d<1||d>days[m-1]||partsNum[3]>23||partsNum[4]>59||partsNum[5]>59)
   note(i,'date','Сверьте дату и маску','Check date and mask',mask,'strong');
 }
 function dateCheck(i,parts){
  if(!parts?.length)return;
  if(parts.length===1){note(i,'date-nls','Проверьте зависимость от NLS','Check NLS defaults');return}
  const value=parts[0][1]===parts[0][0]+1?text(parts[0][0]):null;
  const fmt=parts[1][1]===parts[1][0]+1?text(parts[1][0])?.toUpperCase():null;
  calendarCheck(i,value,fmt);
 }
 function selectParts(a){
  const start=['DISTINCT','ALL','UNIQUE'].includes(w(a))?a+1:a;
  const j=until(start,new Set(['FROM','INTO',';','UNION','INTERSECT','MINUS']));
  if(j<0||!['FROM','INTO'].includes(w(j)))return null;
  const bulk=w(j)==='INTO'&&w(j-2)==='BULK'&&w(j-1)==='COLLECT';
  const parts=split(start,bulk?j-2:j);
  return parts?.length&&!parts.some(wildcard)?{parts,j,bulk}:null;
 }
 function bindCount(items){
  const names=[];
  for(let i=0;i<items.length;i++)if(items[i].v===':'){
   const name=items[i+1]?.v;
   if(!/^(?:[A-Z][\w$#]*|\d+)$/.test(name||'')||['QUOTED_ID','STRING_LITERAL'].includes(name))return null;
   names.push(name);
  }
  return ['BEGIN','DECLARE','CALL'].includes(items[0]?.v)?new Set(names).size:names.length;
 }
 function outputTarget([a,b]){
  const variable=j=>id(w(j))&&!['STRING_LITERAL','NULL','TRUE','FALSE'].includes(w(j));
  return b===a+1&&variable(a)||b===a+3&&variable(a)&&w(a+1)==='.'&&variable(a+2)||
   b===a+2&&w(a)===':'&&(variable(a+1)||number(w(a+1)));
 }
 function returningWidth(i){
  // Count complete top-level lists only. A single record can hold multiple fields.
  const ret=until(i+1,new Set(['RETURNING','RETURN']));
  if(ret<0)return;
  const into=until(ret+1,new Set(['INTO']));
  if(into<0)return;
  const bulk=w(into-2)==='BULK'&&w(into-1)==='COLLECT';
  const expr=split(ret+1,bulk?into-2:into);
  if(!expr?.length||expr.some(wildcard))return;
  let end=until(into+1,new Set([';','LOG']));
  if(end<0){
   if(t.length-into>8192||t.slice(into+1).some(x=>x.v===';'))return;
   end=t.length;
  }
  const targets=split(into+1,end);
  if(!targets?.length||!targets.every(outputTarget)||expr.length===targets.length)return;
  if(targets.length===1&&w(into+1)!==':'&&targets[0][1]===into+2)return;
  note(ret,'returning-width','RETURNING · число выражений и получателей INTO','RETURNING · expressions / INTO targets',expr.length+' ≠ '+targets.length,'strong');
 }
 function dynamic(i,start){
  if(inner)return;
  let j=start,sql=text(j);
  if(sql!==null){
   j++;
   while(w(j)==='||'&&text(j+1)!==null){sql+=text(j+1);j+=2;if(sql.length>50000)break}
  }
  if(sql===null||sql.length>50000||![';','USING','INTO','RETURNING','BULK',undefined].includes(w(j))){
   note(i,'dynamic-unknown','Динамический SQL · итоговый текст неизвестен','Dynamic SQL · check final SQL and USING manually');return;
  }
  try{
   const innerTokens=tokenize(sql);
   const shape={};
   for(const hit of inspectStatement(sql,innerTokens,true,shape))
    note(i,hit.k,'Динамический SQL · '+hit.ru,'Dynamic SQL · '+hit.en,hit.detail,hit.level);
   const ordinary=['SELECT','WITH','INSERT','UPDATE','DELETE','MERGE'].includes(innerTokens[0]?.v);
   if(innerTokens[0]?.v==='WITH'&&innerTokens.some(v=>['FUNCTION','PROCEDURE'].includes(v.v)))return;
   if(ordinary&&innerTokens.some(v=>v.v===';'))
    note(i,'dynamic-syntax','SQL внутри строки содержит разделитель ; · для одной SQL-команды он не нужен','SQL string contains a statement separator ; · omit it for a single SQL command','','strong');
   if(innerTokens.some((v,k)=>v.v===','&&innerTokens[k+1]?.v==='FROM'))
    note(i,'dynamic-syntax','Запятая перед FROM внутри строки','Comma before FROM in SQL string','','strong');
   try{for(const hit of review(sql).slice(0,3))
    note(i,'dynamic-rule','Динамический SQL · '+hit.code,'Dynamic SQL · '+hit.code);
   }catch{note(i,'dynamic-syntax','Сверьте кавычки и скобки в итоговом SQL','Check quotes and parentheses in generated SQL')}
   const kind=innerTokens[0]?.v;
   const query=['SELECT','WITH'].includes(kind);
   const dml=['UPDATE','DELETE','INSERT'].includes(kind);
   if(!ordinary&&!['BEGIN','DECLARE','CALL'].includes(kind))return;
   if(ordinary&&innerTokens.some(x=>x.v===';'))return;
   // INTO and BULK COLLECT INTO describe result targets, independent of USING.
   if(query&&w(i)==='EXECUTE'){
    if(w(j)==='BULK'&&w(j+1)==='COLLECT'&&w(j+2)==='INTO')j+=2;
    if(w(j)==='INTO'){
     const end=until(j+1,new Set(['USING',';','RETURNING','BULK']));
     const targets=end<0?null:split(j+1,end);
     if(!targets?.length){
      if(end===j+1)note(j,'dynamic-empty','INTO · укажите получателя','INTO · specify a target');
      return;
     }
     // A single identifier may denote a record or a collection of records.
     if(shape.width&&targets.every(outputTarget)&&targets.length!==shape.width&&
        !(targets.length===1&&targets[0][1]===j+2&&w(j+1)!==':'))
      note(j,'dynamic-width','Сверьте столбцы SELECT и получателей INTO','Compare SELECT columns with INTO targets',shape.width+' ≠ '+targets.length,'strong');
     j=end;
    }
   }
   const returning=dml?innerTokens.findIndex(x=>['RETURNING','RETURN'].includes(x.v)):-1;
   let args=[];
   if(w(j)==='USING'){
    const end=until(j+1,new Set([';','RETURNING','RETURN','INTO','BULK']));
    if(end<0)return;
    args=split(j+1,end);
    if(!args?.length){
     if(end===j+1)note(j,'dynamic-empty','USING · укажите значение','USING · specify a value');
     return;
    }
    for(const [a,b] of args){
     const first=w(a)==='IN'?a+1:a;
     const output=w(first)==='OUT';
     const value=output?first+1:first;
     if(ordinary&&output)note(first,'dynamic-mode','USING · для SQL используйте IN, результат передайте через INTO или RETURNING INTO','USING · use IN for SQL and INTO or RETURNING INTO for results');
     if(value+1===b&&w(value)==='NULL')note(value,'dynamic-null','USING NULL · передайте неинициализированную переменную','USING NULL · bind an uninitialized variable');
    }
    if(query&&w(i)==='EXECUTE'&&(w(end)==='INTO'||(w(end)==='BULK'&&w(end+1)==='COLLECT'&&w(end+2)==='INTO'))){
     note(end,'dynamic-order','Перенесите INTO перед USING','Move INTO before USING');return;
    }
    j=end;
   }
   if(dml&&returning<0&&w(j)==='RETURNING'&&
      (w(j+1)==='INTO'||(w(j+1)==='BULK'&&w(j+2)==='COLLECT'&&w(j+3)==='INTO'))){
    note(j,'dynamic-return','В строке DML отсутствует RETURNING INTO','The DML string has no RETURNING INTO clause');return;
   }
   if(returning>=0){
    // Accept only a direct list of output placeholders and simple target variables.
    if(w(j)===';'){
     const into=innerTokens.findIndex((x,k)=>k>returning&&x.v==='INTO');
     if(into>returning&&innerTokens[into+1]?.v===':')note(i,'dynamic-return','Добавьте RETURNING INTO после строки SQL и USING','Add RETURNING INTO after the SQL string and any USING clause');
     return;
    }
    if(!['RETURNING','RETURN'].includes(w(j)))return;
    j++;
    if(w(j)==='BULK'&&w(j+1)==='COLLECT')j+=2;
    if(w(j)!=='INTO')return;
    const end=until(j+1,new Set([';']));
    const targets=end<0?null:split(j+1,end);
    if(!targets?.length||!targets.every(outputTarget))return;
    const into=innerTokens.findIndex((x,k)=>k>returning&&x.v==='INTO');
    if(into<=returning+1||innerTokens.slice(returning,into).some(x=>x.v===':'))return;
    const outputs=innerTokens.slice(into+1);
    const count=bindCount(outputs);
    if(!count||outputs.length!==3*count-1||!outputs.every((x,k)=>k%3===0?x.v===':':k%3===2?x.v===',':true))return;
    if(count!==targets.length)note(i,'binds-out','Динамический SQL · выходные параметры RETURNING / INTO','Dynamic SQL · RETURNING placeholders / INTO targets',count+' ≠ '+targets.length,'strong');
   }else if(![';',undefined].includes(w(j)))return;
   const expected=bindCount(returning<0?innerTokens:innerTokens.slice(0,returning));
   if(expected!==null&&expected!==args.length)note(i,'binds','Динамический SQL · число bind-параметров и USING','Dynamic SQL · bind placeholders / USING',expected+' ≠ '+args.length,'strong');
  }catch{note(i,'dynamic-syntax','Сверьте кавычки и скобки в итоговом SQL','Check quotes and parentheses in generated SQL')}
 }
 // Parse declared signatures with named/default parameters. Only local unqualified calls are compared.
 for(let i=0;i<t.length;i++){
  if(!['PROCEDURE','FUNCTION'].includes(w(i))||!id(w(i+1)))continue;
  const name=w(i+1),open=i+2;
  if(w(open)!=='(')continue;
  declarations.add(i+1);
  const parts=list(open);if(!parts)continue;
  const params=parts.map(([a,b])=>{
   if(!id(w(a)))return null;
   let j=a+1,mode='IN';
   if(w(j)==='IN'){j++;if(w(j)==='OUT'){mode='IN OUT';j++}}
   else if(w(j)==='OUT'){mode='OUT';j++}
   if(w(j)==='NOCOPY')j++;
   return {name:w(a),mode,type:typeFamily(w(j)),optional:t.slice(j,b).some(x=>['DEFAULT',':='].includes(x.v))};
  });
  if(params.some(x=>!x))continue;
  if(!definitions.has(name))definitions.set(name,[]);
  definitions.get(name).push(params);
 }
 function checkCall(i){
  const defs=definitions.get(w(i));if(!defs||declarations.has(i)||w(i-1)==='.'||['PROCEDURE','FUNCTION'].includes(w(i-1)))return;
  const args=list(i+1);if(!args)return;
  const actual=args.map(([a,b])=>({name:w(a+1)==='=>'&&id(w(a))?w(a):null,a:w(a+1)==='=>'?a+2:a,b}));
  function match(params){
   const used=new Set();let positional=0,named=false,typeMismatch=false,outLiteral=false;
   for(const arg of actual){
    if(arg.name)named=true;
    else if(named)return {struct:false};
    const j=arg.name?params.findIndex(p=>p.name===arg.name):positional++;
    if(j<0||j>=params.length||used.has(j))return {struct:false};
    used.add(j);
    const p=params[j],f=family(arg.a,arg.b);
    if(p.mode!=='IN'&&f!=='unknown')outLiteral=true;
    if(incompatible(p.type,f)&&!typeMismatch)typeMismatch={at:arg.a,detail:p.name+' · '+f+' → '+p.type};
   }
   if(params.some((p,j)=>!p.optional&&!used.has(j)))return {struct:false};
   return {struct:true,typeMismatch,outLiteral};
  }
  const matches=defs.map(match).filter(x=>x.struct);
  if(!matches.length)note(i,'args','Число / имена аргументов вызова и объявлений','Call / declared argument counts or names',args.length+' / '+defs.map(d=>d.length).join(', '),'candidate');
  else if(matches.every(x=>x.outLiteral))note(i,'args-out','OUT-параметр требует переменной','OUT parameter requires an assignable variable','','strong');
  else if(matches.every(x=>x.typeMismatch)){
   const mismatch=matches.length===1?matches[0].typeMismatch:null;
   note(mismatch?.at??i,'args-type','Сверьте тип аргумента с объявлением','Check argument type against declaration',mismatch?.detail||'');
  }
 }
 // Only bind FETCH to unambiguous declarations in a single simple unit.
 const cursors=new Map();
 let units=0;
 for(let k=0;k<t.length;k++){
  if(w(k)==='BEGIN'&&++units>1){cursors.clear();break}
  if(w(k)!=='CURSOR'||!id(w(k+1)))continue;
  const name=w(k+1);
  let j=k+2;
  const params=w(j)==='('?list(j):[];
  if(w(j)==='('&&pairs.has(j))j=pairs.get(j)+1;
  const src=w(j)==='IS'&&w(j+1)==='SELECT'?selectParts(j+2):null;
  cursors.set(name,!cursors.has(name)&&src&&w(src.j)==='FROM'?{at:k,width:src.parts.length,params}:null);
 }
 function cursorArguments(i,cur){
  const formal=cur.params;
  if(!formal||formal.some(([a,b])=>b-a<2||!id(w(a))))return;
  const args=w(i+2)==='('?list(i+2):[];
  const end=w(i+2)==='('?pairs.get(i+2)+1:i+2;
  if(!args||w(end)!==';')return;
  const names=new Map(formal.map(([a],k)=>[w(a),k]));
  if(names.size!==formal.length)return;
  const used=new Set();
  let named=false,reason='';
  for(const [a,b] of args){
   const label=w(a+1)==='=>';
   if(label&&a+2>=b)return;
   if(!label&&named){reason='order';break}
   named=named||label;
   const k=label?names.get(w(a)):used.size;
   if(k===undefined){reason='name';break}
   if(k>=formal.length){reason='extra';break}
   if(used.has(k)){reason='duplicate';break}
   used.add(k);
  }
  if(!reason&&formal.some(([a,b],k)=>!used.has(k)&&!t.slice(a,b).some(x=>['DEFAULT',':='].includes(x.v))))reason='missing';
  const labels={
   order:['Позиционный аргумент после именованного','Positional argument after named argument'],
   name:['Неизвестное имя параметра','Unknown parameter name'],
   extra:['Лишний аргумент','Extra argument'],
   duplicate:['Параметр передан дважды','Duplicate argument'],
   missing:['Пропущен обязательный параметр','Required argument missing']
  };
  if(reason)note(i,'cursor-args','OPEN · '+labels[reason][0],'OPEN · '+labels[reason][1]);
 }
 // Track only straight-line statements. Discard assumptions across control flow.
 const states=new Map();
 let linear=false;
 function cursorStep(i){
  if(units!==1)return;
  const a=w(i);
  if(a==='BEGIN'){linear=true;return}
  if(['IF','ELSIF','ELSE','LOOP','FOR','WHILE','CASE','EXCEPTION','GOTO','RETURN','RAISE','END'].includes(a)){
   linear=false;states.clear();return;
  }
  if(!['BEGIN',';','THEN','ELSE','LOOP'].includes(w(i-1)))return;
  const name=w(i+1),cur=cursors.get(name);
  if(!cur||cur.at>=i||!['OPEN','CLOSE','FETCH'].includes(a)){
   if(a!=='NULL')states.clear();
   return;
  }
  if(a==='OPEN'&&w(i+2)!=='FOR')cursorArguments(i,cur);
  if(!linear)return;
  const prior=states.get(name);
  if(a==='OPEN'){
   if(w(i+2)==='FOR'){states.delete(name);return}
   if(prior==='open')note(i,'cursor-reopen','OPEN · курсор уже открыт, проверьте CLOSE','OPEN · cursor already open, check CLOSE');
   states.set(name,'open');
  }else{
   if(prior==='closed')note(i,'cursor-closed',a+' · курсор закрыт, проверьте OPEN',a+' · cursor is closed, check OPEN');
   if(a==='CLOSE')states.set(name,'closed');
  }
 }
 function fetchWidth(i){
  const cur=cursors.get(w(i+1));
  if(!cur||cur.at>=i||units!==1)return;
  let j=i+2;
  const bulk=w(j)==='BULK'&&w(j+1)==='COLLECT';
  if(bulk)j+=2;
  if(w(j)!=='INTO')return;
  const end=until(j+1,new Set(bulk?['LIMIT',';']:[';']));
  if(end<0)return;
  const dst=split(j+1,end);
  if(!dst?.length||!dst.every(outputTarget)||dst.length===cur.width)return;
  if(dst.length===1&&dst[0][1]===j+2)return;
  note(i,'fetch-width','FETCH · столбцы курсора / получатели INTO','FETCH · cursor columns / INTO targets',cur.width+' ≠ '+dst.length,'strong');
 }
 let locals=new Map(),records=new Map(),rowFields=new Map();
 const frames=[];
 let pending=-1,routine=false,cases=0;
 // Resolve catalog anchors by name only. Catalog row order is not field order.
 let catalogIndex;
 function anchor(j,end){
  const names=[w(j++)];
  while(w(j)==='.'&&names.length<3){names.push(w(j+1));j+=2}
  if(w(j)!=='%'||!['TYPE','ROWTYPE'].includes(w(j+1)))return;
  const row=w(j+1)==='ROWTYPE';
  j+=2;
  if(j>end||(j!==end&&!['DEFAULT',':='].includes(w(j))))return;
  const column=row?null:names.pop();
  if(!names.length){
   const spec=locals.get(column);
   if(spec)return {...spec,required:false,j};
   return;
  }
  if(!rows?.length||names.length>2)return;
  if(!catalogIndex){
   catalogIndex=new Map();
   for(const [owner,table,col,raw] of rows){
    if(!catalogIndex.has(table))catalogIndex.set(table,new Map());
    const owners=catalogIndex.get(table);
    if(!owners.has(owner))owners.set(owner,new Map());
    const cols=owners.get(owner);
    const m=/^(NUMBER|VARCHAR2|NVARCHAR2|CHAR|NCHAR)(?:\((\d+)(?:,\s*(-?\d+)| (?:CHAR|BYTE))?\))?$/i.exec(String(raw).trim());
    const type=m?.[1].toUpperCase(),scale=Number(m?.[3]||0);
    cols.set(col,!m||cols.has(col)||scale< -84||scale>127?null:
     {type,kind:typeFamily(type),size:Number(m[2])||undefined,scale});
   }
  }
  const owners=catalogIndex.get(names.at(-1));
  const cols=names.length===2?owners?.get(names[0]):owners?.size===1?owners.values().next().value:null;
  if(row)return cols?{cols,j}:null;
  const spec=cols?.get(column);
  if(spec)return {...spec,j};
 }
 // Track lengths only across consecutive simple assignments, never infer data values.
 const lengths=new Map();
 function textLength(a,b){
  if(a>=b||b-a>255||(b-a)%2===0)return;
  let n=0;
  for(let k=a;k<b;k+=2){
   if(k+1<b&&w(k+1)!=='||')return;
   const val=text(k),len=val===null?lengths.get(w(k)):Array.from(val).length;
   if(len===undefined||n+len>500000)return;
   n+=len;
  }
  return n;
 }
 function remember(name,spec,a,b){
  const n=spec?.type==='VARCHAR2'||spec?.type==='NVARCHAR2'?textLength(a,b):undefined;
  if(n===undefined||!n||n>spec.size)lengths.delete(name);
  else lengths.set(name,n);
 }

 function scalar(j,end){
  const type=w(j++),kind=typeFamily(type);
  if(!['VARCHAR2','NVARCHAR2','CHAR','NCHAR','NUMBER','PLS_INTEGER','BINARY_INTEGER'].includes(type))return;
  let size,scale=0;
  if(w(j)==='('){
   const close=pairs.get(j);
   if(!(close<end)||!number(w(j+1)))return;
   size=Number(w(j+1));j+=2;
   if(type==='NUMBER'){
    if(size<1||size>38)return;
    if(w(j)===','){
     j++;
     const sign=w(j)==='-'?-1:1;
     if(['-','+'].includes(w(j)))j++;
     if(!number(w(j)))return;
     scale=sign*Number(w(j++));
     if(scale< -84||scale>127)return;
    }
   }else if(['BYTE','CHAR'].includes(w(j)))j++;
   if(j!==close)return;
   j++;
  }
  const required=w(j)==='NOT'&&w(j+1)==='NULL';
  if(required)j+=2;
  if(j!==end&&!['DEFAULT',':='].includes(w(j)))return;
  return {type,kind,size,scale,required,j};
 }
 function checkValue(at,spec,a,b){
  if(!spec||a>=b||b-a>256)return;
  while(w(a)==='('&&pairs.get(a)===b-1){a++;b--}
  const literal=b===a+1?text(a):null;
  if(spec.required&&(literal===''||(b===a+1&&w(a)==='NULL'))){
   note(at,'assign-null','NOT NULL · укажите непустое значение','NOT NULL · supply a non-null value',spec.type,'strong');return;
  }
  if(spec.kind==='text'&&spec.size){
   const count=textLength(a,b);
   if(count>spec.size)
    note(at,'assign-length','Строка длиннее буфера · проверьте размер переменной','String exceeds buffer · check declared length',spec.type+' · '+count+' > '+spec.size,'strong');
  }
  if(spec.kind!=='number')return;
  if(literal!==null){
   if(!numberText(literal)&&/[a-zа-яё]/i.test(literal))note(at,'assign-number','Проверьте текст перед присваиванием числу','Validate text before numeric assignment',spec.type);
   return;
  }
  const raw=source.slice(t[a].at,t[b-1].end);
  if(raw.length>256||!/^[-+]?(?:\d+(?:\.\d*)?|\.\d+)$/.test(raw))return;
  const [whole,frac='']=raw.replace(/^[-+]/,'').split('.');
  // Round the absolute decimal digits at the declared scale without binary floats.
  const digits=whole+frac,cut=whole.length+spec.scale;
  const rounded=BigInt(digits.slice(0,Math.max(0,cut)).padEnd(cut,'0')||'0')+(digits[cut]>='5'?1n:0n);
  if(spec.type==='NUMBER'){
   if(spec.size&&rounded.toString().length>spec.size)
    note(at,'assign-precision','Число после округления не помещается · проверьте точность и масштаб','Rounded value exceeds precision · check precision and scale','NUMBER('+spec.size+','+spec.scale+')','strong');
  }else if(rounded>(raw.startsWith('-')?2147483648n:2147483647n))
   note(at,'assign-integer','Выход за диапазон · проверьте необходимость NUMBER','Integer overflow · consider NUMBER',spec.type,'strong');
 }
 function readLocals(start,begin){
  const types=new Map();
  while(start<begin){
   const end=until(start,new Set([';']));
   if(end<0||end>=begin)break;
   const name=w(start);
   if(name==='TYPE'&&w(start+2)==='IS'&&w(start+3)==='RECORD'&&pairs.get(start+4)===end-1){
    const fields=list(start+4);
    if(fields?.length)types.set(w(start+1),fields.map(([a,b])=>({name:w(a),spec:scalar(a+1,b)})));
   }else if(id(name)){
    const j=start+(w(start+1)==='CONSTANT'?2:1);
    if(types.has(w(j))&&j+1===end)records.set(name,types.get(w(j)));
    const spec=scalar(j,end)||anchor(j,end);
    locals.delete(name);rowFields.delete(name);lengths.delete(name);
    if(!types.has(w(j)))records.delete(name);
    if(spec?.cols){rowFields.set(name,spec.cols);start=end+1;continue}
    if(spec){
     locals.set(name,spec);
     if(spec.j<end){
      checkValue(start,spec,spec.j+1,end);
      remember(name,spec,spec.j+1,end);
     }
    }
   }
   start=end+1;
  }
 }
 function localStep(i,a,b){
  if(inner||!units)return;
  if(a==='DECLARE'){pending=i+1;routine=false}
  if(['PROCEDURE','FUNCTION'].includes(a)&&id(b)){
   const marker=until(i+2,new Set(['IS','AS']));
   if(marker>=0){pending=marker+1;routine=true}
  }
  if(a==='CASE'&&w(i-1)!=='END')cases++;
  if(a==='END'&&cases){cases--;return}
  if(a==='BEGIN'){
   lengths.clear();
   frames.push({locals,records,rowFields});
   const inherit=!routine&&frames.length<=16;
   locals=new Map(inherit?locals:[]);records=new Map(inherit?records:[]);rowFields=new Map(inherit?rowFields:[]);
   if(pending>=0&&pending<=i&&i-pending<=8192)readLocals(pending,i);
   pending=-1;routine=false;
  }else if(a==='END'&&!['LOOP','IF','CASE'].includes(b)&&frames.length){
   ({locals,records,rowFields}=frames.pop());lengths.clear();
  }else if(['IF','ELSIF','ELSE','LOOP','FOR','WHILE','EXCEPTION','GOTO','RETURN','RAISE','CASE','END'].includes(a)||
    (['BEGIN',';','THEN','ELSE','LOOP'].includes(w(i-1))&&b!==':='))lengths.clear();
 }
 function targetSpec(a,b){
  if(b===a+1)return locals.get(w(a));
  if(b===a+3&&w(a+1)==='.')return rowFields.get(w(a))?.get(w(a+2))||records.get(w(a))?.find(f=>f.name===w(a+2))?.spec;
 }
 const filters=[false];
 for(let i=0;i<t.length&&out.length<100;i++){
  const a=w(i),b=w(i+1);
  syntax(i);
  localStep(i,a,b);
  if(a===':='&&frames.length&&(locals.size||records.size||rowFields.size)){
   const start=w(i-2)==='.'?i-3:i-1;
   if(['BEGIN',';','THEN','ELSE','LOOP'].includes(w(start-1))){
    const spec=targetSpec(start,i);
    const end=until(i+1,new Set([';']));
    if(spec)checkValue(start,spec,i+1,end);
    if(start===i-1)remember(w(start),spec,i+1,end);
    if(!spec||t.slice(i+1,end<0?i+1:end).some(x=>x.v==='('))lengths.clear();
   }
  }
  cursorStep(i);
  if(a==='FETCH')fetchWidth(i);
  if(['INSERT','UPDATE','DELETE'].includes(a)&&(i===0||[';','BEGIN','THEN','ELSE','LOOP'].includes(w(i-1)))&&b!=='SET')returningWidth(i);
  if(a==='(')filters.push(filters.at(-1));
  if(a===')'&&filters.length>1)filters.pop();
  if(['WHERE','ON','HAVING','WHEN','IF','ELSIF'].includes(a)&&w(i-1)!=='END')filters[filters.length-1]=true;
  if(['SELECT','FROM','SET','VALUES','THEN','ELSE','END','GROUP','ORDER',';'].includes(a))filters[filters.length-1]=false;
  if(a==='DATE'&&b==='STRING_LITERAL')calendarCheck(i,text(i+1),'YYYY-MM-DD');
  if(a==='INSERT'&&b==='INTO'){
   let k=i+3;if(w(k)==='.')k+=2; // INSERT INTO schema.table
   if(w(k)==='('&&pairs.has(k)){
    const dst=list(k),next=pairs.get(k)+1;
    if(dst&&dst.every(([a,b])=>b===a+1&&(id(w(a))||w(a)==='QUOTED_ID')&&w(a)!=='STRING_LITERAL')){
     let src=null;
     if(w(next)==='SELECT')src=selectParts(next+1)?.parts;
     if(w(next)==='VALUES'&&w(next+1)==='(')src=list(next+1);
     if(src&&!src.some(wildcard)&&dst.length!==src.length)note(i,'insert','INSERT / SELECT или VALUES','INSERT / SELECT or VALUES',dst.length+' ≠ '+src.length,'strong');
    }
   }
  }
  if(a==='SELECT'){
   const src=selectParts(i+1);
   if(projection&&i===0&&src&&w(src.j)==='FROM')projection.width=src.parts.length;
   if(src&&w(src.j)==='INTO'){
    const end=until(src.j+1,new Set(['FROM']));
    const dst=end>=0?split(src.j+1,end):null;
    if(!src.bulk&&dst?.length&&['ORA-01403','ORA-01422'].includes(cause)){
     const stop=until(end,new Set(['GROUP','HAVING','UNION','OFFSET',';']));
     const aggregate=stop>=0&&w(stop)===';'&&src.parts.every(([a,b])=>
      ['COUNT','SUM','AVG','MIN','MAX'].includes(w(a))&&pairs.get(a+1)===b-1);
     if(!aggregate){
     const empty=cause==='ORA-01403';
     note(i,'exact-fetch',empty?'SELECT INTO · проверьте фильтр и обработку NO_DATA_FOUND':'SELECT INTO · проверьте уникальность ключа и JOIN',
      empty?'SELECT INTO · check filters and NO_DATA_FOUND handling':'SELECT INTO · check key uniqueness and join multiplicity');
     }
    }
    const rec=!src.bulk&&dst?.length===1&&dst[0][1]===src.j+2?records.get(w(src.j+1)):null;
    if(!src.bulk&&dst?.length){
     const record=rec;
     if(record&&record.length!==src.parts.length)
      note(i,'record-width','Сверьте число полей RECORD и столбцов SELECT','Compare RECORD fields with SELECT columns',src.parts.length+' ≠ '+record.length,'strong');
     else if((record||dst).length===src.parts.length)
      src.parts.forEach(([a,b],k)=>{
       const before=out.length;
       checkValue(dst[record?0:k][0],record?record[k].spec:targetSpec(...dst[k]),a,b);
       if(record&&out.length>before)out[before].detail=record[k].name+' · '+out[before].detail;
      });
    }
    if(!rec&&dst?.length&&dst.every(outputTarget)&&dst.length!==src.parts.length){
     const record=dst.length===1&&dst[0][1]===src.j+2;
     const label=src.bulk?'SELECT / BULK COLLECT INTO':'SELECT / INTO';
     if(!(record&&src.bulk))note(i,'into',label+(record?' · возможна запись RECORD':''),label+(record?' · a record target may be valid':''),src.parts.length+' ≠ '+dst.length,record?'candidate':'strong');
    }
   }
  }
  if(b==='('&&pairs.has(i+1)){
   const parts=list(i+1);
   if(parts&&['TO_DATE','TO_TIMESTAMP'].includes(a))dateCheck(i,parts);
   if(parts&&['NVL','COALESCE','NVL2'].includes(a))mixed(i,'mixed',a==='NVL2'?parts.slice(1):parts);
   if(lookup&&a==='DECODE'&&parts?.length>=3){
    const search=[parts[0]],result=[];
    for(let n=1;n<parts.length;n+=2){
     if(n+1===parts.length)result.push(parts[n]);
     else{search.push(parts[n]);result.push(parts[n+1])}
    }
    mixed(i,'search',search);mixed(i,'result',result);
   }
   if(parts&&a==='TO_NUMBER'&&parts.length===1){
    const [x,y]=parts[0],value=y===x+1?text(x):null;
    const col=lookup?.(x,y);
    if(col?.kind==='text')columnHint(parts[0],col,'TO_NUMBER · проверьте нечисловые значения и формат','TO_NUMBER · check nonnumeric rows and decimal format');
    else if(col?.kind==='number')continue;
    else if(value!==null&&!numberText(value))note(i,'number','TO_NUMBER · текстовый литерал требует проверки','TO_NUMBER · check text literal');
    else if(value===null&&family(x,y)==='unknown')note(i,'number','TO_NUMBER · проверьте значения и тип','TO_NUMBER · verify input values and type');
   }
   if(id(a))checkCall(i);
   if(a==='RAISE_APPLICATION_ERROR'&&parts&&parts.length>=2&&(parts.length===2||w(parts[2][0])==='FALSE'))
    note(i,'exception-stack','RAISE_APPLICATION_ERROR может заменить исходный стек','RAISE_APPLICATION_ERROR may replace the underlying error stack');
  }
  if(a==='CASE'){
   let depth=0,branches=[],start=-1;
   for(let j=i+1;j<t.length&&j-i<4096;j++){
    const v=w(j);
    if(v==='('&&pairs.has(j)){j=pairs.get(j);continue}
    if(v==='CASE'){depth++;continue}
    if(v==='END'&&depth){depth--;continue}
    if(depth)continue;
    if(['WHEN','ELSE','END'].includes(v)&&start>=0){branches.push([start,j]);start=-1}
    if(['THEN','ELSE'].includes(v))start=j+1;
    if(v==='END'){mixed(i,'mixed',branches);break}
    if(v===';')break;
   }
  }
  if(filters.at(-1)&&['=','<>','!=','<','>','<=','>='].includes(a)){
   if((!b||boundaries.has(b)||b===')')&&!['=','<>','!=','<','>','<=','>='].includes(w(i-1)))
    note(i,'missing-expression','После оператора сравнения нет выражения','Missing expression after comparison operator','','strong');
   const left=operand(i,-1),right=operand(i,1);
   if(left&&right&&left[0]<left[1]&&right[0]<right[1]){
    const x=family(...left),y=family(...right);
    const l=lookup?.(...left),r=lookup?.(...right);
    const lk=l?.kind||x,rk=r?.kind||y;
    if((lk==='text'&&rk==='number'||lk==='number'&&rk==='text')&&(l||r)){
     const col=l?.kind==='text'?l:r?.kind==='text'?r:l||r;
     const isText=col.kind==='text';
     columnHint(col===l?left:right,col,
      isText?'Текст сравнивается с числом · для кода используйте текстовый параметр, для числа проверьте данные':'Число сравнивается с текстом · проверьте значение и используйте числовой параметр',
      isText?'Text compared with number · use a text bind for codes or validate numeric data':'Number compared with text · validate the value and use a numeric bind');
    }else if(lk==='number'&&rk==='number')continue;
    else if(incompatible(x,y))note(i,'conversion','Сравнение выражений разных типов','Comparison of expressions with different types',x+' / '+y);
    else if((x==='number'&&field(...right))||(y==='number'&&field(...left)))
     note(i,'conversion-unknown','Числовое сравнение · уточните тип столбца','Numeric comparison · verify column datatype');
   }
  }
  if(filters.at(-1)&&a==='IN'&&b==='('&&w(i+2)===')')
   note(i,'missing-expression','Пустой список IN','Empty IN list','','strong');
  if(a==='WHEN'&&b==='OTHERS'&&w(i+2)==='THEN'&&['NULL','RETURN'].includes(w(i+3)))
   note(i,'exception','Проверьте, не теряется ли исходная ошибка','Check whether the original exception is discarded');
  if(a==='EXECUTE'&&b==='IMMEDIATE')dynamic(i,i+2);
  if(a==='OPEN'&&id(b)&&w(i+2)==='FOR'&&!['SELECT','WITH'].includes(w(i+3)))dynamic(i,i+3);
 }
 return out;
}
const diagnosticCodes={
 'exact-fetch':['ORA-01403','ORA-01422'],
 'assign-length':['ORA-06502'],'assign-precision':['ORA-06502'],'assign-integer':['ORA-06502','ORA-01426'],
 'assign-number':['ORA-06502','ORA-01722'],'assign-null':['ORA-06502'],'record-width':['ORA-00947','ORA-00913','PLS-00394'],
 'union-width':['ORA-01789'],'union-type':['ORA-01790','ORA-00932'],
 'fetch-width':['PLS-00394'],'cursor-args':['PLS-00306'],'cursor-reopen':['ORA-06511'],'cursor-closed':['ORA-01001'],
 'returning-width':['ORA-00947','ORA-00913','PLS-00394','PLS-00396'],
 insert:['PLS-00396','ORA-00913','ORA-00947'],into:['PLS-00394','ORA-00947','ORA-00913'],
 args:['PLS-00306','PLS-00307'], 'args-type':['PLS-00306','PLS-00382','ORA-00932','ORA-06502'],
 'args-out':['PLS-00306','PLS-00363'],mixed:['ORA-00932','ORA-01722','ORA-06502','PLS-00382'],
 'schema-number':['ORA-01722','ORA-06502','ORA-00932'],conversion:['ORA-01722','ORA-00932','ORA-06502'],'conversion-unknown':['ORA-01722','ORA-00932'],number:['ORA-01722','ORA-06502'],
 date:['ORA-01830','ORA-01839','ORA-01840','ORA-01841','ORA-01843','ORA-01847','ORA-01858','ORA-01861'],
 'missing-expression':['ORA-00936','ORA-00933'], 'unexpected-clause':['ORA-00933','ORA-00936'],
 'date-nls':['ORA-01843','ORA-01861'],'dynamic-syntax':['ORA-00900','ORA-00907','ORA-00933','ORA-00936','PLS-00103','ORA-01756'],
 'dynamic-width':['ORA-00947','ORA-00913','ORA-01007'],'dynamic-order':['PLS-00103'],'dynamic-empty':['PLS-00103'],
 'dynamic-mode':['ORA-06537','PLS-00457'],'dynamic-null':['PLS-00457'],'dynamic-return':['ORA-01008','ORA-01036'],
 'dynamic-unknown':['ORA-00900','ORA-00933','ORA-00936','ORA-01006','ORA-01008'],'binds-out':['ORA-01006','ORA-01008','ORA-01036','ORA-00947'],binds:['ORA-01006','ORA-01008','ORA-01036'],
 exception:['ORA-06510','ORA-06512','ORA-06502'],'exception-stack':[]
};
function rankedEvidence(source,errors,tokens,rows=null){
 const primary=errors.find(e=>e.role==='cause');
 const identified=errors.filter(e=>e.object&&e.line),matched=identified.some(e=>!errorLocation(e,source).reason);
 if(identified.length&&!matched)return {findings:[],unverified:true};
 const locations=errors.map(e=>errorLocation(e,source)).filter(x=>!x.reason);
 const hits=inspectStatement(source,tokens,false,null,rows,primary?.code).map(hit=>{
  const relevant=!!primary&&(diagnosticCodes[hit.k]||[]).includes(primary.code)||
    !!primary&&/^ORA-20\d{3}$/.test(primary.code)&&hit.k==='exception-stack';
  const nearby=locations.some(x=>source.lastIndexOf('\n',x.at-1)<hit.token.at&&hit.token.at<=x.end);
  return {...hit,relevant,nearby,score:(relevant?4:0)+(nearby?2:0)+(hit.level==='strong'?1:0)};
 }).sort((a,b)=>b.score-a.score||a.token.at-b.token.at);
 return {findings:hits.slice(0,20),unverified:false};
}
