import sys
from desktop import ROOT, review, serve

if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        import openpyxl
        assert (ROOT / 'desktop.html').is_file()
        demo = review(dict(action='inspect', sample=True))
        result = review(dict(sql=demo['example'], sample=True))
        assert [x['code'] for x in result['findings']] == ['OL002']
        assert {'OL002', 'OL020', 'OL021'} <= set(result['rules'])
        check = review(dict(sql="begin if v = null then null; end if; end;"))
        assert [x['code'] for x in check['findings']] == ['OL005']
        examples = review(dict(action='plans', sample=True))
        plans = review(dict(action='plans', **examples))
        assert plans['changes'] and plans['a']['rows'][1]['ratio'] == 20
        deps = review(dict(action='dependencies', sql=''))
        assert len(review(dict(action='dependencies', sql=deps['example']))['rows']) == 8
        assert len(result['rules']) == 35
        assert plans['comparison']['metrics']['elapsed']['percent'] == -50
        advice = review(dict(action='performance',
                             sql='select pkg.score(id) from books where pkg.score(id)>10;'))
        assert advice['rows'][0]['code'] == 'CALL'
        rename = review(dict(action='identifier', offset=8, replacement='v_new',
                             sql='declare x number; begin x:=1; end;'))
        assert rename['total'] == 2
        print('OraLens smoke test passed')
    else:
        serve(open_browser=sys.argv[1:] != ['--no-browser'])
