"""Synthetic counterexamples. Each pair changes a review-relevant property."""


def joins():
    for clause in ('b.book_id > 0', 'b.title like :prefix', 'b.author_id is not null',
                   'b.book_id between 1 and 9', 'b.title <> :name'):
        for join in ('left join', 'left outer join'):
            base = f'select a.name from authors a {join} books b on b.author_id=a.author_id'
            yield 4, base + ' where ' + clause, base + ' and ' + clause
        base = 'select a.name from authors a, books b where '
        yield 4, base + 'a.author_id=b.author_id(+) and ' + clause, base + 'a.author_id=b.author_id and ' + clause
        yield 4, base + clause + ' and b.author_id(+)=a.author_id', base + clause + ' and b.author_id=a.author_id'
        base = 'select a.name from authors a left join books b on a.author_id=b.author_id where '
        yield 4, base + 'a.author_id>0 and ' + clause, base + clause + ' or b.book_id is null'


def grouped_joins():
    base = 'select a.name from authors a left join books b on b.author_id=a.author_id where '
    for pred in ('b.book_id=2', 'b.title like :prefix', 'b.author_id is not null',
                 'b.book_id in (1,2)', 'b.book_id between 1 and 5'):
        yield 4, base + f'({pred})', base + '(b.book_id is null) and (' + pred + ' or a.name is null)'
        yield 4, base + f'{pred} and (a.name is null or a.author_id=4)', base + f'{pred} or a.name is null'
        yield 4, base + f'({pred} or b.title is not null)', base + f'({pred} or b.title is null)'
        legacy = 'select a.name from authors a, books b where a.author_id=b.author_id(+) and '
        yield 4, legacy + f'(({pred}))', base + f'((a.author_id=4 or {pred}))'


def nulls():
    for value in ('x', 't.y', 'coalesce(x,y)', 'x+1', 'length(title)'):
        base = 'select 1 from t where '
        for op in ('=', '<>', '!='):
            yield 5, base + value + op + 'null', base + value + op + ':null'
        yield 5, base + 'null = ' + value, base + value + ' is null'
        yield 5, base + value + ' = /* missing */ (null)', base + value + " = q'[null]'"


def dates():
    for end in ("date '2024-02-29'", "to_date('01.01.2025','DD.MM.RRRR')",
                "to_date('2024-12-31','YYYY-MM-DD')", "to_date('30/04/2025','dd/mm/yyyy')",
                "to_date('31-03-2025','dd-mm-yyyy')"):
        base = 'select id from events e where '
        for field in ('d', 'e.created_at', 'e . posted_at'):
            yield 3, base + field + '<=' + end, base + field + '<' + end
        for start in ("date '2024-01-01'", "to_date('01.02.2024','dd.mm.yyyy')"):
            sql = base + f'e.d between {start} and {end}'
            yield 3, sql, sql + ' + 1'


def logic():
    for expr in ('x=1', 'a between 2 and 4', 'b is null', 'exists (select 1 from u)',
                 "note=q'[or and]'"):
        for context in ('select x from t where {}',
                        'select case when {} then 1 else 0 end from t',
                        'select x from t where case when {} then 1 end=1',
                        'select case when ok=1 then 1 when {} then 2 end from t',
                        'select case when ok=1 then case when {} then 1 end end from t'):
            yield 1, context.format(expr + ' or y=2 and z=3'), context.format('(' + expr + ' or y=2) and z=3')


def subqueries():
    for tail in ('', ' where b.book_id>0', ' where b.title is not null',
                 ' where b.author_id=:id', ' where b.book_id in (select book_id from books)'):
        body = 'select b.book_id, b.title from books b' + tail
        for context in ('with q as (' + body + ') select q.{} from q',
                        'select q.{} from (' + body + ') q'):
            yield 6, context.format('typo'), context.format('title')
        base = 'with q as (' + body + ') select '
        join = ' from q join books b on q.book_id=b.book_id'
        yield 7, base + 'book_id' + join, base + 'q.book_id' + join
        yield 8, base + 'z.book_id from q', base + 'q.book_id from q'
        base += 'q.book_id from q where q.book_id not in (select {} from demo.books)'
        yield 2, base.format('author_id'), base.format('book_id')


