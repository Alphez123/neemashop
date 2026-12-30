import os
import json
import sqlite3
from datetime import datetime, date
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "cloud_shop.db"
STATIC_DIR = BASE_DIR / "static"

app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="")
app.config["SECRET_KEY"] = os.environ.get("PWA_SECRET_KEY", "neema-shop-secure-sync-key-2026")

DEFAULT_SYNC_TOKEN = "neema_secret_token_789"
DEFAULT_ADMIN_PIN = "1234"

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=30000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS meta_settings (
        key TEXT PRIMARY KEY,
        val TEXT
    );

    CREATE TABLE IF NOT EXISTS pwa_products (
        id INTEGER PRIMARY KEY,
        name TEXT UNIQUE NOT NULL,
        category TEXT DEFAULT '',
        bp REAL DEFAULT 0,
        sp REAL DEFAULT 0,
        stock REAL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS pwa_sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sales_date TEXT UNIQUE NOT NULL,
        cash REAL DEFAULT 0,
        stock_spent REAL DEFAULT 0,
        mpesa REAL DEFAULT 0,
        total REAL DEFAULT 0,
        is_pending INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS pwa_purchases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        purchase_date TEXT NOT NULL,
        product_name TEXT NOT NULL,
        supplier TEXT DEFAULT '',
        qty REAL DEFAULT 0,
        bp REAL DEFAULT 0,
        sp REAL DEFAULT 0,
        total REAL DEFAULT 0,
        receipt TEXT DEFAULT '',
        notes TEXT DEFAULT '',
        is_pending INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS pending_updates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        update_type TEXT NOT NULL,
        payload TEXT NOT NULL,
        created_at TEXT NOT NULL,
        status TEXT DEFAULT 'pending'
    );

    CREATE INDEX IF NOT EXISTS idx_pwa_purchases_prod_date ON pwa_purchases (product_name, purchase_date DESC, id DESC);
    """)

    # Auto-migrate existing database to ensure stock_spent and receipt columns exist
    try:
        conn.execute("ALTER TABLE pwa_sales ADD COLUMN stock_spent REAL DEFAULT 0")
        conn.commit()
    except sqlite3.OperationalError:
        pass

    try:
        conn.execute("ALTER TABLE pwa_purchases ADD COLUMN receipt TEXT DEFAULT ''")
        conn.commit()
    except sqlite3.OperationalError:
        pass

    try:
        conn.execute("ALTER TABLE pwa_purchases ADD COLUMN paid_from_cash INTEGER DEFAULT 0")
        conn.commit()
    except sqlite3.OperationalError:
        pass

    try:
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_pwa_sales_date ON pwa_sales (sales_date)")
        conn.commit()
    except sqlite3.OperationalError:
        pass

    try:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS pwa_receipt_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            receipt_date TEXT NOT NULL,
            filename TEXT NOT NULL,
            image_data TEXT NOT NULL,
            title TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            is_pending INTEGER DEFAULT 1
        )
        """)
        conn.commit()
    except sqlite3.OperationalError:
        pass

    try:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS pwa_collected_money (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            deposit_date TEXT UNIQUE NOT NULL,
            cash_collected REAL DEFAULT 0,
            mpesa_sales REAL DEFAULT 0,
            total_collected REAL DEFAULT 0,
            notes TEXT DEFAULT '',
            is_pending INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """)
        conn.commit()
    except sqlite3.OperationalError:
        pass

    # Seed default settings if not exists
    c.execute("INSERT OR IGNORE INTO meta_settings (key, val) VALUES ('sync_token', ?)", (DEFAULT_SYNC_TOKEN,))
    c.execute("INSERT OR IGNORE INTO meta_settings (key, val) VALUES ('admin_pin', ?)", (DEFAULT_ADMIN_PIN,))

    # Auto-sync cash purchases to pwa_sales
    try:
        cash_dates = [r[0] for r in c.execute("SELECT DISTINCT purchase_date FROM pwa_purchases WHERE paid_from_cash = 1").fetchall()]
        for cd in cash_dates:
            tot = c.execute("SELECT COALESCE(SUM(total), 0) FROM pwa_purchases WHERE purchase_date = ? AND paid_from_cash = 1", (cd,)).fetchone()[0]
            tot = float(tot or 0)
            s_row = c.execute("SELECT id, cash, mpesa FROM pwa_sales WHERE sales_date = ?", (cd,)).fetchone()
            if s_row:
                new_tot = float(s_row["cash"] or 0) + tot + float(s_row["mpesa"] or 0)
                c.execute("UPDATE pwa_sales SET stock_spent = ?, total = ? WHERE id = ?", (tot, new_tot, s_row["id"]))
            elif tot > 0:
                c.execute("INSERT INTO pwa_sales (sales_date, cash, stock_spent, mpesa, total, is_pending) VALUES (?, 0, ?, 0, ?, 1)", (cd, tot, tot))
    except Exception:
        pass

    conn.commit()
    conn.close()

init_db()

def get_setting(key, default=""):
    conn = get_db()
    row = conn.execute("SELECT val FROM meta_settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    return row["val"] if row else default

def set_setting(key, val):
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO meta_settings (key, val) VALUES (?, ?)", (key, str(val)))
    conn.commit()
    conn.close()

# ----------------- Static & PWA Routes -----------------
@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")

@app.route("/<path:path>")
def static_files(path):
    file_path = STATIC_DIR / path
    if file_path.exists():
        return send_from_directory(STATIC_DIR, path)
    return send_from_directory(STATIC_DIR, "index.html")

# ----------------- Auth API -----------------
@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json(force=True, silent=True) or {}
    pin = str(data.get("pin", "")).strip()
    configured_pin = get_setting("admin_pin", DEFAULT_ADMIN_PIN)
    if pin == configured_pin:
        return jsonify({"success": True, "token": "pwa_session_auth_ok"})
    return jsonify({"success": False, "error": "Invalid PIN/Password. Please try again."}), 401

@app.route("/api/auth/verify", methods=["POST"])
def auth_verify():
    data = request.get_json(force=True, silent=True) or {}
    token = data.get("token", "")
    if token == "pwa_session_auth_ok":
        return jsonify({"valid": True})
    return jsonify({"valid": False}), 401

# ----------------- Data APIs for PWA Tabs -----------------
@app.route("/api/summary", methods=["GET"])
def get_summary():
    conn = get_db()
    # 1. Total sales all time (total, cash, mpesa)
    sales_row = conn.execute("""
        SELECT 
            COALESCE(SUM(total), 0) AS total_sales,
            COALESCE(SUM(cash + COALESCE(stock_spent, 0)), 0) AS total_cash,
            COALESCE(SUM(mpesa), 0) AS total_mpesa
        FROM pwa_sales
    """).fetchone()

    # 2. Total stock bought in cash only (sum of all purchases total spend)
    purchases_row = conn.execute("""
        SELECT COALESCE(SUM(total), 0) AS total_stock_bought
        FROM pwa_purchases
    """).fetchone()

    # 3. Highest single-day sales
    highest_row = conn.execute("""
        SELECT sales_date, cash, COALESCE(stock_spent, 0) AS stock_spent, mpesa, total
        FROM pwa_sales
        ORDER BY total DESC
        LIMIT 1
    """).fetchone()

    # 4. Total products & pending updates count
    prod_count = conn.execute("SELECT COUNT(*) AS cnt FROM pwa_products").fetchone()["cnt"]
    pending_count = conn.execute("SELECT COUNT(*) AS cnt FROM pending_updates WHERE status = 'pending'").fetchone()["cnt"]

    conn.close()

    highest_data = None
    if highest_row:
        highest_data = {
            "sales_date": highest_row["sales_date"],
            "cash": float(highest_row["cash"]),
            "stock_spent": float(highest_row["stock_spent"]),
            "mpesa": float(highest_row["mpesa"]),
            "total": float(highest_row["total"])
        }

    return jsonify({
        "success": True,
        "total_sales": float(sales_row["total_sales"]),
        "total_cash": float(sales_row["total_cash"]),
        "total_mpesa": float(sales_row["total_mpesa"]),
        "total_stock_bought_cash": float(purchases_row["total_stock_bought"]),
        "highest_sales_day": highest_data,
        "total_products": prod_count,
        "pending_updates": pending_count,
        "server_time": datetime.now().isoformat()
    })

@app.route("/api/sales", methods=["GET"])
def get_sales():
    conn = get_db()
    rows = conn.execute("""
        SELECT id, sales_date, cash, COALESCE(stock_spent, 0) AS stock_spent, mpesa, total, is_pending
        FROM pwa_sales
        ORDER BY sales_date DESC, id DESC
    """).fetchall()
    conn.close()

    result = [
        {
            "id": r["id"],
            "date": r["sales_date"],
            "cash": float(r["cash"]),
            "stock_spent": float(r["stock_spent"]),
            "mpesa": float(r["mpesa"]),
            "total": float(r["total"]),
            "is_pending": bool(r["is_pending"])
        }
        for r in rows
    ]
    return jsonify({"success": True, "sales": result})

@app.route("/api/chart-sales", methods=["GET"])
def get_chart_sales():
    conn = get_db()
    # Ordered chronologically for graphs
    rows = conn.execute("""
        SELECT sales_date, (cash + COALESCE(stock_spent, 0)) AS cash, mpesa, total
        FROM pwa_sales
        ORDER BY sales_date ASC
    """).fetchall()
    conn.close()

    dates = []
    cash_arr = []
    mpesa_arr = []
    total_arr = []

    for r in rows:
        dates.append(r["sales_date"])
        cash_arr.append(float(r["cash"]))
        mpesa_arr.append(float(r["mpesa"]))
        total_arr.append(float(r["total"]))

    return jsonify({
        "success": True,
        "dates": dates,
        "cash": cash_arr,
        "mpesa": mpesa_arr,
        "total": total_arr
    })

@app.route("/api/purchases", methods=["GET"])
def get_purchases():
    conn = get_db()
    rows = conn.execute("""
        SELECT id, purchase_date, product_name, supplier, qty, bp, sp, total, notes,
               COALESCE(receipt, '') AS receipt, COALESCE(paid_from_cash, 0) AS paid_from_cash, is_pending
        FROM pwa_purchases
        ORDER BY purchase_date DESC, id DESC
    """).fetchall()
    conn.close()

    result = [
        {
            "id": r["id"],
            "date": r["purchase_date"],
            "item": r["product_name"],
            "supplier": r["supplier"] or "",
            "qty": float(r["qty"] or 0),
            "bp": float(r["bp"] or 0),
            "sp": float(r["sp"] or 0),
            "total": float(r["total"] or 0),
            "receipt": r["receipt"] or "",
            "notes": r["notes"] or "",
            "paid_from_cash": int(r["paid_from_cash"] or 0),
            "is_pending": bool(r["is_pending"])
        }
        for r in rows
    ]
    return jsonify({"success": True, "purchases": result})

def sync_pwa_sales_stock_spent(conn, target_date=None):
    """Auto-syncs total stock purchases marked 'paid_from_cash=1' into pwa_sales.stock_spent and total."""
    c = conn.cursor()
    if target_date:
        dates = [target_date]
    else:
        dates = [r[0] for r in c.execute("SELECT DISTINCT purchase_date FROM pwa_purchases WHERE paid_from_cash = 1").fetchall()]

    for d in dates:
        if not d:
            continue
        tot_spent = c.execute("SELECT COALESCE(SUM(total), 0) FROM pwa_purchases WHERE purchase_date = ? AND paid_from_cash = 1", (d,)).fetchone()[0]
        tot_spent = float(tot_spent or 0)
        s_row = c.execute("SELECT id, cash, mpesa FROM pwa_sales WHERE sales_date = ?", (d,)).fetchone()
        if s_row:
            new_tot = float(s_row["cash"] or 0) + tot_spent + float(s_row["mpesa"] or 0)
            c.execute("UPDATE pwa_sales SET stock_spent = ?, total = ?, is_pending = 1 WHERE id = ?", (tot_spent, new_tot, s_row["id"]))
        elif tot_spent > 0:
            c.execute("INSERT INTO pwa_sales (sales_date, cash, stock_spent, mpesa, total, is_pending) VALUES (?, 0, ?, 0, ?, 1)", (d, tot_spent, tot_spent))

@app.route("/api/purchases/<int:purchase_id>", methods=["PUT", "POST"])
def update_purchase(purchase_id):
    data = request.get_json(force=True, silent=True) or {}
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if token != "pwa_session_auth_ok" and data.get("auth_token") != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized. Please authenticate with PIN."}), 401

    conn = get_db()
    c = conn.cursor()
    old_row = c.execute("SELECT * FROM pwa_purchases WHERE id = ?", (purchase_id,)).fetchone()
    if not old_row:
        conn.close()
        return jsonify({"success": False, "error": "Purchase record not found."}), 404

    old_date = old_row["purchase_date"]
    new_date = (data.get("date") or old_date).strip()
    product_name = (data.get("item") or old_row["product_name"]).strip()
    supplier = str(data.get("supplier", old_row["supplier"] or "")).strip()
    notes = str(data.get("notes", old_row["notes"] or "")).strip()

    try:
        qty = float(data.get("qty", old_row["qty"] or 0))
        bp = float(data.get("bp", old_row["bp"] or 0))
        sp = float(data.get("sp", old_row["sp"] or 0))
        total = float(data.get("total", old_row["total"] or 0))
        if total <= 0 and qty > 0 and bp > 0:
            total = round(qty * bp, 2)
    except (ValueError, TypeError):
        conn.close()
        return jsonify({"success": False, "error": "Invalid numerical values."}), 400

    paid_from_cash = 1 if data.get("paid_from_cash") else 0

    c.execute("""
        UPDATE pwa_purchases
        SET purchase_date = ?, product_name = ?, supplier = ?, qty = ?, bp = ?, sp = ?, total = ?, notes = ?, paid_from_cash = ?, is_pending = 1
        WHERE id = ?
    """, (new_date, product_name, supplier, qty, bp, sp, total, notes, paid_from_cash, purchase_id))

    sync_pwa_sales_stock_spent(conn, old_date)
    if new_date != old_date:
        sync_pwa_sales_stock_spent(conn, new_date)

    # Queue update for desktop sync
    payload = json.dumps({
        "id": purchase_id,
        "date": new_date,
        "old_date": old_date,
        "item": product_name,
        "supplier": supplier,
        "qty": qty,
        "bp": bp,
        "sp": sp,
        "total": total,
        "notes": notes,
        "paid_from_cash": paid_from_cash,
        "action": "update",
        "submitted_at": datetime.now().isoformat()
    })
    c.execute("""
        INSERT INTO pending_updates (update_type, payload, created_at, status)
        VALUES ('stock_edit', ?, ?, 'pending')
    """, (payload, datetime.now().isoformat()))

    conn.commit()
    conn.close()

    return jsonify({"success": True, "message": f"Purchase batch #{purchase_id} updated successfully!"})

@app.route("/api/purchases/<int:purchase_id>", methods=["DELETE"])
def delete_purchase(purchase_id):
    data = request.get_json(force=True, silent=True) or {}
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if token != "pwa_session_auth_ok" and data.get("auth_token") != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized."}), 401

    conn = get_db()
    c = conn.cursor()
    old_row = c.execute("SELECT * FROM pwa_purchases WHERE id = ?", (purchase_id,)).fetchone()
    if not old_row:
        conn.close()
        return jsonify({"success": False, "error": "Purchase not found."}), 404

    old_date = old_row["purchase_date"]
    c.execute("DELETE FROM pwa_purchases WHERE id = ?", (purchase_id,))
    sync_pwa_sales_stock_spent(conn, old_date)

    payload = json.dumps({
        "id": purchase_id,
        "action": "delete",
        "submitted_at": datetime.now().isoformat()
    })
    c.execute("""
        INSERT INTO pending_updates (update_type, payload, created_at, status)
        VALUES ('stock_delete', ?, ?, 'pending')
    """, (payload, datetime.now().isoformat()))

    conn.commit()
    conn.close()

    return jsonify({"success": True, "message": "Purchase batch deleted successfully!"})

@app.route("/api/receipts", methods=["GET"])
def get_receipts():
    conn = get_db()
    rows = conn.execute("""
        SELECT id, receipt_date, filename, image_data, title, created_at
        FROM pwa_receipt_photos
        ORDER BY receipt_date DESC, id DESC
    """).fetchall()

    sales_dates = [r[0] for r in conn.execute("SELECT DISTINCT sales_date FROM pwa_sales ORDER BY sales_date DESC LIMIT 30").fetchall()]
    conn.close()

    days_dict = {}
    for r in rows:
        d = r["receipt_date"]
        if d not in days_dict:
            days_dict[d] = []
        days_dict[d].append({
            "id": r["id"],
            "date": d,
            "filename": r["filename"],
            "image_data": r["image_data"],
            "title": r["title"] or "Receipt Photo",
            "created_at": r["created_at"]
        })

    all_dates = set(days_dict.keys())
    all_dates.add(date.today().isoformat())
    all_dates.update(sales_dates)
    sorted_dates = sorted(list(all_dates), reverse=True)

    days_list = []
    for d in sorted_dates:
        photos = days_dict.get(d, [])
        days_list.append({
            "date": d,
            "photo_count": len(photos),
            "photos": photos
        })

    return jsonify({"success": True, "days": days_list})

@app.route("/api/products", methods=["GET"])
def get_products():
    q = request.args.get("q", "").strip().lower()
    conn = get_db()
    query = """
        SELECT 
            p.id, p.name, p.category, p.bp, p.sp, p.stock,
            COALESCE(
                (SELECT pu.bp FROM pwa_purchases pu WHERE LOWER(pu.product_name) = LOWER(p.name) ORDER BY pu.purchase_date DESC, pu.id DESC LIMIT 1),
                p.bp,
                0
            ) AS last_bought_price,
            (SELECT pu.purchase_date FROM pwa_purchases pu WHERE LOWER(pu.product_name) = LOWER(p.name) ORDER BY pu.purchase_date DESC, pu.id DESC LIMIT 1) AS last_bought_date
        FROM pwa_products p
    """
    if q:
        query += """
            WHERE LOWER(p.name) LIKE ? OR LOWER(p.category) LIKE ?
            ORDER BY p.name ASC
        """
        rows = conn.execute(query, (f"%{q}%", f"%{q}%")).fetchall()
    else:
        query += " ORDER BY p.name ASC"
        rows = conn.execute(query).fetchall()
    conn.close()

    result = [
        {
            "id": r["id"],
            "name": r["name"],
            "category": r["category"] or "",
            "bp": float(r["bp"] or 0),
            "sp": float(r["sp"] or 0),
            "stock": float(r["stock"] or 0),
            "last_bought_price": float(r["last_bought_price"] or 0),
            "last_bought_date": r["last_bought_date"] or ""
        }
        for r in rows
    ]
    return jsonify({"success": True, "products": result})

# ----------------- Input / Entry APIs (Authenticated) -----------------
@app.route("/api/entry/sales", methods=["POST"])
def entry_sales():
    data = request.get_json(force=True, silent=True) or {}
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if token != "pwa_session_auth_ok" and data.get("auth_token") != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized. Please login."}), 401

    sales_date = data.get("date") or date.today().isoformat()
    try:
        cash = float(data.get("cash", 0))
        stock_spent = float(data.get("stock_spent", 0))
        mpesa = float(data.get("mpesa", 0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Cash, Stock, and M-Pesa amounts must be valid numbers."}), 400

    conn = get_db()
    c = conn.cursor()

    # Ensure stock_spent accounts for any cash purchases for this date if not already included
    pur_spent = c.execute("SELECT COALESCE(SUM(total), 0) FROM pwa_purchases WHERE purchase_date = ? AND paid_from_cash = 1", (sales_date,)).fetchone()[0]
    pur_spent = float(pur_spent or 0)
    if pur_spent > 0 and stock_spent == 0:
        stock_spent = pur_spent

    total = cash + stock_spent + mpesa

    # Check if a sale record already exists for this date
    existing = c.execute("SELECT id FROM pwa_sales WHERE sales_date = ?", (sales_date,)).fetchone()
    if existing:
        c.execute("""
            UPDATE pwa_sales
            SET cash = ?, stock_spent = ?, mpesa = ?, total = ?, is_pending = 1
            WHERE id = ?
        """, (cash, stock_spent, mpesa, total, existing["id"]))
        sale_id = existing["id"]
    else:
        c.execute("""
            INSERT INTO pwa_sales (sales_date, cash, stock_spent, mpesa, total, is_pending)
            VALUES (?, ?, ?, ?, ?, 1)
        """, (sales_date, cash, stock_spent, mpesa, total))
        sale_id = c.lastrowid

    # Queue in pending_updates for desktop app sync
    payload = json.dumps({
        "date": sales_date,
        "cash": cash,
        "stock_spent": stock_spent,
        "mpesa": mpesa,
        "total": total,
        "submitted_at": datetime.now().isoformat()
    })
    c.execute("""
        INSERT INTO pending_updates (update_type, payload, created_at, status)
        VALUES ('sales', ?, ?, 'pending')
    """, (payload, datetime.now().isoformat()))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "sale_id": sale_id,
        "total": total,
        "message": f"Daily sales for {sales_date} saved successfully and queued for desktop sync."
    })

@app.route("/api/entry/stock", methods=["POST"])
def entry_stock():
    data = request.get_json(force=True, silent=True) or {}
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if token != "pwa_session_auth_ok" and data.get("auth_token") != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized. Please login."}), 401

    purchase_date = data.get("date") or date.today().isoformat()
    product_name = str(data.get("item", "")).strip()
    if not product_name:
        return jsonify({"success": False, "error": "Product name is required."}), 400

    supplier = str(data.get("supplier", "")).strip()
    notes = str(data.get("notes", "")).strip()

    try:
        qty = float(data.get("qty", 0))
        bp = float(data.get("bp", 0))
        sp = float(data.get("sp", 0))
        total = float(data.get("total", 0))
        if total <= 0:
            total = round(qty * bp, 2)
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Quantities and prices must be numeric."}), 400

    paid_from_cash = 1 if data.get("paid_from_cash") else 0

    conn = get_db()
    c = conn.cursor()

    # Insert into pwa_purchases
    c.execute("""
        INSERT INTO pwa_purchases (purchase_date, product_name, supplier, qty, bp, sp, total, notes, paid_from_cash, is_pending)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
    """, (purchase_date, product_name, supplier, qty, bp, sp, total, notes, paid_from_cash))
    purchase_id = c.lastrowid

    # If paid from cash, auto-update daily sales stock_spent and total for that date
    if paid_from_cash:
        tot_spent = c.execute("SELECT COALESCE(SUM(total), 0) FROM pwa_purchases WHERE purchase_date = ? AND paid_from_cash = 1", (purchase_date,)).fetchone()[0]
        tot_spent = float(tot_spent or 0)
        sale_rec = c.execute("SELECT id, cash, mpesa FROM pwa_sales WHERE sales_date = ?", (purchase_date,)).fetchone()
        if sale_rec:
            new_tot = float(sale_rec["cash"] or 0) + tot_spent + float(sale_rec["mpesa"] or 0)
            c.execute("UPDATE pwa_sales SET stock_spent = ?, total = ?, is_pending = 1 WHERE id = ?", (tot_spent, new_tot, sale_rec["id"]))
        else:
            c.execute("INSERT INTO pwa_sales (sales_date, cash, stock_spent, mpesa, total, is_pending) VALUES (?, 0, ?, 0, ?, 1)", (purchase_date, tot_spent, tot_spent))

    # Update or add into pwa_products
    prod_row = c.execute("SELECT id, stock FROM pwa_products WHERE name = ?", (product_name,)).fetchone()
    if prod_row:
        new_stock = (prod_row["stock"] or 0) + qty
        c.execute("""
            UPDATE pwa_products 
            SET bp = ?, sp = CASE WHEN ? > 0 THEN ? ELSE sp END, stock = ?
            WHERE id = ?
        """, (bp, sp, sp, new_stock, prod_row["id"]))
    else:
        c.execute("""
            INSERT INTO pwa_products (name, category, bp, sp, stock)
            VALUES (?, 'Inbound', ?, ?, ?)
        """, (product_name, bp, sp, qty))

    # Queue for desktop sync
    payload = json.dumps({
        "date": purchase_date,
        "item": product_name,
        "supplier": supplier,
        "qty": qty,
        "bp": bp,
        "sp": sp,
        "total": total,
        "notes": notes,
        "paid_from_cash": paid_from_cash,
        "submitted_at": datetime.now().isoformat()
    })
    c.execute("""
        INSERT INTO pending_updates (update_type, payload, created_at, status)
        VALUES ('stock', ?, ?, 'pending')
    """, (payload, datetime.now().isoformat()))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "purchase_id": purchase_id,
        "message": f"Stock entry for '{product_name}' saved and queued for desktop sync."
    })

@app.route("/api/entry/product", methods=["POST"])
def entry_product():
    data = request.get_json(force=True, silent=True) or {}
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if token != "pwa_session_auth_ok" and data.get("auth_token") != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized. Please login."}), 401

    name = str(data.get("name", "")).strip()
    if not name:
        return jsonify({"success": False, "error": "Product name is required."}), 400

    category = str(data.get("category", "")).strip() or "General"
    try:
        pack_size = int(data.get("pack_size", 1)) or 1
        stock = float(data.get("stock", 0))
        cost_of_good = float(data.get("cost_of_good", 0))
        bp = float(data.get("bp", 0))
        sp = float(data.get("sp", 0))
        reorder_level = float(data.get("reorder_level", 5))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid numerical values."}), 400

    # Auto-calculate BP or cost_of_good if one is missing
    if bp <= 0 and stock > 0 and cost_of_good > 0:
        bp = round(cost_of_good / stock, 2)
    elif cost_of_good <= 0 and stock > 0 and bp > 0:
        cost_of_good = round(stock * bp, 2)

    conn = get_db()
    c = conn.cursor()

    # Insert or update in pwa_products
    c.execute("""
        INSERT INTO pwa_products (name, category, bp, sp, stock)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            category = excluded.category,
            bp = excluded.bp,
            sp = excluded.sp,
            stock = excluded.stock
    """, (name, category, bp, sp, stock))
    prod_id = c.lastrowid

    paid_from_cash = 1 if data.get("paid_from_cash") else 0
    purchase_date = (data.get("date") or data.get("purchase_date") or date.today().isoformat()).strip()

    # If initial stock is positive, record in pwa_purchases as Initial Inventory
    if stock > 0 and (bp > 0 or cost_of_good > 0):
        c.execute("""
            INSERT INTO pwa_purchases (purchase_date, product_name, supplier, qty, bp, sp, total, notes, paid_from_cash, is_pending)
            VALUES (?, ?, 'Initial Inventory', ?, ?, ?, ?, 'Initial stock via PWA', ?, 1)
        """, (purchase_date, name, stock, bp, sp, cost_of_good, paid_from_cash))

        # If paid from cash, auto-update daily sales for purchase_date
        if paid_from_cash:
            tot_spent = c.execute("SELECT COALESCE(SUM(total), 0) FROM pwa_purchases WHERE purchase_date = ? AND paid_from_cash = 1", (purchase_date,)).fetchone()[0]
            tot_spent = float(tot_spent or 0)
            sale_rec = c.execute("SELECT id, cash, mpesa FROM pwa_sales WHERE sales_date = ?", (purchase_date,)).fetchone()
            if sale_rec:
                new_tot = float(sale_rec["cash"] or 0) + tot_spent + float(sale_rec["mpesa"] or 0)
                c.execute("UPDATE pwa_sales SET stock_spent = ?, total = ?, is_pending = 1 WHERE id = ?", (tot_spent, new_tot, sale_rec["id"]))
            else:
                c.execute("INSERT INTO pwa_sales (sales_date, cash, stock_spent, mpesa, total, is_pending) VALUES (?, 0, ?, 0, ?, 1)", (purchase_date, tot_spent, tot_spent))

    # Queue in pending_updates for desktop synchronization
    payload = json.dumps({
        "name": name,
        "item": name,
        "category": category,
        "pack_size": pack_size,
        "stock": stock,
        "qty": stock,
        "cost_of_good": cost_of_good,
        "total": cost_of_good,
        "bp": bp,
        "sp": sp,
        "reorder_level": reorder_level,
        "paid_from_cash": paid_from_cash,
        "supplier": "Initial Inventory",
        "notes": "Added via PWA Mobile",
        "date": purchase_date,
        "submitted_at": datetime.now().isoformat()
    })
    c.execute("""
        INSERT INTO pending_updates (update_type, payload, created_at, status)
        VALUES ('product', ?, ?, 'pending')
    """, (payload, datetime.now().isoformat()))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "product_id": prod_id,
        "name": name,
        "category": category,
        "bp": bp,
        "sp": sp,
        "stock": stock,
        "cost_of_good": cost_of_good,
        "message": f"Product '{name}' added successfully and queued for desktop sync."
    })

@app.route("/api/entry/receipt", methods=["POST"])
def entry_receipt():
    data = request.get_json(force=True, silent=True) or {}
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if token != "pwa_session_auth_ok" and data.get("auth_token") != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized. Please authenticate with your PIN."}), 401

    receipt_date = (data.get("date") or date.today().isoformat()).strip()
    image_data = data.get("image_data") or ""
    filename = (data.get("filename") or f"receipt_{int(datetime.now().timestamp())}.jpg").strip()
    title = (data.get("title") or "Receipt Photo").strip()

    if not image_data:
        return jsonify({"success": False, "error": "Please attach a photo of the receipt."}), 400

    conn = get_db()
    c = conn.cursor()
    c.execute("""
        INSERT INTO pwa_receipt_photos (receipt_date, filename, image_data, title, created_at, is_pending)
        VALUES (?, ?, ?, ?, ?, 1)
    """, (receipt_date, filename, image_data, title, datetime.now().isoformat()))
    photo_id = c.lastrowid

    # Queue for desktop sync
    payload = json.dumps({
        "id": photo_id,
        "date": receipt_date,
        "filename": filename,
        "image_data": image_data,
        "title": title,
        "submitted_at": datetime.now().isoformat()
    })
    c.execute("""
        INSERT INTO pending_updates (update_type, payload, created_at, status)
        VALUES ('receipt_photo', ?, ?, 'pending')
    """, (payload, datetime.now().isoformat()))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Receipt photo recorded successfully!",
        "id": photo_id,
        "date": receipt_date
    })

@app.route("/api/entry/receipt-photo/<int:photo_id>", methods=["DELETE", "POST"])
def delete_receipt_photo(photo_id):
    data = request.get_json(force=True, silent=True) or {}
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if token != "pwa_session_auth_ok" and data.get("auth_token") != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized."}), 401
    conn = get_db()
    conn.execute("DELETE FROM pwa_receipt_photos WHERE id = ?", (photo_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Photo deleted successfully."})

# ----------------- Collected Money APIs -----------------
@app.route("/api/collected-money", methods=["GET"])
def get_collected_money():
    start_date = (request.args.get("start_date") or "2026-10-26").strip()
    end_date = (request.args.get("end_date") or date.today().isoformat()).strip()

    conn = get_db()
    rows = conn.execute("""
        SELECT id, deposit_date, cash_collected, mpesa_sales, total_collected, notes, is_pending, created_at
        FROM pwa_collected_money
        WHERE deposit_date >= ? AND deposit_date <= ?
        ORDER BY deposit_date DESC, id DESC
    """, (start_date, end_date)).fetchall()

    tot_collected = conn.execute("""
        SELECT COALESCE(SUM(total_collected), 0)
        FROM pwa_collected_money
        WHERE deposit_date >= ? AND deposit_date <= ?
    """, (start_date, end_date)).fetchone()[0] or 0.0

    tot_stock_used = conn.execute("""
        SELECT COALESCE(SUM(total), 0)
        FROM pwa_purchases
        WHERE COALESCE(paid_from_cash, 0) = 0
          AND purchase_date >= ? AND purchase_date <= ?
    """, (start_date, end_date)).fetchone()[0] or 0.0

    remaining_balance = float(tot_collected) - float(tot_stock_used)
    conn.close()

    records = [
        {
            "id": r["id"],
            "date": r["deposit_date"],
            "cash_collected": float(r["cash_collected"] or 0),
            "mpesa_sales": float(r["mpesa_sales"] or 0),
            "total_collected": float(r["total_collected"] or 0),
            "notes": r["notes"] or "",
            "is_pending": bool(r["is_pending"]),
            "created_at": r["created_at"]
        }
        for r in rows
    ]

    return jsonify({
        "success": True,
        "records": records,
        "total_collected": float(tot_collected),
        "total_stock_used": float(tot_stock_used),
        "remaining_balance": float(remaining_balance),
        "start_date": start_date,
        "end_date": end_date
    })

@app.route("/api/entry/collected-money", methods=["POST"])
def entry_collected_money():
    data = request.get_json(force=True, silent=True) or {}
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if token != "pwa_session_auth_ok" and data.get("auth_token") != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized. Please authenticate with your PIN."}), 401

    deposit_date = (data.get("date") or date.today().isoformat()).strip()
    try:
        cash_collected = float(data.get("cash_collected", 0) or 0)
        mpesa_sales = float(data.get("mpesa_sales", 0) or 0)
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Cash and M-Pesa amounts must be valid numbers."}), 400

    total_collected = float(data.get("total_collected", cash_collected + mpesa_sales) or (cash_collected + mpesa_sales))
    notes = str(data.get("notes", "")).strip()

    conn = get_db()
    c = conn.cursor()

    existing = c.execute("SELECT id FROM pwa_collected_money WHERE deposit_date = ?", (deposit_date,)).fetchone()
    now_str = datetime.now().isoformat()
    if existing:
        c.execute("""
            UPDATE pwa_collected_money
            SET cash_collected = ?, mpesa_sales = ?, total_collected = ?, notes = ?, is_pending = 1
            WHERE id = ?
        """, (cash_collected, mpesa_sales, total_collected, notes, existing["id"]))
        rec_id = existing["id"]
    else:
        c.execute("""
            INSERT INTO pwa_collected_money (deposit_date, cash_collected, mpesa_sales, total_collected, notes, is_pending, created_at)
            VALUES (?, ?, ?, ?, ?, 1, ?)
        """, (deposit_date, cash_collected, mpesa_sales, total_collected, notes, now_str))
        rec_id = c.lastrowid

    # Queue for desktop sync
    payload = json.dumps({
        "id": rec_id,
        "date": deposit_date,
        "cash_collected": cash_collected,
        "mpesa_sales": mpesa_sales,
        "total_collected": total_collected,
        "notes": notes,
        "submitted_at": now_str
    })
    c.execute("""
        INSERT INTO pending_updates (update_type, payload, created_at, status)
        VALUES ('collected_money', ?, ?, 'pending')
    """, (payload, now_str))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": f"Collected money for {deposit_date} saved successfully!",
        "record_id": rec_id,
        "total_collected": total_collected
    })

@app.route("/api/entry/collected-money/<int:rec_id>", methods=["DELETE", "POST"])
def delete_collected_money(rec_id):
    data = request.get_json(force=True, silent=True) or {}
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if token != "pwa_session_auth_ok" and data.get("auth_token") != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized."}), 401
    conn = get_db()
    conn.execute("DELETE FROM pwa_collected_money WHERE id = ?", (rec_id,))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Record deleted successfully."})

# ----------------- Desktop App Sync Endpoints -----------------
def verify_sync_token():
    expected = get_setting("sync_token", DEFAULT_SYNC_TOKEN)
    provided = request.headers.get("X-Sync-Token") or request.args.get("token")
    return bool(provided and provided == expected)

@app.route("/api/sync/pull", methods=["GET"])
def sync_pull():
    if not verify_sync_token():
        return jsonify({"success": False, "error": "Invalid or missing X-Sync-Token."}), 403

    conn = get_db()
    rows = conn.execute("""
        SELECT id, update_type, payload, created_at
        FROM pending_updates
        WHERE status = 'pending'
        ORDER BY id ASC
    """).fetchall()
    conn.close()

    items = []
    for r in rows:
        try:
            payload_obj = json.loads(r["payload"])
        except Exception:
            payload_obj = {}
        items.append({
            "id": r["id"],
            "type": r["update_type"],
            "created_at": r["created_at"],
            "data": payload_obj
        })

    return jsonify({"success": True, "pending_count": len(items), "items": items})

@app.route("/api/sync/ack", methods=["POST"])
def sync_ack():
    if not verify_sync_token():
        return jsonify({"success": False, "error": "Invalid or missing X-Sync-Token."}), 403

    data = request.get_json(force=True, silent=True) or {}
    ids = data.get("ids", [])
    if not ids:
        return jsonify({"success": True, "updated": 0})

    conn = get_db()
    placeholders = ",".join("?" for _ in ids)
    conn.execute(f"UPDATE pending_updates SET status = 'synced' WHERE id IN ({placeholders})", ids)
    # Also mark is_pending = 0 on sales and purchases
    conn.execute("UPDATE pwa_sales SET is_pending = 0")
    conn.execute("UPDATE pwa_purchases SET is_pending = 0")
    conn.commit()
    conn.close()

    return jsonify({"success": True, "updated": len(ids)})

@app.route("/api/sync/push", methods=["POST"])
def sync_push():
    if not verify_sync_token():
        return jsonify({"success": False, "error": "Invalid or missing X-Sync-Token."}), 403

    data = request.get_json(force=True, silent=True) or {}
    products = data.get("products", [])
    sales = data.get("sales", [])
    purchases = data.get("purchases", [])

    conn = get_db()
    c = conn.cursor()

    try:
        conn.execute("BEGIN TRANSACTION")

        if products:
            prod_rows = [
                (
                    p.get("id"),
                    (p.get("name") or "").strip(),
                    p.get("category", "") or "",
                    float(p.get("bp") or 0),
                    float(p.get("sp") or 0),
                    float(p.get("stock") or 0)
                )
                for p in products if (p.get("name") or "").strip()
            ]
            c.executemany("""
                INSERT OR REPLACE INTO pwa_products (id, name, category, bp, sp, stock)
                VALUES (?, ?, ?, ?, ?, ?)
            """, prod_rows)

        if sales:
            sales_rows = [
                (
                    s.get("date"),
                    float(s.get("cash") or 0),
                    float(s.get("stock_spent") or 0),
                    float(s.get("mpesa") or 0),
                    float(s.get("total") or 0)
                )
                for s in sales if s.get("date")
            ]
            c.executemany("""
                INSERT OR REPLACE INTO pwa_sales (sales_date, cash, stock_spent, mpesa, total, is_pending)
                VALUES (?, ?, ?, ?, ?, 0)
            """, sales_rows)

        if purchases:
            purchases_rows = [
                (
                    pu.get("id"),
                    pu.get("date"),
                    pu.get("item") or "",
                    pu.get("supplier", "") or "",
                    float(pu.get("qty") or 0),
                    float(pu.get("bp") or 0),
                    float(pu.get("sp") or 0),
                    float(pu.get("total") or 0),
                    pu.get("receipt", "") or "",
                    pu.get("notes", "") or "",
                    int(pu.get("paid_from_cash") or 0)
                )
                for pu in purchases if pu.get("id") is not None
            ]
            c.executemany("""
                INSERT OR REPLACE INTO pwa_purchases (id, purchase_date, product_name, supplier, qty, bp, sp, total, receipt, notes, paid_from_cash, is_pending)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """, purchases_rows)

        collected_money = data.get("collected_money", [])
        if collected_money:
            cm_rows = [
                (
                    cm.get("date"),
                    float(cm.get("cash_collected") or 0),
                    float(cm.get("mpesa_sales") or 0),
                    float(cm.get("total_collected") or 0),
                    cm.get("notes", "") or "",
                    datetime.now().isoformat()
                )
                for cm in collected_money if cm.get("date")
            ]
            c.executemany("""
                INSERT OR REPLACE INTO pwa_collected_money (deposit_date, cash_collected, mpesa_sales, total_collected, notes, is_pending, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
            """, cm_rows)

        conn.commit()
    except Exception as err:
        conn.rollback()
        conn.close()
        return jsonify({"success": False, "error": f"Database error during sync: {str(err)}"}), 500

    conn.close()

    return jsonify({
        "success": True,
        "message": f"Successfully synced {len(products)} products, {len(sales)} sales, and {len(purchases)} purchases to PWA Cloud."
    })

@app.route("/api/version", methods=["GET"])
@app.route("/api/app/version", methods=["GET"])
def get_app_version():
    """Provides current application version and release changelog for desktop & PWA updates."""
    app_js = STATIC_DIR / "app.js"
    style_css = STATIC_DIR / "style.css"
    index_html = STATIC_DIR / "index.html"

    js_mtime = int(app_js.stat().st_mtime) if app_js.exists() else 0
    css_mtime = int(style_css.stat().st_mtime) if style_css.exists() else 0
    html_mtime = int(index_html.stat().st_mtime) if index_html.exists() else 0

    return jsonify({
        "success": True,
        "version": "1.0.0",
        "release_date": "2026-11-28",
        "whats_new": [
            "Native Windows Hello & Biometric Fingerprint authentication",
            "Computer-local user registration & secure hashed authentication",
            "Dedicated Software Update Center tab with remote changelog checking",
            "Branded 720x720 hovering splash loading screen on startup",
            "Centralized config.json for PythonAnywhere backend endpoints",
            "Responsive multi-device viewport design with zero horizontal scrolling"
        ],
        "updated_at": max(js_mtime, css_mtime, html_mtime),
        "server_time": datetime.now().isoformat()
    })

_PROCESSED_BATCH_IDS = set()


@app.route("/api/receipts/scan", methods=["POST"])
def scan_receipt():
    """Accepts a receipt image (multipart or base64), runs AI OCR, and matches against inventory."""
    import base64
    from receipt_ocr import validate_and_optimize_image, extract_receipt_with_ai, match_products

    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if not token and request.is_json:
        token = (request.get_json(silent=True) or {}).get("auth_token", "")
    if token != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized. Please login."}), 401

    raw_bytes = b""
    filename = "receipt.jpg"
    if "image" in request.files:
        f = request.files["image"]
        filename = f.filename or "receipt.jpg"
        raw_bytes = f.read()
    elif request.is_json:
        payload = request.get_json(silent=True) or {}
        b64 = str(payload.get("image_base64", ""))
        if "," in b64:
            b64 = b64.split(",", 1)[1]
        filename = str(payload.get("filename", "receipt.jpg"))
        try:
            raw_bytes = base64.b64decode(b64)
        except Exception:
            return jsonify({"success": False, "error": "Invalid base64 image data."}), 400
    else:
        return jsonify({"success": False, "error": "No receipt image provided."}), 400

    opt_bytes, mime_type, err = validate_and_optimize_image(raw_bytes, filename)
    if err:
        return jsonify({"success": False, "error": err}), 400

    parsed, ai_err = extract_receipt_with_ai(opt_bytes, mime_type)
    if ai_err:
        return jsonify({"success": False, "error": ai_err}), 502

    conn = get_db()
    db_products = [dict(r) for r in conn.execute("SELECT id, name, category, bp, sp, stock FROM pwa_products ORDER BY name ASC").fetchall()]
    conn.close()

    matched_items = match_products(parsed.get("items", []), db_products)
    calc_total = round(sum(float(i.get("total") or 0) for i in matched_items), 2)
    receipt_total = float(parsed.get("receipt_total") or 0)

    return jsonify({
        "success": True,
        "supplier": str(parsed.get("supplier") or "").strip(),
        "purchase_date": str(parsed.get("purchase_date") or "").strip() or date.today().isoformat(),
        "receipt_total": receipt_total,
        "calculated_total": calc_total,
        "discrepancy": round(calc_total - receipt_total, 2) if receipt_total > 0 else 0.0,
        "items": matched_items,
    })


@app.route("/api/purchases/batch", methods=["POST"])
def entry_stock_batch():
    """Saves multiple reviewed receipt purchase items atomically with duplicate-submission guard."""
    data = request.get_json(force=True, silent=True) or {}
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    if token != "pwa_session_auth_ok" and data.get("auth_token") != "pwa_session_auth_ok":
        return jsonify({"success": False, "error": "Unauthorized. Please login."}), 401

    sub_id = str(data.get("submission_id", "")).strip()
    if sub_id:
        if sub_id in _PROCESSED_BATCH_IDS:
            return jsonify({"success": False, "error": "Duplicate submission prevented."}), 409
        _PROCESSED_BATCH_IDS.add(sub_id)

    items = data.get("items") or []
    if not items:
        return jsonify({"success": False, "error": "No purchase items to save."}), 400

    purchase_date = str(data.get("date") or date.today().isoformat()).strip()
    supplier = str(data.get("supplier") or "").strip()
    paid_from_cash = 1 if data.get("paid_from_cash") else 0

    conn = get_db()
    c = conn.cursor()
    saved_count = 0
    for item in items:
        product_name = str(item.get("product_name", "")).strip()
        if not product_name:
            continue
        qty = float(item.get("qty") or 0)
        bp = float(item.get("bp") or 0)
        sp = float(item.get("sp") or 0)
        total = float(item.get("total") or round(qty * bp, 2))
        notes = str(item.get("notes") or "Scanned Receipt").strip()

        c.execute("""
            INSERT INTO pwa_purchases (purchase_date, product_name, supplier, qty, bp, sp, total, notes, paid_from_cash, is_pending)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """, (purchase_date, product_name, supplier, qty, bp, sp, total, notes, paid_from_cash))

        prod_row = c.execute("SELECT id, stock, sp FROM pwa_products WHERE LOWER(name) = LOWER(?)", (product_name,)).fetchone()
        if prod_row:
            new_stock = float(prod_row["stock"] or 0) + qty
            new_sp = sp if sp > 0 else float(prod_row["sp"] or 0)
            c.execute("UPDATE pwa_products SET stock = ?, bp = ?, sp = ?, is_pending = 1 WHERE id = ?", (new_stock, bp, new_sp, prod_row["id"]))
        else:
            c.execute("INSERT INTO pwa_products (name, category, bp, sp, stock, is_pending) VALUES (?, 'General', ?, ?, ?, 1)", (product_name, bp, sp, qty))
        saved_count += 1

    if paid_from_cash:
        sync_pwa_sales_stock_spent(conn, purchase_date)

    conn.commit()
    conn.close()
    return jsonify({"success": True, "saved_count": saved_count})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"Starting Neema Shop PWA Cloud Server on http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=True)
