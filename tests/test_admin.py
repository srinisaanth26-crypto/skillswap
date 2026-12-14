"""HTTP integration checks for the admin console, using a temporary database."""
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from test_app import Client, app

class AdminConsoleTests(unittest.TestCase):
    def test_admin_access_and_moderation(self):
        previous = app.DB
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {'SKILLSWAP_ADMIN_PASSWORD': 'temporary-test-admin-123'}):
            app.DB = Path(tmp)/'admin-test.db'
            server = None
            thread = None
            try:
                app.init_db()
                server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
                thread=threading.Thread(target=server.serve_forever,daemon=True)
                thread.start()
                base=f'http://127.0.0.1:{server.server_port}'
                a,b,admin = [Client(base) for _ in range(3)]
                self.assertEqual(admin.call('admin/dashboard')[0],401)
                with patch.dict(os.environ, {'SKILLSWAP_ADMIN_PASSWORD': ''}):
                    self.assertEqual(admin.call('admin/dashboard')[0],503)
                self.assertEqual(a.call('demo','POST',{})[0],200)
                self.assertEqual(a.call('admin/dashboard')[0],401)
                bid=b.call('login','POST',{'email':'ananya@skillswap.local','password':'DemoSwap2026!'})[1]['me']['id']
                self.assertEqual(admin.call('admin/login','POST',{'password':'wrong'})[0],401)
                self.assertEqual(admin.call('admin/login','POST',{'password':'temporary-test-admin-123'},guard=False)[0],403)
                self.assertEqual(admin.call('admin/login','POST',{'password':'temporary-test-admin-123'})[0],200)
                status,data=admin.call('admin/dashboard')
                self.assertEqual(status,200)
                self.assertGreaterEqual(data['counts']['users'],2)
                self.assertNotIn('password',data['users'][0])
                self.assertEqual(admin.call('admin/moderate','POST',{'action':'suspend','id':bid})[0],200)
                self.assertEqual(b.call('me')[0],401)
                self.assertEqual(b.call('login','POST',{'email':'ananya@skillswap.local','password':'DemoSwap2026!'})[0],403)
                self.assertNotIn(bid,[p['id'] for p in a.call('discover')[1]['people']])
                self.assertEqual(a.call('swaps','POST',{'receiver':bid,'offer':'Python','want':'Figma','note':''})[0],403)
                self.assertEqual(admin.call('admin/moderate','POST',{'action':'restore','id':bid})[0],200)
                self.assertEqual(b.call('login','POST',{'email':'ananya@skillswap.local','password':'DemoSwap2026!'})[0],200)
                status,data=a.call('swaps','POST',{'receiver':bid,'offer':'Python','want':'Figma','note':''})
                self.assertEqual(status,200)
                self.assertEqual(admin.call('admin/moderate','POST',{'action':'cancel_swap','id':data['id']})[0],200)
                self.assertEqual(a.call('swaps')[1]['swaps'][0]['status'],'cancelled')
                self.assertEqual(len(admin.call('admin/dashboard')[1]['audit']),3)
                self.assertEqual(admin.call('admin/logout','POST',{})[0],200)
                self.assertEqual(admin.call('admin/dashboard')[0],401)
            finally:
                if server and thread:
                    server.shutdown()
                    server.server_close()
                    thread.join()
                app.DB=previous
