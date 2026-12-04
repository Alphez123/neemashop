import json
import sqlite3
import urllib.request
import urllib.error
from datetime import datetime, date
from pathlib import Path

DEFAULT_SERVER_URL = "http://localhost:5000"
DEFAULT_SYNC_TOKEN = "neema_secret_token_789"

def normalize_server_url(server_url: str) -> str:
    """Validates and normalizes an HTTP(S) PWA server URL; returns '' for local file paths."""
    raw = str(server_url or "").strip().rstrip("/")
    if not raw:
        return ""
    low = raw.lower()
    if low.startswith("http://") or low.startswith("https://"):
        return raw
    return ""

def test_connection(server_url=DEFAULT_SERVER_URL):
    """Pings the cloud server to verify connectivity and health."""
    clean_url = normalize_server_url(server_url)
    if not clean_url:
        return False, f"Invalid PWA server URL '{server_url}'. Configure an http:// or https:// URL."
    try:
        url = clean_url + "/api/summary"
        req = urllib.request.Request(url, headers={"User-Agent": "NeemaShopDesktop/1.0"})
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return True, data
            return False, f"HTTP Status {resp.status}"
    except Exception as e:
        return False, str(e)

def push_desktop_to_pwa(db_path, server_url=DEFAULT_SERVER_URL, sync_token=DEFAULT_SYNC_TOKEN):
    """
    Pushes specific store information from local desktop database to the PWA Cloud:
    - Products catalog (Name, Category, BP, SP, Current Stock)
    - Daily Sales records (Date, Cash, MPesa, Total)
    - Purchase history
    """
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    # 1. Fetch specific products info
    prods = conn.execute("""
        SELECT id, name, category, bp, sp, stock
        FROM products
        ORDER BY name ASC
    """).fetchall()

    products_payload = [
        {
            "id": p["id"],
            "name": p["name"],
            "category": p["category"] or "",
            "bp": float(p["bp"] or 0),
            "sp": float(p["sp"] or 0),
            "stock": float(p["stock"] or 0)
        }
        for p in prods
    ]

    # 2. Fetch daily sales
    sales = conn.execute("""
        SELECT sales_date, cash, COALESCE(stock_spent, 0) as stock_spent, mpesa, total
        FROM daily_sales
        ORDER BY sales_date ASC
    """).fetchall()

    sales_payload = [
        {
            "date": s["sales_date"],
            "cash": float(s["cash"] or 0),
            "stock_spent": float(s["stock_spent"] or 0),
            "mpesa": float(s["mpesa"] or 0),
            "total": float(s["total"] or 0)
        }
        for s in sales
    ]

    # 3. Fetch recent purchases
    purchases = conn.execute("""
        SELECT pu.id, pu.purchase_date, p.name AS item_name, pu.supplier, pu.qty, pu.bp, pu.total, pu.notes, pu.receipt, p.sp,
               COALESCE(pu.paid_from_cash, 0) AS paid_from_cash
        FROM purchases pu
        JOIN products p ON pu.product_id = p.id
        ORDER BY pu.purchase_date ASC
    """).fetchall()

    purchases_payload = [
        {
            "id": pu["id"],
            "date": pu["purchase_date"],
            "item": pu["item_name"],
            "supplier": pu["supplier"] or "",
            "qty": float(pu["qty"] or 0),
            "bp": float(pu["bp"] or 0),
            "sp": float(pu["sp"] or 0),
            "total": float(pu["total"] or 0),
            "receipt": pu["receipt"] or "",
            "notes": pu["notes"] or "",
            "paid_from_cash": int(pu["paid_from_cash"] or 0)
        }
        for pu in purchases
    ]

    # 4. Fetch collected money
    cm_records = conn.execute("""
        SELECT deposit_date, cash_collected, mpesa_sales, total_collected, notes
        FROM collected_money
        ORDER BY deposit_date ASC
    """).fetchall()

    cm_payload = [
        {
            "date": cm["deposit_date"],
            "cash_collected": float(cm["cash_collected"] or 0),
            "mpesa_sales": float(cm["mpesa_sales"] or 0),
            "total_collected": float(cm["total_collected"] or 0),
            "notes": cm["notes"] or ""
        }
        for cm in cm_records
    ]

    conn.close()

    payload = {
        "products": products_payload,
        "sales": sales_payload,
        "purchases": purchases_payload,
        "collected_money": cm_payload,
        "pushed_at": datetime.now().isoformat()
    }

    clean_url = normalize_server_url(server_url)
    if not clean_url:
        return False, f"Invalid PWA server URL '{server_url}'. Configure your https://...pythonanywhere.com or http://localhost:5000 URL."

    url = clean_url + "/api/sync/push"
    data_bytes = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data_bytes,
        headers={
            "Content-Type": "application/json",
            "X-Sync-Token": sync_token,
            "User-Agent": "NeemaShopDesktop/1.0"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=25.0) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
            return True, res_data.get("message", "Sync push completed successfully.")
    except urllib.error.HTTPError as e:
        try:
            err_body = json.loads(e.read().decode("utf-8"))
            err_msg = err_body.get("error") or err_body.get("message") or str(e)
        except Exception:
            err_msg = str(e)
        return False, f"Failed to push to PWA: {err_msg}"
    except Exception as e:
        return False, f"Failed to push to PWA: {e}"

