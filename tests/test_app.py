"""Integration tests for the actual HTTP API, using a disposable SQLite database."""
import http.cookiejar
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app

class Client:
    def __init__(self, base):
        self.base = base
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def call(self, path, method='GET', data=None, guard=True):
        headers = {'X-SkillSwap':'1'} if guard else {}
        if data is not None:
            headers['Content-Type']='application/json'
        req = urllib.request.Request(self.base+'/api/'+path, data=json.dumps(data).encode() if data is not None else None, method=method,headers=headers)
        try:
            response = self.opener.open(req,timeout=5)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            return response.status,json.load(response)

class SkillSwapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        app.DB=Path(cls.temp.name)/'test.db'
        app.init_db()
        cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join();cls.temp.cleanup()
    def setUp(self):
        self.a,self.b,self.c=[Client(self.base) for _ in range(3)]
    def test_01_auth_and_validation(self):
        self.assertEqual(self.a.call('health')[0],200)
        self.assertEqual(self.a.call('me')[0],401)
        self.assertEqual(self.a.call('demo','POST',{},guard=False)[0],403)
        self.assertEqual(self.a.call('login','POST',{'email':'demo@skillswap.local','password':'wrongpassword'})[0],401)
        status,data=self.a.call('register','POST',{'name':'Test Student','email':'test@example.org','password':'testpass123','course':'B.Sc. IT'})
        self.assertEqual(status,200);self.assertEqual(data['me']['name'],'Test Student')
        self.assertEqual(self.a.call('register','POST',{'name':'Test','email':'test@example.org','password':'testpass123','course':'IT'})[0],409)
        self.assertEqual(self.a.call('logout','POST',{})[0],200);self.assertEqual(self.a.call('me')[0],401)
    def test_02_profile_skills_and_match(self):
        self.a.call('demo','POST',{})
        self.assertEqual(self.a.call('profile','POST',{'name':'Alex Morgan','course':'B.Sc. AI & ML','bio':'Test biography'})[0],200)
        people=self.a.call('discover')[1]['people'];self.assertEqual(people[0]['match'],100)
        self.assertEqual(self.a.call('skills','POST',{'kind':'teach','title':'Python','category':'Technology'})[0],409)
        status,data=self.a.call('skills','POST',{'kind':'learn','title':'Chess','category':'Other'});self.assertEqual(status,200)
        sid=next(s['id'] for s in data['me']['skills'] if s['title']=='Chess')
        self.b.call('login','POST',{'email':'ananya@skillswap.local','password':'DemoSwap2026!'})
        self.assertEqual(self.b.call(f'skills/{sid}','DELETE')[0],404)
        self.assertEqual(self.a.call(f'skills/{sid}','DELETE')[0],200)
    def test_03_full_exchange_and_permissions(self):
        self.a.call('demo','POST',{})
        self.b.call('login','POST',{'email':'ananya@skillswap.local','password':'DemoSwap2026!'})
        self.c.call('login','POST',{'email':'test@example.org','password':'testpass123'})
        bid=self.b.call('me')[1]['me']['id']
        payload={'receiver':bid,'offer':'Python','want':'UI/UX Design','note':'Let us learn together.'}
        self.assertEqual(self.a.call('swaps','POST',{**payload,'offer':'Not my skill'})[0],400)
        status,data=self.a.call('swaps','POST',payload);self.assertEqual(status,200);sid=data['id'];route=f'swaps/{sid}'
        self.assertEqual(self.a.call('swaps','POST',payload)[0],409)
        self.assertEqual(self.a.call(route+'/action','POST',{'action':'accept'})[0],409)
        self.assertEqual(self.c.call(route+'/messages')[0],404)
        self.assertEqual(self.a.call(route+'/messages','POST',{'body':'Hi'})[0],409)
        self.assertEqual(self.b.call(route+'/action','POST',{'action':'accept'})[0],200)
        self.assertEqual(self.a.call(route+'/messages','POST',{'body':'Saturday at 10?'})[0],200)
        self.assertEqual(self.b.call(route+'/messages')[1]['messages'][0]['body'],'Saturday at 10?')
        self.assertEqual(self.a.call(route+'/action','POST',{'action':'complete'})[0],200)
        self.assertEqual(self.a.call('swaps')[1]['swaps'][0]['status'],'accepted')
        self.assertEqual(self.b.call(route+'/action','POST',{'action':'complete'})[0],200)
        self.assertEqual(self.a.call('swaps')[1]['swaps'][0]['status'],'completed')
        self.assertEqual(self.a.call('me')[1]['me']['completed'],1)
        self.assertEqual(self.a.call(route+'/messages','POST',{'body':'Closed'})[0],409)
    def test_04_cancel_and_decline(self):
        self.a.call('demo','POST',{})
        bid=self.b.call('login','POST',{'email':'ananya@skillswap.local','password':'DemoSwap2026!'})[1]['me']['id']
        payload={'receiver':bid,'offer':'Python','want':'Figma','note':''}
        sid=self.a.call('swaps','POST',payload)[1]['id']
        self.assertEqual(self.a.call(f'swaps/{sid}/action','POST',{'action':'cancel'})[0],200)
        sid=self.a.call('swaps','POST',payload)[1]['id']
        self.assertEqual(self.b.call(f'swaps/{sid}/action','POST',{'action':'decline'})[0],200)
        self.assertEqual(self.b.call('swaps')[1]['swaps'][0]['status'],'declined')

if __name__=='__main__':
    unittest.main()
