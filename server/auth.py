import hashlib, secrets, hmac, time, re

class ApiError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message

def hash_password(password):
    salt = secrets.token_hex(16)
    return salt + ':' + hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),310000).hex()

def verify(password, stored):
    salt, expected = stored.split(':')
    actual = hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),310000).hex()
    return hmac.compare_digest(actual, expected)

def public(user):
    return {k:user[k] for k in ('id','name','login','role')}

def register(db, data):
    name = str(data.get('name','')).strip()
    login = str(data.get('login','')).strip().lower()
    password = str(data.get('password',''))
    if not 2 <= len(name) <= 80 or not re.fullmatch(r'[a-z0-9_.-]{3,40}',login) or not 8 <= len(password) <= 128:
        raise ApiError(400,'Имя: 2–80 символов; логин: 3–40 латинских букв, цифр или ._-; пароль: от 8 символов.')
    if db.execute('SELECT id FROM users WHERE login=?',(login,)).fetchone():
        raise ApiError(409,'Логин уже занят.')
    cur=db.execute('INSERT INTO users(name,login,password_hash,role) VALUES(?,?,?,?)',(name,login,hash_password(password),'customer'))
    return db.execute('SELECT * FROM users WHERE id=?',(cur.lastrowid,)).fetchone()

def login(db,data):
    login=str(data.get('login','')).strip().lower(); password=str(data.get('password',''))
    user=db.execute('SELECT * FROM users WHERE login=?',(login,)).fetchone()
    if not user or len(password)>128 or not verify(password,user['password_hash']):
        raise ApiError(401,'Неверный логин или пароль.')
    return user

def session(db,user):
    token=secrets.token_urlsafe(32)
    db.execute('DELETE FROM sessions WHERE expires<?',(int(time.time()),))
    db.execute('INSERT INTO sessions VALUES(?,?,?)',(token,user['id'],int(time.time())+86400))
    return token

def current(db,token):
    if not token: return None
    return db.execute('SELECT u.* FROM users u JOIN sessions s ON s.user_id=u.id WHERE s.token=? AND s.expires>?',(token,int(time.time()))).fetchone()

def require(user,admin=False):
    if not user: raise ApiError(401,'Сначала войдите в аккаунт.')
    if admin and user['role']!='admin': raise ApiError(403,'Доступ только администратору.')
