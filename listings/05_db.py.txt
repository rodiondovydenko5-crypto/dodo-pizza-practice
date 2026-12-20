from pathlib import Path
import sqlite3, json, os

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get('DODO_DB', str(ROOT.parent / 'data' / 'pizza.db')))

def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    return conn

def init():
    from .auth import hash_password
    with connect() as db:
        db.executescript((ROOT / 'schema.sql').read_text(encoding='utf-8'))
        for p in json.loads((ROOT / 'products.json').read_text(encoding='utf-8')):
            db.execute('INSERT OR IGNORE INTO products VALUES(:id,:name,:category,:description,:price,:image,:tag)', p)
        if not db.execute('SELECT id FROM users WHERE login=?', ('admin',)).fetchone():
            db.execute('INSERT INTO users(name,login,password_hash,role) VALUES(?,?,?,?)', ('Администратор','admin',hash_password(os.environ.get('DODO_ADMIN_PASSWORD','DemoAdmin123!')),'admin'))
