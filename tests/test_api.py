import json, os, subprocess, sys, tempfile, time, unittest, socket
from pathlib import Path
from urllib.request import build_opener, HTTPCookieProcessor, Request
from urllib.error import HTTPError
from http.cookiejar import CookieJar

ROOT=Path(__file__).resolve().parents[1]
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            cls.port=str(sock.getsockname()[1])
        cls.base='http://127.0.0.1:'+cls.port
        cls.proc=subprocess.Popen([sys.executable,'app.py'],cwd=ROOT,env={**os.environ,'DODO_PORT':cls.port,'DODO_DB':str(Path(cls.tmp.name)/'test.db'),'DODO_NO_BROWSER':'1'},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if build_opener().open(cls.base+'/api/products',timeout=1).status==200: break
            except OSError: time.sleep(.1)
        else:
            cls.proc.terminate()
            cls.proc.wait(timeout=3)
            raise RuntimeError('Сервер не запустился')
    @classmethod
    def tearDownClass(cls): cls.proc.terminate();cls.proc.wait();cls.tmp.cleanup()
    def request(self,client,path,method='GET',data=None):
        r=Request(self.base+'/api/'+path,data=json.dumps(data).encode() if data is not None else None,method=method,headers={'Content-Type':'application/json'} if data is not None else {})
        try: res=client.open(r,timeout=5)
        except HTTPError as e: res=e
        with res: return res.status,json.load(res)
    def test_integration(self):
        c=build_opener(HTTPCookieProcessor(CookieJar())); a=build_opener(HTTPCookieProcessor(CookieJar())); other=build_opener(HTTPCookieProcessor(CookieJar()))
        def req(path,method='GET',data=None): return self.request(c,path,method,data)
        s,products=req('products');self.assertEqual((s,len(products)),(200,9))
        for p in products: self.assertTrue((ROOT/'site'/p['image']).is_file())
        order={'name':'Иван','phone':'+79000000000','address':'Тестовая улица, 1','items':{'1':1,'2':1},'method':'demo','total':1}
        self.assertEqual(req('orders','POST',order)[0],401)
        self.assertEqual(req('register','POST',{'name':'Иван','login':'ivan','password':'TestPass123'})[0],201)
        self.assertEqual(req('me')[1]['role'],'customer')
        self.assertEqual(req('admin/orders')[0],403)
        self.assertEqual(req('orders','POST',{**order,'phone':'bad'})[0],400)
        self.assertEqual(req('orders','POST',{**order,'items':{'1':0}})[0],400)
        self.assertEqual(req('orders','POST',{**order,'items':{'999':1}})[0],400)
        s,o=req('orders','POST',order);self.assertEqual((s,o['total'],o['payment']),(201,1148,'demo_paid'));oid=o['id']
        self.assertEqual(req('orders')[1][0]['items'][0]['quantity'],1)
        self.assertEqual(self.request(other,'register','POST',{'name':'Анна','login':'anna','password':'TestPass123'})[0],201)
        self.assertEqual(self.request(other,'orders')[1],[])
        self.assertEqual(self.request(a,'login','POST',{'login':'admin','password':'wrong'})[0],401)
        self.assertEqual(self.request(a,'login','POST',{'login':'admin','password':os.environ.get('DODO_ADMIN_PASSWORD','DemoAdmin123!')})[1]['role'],'admin')
        self.assertEqual(self.request(a,'admin/orders')[1][0]['id'],oid)
        self.assertEqual(req(f'admin/orders/{oid}','PATCH',{'status':'preparing'})[0],403)
        self.assertEqual(self.request(a,f'admin/orders/{oid}','PATCH',{'status':'preparing'})[0],200)
        self.assertEqual(req('orders')[1][0]['status'],'preparing')
        self.assertEqual(req('logout','POST',{})[0],200);self.assertIsNone(req('me')[1])
        self.assertEqual(req('login','POST',{'login':'ivan','password':'TestPass123'})[0],200)
        self.assertEqual(req('orders')[1][0]['id'],oid)
        s,cash=req('orders','POST',{**order,'method':'cash'}); self.assertEqual((s,cash['payment']),(201,'pending'))
        print('OK: каталог, локальные фото, регистрация, вход/выход, валидация, серверный расчёт, запись заказа/оплаты, история, роли, статус, второй способ оплаты.')
if __name__=='__main__': unittest.main(verbosity=2)
