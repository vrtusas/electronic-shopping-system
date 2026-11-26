
from flask import Flask, render_template, request, redirect, session, flash
import sqlite3, hashlib, os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret")
DB = "shop.db"

def connect():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    c = connect()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE,
        password TEXT, phone TEXT, role TEXT DEFAULT 'user');
    CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY, name TEXT, price REAL,
        description TEXT, category TEXT, image TEXT);
    CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY, user_id INTEGER, address TEXT,
        payment TEXT, total REAL, status TEXT DEFAULT 'Placed');
    CREATE TABLE IF NOT EXISTS order_items(
        id INTEGER PRIMARY KEY, order_id INTEGER,
        product_id INTEGER, name TEXT, price REAL, qty INTEGER);
    """)
    if not c.execute("SELECT * FROM users WHERE email='admin@shop.com'").fetchone():
        c.execute("INSERT INTO users(name,email,password,phone,role) VALUES(?,?,?,?,?)",
                  ("Admin","admin@shop.com",hashlib.sha256("admin123".encode()).hexdigest(),"0000000000","admin"))
    if not c.execute("SELECT * FROM products").fetchone():
        items=[
        ("Laptop",55000,"Powerful laptop for everyday work","Electronics","https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=400"),
        ("Headphones",1500,"Wireless headphones","Electronics","https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400"),
        ("Smart Watch",2500,"Smart watch with fitness features","Electronics","https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=400"),
        ("Shoes",2200,"Comfortable everyday shoes","Fashion","https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=400"),
        ("Backpack",1200,"Durable backpack","Fashion","https://images.unsplash.com/photo-1553062407-98eeb64c6a62?w=400"),
        ("Phone",25000,"Latest smartphone","Electronics","https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=400")]
        c.executemany("INSERT INTO products(name,price,description,category,image) VALUES(?,?,?,?,?)",items)
    c.commit()
    c.close()

init_db()

def is_admin():
    return session.get("role") == "admin"

@app.route("/", methods=["GET"])
def home():
    c=connect()
    search=request.args.get("search","")
    category=request.args.get("category","")
    sort=request.args.get("sort","")
    sql="SELECT * FROM products WHERE name LIKE ?"
    args=["%"+search+"%"]
    if category:
        sql+=" AND category=?"; args.append(category)
    if sort=="low": sql+=" ORDER BY price ASC"
    elif sort=="high": sql+=" ORDER BY price DESC"
    products=c.execute(sql,args).fetchall()
    categories=c.execute("SELECT DISTINCT category FROM products").fetchall()
    c.close()
    return render_template("index.html",products=products,categories=categories)

@app.route("/register",methods=["POST"])
def register():
    try:
        c=connect()
        pwd=hashlib.sha256(request.form["password"].encode()).hexdigest()
        c.execute("INSERT INTO users(name,email,password,phone) VALUES(?,?,?,?)",
                  (request.form["name"],request.form["email"],pwd,request.form["phone"]))
        c.commit(); c.close()
        flash("Registration successful. Please log in.")
    except:
        flash("Email already registered.")
    return redirect("/")

@app.route("/login",methods=["POST"])
def login():
    c=connect()
    pwd=hashlib.sha256(request.form["password"].encode()).hexdigest()
    u=c.execute("SELECT * FROM users WHERE email=? AND password=?",
                (request.form["email"],pwd)).fetchone()
    c.close()
    if u:
        session["uid"]=u["id"]; session["name"]=u["name"]; session["role"]=u["role"]
        flash("Welcome, "+u["name"])
    else: flash("Invalid email or password.")
    return redirect("/")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/cart")
def cart():
    cart=session.get("cart",{})
    c=connect()
    items=[]
    total=0
    for pid,qty in cart.items():
        p=c.execute("SELECT * FROM products WHERE id=?",(pid,)).fetchone()
        if p:
            item=dict(p); item["qty"]=qty; item["subtotal"]=p["price"]*qty
            items.append(item); total+=item["subtotal"]
    c.close()
    return render_template("index.html",cart_items=items,cart_total=total,view="cart")

@app.route("/add/<int:pid>")
def add(pid):
    cart=session.get("cart",{})
    cart[str(pid)]=cart.get(str(pid),0)+1
    session["cart"]=cart
    flash("Product added to cart.")
    return redirect("/")

@app.route("/update/<int:pid>",methods=["POST"])
def update(pid):
    cart=session.get("cart",{})
    qty=int(request.form.get("qty",1))
    if qty<=0: cart.pop(str(pid),None)
    else: cart[str(pid)]=qty
    session["cart"]=cart
    return redirect("/cart")

@app.route("/checkout",methods=["POST"])
def checkout():
    if not session.get("uid"):
        flash("Please log in first."); return redirect("/")
    cart=session.get("cart",{})
    if not cart: return redirect("/cart")
    address=request.form.get("address","")
    payment=request.form.get("payment","Demo")
    c=connect()
    items=[]; total=0
    for pid,qty in cart.items():
        p=c.execute("SELECT * FROM products WHERE id=?",(pid,)).fetchone()
        if p: items.append((p,qty)); total+=p["price"]*qty
    cur=c.execute("INSERT INTO orders(user_id,address,payment,total) VALUES(?,?,?,?)",
                  (session["uid"],address,payment,total))
    oid=cur.lastrowid
    for p,q in items:
        c.execute("INSERT INTO order_items(order_id,product_id,name,price,qty) VALUES(?,?,?,?,?)",
                  (oid,p["id"],p["name"],p["price"],q))
    c.commit(); c.close()
    session["cart"]={}
    flash(f"Order #{oid} placed successfully! Demo payment recorded.")
    return redirect("/orders")

@app.route("/orders")
def orders():
    if not session.get("uid"): return redirect("/")
    c=connect()
    o=c.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC",(session["uid"],)).fetchall()
    data=[]
    for order in o:
        items=c.execute("SELECT * FROM order_items WHERE order_id=?",(order["id"],)).fetchall()
        data.append((order,items))
    c.close()
    return render_template("index.html",orders=data,view="orders")

@app.route("/admin")
def admin():
    if not is_admin(): flash("Admin login required."); return redirect("/")
    c=connect()
    products=c.execute("SELECT * FROM products").fetchall()
    orders=c.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    c.close()
    return render_template("index.html",products=products,orders=orders,view="admin")

@app.route("/product",methods=["POST"])
def product():
    if not is_admin(): return redirect("/")
    c=connect()
    c.execute("INSERT INTO products(name,price,description,category,image) VALUES(?,?,?,?,?)",
              (request.form["name"],request.form["price"],request.form["description"],
               request.form["category"],request.form["image"]))
    c.commit(); c.close()
    return redirect("/admin")

@app.route("/edit/<int:pid>",methods=["POST"])
def edit(pid):
    if not is_admin(): return redirect("/")
    c=connect()
    c.execute("UPDATE products SET name=?,price=?,description=?,category=?,image=? WHERE id=?",
              (request.form["name"],request.form["price"],request.form["description"],
               request.form["category"],request.form["image"],pid))
    c.commit(); c.close()
    return redirect("/admin")

@app.route("/delete/<int:pid>")
def delete(pid):
    if not is_admin(): return redirect("/")
    c=connect()
    c.execute("DELETE FROM products WHERE id=?",(pid,))
    c.commit(); c.close()
    return redirect("/admin")

@app.route("/status/<int:oid>",methods=["POST"])
def status(oid):
    if not is_admin(): return redirect("/")
    c=connect()
    c.execute("UPDATE orders SET status=? WHERE id=?",
              (request.form["status"],oid))
    c.commit(); c.close()
    return redirect("/admin")

if __name__=="__main__":
    app.run(debug=True)
