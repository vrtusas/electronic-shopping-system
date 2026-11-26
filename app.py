
from flask import Flask, render_template, request, redirect, session, flash
import sqlite3
import hashlib

app = Flask(__name__)
app.secret_key = "electronic-shopping-system-demo-key"

DB = "shop.db"


# ---------------- DATABASE ----------------

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def init_db():
    c = get_db()

    c.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT,
        phone TEXT,
        role TEXT DEFAULT 'user'
    );

    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        price REAL,
        description TEXT,
        category TEXT,
        image TEXT
    );

    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        address TEXT,
        payment TEXT,
        total REAL,
        status TEXT DEFAULT 'Placed'
    );

    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER,
        product_id INTEGER,
        name TEXT,
        price REAL,
        qty INTEGER
    );
    """)

    # Create admin account if it does not exist
    admin = c.execute(
        "SELECT id FROM users WHERE email=?",
        ("admin@shop.com",)
    ).fetchone()

    if not admin:
        c.execute(
            """INSERT INTO users(name,email,password,phone,role)
               VALUES(?,?,?,?,?)""",
            ("Admin", "admin@shop.com",
             hash_password("admin123"), "0000000000", "admin")
        )

    # Electronics seed products
    items = [
        (
            "Laptop", 45999,
            "Laptop for work, study and entertainment",
            "Electronics",
            "https://images.unsplash.com/photo-1496181133206-80ce9b88a853"
        ),
        (
            "Wireless Headphones", 1499,
            "Wireless headphones with clear sound",
            "Electronics",
            "https://images.unsplash.com/photo-1505740420928-5e560c06d30"
        ),
        (
            "Smart Watch", 2499,
            "Smart watch with fitness and notification features",
            "Electronics",
            "https://images.unsplash.com/photo-1523275335684-37898b6baf30"
        ),
        (
            "Bluetooth Speaker", 899,
            "Portable Bluetooth speaker with quality sound",
            "Electronics",
            "https://images.unsplash.com/photo-1608043152269-423dbba4e7e1"
        ),
        (
            "Wireless Mouse", 799,
            "Wireless mouse for everyday computer use",
            "Accessories",
            "https://images.unsplash.com/photo-1527814050087-3793815479db"
        ),
        (
            "Mechanical Keyboard", 1999,
            "Mechanical keyboard for typing and gaming",
            "Accessories",
            "https://images.unsplash.com/photo-1511467687858-23d96c32e4ae"
        ),
        (
            "Power Bank", 1299,
            "Portable power bank for mobile devices",
            "Electronics",
            "https://images.unsplash.com/photo-1609592806596-b43b5f9c6b4f"
        ),
        (
            "Webcam", 1599,
            "HD webcam for online meetings",
            "Electronics",
            "https://images.unsplash.com/photo-1587825140708-dfaf72ae4b04"
        ),
        (
            "USB-C Charger", 499,
            "USB-C charger for compatible devices",
            "Accessories",
            "https://images.unsplash.com/photo-1583394838336-acd977736f90"
        ),
        (
            "Smartphone", 15999,
            "Smartphone for everyday use",
            "Electronics",
            "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9"
        )
    ]

    # Remove old demo products
    c.execute(
        "DELETE FROM products WHERE name IN ('Shoes','Backpack','School Bag')"
    )

    # Insert electronics without duplicating existing products
    for item in items:
        existing = c.execute(
            "SELECT id FROM products WHERE name=?",
            (item[0],)
        ).fetchone()

        if not existing:
            c.execute(
                """INSERT INTO products(name,price,description,category,image)
                   VALUES(?,?,?,?,?)""",
                item
            )

    c.commit()
    c.close()


# ---------------- HOME ----------------

@app.route("/")
def home():
    c = get_db()

    search = request.args.get("search", "")
    category = request.args.get("category", "")
    sort = request.args.get("sort", "")

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if search:
        query += " AND name LIKE ?"
        params.append("%" + search + "%")

    if category:
        query += " AND category=?"
        params.append(category)

    if sort == "low":
        query += " ORDER BY price ASC"
    elif sort == "high":
        query += " ORDER BY price DESC"
    else:
        query += " ORDER BY id DESC"

    products = c.execute(query, params).fetchall()

    categories = c.execute(
        "SELECT DISTINCT category FROM products"
    ).fetchall()

    c.close()

    return render_template(
        "index.html",
        products=products,
        categories=categories
    )


# ---------------- REGISTER ----------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "")
        email = request.form.get("email", "").lower().strip()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "")

        c = get_db()

        try:
            c.execute(
                """INSERT INTO users(name,email,password,phone)
                   VALUES(?,?,?,?)""",
                (name, email, hash_password(password), phone)
            )
            c.commit()
            flash("Registration successful. Please login.")

        except sqlite3.IntegrityError:
            flash("Email already registered.")

        c.close()
        return redirect("/")

    return render_template("index.html", view="register")


# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").lower().strip()
        password = request.form.get("password", "")

        c = get_db()

        user = c.execute(
            "SELECT * FROM users WHERE email=? AND password=?",
            (email, hash_password(password))
        ).fetchone()

        c.close()

        if user:
            session["uid"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            session["cart"] = {}
            return redirect("/")

        flash("Invalid email or password.")

    return render_template("index.html", view="login")


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# ---------------- CART ----------------

@app.route("/cart")
def cart():
    if "uid" not in session:
        return redirect("/login")

    cart_data = session.get("cart", {})
    c = get_db()

    cart_items = []
    cart_total = 0

    for pid, qty in cart_data.items():
        product = c.execute(
            "SELECT * FROM products WHERE id=?",
            (pid,)
        ).fetchone()

        if product:
            subtotal = product["price"] * qty
            cart_total += subtotal

            cart_items.append({
                "product": product,
                "qty": qty,
                "subtotal": subtotal
            })

    c.close()

    return render_template(
        "index.html",
        view="cart",
        cart_items=cart_items,
        cart_total=cart_total
    )


# ---------------- ADD TO CART ----------------

@app.route("/add/<int:pid>")
def add(pid):
    if "uid" not in session:
        return redirect("/login")

    cart_data = session.get("cart", {})
    pid = str(pid)

    cart_data[pid] = cart_data.get(pid, 0) + 1
    session["cart"] = cart_data

    return redirect("/")


# ---------------- UPDATE CART ----------------

@app.route("/update/<int:pid>", methods=["POST"])
def update(pid):
    if "uid" not in session:
        return redirect("/login")

    cart_data = session.get("cart", {})
    pid = str(pid)

    try:
        qty = int(request.form.get("qty", "1"))
    except ValueError:
        qty = 1

    if qty <= 0:
        cart_data.pop(pid, None)
    else:
        cart_data[pid] = qty

    session["cart"] = cart_data

    return redirect("/cart")


# ---------------- CHECKOUT ----------------

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    if "uid" not in session:
        return redirect("/login")

    cart_data = session.get("cart", {})

    if not cart_data:
        return redirect("/cart")

    if request.method == "POST":
        address = request.form.get("address", "")
        payment = request.form.get("payment", "Demo Payment")

        if not address.strip():
            flash("Please enter a delivery address.")
            return redirect("/cart")

        c = get_db()

        total = 0
        valid_items = []

        for pid, qty in cart_data.items():
            product = c.execute(
                "SELECT * FROM products WHERE id=?",
                (pid,)
            ).fetchone()

            if product:
                total += product["price"] * qty
                valid_items.append((product, qty))

        if not valid_items:
            c.close()
            session["cart"] = {}
            return redirect("/cart")

        cur = c.execute(
            """INSERT INTO orders(user_id,address,payment,total,status)
               VALUES(?,?,?,?,?)""",
            (session["uid"], address, payment, total, "Placed")
        )

        order_id = cur.lastrowid

        for product, qty in valid_items:
            c.execute(
                """INSERT INTO order_items(order_id,product_id,name,price,qty)
                   VALUES(?,?,?,?,?)""",
                (order_id, product["id"], product["name"],
                 product["price"], qty)
            )

        c.commit()
        c.close()

        session["cart"] = {}
        flash("Order placed successfully!")

        return redirect("/orders")

    return redirect("/cart")


# ---------------- ORDER HISTORY ----------------

@app.route("/orders")
def orders():
    if "uid" not in session:
        return redirect("/login")

    c = get_db()

    raw_orders = c.execute(
        "SELECT * FROM orders WHERE user_id=? ORDER BY id DESC",
        (session["uid"],)
    ).fetchall()

    orders = []

    for raw_order in raw_orders:
        order = dict(raw_order)

        order["items"] = c.execute(
            "SELECT * FROM order_items WHERE order_id=?",
            (order["id"],)
        ).fetchall()

        orders.append(order)

    c.close()

    return render_template(
        "index.html",
        view="orders",
        orders=orders
    )


# ---------------- ADMIN PANEL ----------------

@app.route("/admin")
def admin():
    if session.get("role") != "admin":
        return redirect("/login")

    c = get_db()

    products = c.execute(
        "SELECT * FROM products ORDER BY id DESC"
    ).fetchall()

    orders = c.execute(
        "SELECT * FROM orders ORDER BY id DESC"
    ).fetchall()

    c.close()

    return render_template(
        "index.html",
        view="admin",
        products=products,
        orders=orders
    )


# ---------------- ADD PRODUCT ----------------

@app.route("/product", methods=["POST"])
def product():
    if session.get("role") != "admin":
        return redirect("/login")

    name = request.form.get("name", "")
    description = request.form.get("description", "")
    category = request.form.get("category", "")
    image = request.form.get("image", "")

    try:
        price = float(request.form.get("price", "0"))
    except ValueError:
        flash("Invalid product price.")
        return redirect("/admin")

    c = get_db()

    c.execute(
        """INSERT INTO products(name,price,description,category,image)
           VALUES(?,?,?,?,?)""",
        (name, price, description, category, image)
    )

    c.commit()
    c.close()

    return redirect("/admin")


# ---------------- EDIT PRODUCT ----------------

@app.route("/edit/<int:pid>", methods=["POST"])
def edit(pid):
    if session.get("role") != "admin":
        return redirect("/login")

    name = request.form.get("name", "")
    description = request.form.get("description", "")
    category = request.form.get("category", "")
    image = request.form.get("image", "")

    try:
        price = float(request.form.get("price", "0"))
    except ValueError:
        flash("Invalid product price.")
        return redirect("/admin")

    c = get_db()

    c.execute(
        """UPDATE products
           SET name=?,price=?,description=?,category=?,image=?
           WHERE id=?""",
        (name, price, description, category, image, pid)
    )

    c.commit()
    c.close()

    return redirect("/admin")


# ---------------- DELETE PRODUCT ----------------

@app.route("/delete/<int:pid>")
def delete(pid):
    if session.get("role") != "admin":
        return redirect("/login")

    c = get_db()

    c.execute(
        "DELETE FROM products WHERE id=?",
        (pid,)
    )

    c.commit()
    c.close()

    return redirect("/admin")


# ---------------- UPDATE ORDER STATUS ----------------

@app.route("/status/<int:oid>", methods=["POST"])
def status(oid):
    if session.get("role") != "admin":
        return redirect("/login")

    new_status = request.form.get("status", "Placed")

    allowed_statuses = [
        "Placed", "Processing", "Shipped",
        "Delivered", "Cancelled"
    ]

    if new_status not in allowed_statuses:
        return redirect("/admin")

    c = get_db()

    c.execute(
        "UPDATE orders SET status=? WHERE id=?",
        (new_status, oid)
    )

    c.commit()
    c.close()

    return redirect("/admin")


# ---------------- START ----------------

init_db()

if __name__ == "__main__":
    app.run(debug=True)
