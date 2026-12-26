const errorCatalog={
 'ORA-01722':['Текст не удалось преобразовать в число. Проверьте типы обоих операндов, TO_NUMBER, значения строк и NLS_NUMERIC_CHARACTERS. Не полагайтесь на порядок вычисления условий WHERE. Для текстового идентификатора используйте текстовый bind; для числового значения проверяйте преобразуемость до преобразования.','Number conversion failed. Check both operand types, TO_NUMBER, stored values and NLS_NUMERIC_CHARACTERS. Do not rely on WHERE predicate evaluation order. Use a text bind for text identifiers; validate conversion for numeric values.',"WHERE code = '0012'"],
 'ORA-00932':['Несовместимые типы. Сверьте операнды, ветви CASE, аргументы NVL и позиции столбцов UNION.','Incompatible types. Check operands, CASE, NVL and corresponding UNION columns.',"CASE WHEN flag=1 THEN amount ELSE CAST(NULL AS NUMBER) END"],
 'ORA-00904':['Не найден идентификатор. Проверьте псевдоним, регистр в кавычках и доступность столбца в этом блоке.','Invalid identifier. Check aliases, quoted case and column scope.','SELECT b.id FROM books b'],
 'ORA-00907':['Проверьте закрывающую скобку и синтаксис внутри скобок.','Check closing parentheses and syntax inside them.','SELECT NVL(price, 0) FROM books'],
 'ORA-00936':['Отсутствует выражение. Проверьте список SELECT, лишнюю запятую перед FROM, пустой WHERE или IN, правую часть сравнения и условие после AND/OR. Для динамического SQL сначала проверьте итоговый текст.','Missing expression. Inspect the SELECT list, trailing comma before FROM, empty WHERE or IN, comparison operand and predicate after AND/OR. For dynamic SQL, inspect the final text first.','SELECT id, title FROM books WHERE id = :id'],
 'ORA-00933':['Неожиданное продолжение команды. Проверьте порядок секций и синтаксис Oracle (например, LIMIT). В EXECUTE IMMEDIATE для одиночной SQL-команды не нужен разделитель ; внутри строки; для блока PL/SQL END; имеет другое значение.','Unexpected SQL clause. Check clause order and Oracle dialect (for example LIMIT). For one dynamic SQL statement, omit the separator ; inside the string; a PL/SQL block has different END; syntax.','SELECT id FROM books WHERE id > 0 ORDER BY id'],
 'ORA-00900':['Команда не распознана. Проверьте выделенный фрагмент и режим запуска SQL или PL/SQL.','Invalid statement. Check the selection and SQL or PL/SQL execution mode.','BEGIN NULL; END;'],
 'ORA-00942':['Проверьте владельца объекта, синонимы и права на таблицу или представление.','Check owner, synonyms and privileges for the table or view.','SELECT * FROM library.books'],
 'ORA-00947':['Значений меньше, чем ожидает приёмник. Сверьте списки по позициям.','Too few values. Align source and target columns.','INSERT INTO books(id,title) VALUES (:id,:title)'],
 'ORA-00913':['Значений больше, чем требуется. Сверьте число столбцов и выражений.','Too many values. Count columns and expressions.','INSERT INTO books(id) SELECT id FROM archive_books'],
 'ORA-06502':['Ошибка значения или преобразования. Сверьте длину буфера, точность числа и тип присваивания.','Value or conversion error. Check buffer length, numeric precision and assignments.','v_title books.title%TYPE;'],
 'ORA-06550':['Ошибка компиляции. Смотрите следующее сообщение PLS или ORA и позицию перед ним.','Compilation error. Inspect the following PLS or ORA message and its location.'],
 'ORA-06512':['Строка стека вызовов. Найдите первичную ошибку и откройте именно указанный объект.','Stack frame. Locate the underlying error and open the named object.'],
 'ORA-01403':['Строка не найдена. Проверьте фильтр SELECT INTO и ожидаемое поведение при пустой выборке.','No data found. Check SELECT INTO and the expected empty result.'],
 'ORA-01422':['Точная выборка вернула несколько строк. Проверьте уникальность ключа и JOIN.','Exact fetch returned multiple rows. Check keys and joins.'],
 'ORA-01476':['Делитель равен нулю. NULLIF подходит, если результат NULL допустим.','Zero divisor. Use NULLIF only when NULL is acceptable.','amount / NULLIF(quantity, 0)'],
 'ORA-01861':['Значение не соответствует формату. Проверьте маску даты и тип входа.','Literal does not match the format. Check the date mask and input type.',"TO_DATE('2026-12-22','YYYY-MM-DD')"],
 'PLS-00103':['Неожиданный символ. Проверьте предыдущий оператор, кавычки, скобки и завершение блока.','Unexpected symbol. Inspect the preceding statement, quotes, parentheses and block endings.','BEGIN NULL; END;'],
 'PLS-00201':['Имя не объявлено или недоступно. Проверьте область видимости и права.','Identifier not declared or inaccessible. Check scope and privileges.','DECLARE n NUMBER; BEGIN n := 1; END;'],
 'PLS-00306':['Не совпадают число или типы аргументов вызова. Сверьте перегрузку, режимы IN/OUT и порядок аргументов.','Wrong argument count or types. Check overloads, modes and argument order.','calculate_total(p_id => v_id);'],
 'PLS-00382':['Тип выражения не подходит. Сопоставьте типы источника и приёмника.','Expression has the wrong type. Compare source and target types.','v_price books.price%TYPE;'],
 'PLS-00396':['Число столбцов подзапроса INSERT не совпадает с целевым списком. Раскройте звёздочку и сопоставьте позиции.','INSERT subquery column count differs from the target list. Expand wildcards and match positions.','INSERT INTO books(id,title) SELECT id,title FROM archive_books']
};
Object.assign(errorCatalog,{
'ORA-00001':['Повтор уникального ключа. Сверьте ограничение и входные дубли.','Duplicate key. Check the constraint and incoming duplicates.'],
'ORA-00054':['Ресурс занят. Проверьте владельца блокировки и режим ожидания.','Resource busy. Check lock ownership and wait settings.'],
'ORA-00060':['Взаимоблокировка. Сравните порядок захвата ресурсов в транзакциях.','Deadlock. Compare lock ordering across transactions.'],
'ORA-00905':['Пропущено ключевое слово. Проверьте синтаксис секции.','Missing keyword. Inspect the clause syntax.'],
'ORA-00911':['Недопустимый символ. Проверьте разделители и скопированные символы.','Invalid character. Check separators and pasted punctuation.'],
'ORA-00917':['Пропущена запятая. Сверьте список выражений.','Missing comma. Inspect the expression list.'],
'ORA-00918':['Неоднозначное имя столбца. Укажите псевдоним таблицы.','Ambiguous column. Qualify the reference.'],
'ORA-00920':['Проверьте оператор сравнения в условии.','Check the relational operator in the condition.'],
'ORA-00923':['Проверьте FROM, запятые и псевдонимы в SELECT.','Inspect FROM, commas and aliases in SELECT.'],
'ORA-00928':['Ожидается SELECT. Проверьте подзапрос после INSERT или WITH.','SELECT expected. Check INSERT or WITH.'],
'ORA-00934':['Агрегат в недопустимой позиции. Проверьте HAVING.','Aggregate not allowed here. Check HAVING.'],
'ORA-00937':['Агрегат смешан с отдельными полями. Проверьте группировку.','Check grouping of aggregate and nonaggregate expressions.'],
'ORA-00979':['Выражение не входит в группировку. Сравните SELECT и GROUP BY.','Compare projected expressions with GROUP BY.'],
'ORA-01006':['Проверьте, есть ли в SQL место для каждого переданного значения USING.','Check that each USING value has a matching placeholder.'],
'ORA-06537':['Проверьте OUT или IN OUT на месте входного параметра.','Check for OUT or IN OUT at an input bind position.'],
'ORA-01008':['Не все параметры связаны. Проверьте USING и заполнение переменных.','Missing bind values. Check USING and client bindings.'],
'ORA-01031':['Недостаточно прав. Проверьте пользователя и прямые разрешения.','Insufficient privileges. Check identity and direct grants.'],
'ORA-01400':['В обязательный столбец передан NULL. Проверьте источник.','NULL in a mandatory column. Inspect the source.'],
'ORA-01427':['Скалярный подзапрос вернул несколько строк. Проверьте ключи.','Scalar subquery returned multiple rows. Check keys.'],
'ORA-01756':['Не закрыта строка. Проверьте удвоение апострофов.','Unterminated string. Check doubled quotes.',"SELECT 'O''Brien' FROM dual"],
'ORA-01830':['После разбора даты остались символы. Проверьте часть времени.','Date mask ends too soon. Check time fields.'],
'ORA-01839':['Такой даты в месяце нет. Проверьте день и високосный год.','Invalid day for the month. Check leap years.'],
'ORA-01843':['Некорректный месяц. Проверьте порядок полей и язык месяца.','Invalid month. Check field order and date language.'],
'ORA-01847':['День вне диапазона для месяца. Проверьте DD.','Day outside month range. Check DD.'],
'ORA-01858':['В числовой части даты обнаружен другой символ. Проверьте маску.','Non-numeric character in date field. Verify mask.'],
'ORA-06503':['Функция завершилась без значения. Проверьте все ветви RETURN.','Function ended without a value. Check RETURN paths.'],
'ORA-12899':['Значение длиннее столбца. Сравните LENGTH и LENGTHB.','Value too long. Compare LENGTH and LENGTHB.'],
'PLS-00302':['Компонент не объявлен. Проверьте спецификацию пакета.','Component not declared. Inspect the package specification.'],
'PLS-00307':['Подходят несколько перегрузок. Уточните типы аргументов.','Ambiguous overload. Check argument types.'],
'PLS-00394':['Сопоставьте по порядку столбцы SELECT курсора и получатели FETCH INTO. Для BULK COLLECT проверьте коллекции. Одна запись RECORD может принимать несколько полей. LIMIT задаёт число строк в порции.','Match cursor SELECT columns to FETCH INTO targets in order. Check collections for BULK COLLECT. One record can hold multiple fields. LIMIT controls the batch row count.']
});
Object.assign(errorCatalog,{
 "ORA-00018": [
  "Исчерпан лимит сессий. Сверьте число подключений и настройки пула с администратором.",
  "Session limit reached. Check pool size and idle sessions with the DBA."
 ],
 "ORA-00020": [
  "Достигнут лимит процессов. Проверьте всплеск подключений и утечки в пуле.",
  "Process limit reached. Inspect connection spikes and pool leaks."
 ],
 "ORA-00028": [
  "Сессия завершена администратором. Перед повтором уточните состояние транзакции.",
  "Session terminated. Verify transaction state before retrying."
 ],
 "ORA-00036": [
  "Превышена глубина рекурсивного SQL. Проверьте цепочки триггеров.",
  "Recursive SQL depth exceeded. Inspect trigger chains."
 ],
 "ORA-00051": [
  "Истекло ожидание ресурса. Уточните, какая операция его удерживает.",
  "Timed out waiting for a resource. Identify the holder."
 ],
 "ORA-00903": [
  "Недопустимое имя таблицы. Проверьте подстановку имени и зарезервированные слова.",
  "Invalid table name. Inspect generated identifiers and reserved words."
 ],
 "ORA-00906": [
  "Пропущена открывающая скобка. Проверьте синтаксис списка и определения типов.",
  "Missing left parenthesis. Check lists and type declarations."
 ],
 "ORA-00909": [
  "Неверное число аргументов функции. Проверьте сигнатуру и запятые.",
  "Invalid argument count. Verify the function signature and commas."
 ],
 "ORA-00910": [
  "Задана чрезмерная длина типа. Сверьте тип и ограничения версии базы.",
  "Declared length exceeds the limit for this data type. Check database settings."
 ],
 "ORA-00919": [
  "Недопустимый вызов функции. Проверьте имя и синтаксис аргументов.",
  "Invalid function. Verify its name and argument syntax."
 ],
 "ORA-00921": [
  "Оператор SQL неожиданно закончился. Проверьте последний фрагмент после подстановок.",
  "Unexpected end of SQL. Inspect the final generated clause."
 ],
 "ORA-00926": [
  "В INSERT пропущено VALUES. Проверьте, как передаются данные.",
  "Missing VALUES. Check the INSERT source."
 ],
 "ORA-00927": [
  "Пропущен знак равенства. Проверьте присваивания в SET.",
  "Missing equals sign. Inspect SET assignments."
 ],
 "ORA-00931": [
  "Ожидается идентификатор. Проверьте имя после точки или запятой.",
  "Missing identifier. Check the name after a dot or comma."
 ],
 "ORA-00955": [
  "Имя уже занято объектом. Уточните тип объекта и текущую схему.",
  "Name already in use. Inspect the existing object and schema."
 ],
 "ORA-00957": [
  "Имя столбца повторяется. Проверьте целевой список и псевдонимы.",
  "Duplicate column name. Review the target list and aliases."
 ],
 "ORA-00972": [
  "Идентификатор слишком длинный. Проверьте длину в байтах и кавычки вокруг строк.",
  "Identifier too long. Check byte length and quoting of literals."
 ],
 "ORA-00984": [
  "Здесь нельзя ссылаться на столбец. Проверьте кавычки в VALUES.",
  "Column not allowed here. Inspect VALUES and literal quoting."
 ],
 "ORA-06511":["Повторное открытие курсора. Проверьте путь от предыдущего OPEN до CLOSE, включая обработку исключений.","Cursor already open. Trace the preceding OPEN and CLOSE, including exception paths."],
 "ORA-01001": [
  "Недопустимый курсор. Проверьте порядок OPEN, FETCH и CLOSE.",
  "Invalid cursor. Verify OPEN, FETCH and CLOSE order."
 ],
 "ORA-01002": [
  "Нарушена последовательность FETCH. Проверьте повторное чтение и COMMIT при FOR UPDATE.",
  "Fetch out of sequence. Check cursor exhaustion and commits during FOR UPDATE."
 ],
 "ORA-01013": [
  "Операция отменена. Сверьте тайм-аут клиента и ручную отмену.",
  "Operation cancelled. Check client timeout and manual cancellation."
 ],
 "ORA-01017": [
  "Не удалось войти. Проверьте выбранный сервис и учётную запись. Не вставляйте пароль в журнал.",
  "Login rejected. Verify the service and account. Keep passwords out of logs."
 ],
 "ORA-01033": [
  "База запускается или останавливается. Уточните её состояние у администратора.",
  "Database starting or stopping. Confirm availability with the DBA."
 ],
 "ORA-01034": [
  "Экземпляр Oracle недоступен. Проверьте адрес сервиса и состояние экземпляра.",
  "Oracle unavailable. Verify the service and instance status."
 ],
 "ORA-01036": [
  "Неверное имя или номер переменной привязки. Сравните параметры с текстом SQL.",
  "Illegal bind name or number. Match supplied binds to placeholders."
 ],
 "ORA-01086": [
  "Точка сохранения недоступна. Проверьте имя и границы транзакции.",
  "Savepoint missing or invalid. Check its name and transaction boundaries."
 ],
 "ORA-01401": [
  "Значение не помещается в столбец. Сравните длину и размер поля.",
  "Inserted value too large. Compare value length and column capacity."
 ],
 "ORA-01407": [
  "UPDATE присваивает NULL обязательному полю. Проверьте пустой результат подзапроса.",
  "Cannot update a required field to NULL. Inspect empty scalar subqueries."
 ],
 "ORA-01410": [
  "Некорректный ROWID. Проверьте источник и актуальность значения.",
  "Invalid ROWID. Check its origin and validity."
 ],
 "ORA-01417": [
  "В старом синтаксисе внешних соединений таблица связана с несколькими источниками. Проверьте версию и ANSI JOIN.",
  "Legacy outer join spans multiple sources. Review database version and ANSI joins."
 ],
 "ORA-01426": [
  "Числовое переполнение. Проверьте промежуточные значения выражения.",
  "Numeric overflow. Check intermediate calculations."
 ],
 "ORA-01438": [
  "Число превышает точность столбца. Сверьте NUMBER(p,s) и округление.",
  "Value exceeds column precision. Check NUMBER(p,s) and rounding."
 ],
 "ORA-01461": [
  "Значение привязано как LONG. Проверьте длину и тип параметра в драйвере.",
  "Bind treated as LONG. Inspect driver bind types and lengths."
 ],
 "ORA-01489": [
  "Слишком длинный результат конкатенации. Проверьте размер группы LISTAGG и допустимость сокращения.",
  "Concatenation too long. Check LISTAGG group size and truncation policy."
 ],
 "ORA-01555": [
  "Нужная версия данных уже недоступна. Сопоставьте время чтения с удержанием undo.",
  "Snapshot too old. Compare query duration with undo retention."
 ],
 "ORA-01652": [
  "Не удалось расширить временный сегмент. Проверьте сортировки и доступное место в указанном пространстве.",
  "Temporary segment cannot grow. Check sorts and available tablespace."
 ],
 "ORA-01653": [
  "Не удалось расширить таблицу. Уточните доступное место у администратора.",
  "Table cannot extend. Check tablespace capacity with the DBA."
 ],
 "ORA-01719": [
  "Оператор внешнего соединения (+) попал в OR или IN. Проверьте условия ANSI JOIN.",
  "Legacy outer join operator inside OR or IN. Review ANSI join semantics."
 ],
 "ORA-01741": [
  "Пустой идентификатор в двойных кавычках. Проверьте сгенерированный псевдоним.",
  "Empty quoted identifier. Inspect the generated alias."
 ],
 "ORA-01745": [
  "Недопустимое имя bind-переменной. Проверьте текст после двоеточия.",
  "Invalid bind variable name. Inspect the token after the colon."
 ],
 "ORA-01785": [
  "В ORDER BY ожидается номер позиции списка. Проверьте сортировку составного запроса.",
  "ORDER BY requires a select-list position. Inspect compound query ordering."
 ],
 "ORA-01789": [
  "Части составного запроса возвращают разное число столбцов. Раскройте звёздочки.",
  "Set query column counts differ. Expand wildcards and compare projections."
 ],
 "ORA-01790": [
  "Типы столбцов в одинаковых позициях несовместимы. Сверьте ветви UNION.",
  "Corresponding set query columns have incompatible types. Compare each position."
 ],
 "ORA-01821": [
  "Неизвестный формат даты. Проверьте элементы маски преобразования.",
  "Date format not recognized. Inspect format elements."
 ],
 "ORA-01840": [
  "Входная строка короче маски даты. Проверьте наличие времени.",
  "Input too short for the date mask. Check missing time components."
 ],
 "ORA-01841": [
  "Год вне диапазона или равен нулю. Проверьте порядок частей даты.",
  "Year outside valid range or zero. Check date component order."
 ],
 "ORA-01850": [
  "Час вне диапазона 0–23. Проверьте значение для HH24.",
  "Hour outside 0–23. Verify the HH24 component."
 ],
 "ORA-02291": [
  "Не найден родительский ключ. Сверьте значение внешнего ключа и порядок загрузки.",
  "Parent key missing. Check foreign key values and load order."
 ],
 "ORA-02292": [
  "Есть зависимые строки. Проверьте дочерние записи до изменения ключа.",
  "Child rows exist. Review dependent records before modifying the parent."
 ],
 "ORA-06508": [
  "Вызываемый модуль PL/SQL недоступен. Сверьте статус и ошибки компиляции зависимостей.",
  "PL/SQL unit unavailable. Inspect validity and dependency compile errors."
 ]
});
Object.assign(errorCatalog,{
 'ORA-03302':['Дополнительные данные к ORA-01722: строка, которую не удалось преобразовать. Используйте её только локально.','Supplement to ORA-01722: the string that failed conversion. Inspect it locally.'],
 'ORA-02063':['Контекст удалённой базы. Ищите исходную ошибку выше и проверьте ссылку на БД.','Remote database context. Inspect the preceding error and identify the database link.']
});
const contextCodes=new Set(['ORA-06550','ORA-06512','ORA-04088','ORA-00604','ORA-12801','ORA-02063','ORA-03302']);
function errorRole(code){
 if(code==='ORA-06512')return 'frame';
 if(code==='ORA-06550')return 'compile';
 if(code==='ORA-03302')return 'detail';
 return contextCodes.has(code)?'context':'cause';
}
function errorPoint(text){
 const m=text.match(/^\s*(?:Error\s+at\s+)?(?:line\s+)?[\[(]?(\d+)\s*[,;:/]\s*(?:col(?:umn)?\.?\s*)?(\d+)\b[\])]?/i)||
  text.match(/(?:\bline|строк[аеуи]?|стр\.)\s*[:=]?\s*(\d+)(?:[\s,:]+(?:column|position|col\.?|столб(?:ец|це)|позици[яи]|колонка)\s*[:=]?\s*(\d+))?/i);
 if(!m)return null;
 const line=Number(m[1]),col=m[2]?Number(m[2]):1;
 if(!Number.isSafeInteger(line)||!Number.isSafeInteger(col)||line<1||col<1)return null;
 return {line,col,hasColumn:!!m[2]};
}
function readErrors(text){
 const errors=[];
 let pending=null,last=null,unit=null,compile=null,ignored=false;
 function push(raw,body,point,object,kind){
  const [prefix,num]=raw.toUpperCase().split('-'),code=prefix+'-'+num.padStart(5,'0');
  const error={code,role:errorRole(code),message:body.trim().slice(0,1000),...(point||{}),...(object?{object}:{}),...(kind?{kind}:{})};
  errors.push(error);last=error;
  return error;
 }
 for(const rawLine of text.split(/\r\n?|\n/)){
  if(errors.length>=100)break;
  const line=rawLine.trim();
  if(!line)continue;
  if(/^(?:Error\s*:\s*)?PL\/SQL:\s*(?:SQL )?Statement ignored\s*$/i.test(line)){last=null;pending=null;ignored=true;continue}
  const heading=line.match(/^Compilation errors for\s+(PACKAGE BODY|PACKAGE|PROCEDURE|FUNCTION|TRIGGER|TYPE BODY)\s+([A-Z][\w$#]*(?:\.[A-Z][\w$#]*)?)\s*$/i);
  if(heading){unit={object:heading[2].toUpperCase(),kind:heading[1].toUpperCase()};pending=null;last=null;compile=null;ignored=false;continue}
  // Only accept a code at the record start, or after a recognised position prefix.
  // Never interpret a code quoted inside an invalid value as a second error.
  const header=line.match(/^(?:Error\s*:\s*)?(?:PL\/SQL:\s*)?(?:(?:Error\s+at\s+)?(?:line\s+)?[\[(]?\d+\s*[,;:/]\s*(?:col(?:umn)?\.?\s*)?\d+[\])]?[\s:]+)?((?:ORA|PLS)-\d{3,5})\b\s*:?\s*(.*)$/i);
  if(!header){
   if(ignored)continue;
   const col=line.match(/^(?:column|col\.?|столбец|позиция)\s*[:=]?\s*(\d+)\s*$/i);
   if(col){
    const target=last?.line&&!last.hasColumn?last:pending;
    const value=Number(col[1]);
    if(target&&Number.isSafeInteger(value)&&value>0){target.col=value;target.hasColumn=true}
    continue;
   }
   if(/^(?:(?:Error\s+at\s+)?(?:line\s+)?[\[(]?\d+\s*[,;:/]|(?:line|строк[аеуи]?|стр\.)\s*[:=]?\s*\d+)/i.test(line)){
    const point=errorPoint(line);
    if(point){if(last&&!last.line)Object.assign(last,point);else pending=point}
   }
   continue;
  }
  ignored=false;
  const code=header[1].toUpperCase().replace(/^(ORA|PLS)-(\d+)$/,(_,p,n)=>p+'-'+n.padStart(5,'0'));
  const body=header[2],role=errorRole(code);
  const own=errorPoint(line.slice(0,line.indexOf(header[1])));
  let point=own||pending,object=unit?.object,kind=unit?.kind;
  pending=null;
  if(role==='frame'){
   point=errorPoint(body);object=null;kind=null;
   const name=body.match(/^\s*(?:at|в)\s+["']([^"']+)["']/i);
   if(name)object=name[1];
  }else if(role==='compile'||/^PLS-/.test(code)||(role==='cause'&&compile)){
   point=own||errorPoint(body)||point||(role==='cause'?compile?.point:null);
   if(compile&&role==='cause'&&!unit){object=compile.object;kind=compile.kind}
  }else{
   compile=null;
   // Some clients attach a position directly to the code, e.g. ORA-00904.
   if(!point&&/^(?:line|строк[аеуи]?|стр\.)\s*[:=]?\s*\d+/i.test(body))point=errorPoint(body);
   if(code==='ORA-04088'){
    const name=body.match(/["']([^"']+)["']/);
    if(name)object=name[1];
    point=null;kind='TRIGGER';
   }
  }
  const e=push(header[1],body,point,object,kind);
  if(role==='compile'){
   compile={point,object,kind};
   // Oracle can place the subordinate compiler code after the position on the same line.
   const inline=body.match(/^(?:line|строк[аеуи]?)\s*[:=]?\s*\d+\s*,\s*(?:column|col\.?|столбец)\s*[:=]?\s*\d+\s*:\s*((?:ORA|PLS)-\d{3,5})\b\s*:?\s*(.*)$/i);
   if(inline&&errors.length<100)push(inline[1],inline[2],point,object,kind);
  }else if(role==='cause'||role==='frame')compile=null;
 }
 return errors;
}
// Map only a qualified named frame to the same explicitly named source unit.
// Unnamed stack frames are intentionally not mapped to an arbitrary editor tab.
function errorLocation(error,source){
 if(!error.line||!source)return {reason:'missing'};
 if(error.role==='frame'&&!error.object)return {reason:'anonymous'};
 let base=0,limit=source.length;
 if(error.object){
  const header=source.match(/^\s*(?:CREATE\s+(?:OR\s+REPLACE\s+)?(?:(?:NON)?EDITIONABLE\s+)?)?(PACKAGE BODY|PACKAGE|PROCEDURE|FUNCTION|TRIGGER|TYPE BODY)\s+([A-Z][\w$#]*\.[A-Z][\w$#]*)(?=\s|\()/i);
  if(!header||header[2].toUpperCase()!==error.object||error.kind&&header[1].toUpperCase()!==error.kind||error.role==='frame'&&header[1].toUpperCase()==='PACKAGE')return {reason:'object'};
  const leading=header[0].search(/\S/),kindAt=header[0].toUpperCase().lastIndexOf(header[1].toUpperCase()+' ');
  // Reject multi-line CREATE prefixes: their compiled source offsets are uncertain.
  if(kindAt<0||/\n/.test(source.slice(leading,kindAt)))return {reason:'object'};
  const first=source.slice(0,leading);
  base=(first.match(/\n/g)||[]).length;
  const slash=source.match(/^\s*\/\s*$/m);
  if(slash)limit=slash.index;
 }
 const rows=source.split('\n'),line=base+error.line-1;
 if(line<0||line>=rows.length)return {reason:'outside'};
 const row=rows[line].replace(/\r$/,''),col=error.col||1;
 if(col>Array.from(row).length+1)return {reason:'outside'};
 const start=rows.slice(0,line).reduce((n,r)=>n+r.length+1,0),at=start+Array.from(row).slice(0,col-1).join('').length;
 if(at>=limit)return {reason:'outside'};
 return {line,at,end:Math.min(start+row.length,limit)};
}
function errorExtra(error){
 if(['ORA-01006','ORA-01008','ORA-01036'].includes(error.code))return ['Сопоставьте placeholders и USING в итоговом SQL. Повторы имён в обычном SQL считаются по позициям, а в анонимном PL/SQL-блоке и CALL — по уникальным именам.','Compare placeholders with USING in the final SQL. Repeated names use positional association in SQL, and unique names in anonymous PL/SQL blocks and CALL.'];
 if(/^ORA-20\d{3}$/.test(error.code))return ['Прикладная ошибка. Найдите RAISE_APPLICATION_ERROR с этим кодом и проверьте условия вызова.','Application-defined error. Find RAISE_APPLICATION_ERROR with this code and inspect its condition.'];
 if(error.code==='ORA-06502'){
  const m=error.message.toLowerCase();
  if(/buffer too small|слишком мал.*буфер/.test(m))return ['Проверьте длину локальной переменной и OUT-параметра, включая байты и символы.','Check local variable and OUT parameter lengths, including byte versus character semantics.'];
  if(/character to number|преобразован.*числ/.test(m))return ['Найдите присваивание числа из текста и проверьте входные параметры и NLS_NUMERIC_CHARACTERS.','Locate text-to-number assignment and verify input values and NLS_NUMERIC_CHARACTERS.'];
  if(/precision too large|numeric precision/.test(m))return ['Сопоставьте фактическую точность числа с NUMBER(p,s).','Compare actual numeric precision with NUMBER(p,s).'];
 }
 return null;
}
function errorReason(reason){
 return ({
  object:['Объект не подтверждён: откройте исходник с точным именем схемы и объекта.','Object not verified: open the source with the exact schema and object name.'],
  anonymous:['Кадр анонимного блока: соответствие текущему SQL не подтверждено.','Anonymous stack frame: current SQL has not been verified.'],
  outside:['Позиция вне текущего SQL.','Position outside current SQL.']
 })[reason]||null;
}
// Templates contain only bind placeholders, never values from the user's log.
function errorChecks(error){
 const queries=[];
 if(error.role==='frame'&&error.object)queries.push(
  "SELECT line, text FROM all_source WHERE owner = UPPER(:owner) AND name = UPPER(:object_name) AND type = UPPER(:object_type) AND line BETWEEN GREATEST(1, :error_line - 3) AND :error_line + 3 ORDER BY line"
 );
 if(['PLS-00306','PLS-00307'].includes(error.code))queries.push(
  "SELECT package_name, object_name, subprogram_id, overload, position, argument_name, data_type, in_out, defaulted FROM all_arguments WHERE owner = UPPER(:owner) AND object_name = UPPER(:routine_name) ORDER BY package_name, subprogram_id, sequence"
 );
 if(error.role==='compile'||error.code.startsWith('PLS-'))queries.push(
  "SELECT sequence, line, position, text FROM all_errors WHERE owner = UPPER(:owner) AND name = UPPER(:object_name) AND type = UPPER(:object_type) ORDER BY sequence"
 );
 if(error.code==='ORA-01722')queries.push(
  "SELECT parameter, value FROM nls_session_parameters WHERE parameter = 'NLS_NUMERIC_CHARACTERS'"
 );
 if(error.code.startsWith('ORA-018'))queries.push(
  "SELECT parameter, value FROM nls_session_parameters WHERE parameter IN ('NLS_DATE_FORMAT','NLS_DATE_LANGUAGE','NLS_TIMESTAMP_FORMAT','NLS_CALENDAR')"
 );
 if(['ORA-00904','ORA-00932','ORA-01722','ORA-06502','PLS-00382'].includes(error.code))queries.push(
  "SELECT column_name, data_type, data_length, data_precision, data_scale FROM all_tab_columns WHERE owner = UPPER(:owner) AND table_name = UPPER(:table_name) ORDER BY column_id"
 );
 return queries;
}
