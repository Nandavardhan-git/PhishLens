import unittest
from fastapi.testclient import TestClient
from server import app
from rank_context import predict, frozen
from context_checks import check_destination
from page_analysis import inspect_page

class Screening(unittest.TestCase):
    def test_exact(self):
        for s in ('https://www.google.com/','amazon.com','amazon.in','www.flipkart.com'):
            r=predict(s)
            self.assertTrue(r['homepageContext'])
            self.assertEqual(r['probability'],frozen(s)['probability'])
            self.assertLess(r['screeningScore'],r['probability'])
            self.assertEqual(len(r['features']),55)
        self.assertEqual(predict('amazon.in')['level'],'Review')

    def test_no_inheritance(self):
        for s in ('http://google.com','docs.google.com','google.com/search','google.com?q=test',
                  'google.com#fragment','google.com.example.org','https://user@google.com',
                  'https://google.com:443','https://google.com./','amazon.com/path'):
            r=predict(s)
            self.assertFalse(r['homepageContext'],s)
            self.assertEqual(r['screeningScore'],r['probability'])

    def test_conflict(self):
        r=check_destination(predict('google.com'),'example.org')
        self.assertEqual(r['level'],'Review')
        a=inspect_page('https://www.google.com/', '<main>Directory of resources</main>')
        b=inspect_page('https://www.google.com/', '<form action="https://elsewhere.invalid/" method="post"><input type="password" disabled></form>')
        self.assertEqual(a['screeningScore'],b['screeningScore'])
        self.assertEqual(b['verdict'],'High risk')
        self.assertIn('preview',b['page'])

    def test_routes(self):
        with TestClient(app) as c:
            self.assertEqual(c.get('/api/health').json()['appRelease'],'2.2')
            study=c.get('/api/evaluation').json()['rankStudy']
            import rank_context
            self.assertEqual(study['offset'],rank_context.read_rank()[1])
            r=c.post('/api/scan',json={'urls':['google.com','bad','google.com']}).json()
            self.assertEqual(r[0],r[2])
            self.assertEqual(r[1]['level'],'Invalid')
            self.assertEqual(c.post('/api/page',json={'mode':'snapshot','url':'google.com','html':'<main>Directory</main>'}).json()['screeningScore'],r[0]['screeningScore'])
