/* Conservative local source evidence. No database calls or SQL execution.
   Every result points to an existing token. Unknown types/scopes remain unknown. */
function inspectStatement(source,tokens,inner=false){
 const t=tokens, w=i=>t[i]?.v, out=[], pairs=new Map(), stack=[], definitions=new Map(), declarations=new Set(), calls=[];
 if(t.length>100000)return out;
 for(let i=0;i<t.length;i++){
  if(w(i)==='(')stack.push(i);
  else if(w(i)===')'&&stack.length)pairs.set(stack.pop(),i);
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
  while(w(a)==='('&&pairs.get(a)===b-1){a++;b--}
  if(b===a+1){
   if(w(a)==='STRING_LITERAL')return 'text';
   if(number(w(a)))return 'number';
   if(['TRUE','FALSE'].includes(w(a)))return 'boolean';
   if(w(a)==='NULL')return 'null';
  }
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
  const parts=split(start,j);
  return parts&&!parts.some(wildcard)?{parts,j}:null;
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
 function dynamic(i){
  if(inner)return;
  let j=i+2,sql=text(j);
  if(sql!==null){
   j++;
   while(w(j)==='||'&&text(j+1)!==null){sql+=text(j+1);j+=2;if(sql.length>50000)break}
  }
  if(sql===null||sql.length>50000||![';','USING','INTO','RETURNING','BULK',undefined].includes(w(j))){
   note(i,'dynamic-unknown','Динамический SQL · итоговый текст неизвестен','Dynamic SQL · check final SQL and USING manually');return;
  }
  try{
   const innerTokens=tokenize(sql);
   for(const hit of inspectStatement(sql,innerTokens,true))
    note(i,hit.k,'Динамический SQL · '+hit.ru,'Dynamic SQL · '+hit.en,hit.detail,hit.level);
   if(innerTokens.some((v,k)=>v.v===','&&innerTokens[k+1]?.v==='FROM'))
    note(i,'dynamic-syntax','Запятая перед FROM внутри строки','Comma before FROM in SQL string','','strong');
   try{for(const hit of review(sql).slice(0,3))
    note(i,'dynamic-rule','Динамический SQL · '+hit.code,'Dynamic SQL · '+hit.code);
   }catch{note(i,'dynamic-syntax','Сверьте кавычки и скобки в итоговом SQL','Check quotes and parentheses in generated SQL')}
   // Skip RETURNING/INTO and bulk variants because their bind ownership differs.
   if(w(j)===';'||w(j)==='USING'||w(j)===undefined){
    const end=w(j)==='USING'?until(j+1,new Set([';','RETURNING','INTO'])):j;
    const args=w(j)==='USING'&&end>=0&&w(end)===';'?split(j+1,end):w(j)!=='USING'?[]:null;
    const supported=['SELECT','INSERT','UPDATE','DELETE','MERGE','BEGIN','DECLARE','CALL'].includes(innerTokens[0]?.v)&&!innerTokens.some(x=>x.v==='RETURNING');
    if(args&&supported){const expected=bindCount(innerTokens);
     if(expected!==null&&expected!==args.length)note(i,'binds','Динамический SQL · число bind-параметров и USING','Dynamic SQL · bind placeholders / USING',expected+' ≠ '+args.length,'strong');
    }
   }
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
    if(incompatible(p.type,f))typeMismatch=true;
   }
   if(params.some((p,j)=>!p.optional&&!used.has(j)))return {struct:false};
   return {struct:true,typeMismatch,outLiteral};
  }
  const matches=defs.map(match).filter(x=>x.struct);
  if(!matches.length)note(i,'args','Число / имена аргументов вызова и объявлений','Call / declared argument counts or names',args.length+' / '+defs.map(d=>d.length).join(', '),'candidate');
  else if(matches.every(x=>x.outLiteral))note(i,'args-out','OUT-параметр требует переменной','OUT parameter requires an assignable variable','','strong');
  else if(matches.every(x=>x.typeMismatch))note(i,'args-type','Типы аргументов отличаются от объявлений','Call argument types differ from local declarations');
 }
 const filters=[false];
 for(let i=0;i<t.length&&out.length<100;i++){
  const a=w(i),b=w(i+1);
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
   if(src&&w(src.j)==='INTO'&&w(src.j-1)!=='COLLECT'){
    const end=until(src.j+1,new Set(['FROM']));
    const dst=end>=0?split(src.j+1,end):null;
    if(dst&&dst.length!==src.parts.length)note(i,'into','SELECT / INTO'+(dst.length===1?' · возможна запись RECORD':''),'SELECT / INTO'+(dst.length===1?' · a record target may be valid':''),src.parts.length+' ≠ '+dst.length,dst.length===1?'candidate':'strong');
   }
  }
  if(b==='('&&pairs.has(i+1)){
   const parts=list(i+1);
   if(parts&&['TO_DATE','TO_TIMESTAMP'].includes(a))dateCheck(i,parts);
   if(parts&&['NVL','COALESCE','NVL2'].includes(a))mixed(i,'mixed',a==='NVL2'?parts.slice(1):parts);
   if(parts&&a==='TO_NUMBER'&&parts.length===1){
    const [x,y]=parts[0],value=y===x+1?text(x):null;
    if(value!==null&&/[A-Za-z]/.test(value)&&!/^[+-]?\d+(?:[.,]\d+)?[Ee][+-]?\d+$/.test(value.trim()))note(i,'number','TO_NUMBER · текстовый литерал требует проверки','TO_NUMBER · check text literal');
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
   const x=family(i-1,i),y=family(i+1,i+2);
   if(i>0&&incompatible(x,y))note(i,'conversion','Сравнение литералов разных типов','Comparison of literals with different types',x+' / '+y);
   else if(['=','<>','!=','<','>','<=','>='].includes(a)&&number(b)&&id(w(i-1))&&!['NULL','STRING_LITERAL','QUOTED_ID'].includes(w(i-1))&&w(i-2)!==':')
    note(i,'conversion-unknown','Числовое сравнение · уточните тип столбца','Numeric comparison · verify column datatype');
  }
  if(a==='WHEN'&&b==='OTHERS'&&w(i+2)==='THEN'&&['NULL','RETURN'].includes(w(i+3)))
   note(i,'exception','Проверьте, не теряется ли исходная ошибка','Check whether the original exception is discarded');
  if(a==='EXECUTE'&&b==='IMMEDIATE')dynamic(i);
 }
 return out;
}
const diagnosticCodes={
 insert:['PLS-00396','ORA-00913','ORA-00947'],into:['PLS-00394','ORA-00947','ORA-00913'],
 args:['PLS-00306','PLS-00307'], 'args-type':['PLS-00306','PLS-00382','ORA-00932','ORA-06502'],
 'args-out':['PLS-00306','PLS-00363'],mixed:['ORA-00932','ORA-01722','ORA-06502','PLS-00382'],
 conversion:['ORA-01722','ORA-00932','ORA-06502'],'conversion-unknown':['ORA-01722','ORA-00932'],number:['ORA-01722','ORA-06502'],
 date:['ORA-01830','ORA-01839','ORA-01840','ORA-01841','ORA-01843','ORA-01847','ORA-01858','ORA-01861'],
 'date-nls':['ORA-01843','ORA-01861'],'dynamic-syntax':['ORA-00900','ORA-00907','ORA-00933','ORA-00936','PLS-00103','ORA-01756'],
 'dynamic-unknown':['ORA-00900','ORA-00933','ORA-01006','ORA-01008'],binds:['ORA-01006','ORA-01008','ORA-01036'],
 exception:['ORA-06510','ORA-06512','ORA-06502'],'exception-stack':[]
};
function rankedEvidence(source,errors,tokens){
 const primary=errors.find(e=>e.role==='cause');
 const identified=errors.filter(e=>e.object&&e.line),matched=identified.some(e=>!errorLocation(e,source).reason);
 if(identified.length&&!matched)return {findings:[],unverified:true};
 const locations=errors.map(e=>errorLocation(e,source)).filter(x=>!x.reason);
 const hits=inspectStatement(source,tokens).map(hit=>{
  const relevant=!!primary&&(diagnosticCodes[hit.k]||[]).includes(primary.code)||
    !!primary&&/^ORA-20\d{3}$/.test(primary.code)&&hit.k==='exception-stack';
  const nearby=locations.some(x=>source.lastIndexOf('\n',x.at-1)<hit.token.at&&hit.token.at<=x.end);
  return {...hit,relevant,nearby,score:(relevant?4:0)+(nearby?2:0)+(hit.level==='strong'?1:0)};
 }).sort((a,b)=>b.score-a.score||a.token.at-b.token.at);
 return {findings:hits.slice(0,20),unverified:false};
}
