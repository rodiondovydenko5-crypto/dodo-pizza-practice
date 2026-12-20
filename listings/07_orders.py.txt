import re
from .auth import ApiError

def create(db,user,data):
    name=str(data.get('name','')).strip(); phone=str(data.get('phone','')).strip(); address=str(data.get('address','')).strip()
    method=data.get('method'); cart=data.get('items')
    if not 2<=len(name)<=80 or not re.fullmatch(r'[+\d() -]{7,25}',phone) or not 7<=len(re.sub(r'\D','',phone))<=15 or not 5<=len(address)<=250:
        raise ApiError(400,'Проверьте имя, телефон и адрес доставки.')
    if method not in ('demo','cash') or not isinstance(cart,dict) or not 1<=len(cart)<=50:
        raise ApiError(400,'Выберите товары и способ оплаты.')
    rows=[]; total=0
    for key,qty in cart.items():
        if not isinstance(key,str) or not key.isascii() or not key.isdigit() or len(key)>9 or type(qty)!=int or not 1<=qty<=99:
            raise ApiError(400,'Некорректное количество товара.')
        p=db.execute('SELECT * FROM products WHERE id=?',(int(key),)).fetchone()
        if not p: raise ApiError(400,'Товар не найден.')
        rows.append((p['id'],qty,p['price'])); total+=qty*p['price']
    cur=db.execute('INSERT INTO orders(user_id,name,phone,address,total) VALUES(?,?,?,?,?)',(user['id'],name,phone,address,total)); oid=cur.lastrowid
    db.executemany('INSERT INTO order_items(order_id,product_id,quantity,unit_price) VALUES(?,?,?,?)',[(oid,*row) for row in rows])
    payment='demo_paid' if method=='demo' else 'pending'
    db.execute('INSERT INTO payments(order_id,amount,method,status) VALUES(?,?,?,?)',(oid,total,method,payment))
    return {'id':oid,'total':total,'status':'new','payment':payment}

def list_orders(db,user,admin=False):
    sql='SELECT o.*, p.method, p.status AS payment FROM orders o JOIN payments p ON p.order_id=o.id'
    rows=db.execute(sql+' ORDER BY o.id DESC' if admin else sql+' WHERE o.user_id=? ORDER BY o.id DESC', () if admin else (user['id'],)).fetchall()
    result=[]
    for row in rows:
        item=dict(row); item['items']=[dict(x) for x in db.execute('SELECT p.name,i.quantity,i.unit_price FROM order_items i JOIN products p ON p.id=i.product_id WHERE i.order_id=?',(row['id'],))]; result.append(item)
    return result

def update(db,oid,status):
    if status not in ('new','preparing','delivered','cancelled'): raise ApiError(400,'Неизвестный статус.')
    if not db.execute('UPDATE orders SET status=? WHERE id=?',(status,oid)).rowcount: raise ApiError(404,'Заказ не найден.')
    return {'id':oid,'status':status}