def analytics():
    # Check interactions with surrounding predicates, not window semantics.
    for agg, window in zip(('count', 'max', 'min', 'avg', 'sum'), (
                   'row_number() over(order by book_id)',
                   'rank() over(partition by author_id order by book_id)',
                   'lag(book_id) over(order by book_id)',
                   'sum(book_id) over(order by book_id rows unbounded preceding)',
                   'max(book_id) over(partition by author_id)')):
        base = f'select {window} as metric from t where '
        for rule, hit, clean in (
                (9, 'upper(name)=:n', 'name=:n'),
                (11, "name like '%abc'", "name like 'abc%'"),
                ):
            yield rule, base + hit, base + clean
        scalar = f'select distinct {agg}(book_id)'
        yield 13, scalar + ' from books', scalar + ' over(partition by author_id) from books'
        join = f'select {window} from t '
        yield 12, join + 'cross join u', join + 'join u on u.key_id=t.book_id'
        title = f'select {window} from books where title='
        yield 10, title + '42', title + "'42'"


def procedural():
    for wrap in ('begin {} end;', 'begin begin {} end; end;',
                 'create or replace procedure p is begin {} end p;',
                 'create or replace package body pkg is procedure p is begin {} end p; end pkg;',
                 'declare procedure p is begin {} end; begin p; end;'):
        for rule, hit, clean in (
                (14, 'declare n number; begin null; end;', 'declare n number; begin n:=1; end;'),
                (15, 'null; exception when others then null;', 'null; exception when others then raise;'),
                (16, 'loop commit; exit; end loop;', 'loop exit; end loop; commit;'),
                (17, 'for i in 1..5 loop delete from t where id=:id; end loop;', 'delete from t where id=:id;'),
                (18, 'dbms_output.put_line(1 / (0));', 'dbms_output.put_line(1 / 10);'),
                (19, 'declare procedure f(x number) is begin null; end; begin f(1); end;',
                 'declare procedure f(x number) is begin dbms_output.put_line(x); end; begin f(1); end;'),
                (20, 'declare n number; begin select count(*) into n from t group by k; end;',
                 'declare n number; begin select count(*) into n from t; end;'),
                (21, "execute immediate 'delete from t where id=' || 1;",
                 "execute immediate 'delete from t where id=:1' using 1;"),
                (5, 'if 1=null then null; end if;', 'if 1 is null then null; end if;'),
                (16, 'while true loop begin commit work; end; exit; end loop;',
                 'while true loop begin null; end; exit; end loop;')):
            yield rule, wrap.format(hit), wrap.format(clean)


def constraints():
    pairs = (
        (22, 'x=1 and x=2', 'x=1 or x=2'),
        (22, 'x=1 and x<>1', 'x=1 and x<>2'),
        (22, 'x>5 and x<=5', 'x>=5 and x<=5'),
        (22, 'x<0 and 0<=x', 'x<0 and -1<=x'),
        (22, 'x is null and x=0', 'x is null or x=0'),
        (22, 'x is not null and x is null', 'x is not null or x is null'),
        (22, 'x between 8 and 2', 'x between 2 and 8'),
        (22, 'x between 1 and 5 and x>6', 'x between 1 and 5 and y>6'),
        (22, 'x>=3 and x<=3 and x!=3', 'x>=3 and x<=4 and x!=3'),
        (23, 'x=1 and x=1', 'x=1 and y=1'),
        (23, 'x>10 and x>=5', 'x>10 and x<=20'),
        (23, 'x<1 and x<=2', 'x<1 and y<=2'),
        (23, 'x is null and x is null', 'x is null and y is null'),
        (24, 'x not in (1,null,3)', 'x not in (1,2,3)'),
        (24, 'x not in (null)', 'x in (null)'),
    )
    for base in ('select 1 from t where {}', 'select case when {} then 1 end from t'):
        for code, hit, clean in pairs:
            yield code, base.format(hit), base.format(clean)


def disconnected():
    for clause in ('b.book_id=2', 'a.author_id>0', 'b.title is null',
                   'b.book_id=:id', "a.name='Demo'"):
        base = 'select b.title from demo.books b, demo.authors a where ' + clause
        yield 25, base, base + ' and b.author_id=a.author_id'
        base = ('select b.title from demo.books b, demo.authors a, demo.books c '
                'where b.author_id=a.author_id and ' + clause)
        yield 25, base, base + ' and c.author_id=a.author_id'