def pull_pending_from_pwa(server_url=DEFAULT_SERVER_URL, sync_token=DEFAULT_SYNC_TOKEN):
    """Pulls all pending submissions made from mobile / PWA waiting to be merged into desktop."""
    clean_url = normalize_server_url(server_url)
    if not clean_url:
        return False, f"Invalid PWA server URL '{server_url}'. Configure an http:// or https:// URL."

    url = clean_url + "/api/sync/pull"
    req = urllib.request.Request(
        url,
        headers={
            "X-Sync-Token": sync_token,
            "User-Agent": "NeemaShopDesktop/1.0"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=20.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("success"):
                return True, data.get("items", [])
            return False, data.get("error", "Failed to retrieve pending updates.")
    except urllib.error.HTTPError as e:
        try:
            err_body = json.loads(e.read().decode("utf-8"))
            err_msg = err_body.get("error") or err_body.get("message") or str(e)
        except Exception:
            err_msg = str(e)
        return False, f"Failed to connect to PWA: {err_msg}"
    except Exception as e:
        return False, f"Failed to connect to PWA: {e}"

def apply_pwa_updates_to_desktop(db_path, updates, server_url=DEFAULT_SERVER_URL, sync_token=DEFAULT_SYNC_TOKEN):
    """
    Applies updates recorded on mobile PWA into local desktop SQLite database:
    - Daily Sales: Inserts or updates daily_sales table
    - Stock: Inserts into purchases table and increments product stock
    Then sends acknowledgement to the cloud so records are marked 'synced'.
    """
    if not updates:
        return True, 0, "No pending updates to apply."

    conn = sqlite3.connect(db_path, timeout=30.0)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    applied_ids = []
    sales_applied = 0
    stock_applied = 0

    try:
        for item in updates:
            up_id = item["id"]
            up_type = item["type"]
            data = item.get("data", {})

            if up_type == "sales":
                s_date = data.get("date")
                cash = float(data.get("cash", 0))
                stock_spent = float(data.get("stock_spent", 0))
                mpesa = float(data.get("mpesa", 0))
                pur_spent = c.execute("SELECT COALESCE(SUM(total), 0) FROM purchases WHERE purchase_date=? AND paid_from_cash=1", (s_date,)).fetchone()[0]
                if pur_spent > 0 and stock_spent == 0:
                    stock_spent = float(pur_spent)
                    total = cash + stock_spent + mpesa
                else:
                    total = float(data.get("total", cash + stock_spent + mpesa))
                if total != cash + stock_spent + mpesa and (cash + stock_spent + mpesa) > 0:
                    total = cash + stock_spent + mpesa

                # Insert or update in daily_sales
                c.execute("""
                    INSERT INTO daily_sales (sales_date, cash, stock_spent, mpesa, total)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(sales_date) DO UPDATE SET
                        cash = excluded.cash,
                        stock_spent = excluded.stock_spent,
                        mpesa = excluded.mpesa,
                        total = excluded.total
                """, (s_date, cash, stock_spent, mpesa, total))
                sales_applied += 1
                applied_ids.append(up_id)

            elif up_type in ("stock", "product", "new_product"):
                p_date = data.get("date") or date.today().isoformat()
                item_name = (data.get("name") or data.get("item") or "").strip()
                category = (data.get("category") or "Inbound").strip()
                pack_size = int(data.get("pack_size", 1)) or 1
                reorder_level = float(data.get("reorder_level", 5))
                supplier = (data.get("supplier") or "Initial Inventory").strip()
                qty = float(data.get("stock", data.get("qty", 0)) or 0)
                bp = float(data.get("bp", 0))
                sp = float(data.get("sp", 0))
                total = float(data.get("cost_of_good", data.get("total", qty * bp)) or (qty * bp))
                notes = data.get("notes", "")

                if not item_name:
                    continue

                # Find or create product
                prod_row = c.execute("SELECT id, stock, bp, sp FROM products WHERE name = ?", (item_name,)).fetchone()
                if prod_row:
                    pid = prod_row[0]
                    new_stock = (prod_row[1] or 0) + qty
                    c.execute("""
                        UPDATE products
                        SET stock = ?, bp = ?, sp = CASE WHEN ? > 0 THEN ? ELSE sp END,
                            category = CASE WHEN ? != 'Inbound' THEN ? ELSE category END
                        WHERE id = ?
                    """, (new_stock, bp, sp, sp, category, category, pid))
                else:
                    cur = c.execute("""
                        INSERT INTO products (name, category, bp, sp, stock, pack_size, reorder_level, notes)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (item_name, category, bp, sp, qty, pack_size, reorder_level, f"Added via PWA Mobile: {notes}".strip()))
                    pid = cur.lastrowid

                # Insert into purchases if quantity or cost was provided
                paid_from_cash = 1 if data.get("paid_from_cash") else 0
                if qty > 0 or total > 0:
                    c.execute("""
                        INSERT INTO purchases (purchase_date, product_id, supplier, qty, bp, total, receipt, notes, paid_from_cash)
                        VALUES (?, ?, ?, ?, ?, ?, '', ?, ?)
                    """, (p_date, pid, supplier, qty, bp, total, f"PWA Mobile: {notes}".strip(), paid_from_cash))
                    if paid_from_cash:
                        rec = c.execute("SELECT cash, mpesa FROM daily_sales WHERE sales_date = ?", (p_date,)).fetchone()
                        tot_spent = c.execute("SELECT COALESCE(SUM(total), 0) FROM purchases WHERE purchase_date=? AND paid_from_cash=1", (p_date,)).fetchone()[0]
                        tot_spent = float(tot_spent or 0)
                        if rec:
                            new_tot = float(rec["cash"] or 0) + tot_spent + float(rec["mpesa"] or 0)
                            c.execute("UPDATE daily_sales SET stock_spent=?, total=? WHERE sales_date=?", (tot_spent, new_tot, p_date))
                        else:
                            c.execute("INSERT INTO daily_sales (sales_date, cash, stock_spent, mpesa, total) VALUES (?, 0, ?, 0, ?)", (p_date, tot_spent, tot_spent))
                stock_applied += 1
                applied_ids.append(up_id)

            elif up_type == "receipt":
                p_date = data.get("date") or date.today().isoformat()
                receipt_no = (data.get("receipt") or "").strip()
                supplier = (data.get("supplier") or "").strip()
                notes = (data.get("notes") or "").strip()
                items = data.get("items", [])

                for itm in items:
                    item_name = (itm.get("name") or itm.get("item") or itm.get("product_name") or "").strip()
                    if not item_name:
                        continue
                    qty = float(itm.get("qty", 0))
                    bp = float(itm.get("bp", 0))
                    sp = float(itm.get("sp", 0))
                    total = float(itm.get("total", qty * bp))
                    if total <= 0:
                        total = qty * bp
                    item_note = (itm.get("notes") or notes or "").strip()

                    # Find or create product
                    prod_row = c.execute("SELECT id, stock FROM products WHERE name = ?", (item_name,)).fetchone()
                    if prod_row:
                        pid = prod_row[0]
                        new_stock = (prod_row[1] or 0) + qty
                        c.execute("""
                            UPDATE products
                            SET stock = ?,
                                bp = CASE WHEN ? > 0 THEN ? ELSE bp END,
                                sp = CASE WHEN ? > 0 THEN ? ELSE sp END
                            WHERE id = ?
                        """, (new_stock, bp, bp, sp, sp, pid))
                    else:
                        cur = c.execute("""
                            INSERT INTO products (name, category, bp, sp, stock, pack_size, reorder_level, notes)
                            VALUES (?, 'Inbound', ?, ?, ?, 1, 5, ?)
                        """, (item_name, bp, sp, qty, f"Added from Receipt: {receipt_no}"))
                        pid = cur.lastrowid

                    c.execute("""
                        INSERT INTO purchases (purchase_date, product_id, supplier, qty, bp, total, receipt, notes)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (p_date, pid, supplier, qty, bp, total, receipt_no, item_note))

                stock_applied += 1
                applied_ids.append(up_id)

            elif up_type == "receipt_photo":
                p_date = data.get("date") or date.today().isoformat()
                filename = data.get("filename") or f"receipt_{int(datetime.now().timestamp())}.jpg"
                title = data.get("title") or "Receipt Photo"
                image_data = data.get("image_data") or ""

                file_path = ""
                if image_data and "," in image_data:
                    import base64
                    try:
                        header, encoded = image_data.split(",", 1)
                        raw_bytes = base64.b64decode(encoded)
                        receipts_dir = Path(db_path).parent / "receipts"
                        receipts_dir.mkdir(exist_ok=True)
                        dest = receipts_dir / f"{datetime.now().strftime('%Y%m%d_%H%M%S_')}{filename}"
                        dest.write_bytes(raw_bytes)
                        file_path = str(dest)
                    except Exception:
                        pass

                c.execute("""
                    INSERT INTO receipt_photos (receipt_date, file_path, filename, title, created_at)
                    VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (p_date, file_path, filename, title))
                stock_applied += 1
                applied_ids.append(up_id)

            elif up_type == "collected_money":
                c_date = data.get("date") or date.today().isoformat()
                cash_coll = float(data.get("cash_collected", 0) or 0)
                mpesa_s = float(data.get("mpesa_sales", 0) or 0)
                tot_coll = float(data.get("total_collected", cash_coll + mpesa_s) or (cash_coll + mpesa_s))
                c_notes = str(data.get("notes", "")).strip()

                c.execute("""
                    INSERT INTO collected_money (deposit_date, cash_collected, mpesa_sales, total_collected, notes)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(deposit_date) DO UPDATE SET
                        cash_collected = excluded.cash_collected,
                        mpesa_sales = excluded.mpesa_sales,
                        total_collected = excluded.total_collected,
                        notes = excluded.notes
                """, (c_date, cash_coll, mpesa_s, tot_coll, c_notes))
                stock_applied += 1
                applied_ids.append(up_id)

        conn.commit()
    except Exception as e:
        conn.rollback()
        conn.close()
        return False, 0, f"Error writing to local database: {e}"

    conn.close()

    # Send acknowledgement to cloud
    if applied_ids:
        clean_url = normalize_server_url(server_url)
        if clean_url:
            try:
                ack_url = clean_url + "/api/sync/ack"
                ack_data = json.dumps({"ids": applied_ids}).encode("utf-8")
                req = urllib.request.Request(
                    ack_url,
                    data=ack_data,
                    headers={
                        "Content-Type": "application/json",
                        "X-Sync-Token": sync_token,
                        "User-Agent": "NeemaShopDesktop/1.0"
                    },
                    method="POST"
                )
                with urllib.request.urlopen(req, timeout=10.0) as resp:
                    pass
            except Exception as e:
                print(f"[Sync] Warning: Failed to send sync ACK to cloud: {e}")

    summary_msg = f"Applied {sales_applied} daily sales and {stock_applied} stock batches from PWA."
    return True, len(applied_ids), summary_msg
