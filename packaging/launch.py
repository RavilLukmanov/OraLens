import sys
from desktop import ROOT, review, serve

if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        import openpyxl
        assert (ROOT / 'desktop.html').is_file()
        demo = review(dict(action='inspect', sample=True))
        result = review(dict(sql=demo['example'], sample=True))
        assert [x['code'] for x in result['findings']] == ['OL002']
        assert len(result['rules']) == 19
        examples = review(dict(action='plans', sample=True))
        assert review(dict(action='plans', **examples))['changes']
        print('OraLens smoke test passed')
    else:
        serve()