def dml_scope():
    for table in ('books', 'demo.books b', 'authors', 'demo.authors a', 'items'):
        for stmt in (f'delete from {table}', f'update {table} set flag=1'):
            yield 26, stmt, stmt + ' where id=:id'


def dml_constants():
    for clause in ('1=1', '3>2', '1<>0', 'id=:id or 2>=1', '(-1)<0 and 4<=5'):
        for stmt in ('delete from books', 'update books set title=:title'):
            hit = stmt + ' where ' + clause
            yield 26, hit, stmt + ' where (' + clause + ') and book_id=:key'


def division():
    for expr in ('sum(price)', 'avg(price)', 'count(*)', 'count(b.id)', 'sum(b.qty)'):
        for numerator in ('1', '100'):
            base = f'select {numerator} / {{}} from items b'
            yield 27, base.format(expr), base.format(f'nullif({expr},0)')


def aggregate_nulls():
    for expr in ('max(b.id)', 'min(b.id)', 'sum(b.id)', 'avg(b.id)', 'max(distinct b.id)'):
        for extra in ('', ' where b.id>:cutoff'):
            base = f'select id from items where id not in (select {expr} from items b{extra}'
            yield 28, base + ')', base + ' having count(b.id)>0)'


def tagged_union():
    for tag in range(1, 11):
        first = f'select distinct {tag} as src, item_id from items'
        second = f'select distinct {tag+1} as src, item_id from archive'
        yield 29, first + ' union ' + second, first + ' union all ' + second


def scalar_review():
    for agg in ('count(*)', 'max(b.qty)', 'min(b.qty)', 'avg(b.qty)', 'sum(b.qty)'):
        for link in ('a.id=b.id', 'b.id=a.id'):
            sql = f'select (select {agg} from items b where {{}}) from inventory a'
            yield 30, sql.format(link), sql.format(link.replace('a.id', ':id'))


def grouped_distinct():
    for agg in ('count(*)', 'max(qty)', 'min(qty)', 'avg(qty)', 'sum(qty)'):
        for keys in ('id', 'id, category'):
            sql = f'select distinct {{}}{agg} from items group by {keys}'
            yield 31, sql.format(keys + ', '), sql.format('')


def handler_status():
    for value in ('0', '1', '-1', '99', 'NULL'):
        for stmt in ('return ', 'rc := '):
            base = 'function f return number is rc number; begin rc:=1; return rc; exception when others then '
            yield 32, base + stmt + value + '; end;', base + 'log_error(sqlcode); ' + stmt + value + '; end;'


def cursor_scope():
    for i in range(10):
        name = f'cur_{i}'
        base = f'declare cursor {name} is select id from items where qty>{i}; begin open {name};'
        yield 33, base + ' end;', base + f' close {name}; end;'


def select_scope():
    for i in range(10):
        base = f'declare v number; begin select id into v from items where qty={i}; '
        yield 34, base + 'end;', base + 'exception when no_data_found or too_many_rows then raise; end;'


def repeated_outputs():
    for fn in ('upper', 'lower', 'trim', 'round', 'abs'):
        for prefix in ('', 't.'):
            base = f'select {fn}({prefix}x) a, {fn}({prefix}'
            yield 35, base + 'x) b from items t', base + 'y) b from items t'


def nested_queries():
    for depth in range(1, 6):
        def wrap(query):
            for i in range(depth):
                query = f'select q{i}.title from ({query}) q{i}'
            return query
        yield 6, wrap('select b.missing as title from books b'), wrap('select b.title from books b')
        yield 8, wrap('select z.title from books b'), wrap('select b.title from books b where b.book_id>0')
        yield 5, wrap('select b.title from books b where b.author_id=null'), wrap('select b.title from books b where b.author_id is null')
        yield 24, wrap('select b.title from books b where b.book_id not in (1,null,3)'), wrap('select b.title from books b where b.book_id not in (1,2,3)')


