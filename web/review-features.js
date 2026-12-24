const ruRules={
 OL035:["Повтор функции в SELECT", "Проверьте, нужны ли оба столбца. Если формат результата позволяет, удалите повтор."],
 OL033:["Курсор без CLOSE", "Проверьте владельца курсора и обработку исключений. Закройте курсор после работы."],
 OL031:["Лишний DISTINCT при группировке", "Уберите DISTINCT, если выбраны все простые ключи группировки."],
 OL028:["Агрегат в NOT IN", "MAX на пустом наборе возвращает NULL. Исключите такую группу, если нужно сохранить все ID."],
 OL027:["Деление на агрегат", "При нулевой сумме возможна ORA-01476. Используйте NULLIF, если допустим NULL."],
 OL025:["Таблицы без связи", "Каждый автор сочетается с каждой книгой. Укажите связь таблиц."],
 OL022:["Противоречивые равенства", "Один идентификатор не равен двум разным числам одновременно. Для выбора любого используйте IN."],
 OL020:["Группировка в SELECT INTO", "Несколько групп могут вызвать TOO_MANY_ROWS. Обработайте группы курсором."],
 OL004:["Фильтр после LEFT JOIN", "Перенесите условие в ON, если нужны авторы без подходящих книг."],
 OL003:["Граница в полночь", "Для всего апреля используйте верхнюю границу до 1 мая без включения. Проверьте тип столбца."],
 OL001:['Смешаны AND и OR','AND выполняется первым. Скобками покажите, к каким веткам относится фильтр.'],
 OL005:['Сравнение с NULL','Для проверки отсутствующего значения используйте IS NULL или IS NOT NULL.'],
 OL009:['Функция над полем фильтра','Проверьте план, возможность фильтра по диапазону или индекс по выражению.'],
 OL011:['Шаблон LIKE начинается с маски','Начальный символ % или _ может ограничить индексный поиск. Проверьте план и смысл условия.'],
 OL012:['Декартово произведение','Проверьте, нужны ли все комбинации строк двух таблиц.'],
 OL013:['DISTINCT у агрегата','Один агрегат без группировки уже возвращает не более одной строки.'],
 OL015:['Подавление исключения','WHEN OTHERS скрывает ошибку. Проверьте необходимость записи ошибки или её повторного вызова.'],
 OL016:['COMMIT внутри цикла','При сбое предыдущие итерации останутся зафиксированными. Так задумано?'],
 OL017:['SQL внутри цикла','Оцените число повторений. Можно ли обработать строки одним запросом?'],
 OL018:['Деление на ноль','Определите, каким должен быть результат при нулевом знаменателе.'],
 OL021:['Склейка динамического SQL','Передавайте значения через параметры привязки и проверяйте имена объектов.'],
 OL023:['Повтор сравнения','Возможно, здесь должно быть другое поле или значение.'],
 OL024:['NULL в списке NOT IN','Для несовпавших значений результат неизвестен. Проверьте список и обработку пропусков.'],
 OL026:['Изменение без фильтра','Фильтр отсутствует или всегда истинен. Проверьте, нужно ли изменять все строки.'],
 OL032:['Фиксированный ответ при ошибке','Возврат константы скрывает исходную ошибку. Проверьте логику вызывающего кода.']
};
const controls={
 OL035:"SELECT UPPER(title) FROM books;",
 OL033:"BEGIN OPEN c_books; FETCH c_books INTO r; CLOSE c_books; END;",
 OL031:"SELECT author_id, SUM(price) FROM books GROUP BY author_id;",
 OL028:"SELECT id FROM books WHERE id NOT IN (SELECT MAX(book_id) FROM loans HAVING MAX(book_id) IS NOT NULL);",
 OL027:"SELECT SUM(price) / NULLIF(SUM(quantity),0) FROM books;",
 OL025:"SELECT * FROM authors a JOIN books b ON b.author_id=a.id;",
 OL022:"SELECT title FROM books WHERE id IN (2,3);",
 OL020:"FOR r IN (SELECT author_id, COUNT(*) n FROM books GROUP BY author_id) LOOP NULL; END LOOP;",
 OL004:"SELECT a.id FROM authors a LEFT JOIN books b ON b.author_id=a.id AND b.active=1;",
 OL003:"SELECT id FROM books WHERE created >= DATE '2026-04-01' AND created < DATE '2026-05-01';",
 OL001:"SELECT title FROM books WHERE (category='History' OR category='Science') AND available=1;",
 OL005:'SELECT title FROM books WHERE author_id IS NULL;',
 OL009:"SELECT * FROM books WHERE title = 'SQL';",
 OL011:"SELECT title FROM books WHERE title LIKE 'Oracle%';",
 OL012:'SELECT * FROM books b JOIN authors a ON a.id=b.author_id;',
 OL013:'SELECT COUNT(*) FROM books;',
 OL015:'BEGIN refresh_books(); EXCEPTION WHEN OTHERS THEN RAISE; END;',
 OL016:'BEGIN FOR i IN 1..5 LOOP NULL; END LOOP; COMMIT; END;',
 OL017:'INSERT INTO books(id) SELECT LEVEL FROM dual CONNECT BY LEVEL <= 5;',
 OL018:'SELECT price / NULLIF(quantity,0) FROM books;',
 OL021:"BEGIN EXECUTE IMMEDIATE 'DELETE FROM books WHERE id=:1' USING book_id; END;",
 OL023:'SELECT * FROM books WHERE id=4;',
 OL024:'SELECT title FROM books WHERE author_id NOT IN (2,5);',
 OL026:'UPDATE books SET available=0 WHERE id=5;',
 OL032:'BEGIN RETURN read_total(); EXCEPTION WHEN OTHERS THEN RAISE; END;'
};
function optimization(s,t,add){
 const w=i=>t[i]?.v, id=v=>!!v&&/^[A-Z][A-Z0-9_$#]*$/.test(v)&&!['STRING_LITERAL','QUOTED_ID','NULL','SYSDATE','CURRENT_DATE','SYSTIMESTAMP'].includes(v);
 const seen=new Set(),sources=new Set(),refs=new Map(),candidates=[],groups=[],intern=new Map();
 let filter=false,star=false;
 function finish(){
  if(!star&&candidates.some(alias=>refs.get(alias)===1))
   add('LEFT_JOIN','Right alias only appears in ON. Check key uniqueness and row counts before considering removal.','Правый псевдоним встречается только в ON. До удаления проверьте уникальность ключа и число строк.');
  candidates.length=0;refs.clear();seen.clear();sources.clear();intern.clear();groups.length=0;filter=star=false;
 }
 for(let i=0;i<t.length;i++){
  const a=w(i),b=w(i+1),c=w(i+2);
  if(a===';'){finish();continue}
  if(a==='('){groups.push({parts:[],filter});continue}
  if(a===')'){
   const g=groups.pop();if(!g)continue;
   filter=g.filter;
   const key=JSON.stringify(g.parts);
   if(!intern.has(key))intern.set(key,intern.size);
   const n=intern.get(key);
   if(g.parts[0]==='SELECT'){
    if(seen.has(n))add('SUBQUERY','Matching subqueries. Compare correlation and Starts in the plan before testing a shared CTE.','Повтор подзапроса. Сверьте внешние ссылки и Starts в плане перед проверкой варианта с общим CTE.');
    seen.add(n);
   }
   if(groups.length)groups[groups.length-1].parts.push(n);
   continue;
  }
  if(groups.length)groups[groups.length-1].parts.push(['STRING_LITERAL','QUOTED_ID'].includes(a)?s.slice(t[i].at,t[i].end):a);
  if(a==='*'&&['SELECT','DISTINCT',',','.'].includes(w(i-1)))star=true;
  if(id(a)&&b==='.')refs.set(a,(refs.get(a)||0)+1);
  if(['WHERE','HAVING','ON'].includes(a))filter=true;
  if(['SELECT','FROM','GROUP','ORDER','JOIN','UNION'].includes(a))filter=false;
  if(filter&&['NVL','COALESCE','TRUNC','TO_CHAR','TO_NUMBER','TO_DATE','UPPER','LOWER','SUBSTR','TRIM'].includes(a)&&b==='('&&id(c)){
   let j=i+3;if(w(j)==='.'&&id(w(j+1)))j+=2;
   if([',',')'].includes(w(j))&&['WHERE','HAVING','ON','AND','OR','('].includes(w(i-1)))
    add('FILTER_FN','Check access vs filter predicates and matching function-based indexes. Preserve NULL, date and conversion semantics.','Сверьте Access и Filter в плане и наличие функционального индекса. Сохраните обработку NULL, дат и преобразований.');
  }
  if((a==='FROM'||a==='JOIN')&&id(b)&&b!=='DUAL'&&!(a==='FROM'&&groups.length&&groups[groups.length-1].parts[0]!=='SELECT')){
   let j=i+2,key=b;
   if(c==='.'&&id(w(j+1))){key+='.'+w(j+1);j+=2}
   if(['(','@','.'].includes(w(j)))continue;
   if(sources.has(key))add('SOURCE','Repeated source name. Compare access paths and buffer reads for each alias. Self-joins may be intentional.','Источник упомянут повторно. Сравните пути доступа и чтения по псевдонимам. Самосоединение может быть необходимым.');
   sources.add(key);
   if(a==='JOIN'&&(w(i-1)==='LEFT'||w(i-1)==='OUTER'&&w(i-2)==='LEFT')&&id(w(j))&&w(j+1)==='ON'){
    const alias=w(j);
    for(let k=j+2;k<Math.min(j+12,t.length)&&!['WHERE','JOIN','GROUP','ORDER',';'].includes(w(k));k++)
     if(w(k)===alias&&w(k+1)==='.'){candidates.push(alias);break}
   }
  }
 }
 finish();
}

function dependencies(t,add){
 const blocks=[],stack=[],w=i=>t[i]?.v, names=new Map(),edges=[];
 const stop=new Set('ON JOIN LEFT RIGHT FULL OUTER INNER CROSS NATURAL WHERE GROUP ORDER UNION MINUS INTERSECT HAVING CONNECT START FETCH OFFSET USING FOR MODEL PIVOT UNPIVOT AS SELECT BY'.split(' '));
 const id=v=>v&&/^[A-Z][A-Z0-9_$#]*$/.test(v)&&!stop.has(v)&&!['QUOTED_ID','STRING_LITERAL'].includes(v);
 let q=null,seq=1,depth=0,previous=null;
 const key=n=>seq+'/'+n;
 function block(i){
  const decl=w(i-1)==='('&&w(i-2)==='AS'&&id(w(i-3))?w(i-3):null;
  const b={n:blocks.length+1,i,seq,depth,decl,parent:stack[stack.length-1],sources:[],refs:[],aliases:new Set(),children:[],used:false};
  if(decl)names.set(key(decl),b);
  if(b.parent)b.parent.children.push(b);
  if(previous){previous.next=b;previous=null}
  blocks.push(b);return b;
 }
 for(let i=0;i<t.length;i++){
  const a=w(i),b=w(i+1);
  if(a===';'){seq++;q=previous=null;continue}
  if(a==='('){stack.push(q);depth++;continue}
  if(a===')'){q=stack.pop();depth--;continue}
  if(a==='SELECT'){q=block(i);continue}
  if(!q)continue;
  if(id(a)&&b==='.')q.refs.push([a,i]);
  if(depth!==q.depth)continue;
  if(['UNION','MINUS','INTERSECT'].includes(a)){q.op=a+(b==='ALL'?' ALL':'');previous=q;q=null;continue}
  if(a==='GROUP'&&b==='BY')q.group=i+2;
  if(a==='FROM')q.from=i;
  if(!['FROM','JOIN'].includes(a))continue;
  if(b==='('){q.inline=true;continue}
  if(!id(b))continue;
  let j=i+2,name=b;
  if(w(j)==='.'&&id(w(j+1))){name+='.'+w(j+1);j+=2}
  const alias=id(w(j))?w(j):name.split('.').pop();
  q.aliases.add(alias);
  const target=names.get(key(name));
  if(target&&target!==q)target.used=true;
  q.sources.push({name,alias,i:i+1,target,kind:a});
  if(a==='JOIN'&&w(j+1)==='ON'&&w(j+3)==='.'&&w(j+5)==='='&&w(j+7)==='.'){
   const left=w(j+2),right=w(j+6);
   if(left===alias||right===alias)edges.push([q,left===alias?right:left]);
  }
 }
 for(const q of blocks){
  if(q.decl&&!q.used)add('CTE_UNUSED','No direct FROM or JOIN reference to a CTE found. Verify comma joins and indirect references.','Не найдена прямая ссылка на CTE через FROM или JOIN. Проверьте связи через запятую и косвенные ссылки.');
  for(const [name,i] of q.refs){
   if(q.aliases.has(name))continue;
   let outer=q.parent;
   while(outer&&!outer.aliases.has(name))outer=outer.parent;
   if(outer){q.outer={name,i,target:outer};add('CORRELATED','Outer alias referenced. Check Starts and actual rows before testing a join or preaggregation.','Ссылка на внешний псевдоним. Проверьте Starts и фактические строки перед заменой на JOIN или агрегацию.');break}
  }
  if(w(q.i+1)==='DISTINCT'&&q.group&&q.from){
   const fields=t.slice(q.i+2,q.from).map(x=>x.v);
   if(fields.length&&fields.every((v,k)=>v===w(q.group+k)&&(k%2?v===',':id(v)))&&[undefined,';',')','ORDER','HAVING'].includes(w(q.group+fields.length)))
    add('DISTINCT_GROUP','Projection matches simple GROUP BY keys. Compare results without DISTINCT.','Поля совпадают с простыми ключами GROUP BY. Сравните результат без DISTINCT.');
  }
  if(q.op==='UNION'&&q.next){
   const tag=b=>/^\d{1,12}$/.test(w(b.i+1))&&w(b.i+2)===','?Number(w(b.i+1)):null;
   if(tag(q)!==null&&tag(q.next)!==null&&tag(q)!==tag(q.next))add('UNION_TAG','Different numeric tags separate adjacent branches. Verify duplicates inside each branch and the rest of the chain before UNION ALL.','Числовые метки различают соседние ветви. Перед UNION ALL проверьте дубли внутри ветвей и остальные части цепочки.');
  }
 }
 for(const [q,base] of edges){
  if(q.hubs?.has(base))add('FANOUT','Multiple joins share a source alias. Check one-to-many keys on both sides and compare totals before and after each join.','Несколько JOIN связаны с одним псевдонимом. Проверьте связи один-ко-многим и суммы до и после каждого соединения.');
  (q.hubs??=new Set()).add(base);
 }
 return blocks;
}
function drawMap(blocks,t,s){
 const panel=el('map');panel.replaceChildren();if(!blocks.length)return;
 const title=document.createElement('summary'),search=document.createElement('input'),list=document.createElement('div'),count=document.createElement('small');
 title.textContent=tr('Query map','Карта запросов')+' · '+blocks.length;
 search.type='search';search.placeholder=tr('Table, alias, CTE, Q…','Таблица, псевдоним, CTE, Q…');search.setAttribute('aria-label',search.placeholder);
 panel.append(title,search,count,list);
 function draw(){
  list.replaceChildren();let total=0;
  for(const b of blocks){
   const nodes=[['Q'+b.n+(b.decl?' · '+b.decl:''),b.i],...b.sources.map(x=>[x.kind+' '+x.name+(x.alias!==x.name?' '+x.alias:'')+(x.target?' → Q'+x.target.n:''),x.i]),...b.children.map(x=>['↳ Q'+x.n,x.i])];
   if(b.outer)nodes.push(['↰ '+b.outer.name+' → Q'+b.outer.target.n,b.outer.i]);
   if(b.next)nodes.push([b.op+' → Q'+b.next.n,b.next.i]);
   if(!nodes.some(([label])=>label.includes(search.value.trim().toUpperCase())))continue;
   if(++total>100)continue;
   const row=document.createElement('div');
   for(const [label,i] of nodes){
    const button=document.createElement('button');button.textContent=label;
    button.onclick=()=>{const {at,end}=t[i];sql.focus();sql.setSelectionRange(at,end);sql.scrollTop=Math.max(0,(s.slice(0,at).split('\n').length-3)*parseFloat(getComputedStyle(sql).lineHeight));sql.scrollLeft=Math.max(0,(at-s.lastIndexOf('\n',at)-12)*parseFloat(getComputedStyle(sql).fontSize)*.6);sync()};
    row.append(button);
   }
   list.append(row);
  }
  count.textContent=' '+Math.min(100,total)+' / '+total+tr(' · Simple SELECT, FROM and JOIN only',' · Только простые SELECT, FROM и JOIN');
 }
 search.oninput=draw;draw();
}

function confidence(key){
 if(['DOUBLE_COMMIT','RETURN_FORM','OL005','OL018','OL024','DUP_BODY'].includes(key))return 'high';
 if(['DYNAMIC','FANOUT','LEFT_JOIN','SOURCE','STAR','CTE_UNUSED','LOOP_EXIT','UNREACHABLE','LOCAL','PARAM'].includes(key))return 'low';
 return 'medium';
}
function certainty(key){const c=confidence(key);return tr(c,{high:'высокая',medium:'средняя',low:'низкая'}[c])}
function plsql(s,t,add,render){
 const w=i=>t[i]?.v,id=x=>!!x&&/^[A-Z][A-Z0-9_$#]*$/.test(x);
 if(!t.some(x=>['FUNCTION','PROCEDURE','BEGIN','DECLARE','PACKAGE','EXECUTE'].includes(x.v)))return;
 const units=[],rows=[],known=new Set(),m={packages:0,routines:0,branches:0,handlers:0,commits:0,dynamic:0,cursors:0,calls:0};
 function show(i,label){if(rows.length<300)rows.push({i,label})}
 function flag(i,key,en,ru){add(key,en,ru);if(render)show(i,key+' · '+w(i)+' · '+certainty(key))}
 for(let i=0;i<t.length;i++){
  const a=w(i);
  if(a==='PACKAGE'&&id(w(i+1))){
   const j=i+(w(i+1)==='BODY'?2:1);
   show(i,'PACKAGE '+(j===i+2?'BODY ':'')+w(j));m.packages++;
  }
  if(!['PROCEDURE','FUNCTION'].includes(a)||!id(w(i+1)))continue;
  const name=w(i+1),params=[];
  let j=i+2,depth=0;
  for(;j<t.length&&w(j)!==';';j++){
   if(!depth&&['IS','AS'].includes(w(j)))break;
   if(w(j)==='(')depth++;
   else if(w(j)===')')depth--;
   else if(depth===1&&['(',','].includes(w(j-1))&&id(w(j)))params.push(j);
  }
  const body=['IS','AS'].includes(w(j));
  known.add(name);units.push({i,name,params,body,start:j+1});i=j;
 }
 const headers=new Map(units.map(u=>[u.i,u])),frames=[],loops=[],copies=new Map(),calls=[];
 const types=new Set(['NUMBER','VARCHAR2','DATE','CHAR','BOOLEAN','PLS_INTEGER','TIMESTAMP','CLOB','INTEGER']);
 const routine=()=>frames[frames.length-1];
 function declare(u,j,param){
  let k=j+1;
  while(['IN','OUT','NOCOPY','CONSTANT'].includes(w(k)))k++;
  u.vars.set(w(j),{j,param,type:w(k),used:false});
 }
 function lookup(name){
  for(let k=frames.length-1;k>=0;k--){
   const v=frames[k].vars.get(name);if(v)return v;
  }
 }
 m.nested=0;m.overloads=0;
 let segment=0;
 for(let j=0;j<t.length;j++){
  const a=w(j),b=w(j+1),prev=w(j-1),h=headers.get(j);
  let u=routine();
  if(h){
   h.parent=u;h.vars=new Map();h.depth=0;h.branches=0;h.cases=0;
   h.path=(u?u.path+'.':'')+h.name;
   const sig=h.params.map(k=>{declare(h,k,true);return h.vars.get(w(k)).type}).join(', ');
   show(j,a+' '+h.path+'('+sig+')'+(h.body?'':' · SPEC'));
   if(h.body){frames.push(h);m.routines++;if(u)m.nested++}
   j=h.start-1;segment=j+1;continue;
  }
  if(a==='LOOP'&&prev!=='END')loops.push({j,plain:['BEGIN',';','THEN','ELSE'].includes(prev)||w(j-2)==='WHILE'&&prev==='TRUE'});
  if(['EXIT','RETURN','RAISE','GOTO'].includes(a)&&loops.length)loops[loops.length-1].exit=true;
  if(a==='END'&&b==='LOOP'){
   const l=loops.pop();
   if(l?.plain&&!l.exit)flag(l.j,'LOOP_EXIT','No explicit exit found in an unconditional loop. Check termination.','В безусловном цикле не найден явный выход. Проверьте условие завершения.');
  }
  if(a==='PRAGMA'&&b==='AUTONOMOUS_TRANSACTION'){
   if(u)u.auto=true;
   show(j,'AUTONOMOUS_TRANSACTION');
  }
  if(a===';'&&j>segment){
   if(['RETURN','RAISE'].includes(w(segment))&&b&&!['END','ELSE','ELSIF','EXCEPTION','WHEN','/','<<','<'].includes(b))
    flag(j+1,'UNREACHABLE','Statement follows RETURN or RAISE in the same sequence. Check control flow.','Оператор после RETURN или RAISE. Проверьте достижимость.');
   segment=j+1;
  }
  if(['BEGIN','THEN','ELSE','LOOP'].includes(a))segment=j+1;
  if(!u)continue;
  if(a==='BEGIN'){if(!u.depth)u.begin=j;u.depth++}
  if(a==='CASE'&&prev!=='END')u.cases++;
  if(a==='END'&&!['LOOP','IF'].includes(b)){
   if(u.cases){u.cases--;continue}
   if(u.depth&&!--u.depth){
    frames.pop();u.complete=true;
    if(u.auto&&!u.tx)flag(u.i,'AUTO_TX','No explicit COMMIT or ROLLBACK in autonomous routine. Check all paths and delegated work.','Нет явного COMMIT или ROLLBACK в автономной подпрограмме. Проверьте ветви и вызовы.');
    if(w(u.i)==='FUNCTION'&&!u.ret&&!u.raise)flag(u.i,'NO_RETURN','No value return found in this function. Check all normal exits.','Нет возврата значения из функции. Проверьте обычные выходы.');
    if(j-u.begin>=10){
     const key=JSON.stringify(t.slice(u.begin,j).map(x=>['STRING_LITERAL','QUOTED_ID'].includes(x.v)?s.slice(x.at,x.end):x.v));
     if(copies.has(key))flag(u.begin,'DUP_BODY','Repeated executable body. Compare parameter types and side effects before sharing code.','Повторяется исполняемая часть. Сверьте типы и побочные эффекты до объединения.');
     else copies.set(key,true);
    }
    continue;
   }
  }
  if(!u.depth&&(j===u.start||prev===';')&&id(a)&&types.has(b)){declare(u,j,false);continue}
  if(prev!=='.'&&b!=='=>'&&id(a)){
   const v=lookup(a);
   if(v){
    v.used=true;
    if([':=','=','<>','<','>'].includes(b)&&(['NUMBER','INTEGER','PLS_INTEGER','DATE','TIMESTAMP'].includes(v.type)&&w(j+2)==='STRING_LITERAL'||['VARCHAR2','CHAR'].includes(v.type)&&/^\d+$/.test(w(j+2))))
     flag(j,'IMPLICIT_TYPE','Literal and declared type differ. Check conversion and NLS settings.','Тип литерала отличается от объявления. Проверьте преобразование и настройки NLS.');
   }
  }
  if(!u.depth)continue;
  if(['COMMIT','ROLLBACK'].includes(a))u.tx=true;
  if(a==='RAISE')u.raise=true;
  if(a==='RETURN'&&['BEGIN','THEN','ELSE',';','LOOP'].includes(prev)){
   if(b!==';')u.ret=true;
   if((w(u.i)==='FUNCTION')===(b===';'))flag(j,'RETURN_FORM','Check RETURN expression against the routine kind.','Проверьте наличие значения RETURN для функции или процедуры.');
  }
  if(prev!=='END'&&['IF','ELSIF','WHEN','LOOP'].includes(a))u.branches++;
  if(known.has(a)&&prev!=='.'&&(b==='('||b===';'&&['BEGIN',';','THEN','ELSE'].includes(prev))){
   let n=0;
   if(b==='('&&w(j+2)!==')'){
    n=1;let d=0;
    for(let k=j+2;k<t.length&&w(k)!==';';k++){
     if(w(k)==='(')d++;
     if(w(k)===')'&&--d<0)break;
     if(!d&&w(k)===',')n++;
    }
   }
   calls.push({j,u,a,n});
  }
 }
 const groups=new Map();
 for(const u of units){
  if(!u.body)continue;
  if(!groups.has(u.path))groups.set(u.path,[]);
  groups.get(u.path).push(u);
  if(!u.complete)continue;
  const branches=u.branches;
  show(u.i,u.path+' · IF / ELSIF / WHEN / LOOP × '+branches);
  m.branches+=branches;
  if(branches>=10)flag(u.i,'BRANCHES','Review paths in this routine with ten or more branches.','Проверьте пути выполнения при десяти и более ветвлениях.');
  for(const v of u.vars.values())if(!v.used){
   if(v.param)flag(v.j,'PARAM','No parameter reference found. Check callers.','Нет ссылок на параметр. Проверьте вызовы.');
   else flag(v.j,'LOCAL','No local reference found. Check initializer effects.','Нет ссылок на переменную. Проверьте инициализацию.');
  }
 }
 for(const g of groups.values())if(g.length>1)m.overloads+=g.length;
 for(const {j,u,a,n} of calls){
  let p=u,g;
  while(p&&!g){g=groups.get(p.path+'.'+a);p=p.parent}
  g=g||groups.get(a);if(!g)continue;
  const candidates=g.filter(x=>x.params.length===n);
  const suffix=g.length===1?'':candidates.length===1?' · /'+n:' · /'+n+' ?';
  m.calls++;show(j,u.path+' → '+a+suffix);
 }
 const open=new Map();
 function flush(){for(const i of open.values())flag(i,'CURSOR_CLOSE','No matching CLOSE in this section. Check ownership and exception paths.','Не найден CLOSE. Проверьте владельца курсора и обработку исключений.');open.clear()}
 for(let i=0;i<t.length;i++){
  const a=w(i),b=w(i+1);
  if(['FUNCTION','PROCEDURE'].includes(a))flush();
  if(a==='OPEN'&&id(b)&&w(i+2)!=='FOR'){m.cursors++;open.set(b,i+1);show(i,'OPEN '+b)}
  if(a==='CLOSE')open.delete(b);
  if(a==='COMMIT'){
   m.commits++;show(i,'COMMIT');
   if(w(i-2)==='COMMIT'&&w(i-1)===';')flag(i,'DOUBLE_COMMIT','Consecutive commits. Check transaction boundaries.','Два COMMIT подряд. Проверьте границы транзакции.');
  }
  if(a==='WHEN'&&b==='OTHERS'){
   m.handlers++;show(i,'WHEN OTHERS');
   if(w(i+2)==='THEN'&&['NULL','RETURN','ROLLBACK'].includes(w(i+3))&&w(i+4)===';'&&w(i+5)==='END')
    flag(i,'HANDLER','Catch-all handler exits without propagating the exception. Check the error contract.','Общий обработчик завершает работу без передачи исключения. Проверьте контракт ошибок.');
  }
  if(a!=='EXECUTE'||b!=='IMMEDIATE')continue;
  m.dynamic++;
  const raw=t[i+2]&&s.slice(t[i+2].at,t[i+2].end);
  let j=i+3,depth=0,using=false,n=0,skip=false;
  for(;j<t.length&&w(j)!==';';j++){
   const x=w(j);
   if(x==='(')depth++;
   if(x===')')depth--;
   if(depth)continue;
   if(x==='RETURNING'||x==='RETURN')skip=true;
   if(x==='USING'){using=true;n=1}
   if(using&&x===',')n++;
  }
  if(skip||w(i+2)!=='STRING_LITERAL'||!raw.startsWith("'")||!['INTO','USING',';','BULK'].includes(w(i+3))){
   flag(i,'DYNAMIC','SQL assembled at runtime or unsupported syntax. Verify binds manually.','Текст формируется при выполнении или синтаксис не поддержан. Сверьте параметры вручную.');continue;
  }
  try{
   const inner=tokenize(raw.slice(1,-1).replaceAll("''","'")),slots=[];
   for(let k=0;k<inner.length;k++)if(inner[k].v===':'&&/^[A-Z0-9_$#]+$/.test(inner[k+1]?.v||''))slots.push(inner[k+1].v);
   const expected=['BEGIN','DECLARE','CALL'].includes(inner[0]?.v)?new Set(slots).size:slots.length;
   show(i,'EXECUTE IMMEDIATE · '+expected+' / USING '+n);
   if(expected!==n)flag(i,'BINDS','Placeholder count differs from USING. Check positional SQL binds and repeated names in PL/SQL.','Число параметров отличается от USING. Сверьте позиции SQL и повторные имена в PL/SQL.');
  }catch{flag(i,'DYNAMIC','Review SQL text manually.','Проверьте текст вручную.')}
 }
 flush();
 if(render){
  const box=el('pl'),head=document.createElement('summary');
  head.textContent='PL/SQL · '+m.routines+tr(' routines · ',' подпрограмм · ')+m.calls+tr(' calls',' вызовов');
  box.append(head,tr('Nested routines · ','Вложенные · ')+m.nested+tr(' / Overloaded definitions · ',' / Перегруженные определения · ')+m.overloads+tr(' · /n = argument count, ? = unresolved. ',' · /n — число аргументов, ? — неоднозначность. '),tr('Approximate local calls and branch counts. First 300 entries.','Приблизительные связи и число ветвлений. Первые 300 записей.'));
  for(const {i,label} of rows){
   const b=document.createElement('button');b.textContent=label;
   b.onclick=()=>{sql.focus();sql.setSelectionRange(t[i].at,t[i].end);sql.scrollTop=Math.max(0,(s.slice(0,t[i].at).split('\n').length-3)*parseFloat(getComputedStyle(sql).lineHeight));sync()};
   box.append(b);
  }
 }
 return m;
}

function profile(s,notes,render){
 const tokens=tokenize(s),stack=[false],p={selects:0,joins:0,depth:0,branches:0},tips=new Map();
 let active=0;
 function add(k,en,ru){tips.set(k,{key:k,en,ru})}
 for(let i=0;i<tokens.length;i++){
  const w=tokens[i].v,next=tokens[i+1]?.v;
  if(w==='(')stack.push(false);
  if(w===')'&&stack.pop())active--;
  if(w==='SELECT'){
   p.selects++;
   if(!stack[stack.length-1]){stack[stack.length-1]=true;active++}
   p.depth=Math.max(p.depth,active-1);
   if(next==='*')add('STAR','Check projected columns and bytes returned. Select only required columns if the output contract allows it.','Проверьте объём результата. Если формат позволяет, перечислите только нужные столбцы.');
  }
  if(w===';'){stack[0]=false;active=0}
  if(w==='JOIN')p.joins++;
  if(['UNION','MINUS','INTERSECT'].includes(w))p.branches++;
  if(w==='UNION'&&next!=='ALL')add('UNION','Check duplicate elimination in the plan. Use UNION ALL only if duplicates are acceptable or impossible.','Проверьте удаление дублей в плане. UNION ALL подходит, если повторы допустимы или исключены.');
  if(w==='ORDER'&&next==='BY'&&active>1)add('SORT','Check nested sorts and temporary space. Preserve ordering used for row limits or analytics.','Проверьте вложенные сортировки и TEMP. Сохраните порядок для ограничения строк и аналитики.');
 }
 for(const {code} of notes)if(['OL009','OL011','OL012','OL013','OL017','OL025','OL035'].includes(code))add(code,rules[code][1],ruRules[code][1]);
 optimization(s,tokens,add);
 const blocks=dependencies(tokens,add);if(render)drawMap(blocks,tokens,s);
 if(tips.has('FILTER_FN'))tips.delete('OL009');
 p.plsql=plsql(s,tokens,add,render);
 const ranked=[...tips.values()];
 for(const tip of ranked)tip.confidence=confidence(tip.key);
 for(const tip of ranked)tip.priority=['BINDS','HANDLER','FANOUT','OL012','OL025','OL017','LEFT_JOIN'].includes(tip.key)?1:['SOURCE','STAR','OL035'].includes(tip.key)?3:2;
 ranked.sort((a,b)=>a.priority-b.priority);
 return {...p,tips:ranked};
}

function extractSQL(text){
 const lines=text.split('\n'),out=lines.map(()=>''),starts=/^\s*(select|with|update|delete\s+from|insert\s+into|merge\s+into|create\s+(or\s+replace\s+)?(function|procedure|package)|begin|declare)\b/i;
 let count=0,start=-1,fence=false;
 function take(end){
  if(start<0)return;
  const block=lines.slice(start,end).join('\n');
  if(block.trim()&&(!/^\s*(select|with)\b/i.test(block)||/\bfrom\b/i.test(block))){
   try{review(block);for(let i=start;i<end;i++)out[i]=lines[i];count++}catch{}
  }
  start=-1;
 }
 for(let i=0;i<lines.length;i++){
  const line=lines[i]=lines[i].replace(/^\s*(?:(?:SQL|PLSQL|Запрос)\s*[:>]|\d+[.)]|[-*>])\s*(?=(?:select|with|update|delete|insert|merge|create|declare|begin)\b)/i,m=>' '.repeat(m.length));
  if(/^\s*`{3}/.test(line)){take(i);fence=!fence;if(fence)start=i+1;continue}
  if(fence)continue;
  if(start>=0&&/^\s*(?:\/\s*$|[А-Яа-яЁё]{2,}\s)/.test(line))take(i);
  if(start>=0&&i>start&&!lines[i-1].trim()&&starts.test(line)&&!/^\s*(with|create|declare|begin)\b/i.test(lines[start]))take(i);
  if(start<0&&starts.test(line))start=i;
  if(start>=0&&(/;\s*(--.*)?$/.test(line)||(!line.trim()&&i+1<lines.length&&/^\s*(?:#|[-*] |\d+[.)] )/.test(lines[i+1]))))take(i+1);
 }
 take(lines.length);
 return {source:out.join('\n'),count};
}
function workbook(rows,summary=[],advice=[]){
 const enc=new TextEncoder(),parts=[],dir=[];
 let offset=0;
 function ints(...fields){
  return fields.flatMap(n=>[n&255,n>>>8&255]);
 }
 const u=n=>ints(n,n>>>16);
 function add(path,body){
  const name=enc.encode(path),bytes=enc.encode(body);
  let crc=-1;
  for(const x of bytes){crc^=x;for(let j=0;j<8;j++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)}
  const common=[...ints(20,0,0,0,33),...u(~crc),...u(bytes.length),...u(bytes.length),...ints(name.length,0)];
  const head=Uint8Array.from([...u(0x04034b50),...common,...name]);
  dir.push(Uint8Array.from([...u(0x02014b50),...ints(20),...common,...ints(0,0,0,0,0),...u(offset),...name]));
  parts.push(head,bytes);offset+=head.length+bytes.length;
 }
 const ns='http://schemas.openxmlformats.org/',sheet=ns+'spreadsheetml/2006/main',rel=ns+'officeDocument/2006/relationships';
 const link=(type,target)=>'<Relationships xmlns="'+ns+'package/2006/relationships"><Relationship Id="r1" Type="'+rel+'/'+type+'" Target="'+target+'"/></Relationships>';
 const mime='application/vnd.openxmlformats-officedocument.spreadsheetml.';
 const names=['Review','Summary','Advice'],widths=[[12,16,12,16,10,78],[12,18,14,12,12,12,12,12],[12,16,90]];
 add('[Content_Types].xml','<Types xmlns="'+ns+'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/xl/workbook.xml" ContentType="'+mime+'sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="'+mime+'styles+xml"/>'+names.map((_,i)=>'<Override PartName="/xl/worksheets/sheet'+(i+1)+'.xml" ContentType="'+mime+'worksheet+xml"/>').join('')+'</Types>');
 add('_rels/.rels',link('officeDocument','xl/workbook.xml'));
 add('xl/_rels/workbook.xml.rels','<Relationships xmlns="'+ns+'package/2006/relationships">'+[1,2,3,4].map(i=>'<Relationship Id="r'+i+'" Type="'+rel+'/'+(i===4?'styles':'worksheet')+'" Target="'+(i===4?'styles.xml':'worksheets/sheet'+i+'.xml')+'"/>').join('')+'</Relationships>');
 add('xl/workbook.xml','<workbook xmlns="'+sheet+'" xmlns:r="'+rel+'"><sheets>'+names.map((n,i)=>'<sheet name="'+n+'" sheetId="'+(i+1)+'" r:id="r'+(i+1)+'"/>').join('')+'</sheets></workbook>');
 add('xl/styles.xml','<styleSheet xmlns="'+sheet+'"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF105850"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment wrapText="1" vertical="center"/></xf><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFill="1" applyFont="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>');
 [rows,summary,advice].forEach((table,i)=>{
  const data=table.map((row,k)=>'<row>'+row.map(x=>typeof x==='number'?'<c><v>'+x+'</v></c>':'<c s="'+(k?0:1)+'" t="inlineStr"><is><t>'+String(x).replaceAll('&','&amp;').replaceAll('<','&lt;')+'</t></is></c>').join('')+'</row>').join('');
  const cols=widths[i].map((w,j)=>'<col min="'+(j+1)+'" max="'+(j+1)+'" width="'+w+'" customWidth="1"/>').join('');
  add('xl/worksheets/sheet'+(i+1)+'.xml','<worksheet xmlns="'+sheet+'"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>'+cols+'</cols><sheetData>'+data+'</sheetData><autoFilter ref="A1:'+['F','H','C'][i]+Math.max(1,table.length)+'"/></worksheet>');
 });
 return new Blob([...parts,...dir,Uint8Array.from([...u(0x06054b50),...ints(0,0,dir.length,dir.length),...u(dir.reduce((n,x)=>n+x.length,0)),...u(offset),0,0])],{type:mime+'sheet'});
}

function parsePlan(text){
 let header,base=null;
 const nodes=[],stack=[];
 for(const line of text.split(/\r?\n/)){
  if(!line.trimStart().startsWith('|'))continue;
  const cells=line.trim().slice(1).split('|'),labels=cells.map(x=>x.trim().toUpperCase());
  if(labels.includes('ID')&&labels.includes('OPERATION')){
   if(nodes.length)break;
   header=labels;continue;
  }
  if(!header)continue;
  const get=key=>cells[header.indexOf(key)]||'',id=get('ID').replace('*','').trim(),raw=get('OPERATION');
  if(!/^\d+$/.test(id)||!raw.trim())continue;
  const value=k=>{
   const match=get(k).trim().replace(/,/g,'').match(/^([\d.]+)\s*([KMGTP]?)/i);
   if(!match)return null;
   const v=Number(match[1])*1000**' KMGTP'.indexOf(match[2].toUpperCase()||' ');
   return Number.isFinite(v)?v:null;
  };
  const op=raw.trim().toUpperCase(),indent=raw.length-raw.trimStart().length;
  while(stack.length&&stack[stack.length-1].indent>=indent)stack.pop();
  const parent=stack[stack.length-1],cost=value(header.find(k=>k.startsWith('COST')));
  const kind=/TABLE ACCESS.*FULL/.test(op)?'FULL':op.includes('NESTED LOOPS')?'NL':op.includes('HASH JOIN')?'HASH':op.includes('MERGE JOIN')?'MERGE':'';
  const n={id,op,kind,indent,parent:parent?.id??'',depth:stack.length,cost,est:value('E-ROWS')??value('ROWS'),actual:value('A-ROWS'),starts:value('STARTS'),buffers:value('BUFFERS'),name:get('NAME').trim(),flags:[]};
  stack.push(n);nodes.push(n);
 }
 const top=nodes.filter(n=>n.parent!==''&&n.cost>0).sort((a,b)=>b.cost-a.cost).slice(0,3);
 for(const n of nodes){
  if(top.includes(n))n.flags.push('COST');
  if(n.kind)n.flags.push(n.kind);
  if(n.est>0&&n.actual!==null&&n.starts>0){
   const ratio=n.actual/n.starts/n.est;
   if(ratio>=10||ratio<=.1)n.flags.push('ROWS');
  }
 }
 return nodes;
}
function differences(a,b){
 const x=a.split('\n'),y=b.split('\n'),out=[];
 let i=0,j=0,m=x.length,n=y.length;
 while(i<m&&j<n&&x[i]===y[j]){i++;j++}
 while(m>i&&n>j&&x[m-1]===y[n-1]){m--;n--}
 const start=i,w=n-j+1,dp=(m-i+1)*w<=1500000?new Uint32Array((m-i+1)*w):null;
 if(dp)for(let r=m-1;r>=i;r--)for(let c=n-1;c>=j;c--){
  const k=(r-start)*w+c-start;
  dp[k]=x[r]===y[c]?dp[k+w+1]+1:Math.max(dp[k+w],dp[k+1]);
 }
 while(i<m||j<n){
  const k=(i-start)*w+j-start;
  if(i<m&&j<n&&x[i]===y[j]){i++;j++}
  else if(i<m&&(j===n||!dp||dp[k+w]>=dp[k+1]))out.push(['−',i+1,x[i++]]);
  else out.push(['+',j+1,y[j++]]);
 }
 return {out,coarse:!dp};
}

function inspectStatement(s,t,inner=false){
 const findings=[],w=i=>t[i]?.v,defs=new Map(),calls=[];
 function note(i,k,ru,en){findings.push({token:t[i],k,ru,en})}
 function count(start,ends){
  let depth=0,n=1;
  for(let j=start;j<t.length&&w(j)!==';'&&j-start<4096;j++){
   const a=w(j);
   if(!depth&&ends.includes(a))return {n:j===start?0:n,j};
   if(!depth&&a==='*')return;
   if(!depth&&a===',')n++;
   if(a==='(')depth++;
   if(a===')'&&--depth<0)return;
  }
 }
 for(let i=0;i<t.length;i++){
  const a=w(i),b=w(i+1);
  if(a==='INSERT'&&b==='INTO'){
   const k=i+(w(i+3)==='.'?5:3),dst=w(k)==='('&&count(k+1,[')']);
   if(dst&&w(dst.j+1)==='SELECT'){
    const src=count(dst.j+2,['FROM']);
    if(src&&dst.n!==src.n)note(i,'insert','INSERT / SELECT','INSERT / SELECT'),findings[findings.length-1].detail=dst.n+' ≠ '+src.n;
   }
  }
  if(a==='SELECT'){
   const src=count(i+1,['FROM','INTO']);
   if(src&&w(src.j)==='INTO'&&w(src.j-1)!=='COLLECT'){
    const dst=count(src.j+1,['FROM']);
    if(dst&&src.n!==dst.n)note(i,'into','SELECT / INTO','SELECT / INTO'),findings[findings.length-1].detail=src.n+' ≠ '+dst.n;
   }
  }
  if(['TO_DATE','TO_TIMESTAMP'].includes(a)&&b==='('){
   const literal=j=>w(j)==='STRING_LITERAL'?s.slice(t[j].at+1,t[j].end-1):'';
   const value=literal(i+2),mask=literal(i+4).toUpperCase();
   if(w(i+3)!==',')note(i,'date','Проверьте зависимость от NLS','Check NLS defaults');
   else if(value&&['DD.MM.YYYY','YYYY-MM-DD','DD/MM/YYYY'].includes(mask)){
    const parts=value.split(mask.includes('-')?'-':mask[2]),[y,m,d]=(mask.startsWith('Y')?parts:parts.reverse()).map(Number);
    const date=new Date(0);date.setUTCFullYear(y,m-1,d);
    if(parts.length!==3||!y||date.getUTCFullYear()!==y||date.getUTCMonth()!==m-1||date.getUTCDate()!==d)note(i,'date','Сверьте дату и маску','Check date and mask');
   }
  }
  if(b==='('&&/^[A-Z][A-Z0-9_$#]*$/.test(a)){
   if(['FUNCTION','PROCEDURE'].includes(w(i-1))){
    const params=count(i+2,[')']);if(!params)continue;
    const def=t.slice(i+2,params.j).map(x=>x.v);
    if(!defs.has(a))defs.set(a,[]);
    defs.get(a).push({n:params.n,optional:def.includes('DEFAULT')||def.includes(':=')});
   }else if(w(i-1)!=='.')calls.push(i);
  }
  if(!inner&&a==='EXECUTE'&&b==='IMMEDIATE'){
   const x=t[i+2],raw=x?s.slice(x.at,x.end):'';
   if(!raw.startsWith("'")||![';','USING','INTO','RETURNING'].includes(w(i+3))){
    note(i,'dynamic','Сверьте итоговый текст SQL и USING вручную','Check final SQL and USING manually');continue;
   }
   const text=raw.slice(1,-1).replaceAll("''","'");
   try{
    const tokens=tokenize(text);
    const nested=inspectStatement(text,tokens,true);
    for(const f of nested)findings.push({...f,token:t[i],ru:'Динамический SQL · '+f.ru,en:'Dynamic SQL · '+f.en});
    if(tokens.some((v,j)=>v.v===','&&tokens[j+1]?.v==='FROM'))note(i,'dynamic','Запятая перед FROM внутри строки','Comma before FROM in SQL string');
    for(const n of review(text).slice(0,3))note(i,'dynamic','Динамический SQL · '+n.code,'Dynamic SQL · '+n.code);
   }catch{note(i,'dynamic','Сверьте кавычки и скобки в итоговом SQL','Check quotes and parentheses in generated SQL')}
  }
 }
 for(const i of calls){
  const defsHere=defs.get(w(i));if(!defsHere)continue;
  const args=count(i+2,[')']);if(args&&defsHere.every(d=>args.n>d.n||!d.optional&&args.n<d.n))
   note(i,'args','Число аргументов вызова / объявлений','Call / declared argument counts'),findings[findings.length-1].detail=args.n+' / '+defsHere.map(d=>d.n).join(', ');
 }
 return findings;
}

const repairs={
 "ORA-01722": [
  "Invalid number",
  "SELECT TO_NUMBER('12X') FROM dual",
  "SELECT TO_NUMBER('12') FROM dual",
  "Check source data and decimal separators. Never strip arbitrary characters from identifiers."
 ],
 "ORA-01476": [
  "Zero divisor",
  "SELECT 10 / 0 FROM dual",
  "SELECT 10 / NULLIF(0,0) FROM dual",
  "The result becomes NULL. Confirm how missing ratios affect averages."
 ],
 "ORA-00936": [
  "Missing expression",
  "SELECT 1, FROM dual",
  "SELECT 1 FROM dual",
  "For generated SQL, check whether a projection was dropped."
 ],
 "ORA-00904": [
  "Invalid identifier",
  "SELECT a.id FROM books b",
  "SELECT b.id FROM books b",
  "Check which alias owns the column in this query block."
 ],
 "ORA-00907": [
  "Missing right parenthesis",
  "SELECT ABS(-5 FROM dual",
  "SELECT ABS(-5) FROM dual",
  "Count nested calls outside strings and comments."
 ],
 "ORA-00933": [
  "SQL command not properly ended",
  "SELECT * FROM books WHERE id = 1 WHERE price > 0",
  "SELECT * FROM books WHERE id = 1 AND price > 0",
  "Inspect the final clauses after assembling dynamic filters."
 ],
 "ORA-00900": [
  "Invalid SQL statement",
  "SELEC 1 FROM dual",
  "SELECT 1 FROM dual",
  "Verify the selected text contains a complete statement."
 ],
 "ORA-00942": [
  "Table or view inaccessible",
  "SELECT * FROM bookz",
  "SELECT * FROM books",
  "Confirm the object, owner and grants before changing a name."
 ],
 "ORA-00947": [
  "Not enough values",
  "INSERT INTO books(id,title) VALUES(1)",
  "INSERT INTO books(id,title) VALUES(1,'Atlas')",
  "Match the values to the target columns in order."
 ],
 "ORA-00913": [
  "Too many values",
  "INSERT INTO books(id) VALUES(1,'Atlas')",
  "INSERT INTO books(id,title) VALUES(1,'Atlas')",
  "Confirm the extra value belongs in title."
 ],
 "ORA-00932": [
  "Inconsistent datatypes",
  "SELECT CASE WHEN 1=1 THEN 1 ELSE 'N' END FROM dual",
  "SELECT CASE WHEN 1=1 THEN '1' ELSE 'N' END FROM dual",
  "Both branches now return text. Decide whether callers need numbers."
 ],
 "ORA-06502": [
  "Numeric or value error",
  "DECLARE x VARCHAR2(1); BEGIN x := 'AB'; END;",
  "DECLARE x VARCHAR2(2); BEGIN x := 'AB'; END;",
  "Check byte and character limits before widening a variable."
 ],
 "ORA-01403": [
  "No data found",
  "SELECT price INTO p FROM books WHERE id = 0;",
  "BEGIN SELECT price INTO p FROM books WHERE id = 0; EXCEPTION WHEN NO_DATA_FOUND THEN p := NULL; END;",
  "Use only when missing data is expected and NULL is acceptable."
 ],
 "ORA-01422": [
  "Exact fetch returned multiple rows",
  "SELECT id INTO v FROM books WHERE title = 'Atlas';",
  "SELECT id INTO v FROM books WHERE id = requested_id;",
  "Use a unique key when one row is required. Handle missing rows separately."
 ],
 "ORA-01861": [
  "Literal does not match format",
  "SELECT TO_DATE('2026-12-23','FXDD/MM/YYYY') FROM dual",
  "SELECT TO_DATE('2026-12-23','FXYYYY-MM-DD') FROM dual",
  "FX asks Oracle to match the mask exactly."
 ],
 "ORA-00905": [
  "Missing keyword",
  "SELECT CASE WHEN 1=1 'Y' END FROM dual",
  "SELECT CASE WHEN 1=1 THEN 'Y' END FROM dual",
  "Check every WHEN and THEN pair."
 ],
 "ORA-00911": [
  "Invalid character",
  "SELECT 1 FROM dual;",
  "SELECT 1 FROM dual",
  "For a single SQL driver call remove the client terminator. PL/SQL blocks still need internal semicolons."
 ],
 "ORA-00917": [
  "Missing comma",
  "INSERT INTO books(id,title) VALUES(1 'Atlas')",
  "INSERT INTO books(id,title) VALUES(1,'Atlas')",
  "Inspect the boundary between literals."
 ],
 "ORA-00918": [
  "Ambiguous column",
  "SELECT id FROM books a JOIN books b ON a.id=b.id",
  "SELECT a.id FROM books a JOIN books b ON a.id=b.id",
  "Pick the intended side explicitly, especially for outer joins."
 ],
 "ORA-00920": [
  "Invalid relational operator",
  "SELECT * FROM books WHERE price => 5",
  "SELECT * FROM books WHERE price >= 5",
  "Check whether the boundary is inclusive."
 ],
 "ORA-00923": [
  "FROM keyword not found",
  "SELECT id AS book id FROM books",
  "SELECT id AS book_id FROM books",
  "An alias containing a space can confuse the parser before FROM."
 ],
 "ORA-00928": [
  "Missing SELECT",
  "INSERT INTO books(id) (1)",
  "INSERT INTO books(id) VALUES(1)",
  "Use VALUES for a literal row and SELECT for a query source."
 ],
 "ORA-00934": [
  "Group function not allowed here",
  "SELECT COUNT(*) FROM books WHERE COUNT(*) > 1",
  "SELECT COUNT(*) FROM books HAVING COUNT(*) > 1",
  "HAVING filters groups after aggregation."
 ],
 "ORA-00937": [
  "Not a single-group group function",
  "SELECT title, COUNT(*) FROM books",
  "SELECT title, COUNT(*) FROM books GROUP BY title",
  "This produces a count per title rather than one total."
 ],
 "ORA-00979": [
  "Not a GROUP BY expression",
  "SELECT title, price, COUNT(*) FROM books GROUP BY title",
  "SELECT title, price, COUNT(*) FROM books GROUP BY title, price",
  "Adding price changes the grouping level. Confirm the desired grain."
 ],
 "ORA-01400": [
  "Cannot insert NULL",
  "INSERT INTO books(id) VALUES(NULL)",
  "INSERT INTO books(id) VALUES(42)",
  "Assume a mandatory key. Use the actual key generator in production."
 ],
 "ORA-01427": [
  "Scalar subquery returned multiple rows",
  "SELECT (SELECT id FROM books) FROM dual",
  "SELECT (SELECT id FROM books WHERE id=42) FROM dual",
  "Assume multiple books and a unique id. A missing match gives NULL."
 ],
 "ORA-01756": [
  "Unterminated quoted string",
  "SELECT 'O'Brien' FROM dual",
  "SELECT 'O''Brien' FROM dual",
  "Bind external values instead of concatenating them."
 ],
 "ORA-01839": [
  "Date invalid for month",
  "SELECT DATE '2025-02-29' FROM dual",
  "SELECT DATE '2024-02-29' FROM dual",
  "Check the original year. Never shift business dates automatically."
 ],
 "ORA-01843": [
  "Invalid month",
  "SELECT TO_DATE('23/12/2026','MM/DD/YYYY') FROM dual",
  "SELECT TO_DATE('23/12/2026','DD/MM/YYYY') FROM dual",
  "Use the input contract to resolve ambiguous day and month values."
 ]
};
function suspects(s,t){
 const hits=[],w=i=>t[i]?.v,id=x=>!!x&&/^[A-Z][A-Z0-9_$#]*$/.test(x)&&!['STRING_LITERAL','QUOTED_ID','NULL','SYSDATE'].includes(x);
 let table='',complex=false;
 for(let i=0;i<t.length;i++){
  const a=w(i),b=w(i+1);
  if(a==='FROM'&&id(b)){
   if(table||w(i+2)==='.'||w(i+2)==='@'||w(i+2)==='(')complex=true;
   table=b;
  }
  if(['JOIN','WITH','UNION','INSERT','UPDATE','DELETE','BEGIN'].includes(a)||a===';'&&b||table&&a===',')complex=true;
  const fn=a==='TO_NUMBER'&&b==='(';
  if(fn||id(a)&&['=','<>','<','>','>=','<='].includes(b)&&/^\d+$/.test(w(i+2)||'')){
   const col=fn?w(i+2):a;
   if(hits.length<20)hits.push({at:t[i].at,end:t[i].end,fn,col:id(col)&&(!fn||w(i+3)===')')?col:null});
  }
 }
 const field=hits.find(x=>x.col)?.col;
 return {hits,query:field&&table&&!complex?'SELECT COUNT(*) AS invalid_rows FROM '+table+' WHERE VALIDATE_CONVERSION('+field+' AS NUMBER) = 0':null};
}

