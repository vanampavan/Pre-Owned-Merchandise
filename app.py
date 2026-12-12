import os, sqlite3, uuid, re
from contextlib import contextmanager
from datetime import datetime
from functools import wraps
from flask import Flask, request, redirect, url_for, session, flash, render_template_string, send_from_directory, abort, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(BASE, "instance"))
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(DATA_DIR, "marketplace.db"))
ALLOWED = {"png", "jpg", "jpeg", "webp"}
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or __import__("secrets").token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

@contextmanager
def connect():
    conn = sqlite3.connect(DB_PATH, timeout=20)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    with connect() as c:
        c.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, email TEXT UNIQUE NOT NULL, phone TEXT DEFAULT '', password_hash TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, seller_id INTEGER NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL, category TEXT NOT NULL, price REAL NOT NULL CHECK(price>=0), condition TEXT NOT NULL, location TEXT NOT NULL, image TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'available', created_at TEXT NOT NULL, FOREIGN KEY(seller_id) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS purchases(id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL, buyer_id INTEGER NOT NULL, price REAL NOT NULL, purchased_at TEXT NOT NULL, FOREIGN KEY(product_id) REFERENCES products(id), FOREIGN KEY(buyer_id) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS feedback(id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL, user_id INTEGER NOT NULL, rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), comment TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(product_id,user_id), FOREIGN KEY(product_id) REFERENCES products(id), FOREIGN KEY(user_id) REFERENCES users(id));
        """)
init_db()

def login_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        if not session.get("uid"):
            flash("Please sign in to continue.")
            return redirect(url_for("login", next=request.path))
        return fn(*a, **kw)
    return wrapped

STYLE = """
:root{--ink:#172033;--muted:#6b7280;--line:#e8eaf0;--bg:#f7f8fc;--purple:#635bff;--green:#0f9f75}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px Inter,system-ui,Arial,sans-serif}a{color:inherit;text-decoration:none}.nav{background:#111827;color:white;padding:17px max(calc((100% - 1160px)/2),22px);display:flex;align-items:center;gap:22px}.brand{font-size:20px;font-weight:850;letter-spacing:-.6px}.brand span{color:#aaa6ff}.navlinks{margin-left:auto;display:flex;align-items:center;gap:18px;font-size:14px}.wrap{max-width:1160px;margin:30px auto;padding:0 20px}.hero{padding:38px;border-radius:22px;background:linear-gradient(120deg,#171d36,#34306d);color:white;margin-bottom:24px}.hero h1{font-size:clamp(30px,5vw,48px);letter-spacing:-1.5px;line-height:1.1;margin:8px 0 12px}.hero p{color:#d8d9ed;max-width:620px;line-height:1.6}.eyebrow{text-transform:uppercase;letter-spacing:1.8px;font-size:11px;color:#aaa6ff;font-weight:800}.btn{display:inline-block;border:0;border-radius:10px;padding:11px 16px;background:var(--purple);color:white;font-weight:700;cursor:pointer}.btn.secondary{background:#eeedff;color:#4e47d6}.btn.dark{background:#202943}.btn.danger{background:#fff0ee;color:#b42318}.card{background:white;border:1px solid var(--line);border-radius:16px;padding:20px;box-shadow:0 6px 24px #1b27400a}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(235px,1fr));gap:17px}.product{padding:0;overflow:hidden}.product img{width:100%;height:185px;object-fit:cover;background:#eef0f5}.product .body{padding:15px}.price{font-size:22px;font-weight:850}.muted{color:var(--muted)}.small{font-size:12px}.pill{display:inline-block;padding:5px 9px;background:#f0efff;color:#5149d8;border-radius:30px;font-size:11px;font-weight:750}.toolbar{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0}.toolbar input,.toolbar select{flex:1;min-width:145px}.field{margin:13px 0}.field label{display:block;font-size:13px;font-weight:700;margin-bottom:6px}.field input,.field textarea,.field select,.toolbar input,.toolbar select{width:100%;border:1px solid #dfe3ec;border-radius:9px;padding:12px;background:white;color:var(--ink)}textarea{min-height:100px;resize:vertical}.form{max-width:560px;margin:0 auto}.flash{background:#eeedff;color:#4039b7;border-radius:10px;padding:12px;margin:12px 0}.row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.split{display:grid;grid-template-columns:1.2fr .8fr;gap:22px}.detail-img{width:100%;max-height:460px;object-fit:cover;border-radius:15px;background:#eee}.footer{padding:30px;text-align:center;color:var(--muted);font-size:12px}@media(max-width:720px){.nav{padding:15px 18px;flex-wrap:wrap}.navlinks{width:100%;margin:0;flex-wrap:wrap}.split{grid-template-columns:1fr}.hero{padding:25px}}
"""
LAYOUT = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{{ title }} · ReMarket</title><style>""" + STYLE + """</style></head><body><nav class="nav"><a class="brand" href="/">re<span>market.</span></a><div class="navlinks"><a href="/">Explore</a>{% if uid %}<a href="/sell">Sell an item</a><a href="/my-listings">My listings</a><a href="/my-purchases">Purchases</a><span class="small">Hi, {{username}}</span><a href="/logout">Log out</a>{% else %}<a href="/login">Sign in</a><a class="btn" href="/register">Join free</a>{% endif %}</div></nav><main class="wrap">{% with msgs=get_flashed_messages() %}{% for m in msgs %}<div class="flash">{{m}}</div>{% endfor %}{% endwith %}{{ content|safe }}</main><footer class="footer">ReMarket · Give good things a second life. &nbsp; No online payments are processed on this demo marketplace.</footer></body></html>"""

def page(title, template, **ctx):
    inner=render_template_string(template, **ctx)
    return render_template_string(LAYOUT, title=title, content=inner, uid=session.get("uid"), username=session.get("username"))

HOME = """
<section class="hero"><div class="eyebrow">Buy better · Waste less</div><h1>Good finds.<br>Second lives.</h1><p>Discover pre-loved electronics, books, fashion and everyday essentials from sellers in your community.</p><a class="btn" href="#listings">Explore listings</a> {% if uid %}<a class="btn secondary" href="/sell">List an item</a>{% endif %}</section>
<div class="row"><div><h2 id="listings">Explore pre-owned finds</h2><p class="muted">Browse listings and find something worth keeping.</p></div><span class="muted small">{{products|length}} results</span></div>
<form class="toolbar" method="get"><input name="q" placeholder="Search products..." value="{{q}}"><select name="category"><option value="">All categories</option>{% for c in categories %}<option value="{{c}}" {% if category==c %}selected{% endif %}>{{c}}</option>{% endfor %}</select><input name="location" placeholder="Location" value="{{location}}"><select name="sort"><option value="newest">Newest first</option><option value="low" {% if sort=='low' %}selected{% endif %}>Price: low to high</option><option value="high" {% if sort=='high' %}selected{% endif %}>Price: high to low</option></select><button class="btn">Search</button></form>
<div class="grid">{% for p in products %}<article class="card product"><a href="/product/{{p.id}}">{% if p.image %}<img src="/uploads/{{p.image}}" alt="{{p.title}}">{% else %}<div style="height:185px;display:grid;place-items:center;background:#f0efff;font-size:42px">♻️</div>{% endif %}</a><div class="body"><span class="pill">{{p.category}}</span><h3 style="margin:10px 0 6px"><a href="/product/{{p.id}}">{{p.title}}</a></h3><div class="price">₹{{'%.0f'|format(p.price)}}</div><p class="muted small">{{p.condition}} · {{p.location}}</p><p class="small muted">Seller: {{p.seller}}</p></div></article>{% else %}<div class="card">No matching products yet. Try another search or list the first item.</div>{% endfor %}</div>
"""
FORM = """
<div class="card form"><h2>{{heading}}</h2><p class="muted">{{sub}}</p><form method="post" enctype="multipart/form-data">{% for f in fields %}<div class="field"><label>{{f.label}}</label>{% if f.kind=='textarea' %}<textarea name="{{f.name}}" required>{{f.value or ''}}</textarea>{% elif f.kind=='select' %}<select name="{{f.name}}" required>{% for o in f.options %}<option value="{{o}}" {% if f.value==o %}selected{% endif %}>{{o}}</option>{% endfor %}</select>{% else %}<input name="{{f.name}}" type="{{f.kind}}" value="{{f.value or ''}}" {% if f.required is not defined or f.required %}required{% endif %} {% if f.min is defined %}min="{{f.min}}"{% endif %}>{% endif %}</div>{% endfor %}{% if upload %}<div class="field"><label>Product photo (JPG, PNG, WEBP · max 5 MB)</label><input type="file" name="image" accept=".jpg,.jpeg,.png,.webp"></div>{% endif %}<button class="btn">{{button}}</button></form></div>
"""

@app.get("/")
def index():
    q=request.args.get("q","").strip(); cat=request.args.get("category",""); loc=request.args.get("location","").strip(); sort=request.args.get("sort","newest")
    sql="""SELECT p.*,u.username seller FROM products p JOIN users u ON u.id=p.seller_id WHERE p.status='available'"""
    args=[]
    if q: sql+=" AND (p.title LIKE ? OR p.description LIKE ?)"; args += [f"%{q}%",f"%{q}%"]
    if cat: sql+=" AND p.category=?"; args.append(cat)
    if loc: sql+=" AND p.location LIKE ?"; args.append(f"%{loc}%")
    sql += " ORDER BY p.price ASC" if sort=="low" else (" ORDER BY p.price DESC" if sort=="high" else " ORDER BY p.id DESC")
    with connect() as c: products=c.execute(sql,args).fetchall()
    return page("Marketplace",HOME,products=products,q=q,category=cat,location=loc,sort=sort,categories=["Electronics","Mobiles","Computers","Books","Fashion","Home & Kitchen","Furniture","Sports","Other"])

@app.route("/register",methods=["GET","POST"])
def register():
    if request.method=="POST":
        username=request.form.get("username","").strip(); email=request.form.get("email","").strip().lower(); phone=request.form.get("phone","").strip(); password=request.form.get("password","")
        if len(username)<3 or len(password)<8 or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$",email):
            flash("Enter a valid username/email and a password of at least 8 characters.")
        else:
            try:
                with connect() as c:
                    cur=c.execute("INSERT INTO users(username,email,phone,password_hash,created_at) VALUES(?,?,?,?,?)",(username,email,phone,generate_password_hash(password),datetime.utcnow().isoformat()))
                    session["uid"]=cur.lastrowid; session["username"]=username
                return redirect("/")
            except sqlite3.IntegrityError: flash("That username or email is already registered.")
    return page("Create account",FORM,heading="Create your account",sub="Join the community and start buying or selling.",fields=[{"name":"username","label":"Username","kind":"text"},{"name":"email","label":"Email","kind":"email"},{"name":"phone","label":"Contact number","kind":"text","required":False},{"name":"password","label":"Password (minimum 8 characters)","kind":"password"}],button="Create account",upload=False)

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        with connect() as c: user=c.execute("SELECT * FROM users WHERE email=?",(request.form.get("email","").strip().lower(),)).fetchone()
        if user and check_password_hash(user["password_hash"],request.form.get("password","")):
            session.clear();session["uid"]=user["id"];session["username"]=user["username"]
            return redirect(request.args.get("next") or "/")
        flash("Email or password is incorrect.")
    return page("Sign in",FORM,heading="Welcome back",sub="Sign in to manage your listings and purchases.",fields=[{"name":"email","label":"Email","kind":"email"},{"name":"password","label":"Password","kind":"password"}],button="Sign in",upload=False)

@app.get("/logout")
def logout(): session.clear(); return redirect("/")

@app.route("/sell",methods=["GET","POST"])
@login_required
def sell():
    cats=["Electronics","Mobiles","Computers","Books","Fashion","Home & Kitchen","Furniture","Sports","Other"]
    if request.method=="POST":
        title=request.form.get("title","").strip(); desc=request.form.get("description","").strip(); category=request.form.get("category",""); condition=request.form.get("condition",""); location=request.form.get("location","").strip()
        try: price=float(request.form.get("price",""))
        except ValueError: price=-1
        if not title or not desc or price<0 or category not in cats or condition not in ["Like New","Good","Fair"] or not location:
            flash("Please complete all fields with a valid price.")
        else:
            image=""
            f=request.files.get("image")
            if f and f.filename:
                ext=f.filename.rsplit(".",1)[-1].lower()
                if ext not in ALLOWED: flash("Unsupported image format.")
                else:
                    image=uuid.uuid4().hex+"."+ext; f.save(os.path.join(UPLOAD_DIR,image))
            with connect() as c: c.execute("INSERT INTO products(seller_id,title,description,category,price,condition,location,image,created_at) VALUES(?,?,?,?,?,?,?,?,?)",(session["uid"],title,desc,category,price,condition,location,image,datetime.utcnow().isoformat()))
            flash("Your item is now listed."); return redirect("/")
    return page("Sell an item",FORM,heading="List an item",sub="Add clear details so buyers know what they are getting.",fields=[{"name":"title","label":"Product name","kind":"text"},{"name":"description","label":"Description","kind":"textarea"},{"name":"category","label":"Category","kind":"select","options":cats},{"name":"price","label":"Price (₹)","kind":"number","min":"0"},{"name":"condition","label":"Condition","kind":"select","options":["Like New","Good","Fair"]},{"name":"location","label":"Your location","kind":"text"}],button="Publish listing",upload=True)

@app.get("/product/<int:pid>")
def detail(pid):
    with connect() as c:
        p=c.execute("SELECT p.*,u.username seller,u.email,u.phone FROM products p JOIN users u ON u.id=p.seller_id WHERE p.id=?",(pid,)).fetchone()
        reviews=c.execute("SELECT f.*,u.username FROM feedback f JOIN users u ON u.id=f.user_id WHERE f.product_id=? ORDER BY f.id DESC",(pid,)).fetchall()
        avg=c.execute("SELECT AVG(rating) n FROM feedback WHERE product_id=?",(pid,)).fetchone()["n"]
    if not p: abort(404)
    template="""<div class="split"><section>{% if p.image %}<img class="detail-img" src="/uploads/{{p.image}}" alt="{{p.title}}">{% else %}<div class="detail-img" style="height:300px;display:grid;place-items:center;font-size:60px">♻️</div>{% endif %}<h1>{{p.title}}</h1><span class="pill">{{p.category}}</span><p class="muted">{{p.condition}} · {{p.location}}</p><p>{{p.description}}</p><div class="card"><h3>Seller details</h3><p>{{p.seller}}</p><p class="muted">{{p.email}} {% if p.phone %}· {{p.phone}}{% endif %}</p></div></section><aside><div class="card"><div class="price">₹{{'%.0f'|format(p.price)}}</div><p class="muted small">Listed {{p.created_at[:10]}}</p>{% if p.status=='available' and uid and uid!=p.seller_id %}<form method="post" action="/buy/{{p.id}}"><button class="btn">Record purchase</button></form>{% elif p.status!='available' %}<span class="pill">Sold</span>{% elif not uid %}<a class="btn" href="/login">Sign in to buy</a>{% else %}<span class="muted small">This is your listing.</span>{% endif %}</div><div class="card" style="margin-top:16px"><h3>Feedback {% if avg %}· {{'%.1f'|format(avg)}}/5{% endif %}</h3>{% if uid and uid!=p.seller_id %}<form method="post" action="/feedback/{{p.id}}"><div class="field"><label>Rating</label><select name="rating">{% for n in range(5,0,-1) %}<option>{{n}}</option>{% endfor %}</select></div><div class="field"><textarea name="comment" placeholder="Share your feedback" required></textarea></div><button class="btn secondary">Submit feedback</button></form>{% endif %}{% for r in reviews %}<p><b>{{r.username}}</b> · {{r.rating}}/5<br>{{r.comment}}</p>{% else %}<p class="muted small">No feedback yet.</p>{% endfor %}</div></aside></div>"""
    return page(p["title"],template,p=p,reviews=reviews,avg=avg,uid=session.get("uid"))

@app.post("/buy/<int:pid>")
@login_required
def buy(pid):
    with connect() as c:
        p=c.execute("SELECT * FROM products WHERE id=? AND status='available'",(pid,)).fetchone()
        if not p: flash("This listing is no longer available.")
        elif p["seller_id"]==session["uid"]: flash("You cannot purchase your own listing.")
        else:
            c.execute("INSERT INTO purchases(product_id,buyer_id,price,purchased_at) VALUES(?,?,?,?)",(pid,session["uid"],p["price"],datetime.utcnow().isoformat()))
            c.execute("UPDATE products SET status='sold' WHERE id=?",(pid,))
            flash("Purchase recorded. Contact the seller to arrange collection and payment.")
    return redirect(url_for("detail",pid=pid))

@app.post("/feedback/<int:pid>")
@login_required
def feedback(pid):
    try: rating=int(request.form.get("rating","0"))
    except ValueError: rating=0
    comment=request.form.get("comment","").strip()
    with connect() as c:
        p=c.execute("SELECT seller_id FROM products WHERE id=?",(pid,)).fetchone()
        if not p: abort(404)
        if p["seller_id"]==session["uid"] or not 1<=rating<=5 or not comment: flash("Invalid feedback.")
        else:
            c.execute("INSERT INTO feedback(product_id,user_id,rating,comment,created_at) VALUES(?,?,?,?,?) ON CONFLICT(product_id,user_id) DO UPDATE SET rating=excluded.rating,comment=excluded.comment,created_at=excluded.created_at",(pid,session["uid"],rating,comment,datetime.utcnow().isoformat()))
            flash("Feedback saved.")
    return redirect(url_for("detail",pid=pid))

@app.get("/my-listings")
@login_required
def my_listings():
    with connect() as c: rows=c.execute("SELECT * FROM products WHERE seller_id=? ORDER BY id DESC",(session["uid"],)).fetchall()
    t="""<h1>My listings</h1><p class="muted">Manage the items you have published.</p><div class="grid">{% for p in rows %}<div class="card"><h3><a href="/product/{{p.id}}">{{p.title}}</a></h3><p>₹{{'%.0f'|format(p.price)}} · {{p.status}}</p><a href="/product/{{p.id}}" class="btn secondary">View listing</a></div>{% else %}<div class="card">You have not listed anything yet. <a href="/sell">Sell an item</a>.</div>{% endfor %}</div>"""
    return page("My listings",t,rows=rows)

@app.get("/my-purchases")
@login_required
def my_purchases():
    with connect() as c: rows=c.execute("SELECT pu.*,p.title FROM purchases pu JOIN products p ON p.id=pu.product_id WHERE pu.buyer_id=? ORDER BY pu.id DESC",(session["uid"],)).fetchall()
    t="""<h1>Purchase history</h1><div class="card"><table style="width:100%;text-align:left"><tr><th>Item</th><th>Price</th><th>Date</th></tr>{% for p in rows %}<tr><td>{{p.title}}</td><td>₹{{'%.0f'|format(p.price)}}</td><td>{{p.purchased_at[:10]}}</td></tr>{% else %}<tr><td colspan="3">No purchases recorded.</td></tr>{% endfor %}</table></div>"""
    return page("Purchases",t,rows=rows)

@app.post("/api/chatbot")
def chatbot():
    data=request.get_json(silent=True) or {}; msg=str(data.get("message","")).strip().lower()
    if not msg or len(msg)>500: return jsonify(status="error",response="Please enter a message (up to 500 characters)."),400
    answers=[
      (["hello","hi","hey"],"Hello! I can help with listing items, searching, buying and account questions."),
      (["sell","list","upload"],"To sell an item, sign in and choose 'Sell an item'. Add its title, description, category, condition, price and location."),
      (["buy","purchase","order"],"Open a product listing and choose 'Record purchase'. This records the deal only; arrange payment and collection directly with the seller."),
      (["payment","pay","upi"],"Online payments are not processed on this demo marketplace. Contact the seller and arrange payment safely."),
      (["contact","seller","phone"],"Open a product page to view the seller's available contact details."),
      (["search","find","category"],"Use the search bar and category/location filters on the Explore page."),
      (["account","register","login","password"],"Create an account with your email and a password of at least 8 characters, then sign in.")
    ]
    reply=next((a for keys,a in answers if any(k in msg for k in keys)),"I can help with selling, searching, purchases, seller contact and account setup. What would you like to do?")
    return jsonify(status="success",response=reply,confidence=1.0)

@app.get("/uploads/<path:name>")
def uploads(name): return send_from_directory(UPLOAD_DIR,name)

@app.get("/health")
def health(): return jsonify(status="ok",app="Pre-Owned Merchandise Marketplace")

@app.errorhandler(413)
def too_large(_): return "File too large. Maximum upload size is 5 MB.",413

if __name__=="__main__": app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
