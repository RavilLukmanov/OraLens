import base64
import http.client
import json
import re
import threading
import unittest

from desktop import Handler, HTTPServer, ROOT, TOKEN


class DesktopTests(unittest.TestCase):
    def setUp(self):
        server = HTTPServer(('127.0.0.1', 0), Handler)
        server.address = '127.0.0.1:' + str(server.server_port)
        self.origin = 'http://' + server.address
        self.client = http.client.HTTPConnection(server.address, timeout=5)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(self.client.close)

    def test_examples(self):
        self.client.request('GET', '/' + TOKEN)
        page = self.client.getresponse().read().decode()
        sql = re.search('<textarea[^>]*>(.*?)</textarea>', page, re.S)[1]
        headers = {'Origin': self.origin}
        self.client.request('POST', '/' + TOKEN, json.dumps(dict(sql=sql)), headers)
        result = json.load(self.client.getresponse())
        self.assertEqual([x['code'] for x in result['findings']], ['OL004', 'OL005'])
        core = ROOT / 'core'
        body = base64.b64encode((core / 'columns.csv').read_bytes()).decode()
        payload = dict(sql=(core / 'not_in.sql').read_text(), file='columns.csv', body=body)
        self.client.request('POST', '/' + TOKEN, json.dumps(payload), headers)
        result = json.load(self.client.getresponse())
        self.assertEqual(result['columns'], 5)
        self.assertEqual(result['findings'][0]['code'], 'OL002')

    def test_foreign_origin(self):
        self.client.request('POST', '/' + TOKEN, '{}', {'Origin': 'https://example.org'})
        self.assertEqual(self.client.getresponse().status, 403)