def cte_chains():
    for depth in range(2, 7):
        chain = 'with q0 as (select book_id,title from books)'
        for i in range(1, depth):
            chain += f', q{i} as (select book_id,title from q{i-1})'
        last = f'q{depth-1}'
        base = chain + f' select {{}} from {last} q'
        yield 6, base.format('q.missing'), base.format('q.title')
        yield 8, base.format('z.title'), base.format('q.book_id')
        yield 7, base.format('book_id') + ' join books b on b.book_id=q.book_id', base.format('q.book_id') + ' join books b on b.book_id=q.book_id'
        yield 5, base.format('q.title') + ' where q.book_id=null', base.format('q.title') + ' where q.book_id is null'


def alias_scopes():
    for a in ('a0', 'b0', 'inner_alias', 'scope_x', 'scope_y'):
        first = f'select (select {{}} from authors {a}) from books b'
        yield 6, first.format(a + '.title'), first.format(a + '.name')
        yield 8, first.format(a + '_missing.name'), first.format('b.title')
        base = f'select {{}} from books {a} join authors b on b.author_id={a}.author_id'
        yield 7, base.format('author_id'), base.format(a + '.author_id')
        nested = f'select x.title from (select {{}} from books {a}) x'
        yield 8, nested.format('b.title'), nested.format(a + '.title')


def correlated_queries():
    for i, agg in enumerate(('count(*)', 'max(i.book_id)', 'min(i.book_id)', 'avg(i.book_id)', 'sum(i.book_id)'), 1):
        base = f'select (select {agg} from books i where {{}}) from authors a'
        yield 30, base.format('i.author_id=a.author_id'), base.format('i.author_id=:id')
        base = f'select a.name from authors a where exists (select 1 from books i where i.author_id=a.author_id and i.book_id>{i} and {{}})'
        yield 5, base.format('i.title=null'), base.format('i.title is null')
        projection = f'select (select {{}} from books i where i.author_id=a.author_id and i.book_id={i}) from authors a'
        yield 6, projection.format('a.title'), projection.format('a.name')
        yield 24, base.format('i.book_id not in (1,null)'), base.format('i.book_id not in (1,2)')


def analytic_windows():
    for fn in ('row_number()', 'rank()', 'dense_rank()', 'lag(b.book_id)', 'sum(b.book_id)'):
        window = f'{fn} over(partition by b.author_id order by b.book_id)'
        base = f'select {window} metric from books b where '
        yield 5, base+'b.title=null', base+'b.title is null'
        yield 24, base+'b.book_id not in (1,null)', base+'b.book_id not in (1,2)'
        yield 11, base+"b.title like '%demo'", base+"b.title like 'demo%'"
        yield 18, f'select {window}/0 from books b', f'select {window}/2 from books b'


def merge_statements():
    for i in range(1, 6):
        base = f'merge into items t using (select id, qty from inventory where batch_id={i}) s on ({{}}) when matched then update set t.qty=s.qty'
        yield 5, base.format('t.id=s.id and s.qty=null'), base.format('t.id=s.id and s.qty is null')
        yield 1, base.format('t.id=s.id or t.qty=2 and s.qty=3'), base.format('(t.id=s.id or t.qty=2) and s.qty=3')
        yield 24, base.format('t.id=s.id and s.qty not in (1,null)'), base.format('t.id=s.id and s.qty not in (1,2)')
        plain = base.format('t.id=s.id')
        yield 18, plain+'/0', plain+'/2'


def procedural_dml():
    for wrap in ('begin {} end;', 'begin null; {} end;',
                 'begin if ready then {} end if; end;',
                 'begin if ready then null; else {} end if; end;',
                 'create or replace procedure purge_demo is begin {} end;'):
        for stmt in ('delete from items', 'update items set qty=0'):
            yield 26, wrap.format(stmt+';'), wrap.format(stmt+' where id=:key;')


def cases():
    for group in (joins, nulls, dates, logic, subqueries, analytics, procedural, constraints, grouped_joins, disconnected, dml_scope, division, aggregate_nulls, tagged_union, scalar_review, grouped_distinct, handler_status, cursor_scope, select_scope, dml_constants, repeated_outputs, nested_queries, cte_chains, alias_scopes, correlated_queries, analytic_windows, merge_statements, procedural_dml):
        for i, (rule, hit, clean) in enumerate(group(), 1):
            key = f'{group.__name__}-{i:02}'
            yield key + '-hit', hit, [f'OL{rule:03}']
            yield key + '-clean', clean, []
