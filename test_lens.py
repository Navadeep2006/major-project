import json, threading, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from app import App
from engine import analyze, verify, audit
from glossary import build
from rank import dataset, split, rouge

class LensTests(unittest.TestCase):
    def test_draft(self):
        a,b,c=audit('Risk may not rise after 5 mg. Results were mixed.',
            'Results were mixed. Risk rose after 6 g. Unrelated content.')['results']
        self.assertTrue(a['exact'])
        self.assertEqual(a['index'],1)
        self.assertEqual(len(b['changes']),4)
        self.assertIsNone(c['index'])
        with self.assertRaises(ValueError):audit('Text',' ')

    def test_split(self):
        self.assertEqual(split('Dr. Lee reported 0.5 mg. No change.'),['Dr. Lee reported 0.5 mg.','No change.'])
        self.assertEqual(split('Group A. Next sentence.'),['Group A.','Next sentence.'])
        self.assertEqual(split('J. Smith reported 5 mg. Next.'),['J. Smith reported 5 mg.','Next.'])

    def test_markers(self):
        v=verify('Risk rose after 6 g.', 'Risk may not rise after 5 mg.')
        self.assertFalse(v['exact'])
        self.assertEqual(set(v['changes']),{'Negation','Units','Numbers','Uncertainty'})
        self.assertFalse(verify('Risk fell.', 'Risk rose.')['exact'])

    def test_rouge(self):
        self.assertEqual(rouge('A B','B A'),[1,.5])
        self.assertEqual(rouge('a a','a'),[2/3,2/3])

    def test_extraction(self):
        text,ref=dataset('test')[0]
        r=analyze(text,40,ref)
        self.assertTrue(0<r['counts'][1]<r['counts'][0])
        self.assertTrue(all(c['exact'] for c in r['checks']))
        self.assertTrue(all(r['source'][i] in text for i in r['ids']))
        self.assertTrue(all(0<=v<=1 for v in r['rouge']))
        self.assertEqual(r['ids'],sorted(set(r['ids'])))

    def test_terms(self):
        r=analyze('Hypertension and breast cancer were recorded.')
        self.assertTrue(any(t['title']=='High Blood Pressure' and t['url'] and t['support'] is None for t in r['terms']))
        self.assertTrue(any(t['term']=='breast cancer' for t in r['terms']))

    def test_utf16_spans(self):
        r=analyze('🔬 Hypertension was recorded.')
        a,b,_=r['spans'][0][0]
        self.assertEqual(a,3)
        self.assertEqual(b,15)

    def test_glossary_build(self):
        xml=b'<health-topics><health-topic language="English" title="Asthma" url="https://example.org"><full-summary>&lt;p&gt;Asthma is a &lt;b&gt;lung&lt;/b&gt; condition.&lt;/p&gt;</full-summary><also-called>Bronchial asthma</also-called></health-topic></health-topics>'
        idx=build(xml)
        self.assertIn('asthma',idx)
        self.assertIn('bronchial asthma',idx)
        self.assertEqual(idx['asthma'][1],'Asthma is a lung condition.')

    def test_invalid(self):
        for s in ('','  ','1'*30001,'One. '*301):
            with self.assertRaises(ValueError):analyze(s)

    def test_http_endpoints(self):
        srv=ThreadingHTTPServer(('127.0.0.1',0),App)
        t=threading.Thread(target=srv.serve_forever,daemon=True)
        t.start()
        base=f'http://127.0.0.1:{srv.server_address[1]}'
        try:
            with urllib.request.urlopen(base+'/') as r:
                self.assertEqual(r.status,200)
                self.assertIn(b'Lens',r.read())
            with urllib.request.urlopen(base+'/favicon.ico') as r:
                self.assertEqual(r.status,200)
                self.assertIn('image/svg+xml',r.headers['Content-Type'])
            with urllib.request.urlopen(base+'/example') as r:
                self.assertIn('text',json.loads(r.read()))
            req=urllib.request.Request(base+'/check',data=json.dumps({'claim':'Risk rose.','source':'Risk rose.'}).encode(),headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req) as r:
                self.assertTrue(json.loads(r.read())['exact'])
            for path,body,ctype,code in [
                ('/missing',None,None,404),
                ('/check',b'{}','text/plain',415),
                ('/check',b'{'+b' '*450001, 'application/json',413),
                ('/analyze',b'{"text":""}','application/json',400),
            ]:
                req=urllib.request.Request(base+path,data=body,headers={'Content-Type':ctype} if ctype else {})
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx.exception.code,code)
        finally:
            srv.shutdown()
            srv.server_close()
