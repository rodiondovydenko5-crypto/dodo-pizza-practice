"""Локальный учебный сервер. Запуск: python app.py"""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlsplit
import json, os, re, webbrowser, threading, sqlite3
from server import db, auth, orders

SITE=Path(__file__).resolve().parent/'site'
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kw): super().__init__(*args,directory=str(SITE),**kw)
    def token(self):
        c=SimpleCookie(); c.load(self.headers.get('Cookie','')); return c['dodo_session'].value if 'dodo_session' in c else ''
    def reply(self,status,data,cookie=None):
        b=json.dumps(data,ensure_ascii=False).encode('utf-8'); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Length',str(len(b)))
        if cookie is not None: self.send_header('Set-Cookie',cookie)
        self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if urlsplit(self.path).path.startswith('/api/'): self.api('GET')
        else: super().do_GET()
    def do_POST(self): self.api('POST')
    def do_PATCH(self): self.api('PATCH')
    def api(self,method):
        path=urlsplit(self.path).path; cookie=None
        try:
            host=self.headers.get('Host','').split(':')[0]
            if host not in ('127.0.0.1','localhost'): raise auth.ApiError(403,'Только локальный доступ.')
            data={}
            if method!='GET':
                if self.headers.get('Content-Type','').split(';')[0]!='application/json': raise auth.ApiError(415,'Требуется JSON.')
                origin=self.headers.get('Origin')
                if origin and origin != 'http://'+self.headers.get('Host',''): raise auth.ApiError(403,'Недопустимый источник.')
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=65536: raise auth.ApiError(400,'Некорректный размер запроса.')
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict): raise auth.ApiError(400,'Ожидается JSON-объект.')
            with db.connect() as conn:
                user=auth.current(conn,self.token())
                if method=='GET' and path=='/api/products': result=[dict(r) for r in conn.execute('SELECT * FROM products ORDER BY id')]
                elif method=='GET' and path=='/api/me': result=auth.public(user) if user else None
                elif method=='POST' and path in ('/api/register','/api/login'):
                    user=(auth.register if path.endswith('register') else auth.login)(conn,data)
                    conn.execute('DELETE FROM sessions WHERE token=?',(self.token(),)); t=auth.session(conn,user); cookie=f'dodo_session={t}; HttpOnly; SameSite=Strict; Path=/; Max-Age=86400'; result=auth.public(user)
                elif method=='POST' and path=='/api/logout':
                    conn.execute('DELETE FROM sessions WHERE token=?',(self.token(),)); cookie='dodo_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'; result={'ok':True}
                elif path=='/api/orders' and method=='POST': auth.require(user); result=orders.create(conn,user,data)
                elif path=='/api/orders' and method=='GET': auth.require(user); result=orders.list_orders(conn,user)
                elif path=='/api/admin/orders' and method=='GET': auth.require(user,True); result=orders.list_orders(conn,user,True)
                elif method=='PATCH' and re.fullmatch(r'/api/admin/orders/\d+',path): auth.require(user,True); result=orders.update(conn,int(path.split('/')[-1]),data.get('status'))
                else: raise auth.ApiError(404,'Метод не найден.')
            self.reply(201 if method=='POST' and path in ('/api/orders','/api/register') else 200,result,cookie)
        except auth.ApiError as e: self.reply(e.status,{'error':e.message})
        except (ValueError,TypeError,OverflowError): self.reply(400,{'error':'Некорректные данные запроса.'})
        except sqlite3.IntegrityError: self.reply(409,{'error':'Конфликт данных.'})
        except Exception as e: print('Ошибка:',repr(e)); self.reply(500,{'error':'Внутренняя ошибка сервера.'})

if __name__=='__main__':
    db.init(); port=int(os.environ.get('DODO_PORT','8765')); address=f'http://127.0.0.1:{port}/'; server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    print('DodoPizza — '+address+'\nДля остановки нажмите Ctrl+C.',flush=True)
    if not os.environ.get('DODO_NO_BROWSER'): threading.Timer(.5,lambda:webbrowser.open(address)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
