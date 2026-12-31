import sys, os, shutil, sqlite3, subprocess, json
import cloud_sync
import excel_sync
from datetime import date, datetime, timedelta
from pathlib import Path
import base64
import urllib.request
import urllib.error
from PySide6.QtCore import Qt, QDate, QRectF, QPropertyAnimation, QEasingCurve, QParallelAnimationGroup, QTimer, QUrl, QFileSystemWatcher, QThread, Signal
from PySide6.QtGui import QFont, QColor, QKeySequence, QShortcut, QPalette, QPixmap, QDesktopServices, QIcon, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox,
    QDateEdit, QTableWidget, QTableWidgetItem, QMessageBox, QFileDialog,
    QStackedWidget, QFrame, QHeaderView, QAbstractItemView, QGroupBox,
    QDialog, QFormLayout, QDialogButtonBox, QSpacerItem, QSizePolicy, QScrollArea,
    QCheckBox, QCompleter, QListWidget, QListWidgetItem, QMenu
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
import numpy as np

import app_config
import bio_auth
import traceback
from splash import NeemaSplashScreen
from auth_dialog import AuthDialog
from update_center import UpdateCenter

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

def handle_unhandled_exception(exc_type, exc_value, exc_traceback):
    """Logs unexpected exceptions to crash log instead of silently terminating the app."""
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return

    err_text = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    crash_log = APP_DIR / "data" / "crash_report.log"
    try:
        crash_log.parent.mkdir(parents=True, exist_ok=True)
        with open(crash_log, "a", encoding="utf-8") as f:
            f.write(f"\n[{datetime.now()}] APPLICATION EXCEPTION:\n{err_text}\n{'='*60}\n")
    except Exception:
        pass
    print(err_text, file=sys.stderr)

sys.excepthook = handle_unhandled_exception
DATA_DIR = APP_DIR / "data"
RECEIPTS_DIR = DATA_DIR / "receipts"
DATA_DIR.mkdir(exist_ok=True)
RECEIPTS_DIR.mkdir(exist_ok=True)
DB = DATA_DIR / "neema_shop.db"
EXCEL_FILE = DATA_DIR / "neema_shop.xlsx"

PRODUCT_SEED = [
    # (receipt, name, category, bp, sp, stock, pack_size, total_cost)
    ("List 1", "Jamhuri Ngano 2KG (BL)", "Flour", 163.33, 170.00, 12, 12, 1960.00),
    ("List 1", "Arimis 200G (OUT)", "Personal Care", 110.00, 110.00, 6, 6, 660.00),
    ("List 1", "Baha Premium Ugali 12X2KG", "Flour", 179.17, 190.00, 12, 12, 2150.00),
    ("List 1", "Pembe Ugali 12X2KG (BL)", "Flour", 143.00, 155.00, 12, 12, 1720.00),
    ("List 1", "dola ugali 12 * 2kg", "Flour", 128.33, 135.00, 12, 12, 1540.00),
    ("List 1", "Pakacha Ugali 2KG (BL)", "Flour", 111.67, 120.00, 12, 12, 1340.00),
    ("List 1", "Pakacha Ugali 24X1KG (BL)", "Flour", 56.67, 65.00, 24, 24, 1360.00),
    ("List 1", "Sugar 50KG (BAG)", "Sugar", 128.00, 140.00, 50, 50, 6400.00),
    ("List 1", "Kabras 10X2KG (BL)", "Sugar", 285.00, 320.00, 10, 10, 2850.00),
    ("List 1", "Downy Stitch Lavender", "Laundry", 15.67, 20.00, 60, 60, 940.00),
    ("List 1", "Ketepa 15G DOZ (DOZ)", "Tea", 6.75, 10.00, 40, 40, 270.00),
    ("List 1", "Ketepa 50G (DZN)", "Tea", 15.83, 25.00, 12, 12, 190.00),
    ("LIST 1", "Raha drinking chocolate 8g ()", "Beverages", 5.83, 10.00, 24, 12, 140.00),
    ("List 1", "Kabras 20X1KG (BL)", "Sugar", 142.50, 160.00, 20, 20, 2850.00),
    ("List 1", "Jab Ngano 24X1KG (BL)", "Flour", 88.75, 90.00, 24, 24, 2130.00),
    ("List 1", "Jab Ngano 12X2KG (BL)", "Flour", 175.00, 185.00, 12, 12, 2100.00),
    ("List 1", "Otus Ngano 2KG (BL)", "Flour", 163.33, 170.00, 12, 12, 1960.00),
    ("List 1", "Fines Biryani 25KG (BAG)", "Rice", 90.00, 120.00, 25, 25, 2250.00),
    ("List 1", "Sindano special", "Rice", 146.00, 160.00, 25, 25, 3650.00),
    ("List 1", "Azmat Basmati PK386 25KG", "Rice", 124.00, 150.00, 25, 25, 3100.00),
    ("List 1", "Pishori Rice 25KG (BAG)", "Rice", 134.00, 150.00, 25, 25, 3350.00),
    ("List 1", "Post Man 20LTR (JKN)", "Cooking Oil", 251.00, 240.00, 20, 20, 5020.00),
    ("List 1", "Ariel 14X20GM (CTN)", "Laundry", 7.99, 10.00, 144, 144, 1150.00),
    ("List 1", "Sunlight 144X30G (CTN)", "Laundry", 8.19, 10.00, 144, 144, 1180.00),
    ("List 1", "Sunlight 72X80G (CTN)", "Laundry", 24.31, 30.00, 72, 72, 1750.00),
    ("List 1", "Omo Powder 108X20GRM (BAG)", "Laundry", 8.52, 10.00, 108, 108, 920.00),
    ("List 1", "Paha Drinking 12X16G (OUT)", "Beverages", 10.83, 15.00, 24, 12, 260.00),
    ("List 1", "Arimis 90GM (OUT)", "Personal Care", 55.83, 70.00, 24, 12, 1340.00),
    ("C9", "Tingting Lollipop 25PC (PC)", "Snacks", 8.80, 10.00, 25, 25, 220.00),
    ("List 2", "Pilau Sachets 10GM (DZN)", "Spices", 20.00, 30.00, 12, 12, 240.00),
    ("List 2", "White Wash CTN (CTN)", "Laundry", 33.96, 40.00, 48, 48, 1630.00),
    ("List 2", "Softcare Pad (BL)", "Baby & Sanitary", 61.67, 80.00, 24, 24, 1480.00),
    ("List 2", "Anti Cavity Tooth Brush (DZN)", "Personal Care", 30.83, 20.00, 12, 12, 370.00),
    ("List 2", "Kiwi Black 15ML (DZN)", "Household", 50.00, 60.00, 12, 12, 600.00),
    ("List 2", "Omo 80GRM (OUT)", "Laundry", 25.00, 30.00, 36, 12, 900.00),
    ("List 2", "Max Fresh 30GRM (OUT)", "Laundry", 20.83, 40.00, 12, 12, 250.00),
    ("List 2", "Nash Tomato Sauce 5LTR", "Spices", 35.42, 50.00, 24, 24, 850.00),
    ("List 2", "Ariel 72X80G (CTN)", "Laundry", 24.86, 30.00, 72, 72, 1790.00),
    ("List 2", "Vaseline 25ML DOZ (DOZ)", "Personal Care", 37.50, 50.00, 12, 12, 450.00),
    ("List 2", "Vaseline 45ML DZN (DZN)", "Personal Care", 66.67, 80.00, 12, 12, 800.00),
    ("List 2", "Blue Band 100G (DZN)", "Spreads", 54.17, 65.00, 12, 12, 650.00),
    ("List 2", "Blue Band 48X250G (DZN)", "Spreads", 130.42, 150.00, 12, 12, 1565.00),
    ("List 2", "Rhino Kubwa (DZN)", "Household", 3.60, 5.00, 100, 100, 360.00),
    ("List 3", "Mount Kenya Milk 18X500ML", "Beverages", 70.56, 75.00, 18, 18, 1270.00),
    ("List 3", "Sossi 70GRM (OUT)", "Snacks", 35.83, 45.00, 12, 12, 430.00),
    ("List 3", "Softcare HC L40 (PC)", "Baby & Sanitary", 16.75, 20.00, 40, 40, 670.00),
    ("List 3", "Softcare HC M42 (PC)", "Baby & Sanitary", 15.95, 20.00, 42, 42, 670.00),
    ("List 3", "Kenskids Blue Medium (OUT)", "Baby & Sanitary", 10.48, 15.00, 42, 42, 440.00),
    ("List 3", "Kenskids Large Blue (OUT)", "Baby & Sanitary", 11.00, 15.00, 40, 40, 440.00),
    ("List 3", "Pekee Tissue Original (BL)", "Paper & Tissue", 25.00, 30.00, 40, 40, 1000.00),
    ("List 3", "Bella Tissue 40P (BL)", "Paper & Tissue", 30.00, 40.00, 40, 40, 1200.00),
    ("List 3", "Kensalt 40X500G (BL)", "Salt", 18.25, 25.00, 40, 40, 730.00),
    ("List 3", "Kensalt 30X200G (BL)", "Salt", 9.33, 15.00, 30, 30, 280.00),
    ("List 3", "Nivita Bisc 60X5 (CTN)", "Snacks", 4.17, 5.00, 60, 60, 250.00),
    ("List 3", "Nice Parle 300PCSX10 CTN (CTN)", "Snacks", 7.33, 10.00, 30, 30, 220.00),
    ("List 3", "Manji Ginger 60X3PCS (CTN)", "Snacks", 4.33, 5.00, 60, 60, 260.00),
    ("List 3", "Colgate Red 15G (DZN)", "Personal Care", 36.00, 40.00, 20, 20, 720.00),
    ("List 3", "Colgate Red 35G (DZN)", "Personal Care", 66.67, 80.00, 12, 12, 800.00),
    ("List 3", "Colgate Herbal 35G CHND", "Personal Care", 66.67, 80.00, 12, 12, 800.00),
    ("List 3", "Weetabix 37GRM (CTN)", "Snacks", 24.17, 30.00, 24, 24, 580.00),
    ("List 3", "Sossi 35GRM (DZN)", "Snacks", 20.00, 30.00, 12, 12, 240.00),
    ("List 3", "Loly Pop (OUT)", "Snacks", 2.80, 5.00, 50, 50, 140.00),
    ("List 3", "Big Daddy (PKT)", "Snacks", 6.00, 10.00, 50, 50, 300.00),
    ("List 3", "Softcare Mini L 8PCX12 (BL)", "Baby & Sanitary", 125.00, 150.00, 12, 12, 1500.00),
    ("List 3", "Softcare Mini M 9PCX12 (BL)", "Baby & Sanitary", 125.00, 150.00, 12, 12, 1500.00),
    ("List 3", "Mara Moja OUT (OUT)", "Health & Medicine", 7.20, 10.00, 50, 50, 360.00),
    ("List 3", "Panadol Extra (BOX)", "Health & Medicine", 14.80, 20.00, 50, 50, 740.00),
    ("List 3", "Blue Band 12X30G (DZN)", "Spreads", 15.83, 20.00, 12, 12, 190.00),
    ("List 3", "Royco Cube 40 (OUT)", "Spices", 4.25, 5.00, 40, 40, 170.00),
    ("List 3", "Royco Chicken SCHT (DZN)", "Spices", 4.58, 5.00, 12, 12, 55.00),
    ("List 3", "Nescafe Sach 6X2G (DZN)", "Tea", 8.33, 10.00, 84, 12, 700.00),
    ("List 3", "Zenta Cream 10X1KG (CTN)", "Personal Care", 157.00, 200.00, 10, 10, 1570.00),
    ("List 3", "Zenta Cream 12X600GM (CTN)", "Personal Care", 99.17, 120.00, 12, 12, 1190.00),

    # List 4 (Purchases & New Products)
    ("List 4", "bread kubwa", "Bakery", 60.00, 60.00, 2, 2, 120.00),
    ("List 4", "mandazi", "Bakery", 8.33, 10.00, 6, 1, 50.00),
    ("List 4", "Youghurt", "Beverages", 29.17, 40.00, 24, 24, 700.00),
    ("List 4", "Handkerchief", "Personal Care", 18.33, 25.00, 0, 1, 0.00),
    ("List 4", "Pencil", "Stationery", 6.67, 10.00, 0, 1, 0.00),
    ("List 4", "Sindano (big)", "Household", 5.00, 10.00, 50, 50, 250.00),
    ("List 4", "Sindano (small)", "Household", 3.00, 5.00, 50, 50, 150.00),
    ("List 4", "Superglue", "Household", 22.22, 30.00, 9, 9, 200.00),
    ("List 4", "Razor blade", "Personal Care", 3.00, 5.00, 100, 100, 300.00),
    ("List 4", "Mfuko ndogo", "Packaging", 2.00, 5.00, 50, 50, 100.00),
    ("List 4", "Mfuko kubwa", "Packaging", 0.67, 10.00, 150, 150, 100.00),
    ("List 4", "Fresha Kubwa", "Beverages", 69.17, 75.00, 12, 12, 830.00),
    ("List 4", "Afya", "Beverages", 60.83, 80.00, 12, 12, 730.00),
    ("List 4", "Tukuza Ugali 12X2KG (BL)", "Flour", 127.50, 127.50, 108, 12, 13770.00),
    ("List 4", "Tukuza ndogo 24X1KG (BL)", "Flour", 64.58, 70.00, 24, 24, 1550.00),
    ("List 4", "Tangawizi", "Beverages", 12.50, 0.00, 12, 12, 150.00),
]

def conn():
    c = sqlite3.connect(DB, timeout=30.0)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def init_db():
    c = conn()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL, category TEXT, bp REAL DEFAULT 0,
        sp REAL DEFAULT 0, stock REAL DEFAULT 0, pack_size INTEGER DEFAULT 1,
        reorder_level REAL DEFAULT 0, notes TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS purchases(
        id INTEGER PRIMARY KEY AUTOINCREMENT, purchase_date TEXT NOT NULL,
        product_id INTEGER NOT NULL, supplier TEXT, qty REAL NOT NULL,
        bp REAL NOT NULL, total REAL NOT NULL, receipt TEXT, notes TEXT,
        FOREIGN KEY(product_id) REFERENCES products(id)
    );
    CREATE TABLE IF NOT EXISTS daily_sales(
        id INTEGER PRIMARY KEY AUTOINCREMENT, sales_date TEXT UNIQUE NOT NULL,
        cash REAL DEFAULT 0, mpesa REAL DEFAULT 0, total REAL DEFAULT 0,
        stock_spent REAL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS expenses(
        id INTEGER PRIMARY KEY AUTOINCREMENT, expense_date TEXT NOT NULL,
        category TEXT, amount REAL NOT NULL, description TEXT
    );
    CREATE TABLE IF NOT EXISTS daily_expenses(
        id INTEGER PRIMARY KEY AUTOINCREMENT, expense_date TEXT NOT NULL,
        category TEXT, amount REAL NOT NULL, description TEXT
    );
    CREATE TABLE IF NOT EXISTS stock_adjustments(
        id INTEGER PRIMARY KEY AUTOINCREMENT, adjustment_date TEXT NOT NULL,
        product_id INTEGER NOT NULL, old_stock REAL, new_stock REAL,
        difference REAL, reason TEXT,
        FOREIGN KEY(product_id) REFERENCES products(id)
    );
    CREATE TABLE IF NOT EXISTS loan_transactions(
        id INTEGER PRIMARY KEY AUTOINCREMENT, tx_date TEXT NOT NULL,
        tx_type TEXT NOT NULL, lender TEXT DEFAULT '', amount REAL NOT NULL,
        payment_method TEXT DEFAULT 'Cash', notes TEXT DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS receipt_photos(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        receipt_date TEXT NOT NULL,
        file_path TEXT NOT NULL,
        filename TEXT NOT NULL,
        title TEXT DEFAULT '',
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS collected_money(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        deposit_date TEXT UNIQUE NOT NULL,
        cash_collected REAL DEFAULT 0,
        mpesa_sales REAL DEFAULT 0,
        total_collected REAL DEFAULT 0,
        notes TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)
    c.commit()

    # Auto-migrate existing database to ensure stock_spent and paid_from_cash columns exist
    try:
        c.execute("ALTER TABLE daily_sales ADD COLUMN stock_spent REAL DEFAULT 0")
        c.commit()
    except sqlite3.OperationalError:
        pass

    try:
        c.execute("ALTER TABLE purchases ADD COLUMN paid_from_cash INTEGER DEFAULT 0")
        c.commit()
    except sqlite3.OperationalError:
        pass

    # Index existing receipt photos if any
    try:
        for f in RECEIPTS_DIR.glob('*'):
            if f.is_file() and f.suffix.lower() in ['.jpg', '.jpeg', '.png', '.webp', '.pdf']:
                name = f.name
                r_date = date.today().isoformat()
                if len(name) >= 8 and name[:8].isdigit():
                    r_date = f"{name[:4]}-{name[4:6]}-{name[6:8]}"
                existing = c.execute("SELECT id FROM receipt_photos WHERE filename = ?", (name,)).fetchone()
                if not existing:
                    c.execute("INSERT INTO receipt_photos (receipt_date, file_path, filename, title, created_at) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)",
                              (r_date, str(f), name, "Receipt Photo"))
        c.commit()
    except Exception:
        pass
    for p in PRODUCT_SEED:
        receipt, name, category, bp, sp, stock, pack_size, total_cost = p
        c.execute("""INSERT OR IGNORE INTO products
        (name, category, bp, sp, stock, pack_size, notes) VALUES(?,?,?,?,?,?,?)""",
                  (name, category, bp, sp, stock, pack_size, ""))
        row = c.execute("SELECT id FROM products WHERE name=?", (name,)).fetchone()
        pid = row[0] if row else None
        if pid and stock > 0:
            existing_purs = c.execute("SELECT count(*) FROM purchases WHERE product_id=?", (pid,)).fetchone()[0]
            if existing_purs == 0:
                if name == "Arimis 90GM (OUT)":
                    c.execute("""INSERT INTO purchases(purchase_date, product_id, supplier, qty, bp, total, receipt, notes)
                    VALUES(?,?,?,?,?,?,?,?)""", (date.today().isoformat(), pid, receipt, 12, bp, 670.0, "", "Initial stock batch 1"))
                    c.execute("""INSERT INTO purchases(purchase_date, product_id, supplier, qty, bp, total, receipt, notes)
                    VALUES(?,?,?,?,?,?,?,?)""", (date.today().isoformat(), pid, receipt, 12, bp, 670.0, "", "Initial stock batch 2"))
                elif name == "Tukuza Ugali 12X2KG (BL)":
                    c.execute("""INSERT INTO purchases(purchase_date, product_id, supplier, qty, bp, total, receipt, notes)
                    VALUES(?,?,?,?,?,?,?,?)""", (date.today().isoformat(), pid, receipt, 60, bp, 7650.0, "", "Batch 1: Tukuza x 5 (5 bales)"))
                    c.execute("""INSERT INTO purchases(purchase_date, product_id, supplier, qty, bp, total, receipt, notes)
                    VALUES(?,?,?,?,?,?,?,?)""", (date.today().isoformat(), pid, receipt, 48, bp, 6120.0, "", "Batch 2: Tukuza x 4 (4 bales)"))
                else:
                    c.execute("""INSERT INTO purchases(purchase_date, product_id, supplier, qty, bp, total, receipt, notes)
                    VALUES(?,?,?,?,?,?,?,?)""", (date.today().isoformat(), pid, receipt, stock, bp, total_cost, "", "Initial stock"))
    sync_daily_sales_stock_spent(c)
    c.commit()
    c.close()

def sync_daily_sales_stock_spent(c=None, target_date=None):
    """
    Ensures daily_sales accurately reflects all purchases paid with money from sales / cash in hand.
    If target_date is given, syncs only that date; otherwise syncs all dates with cash purchases.
    """
    close_at_end = False
    if c is None:
        c = conn()
        close_at_end = True
    try:
        if target_date:
            dates = [target_date]
        else:
            dates = [r[0] for r in c.execute("SELECT DISTINCT purchase_date FROM purchases WHERE paid_from_cash=1").fetchall()]

        for d in dates:
            if not d:
                continue
            tot_spent = c.execute("SELECT COALESCE(SUM(total), 0) FROM purchases WHERE purchase_date=? AND paid_from_cash=1", (d,)).fetchone()[0]
            tot_spent = float(tot_spent or 0)
            rec = c.execute("SELECT sales_date, cash, mpesa, stock_spent, total FROM daily_sales WHERE sales_date=?", (d,)).fetchone()
            if rec:
                cash = float(rec["cash"] or 0)
                mpesa = float(rec["mpesa"] or 0)
                new_tot = cash + tot_spent + mpesa
                if tot_spent == 0 and cash == 0 and mpesa == 0:
                    c.execute("DELETE FROM daily_sales WHERE sales_date=?", (d,))
                else:
                    c.execute("UPDATE daily_sales SET stock_spent=?, total=? WHERE sales_date=?", (tot_spent, new_tot, d))
            elif tot_spent > 0:
                # No daily sales recorded yet for this date, but money was spent on stock from cash
                c.execute("INSERT INTO daily_sales (sales_date, cash, stock_spent, mpesa, total) VALUES (?, 0, ?, 0, ?)", (d, tot_spent, tot_spent))

        if close_at_end:
            c.commit()
    except Exception as e:
        print(f"[Sync Daily Sales Error] {e}")
    finally:
        if close_at_end:
            c.close()

def money(v):
    return f"KSh {float(v):,.2f}"

class NumericTableWidgetItem(QTableWidgetItem):
    """QTableWidgetItem that sorts numerically based on Qt.UserRole value."""
    def __lt__(self, other):
        if other is None:
            return False
        v1 = self.data(Qt.UserRole)
        v2 = other.data(Qt.UserRole)
        if v1 is not None and v2 is not None:
            try:
                return float(v1) < float(v2)
            except (ValueError, TypeError):
                return str(v1).lower() < str(v2).lower()
        return super().__lt__(other)

def compute_product_cycle_stock(product_id, c=None):
    """
    Calculates stock sold, current active stock, and profit of stock sold
    for a single product based on the new stock depletion rule:
    - 1st purchase remains active.
    - When a new stock purchase is recorded, the previous purchase is assumed fully sold/depleted.
    - For N >= 2 purchases: purchases 0 to N-2 are sold; latest purchase (N-1) is current active stock.
    """
    close_conn = False
    if c is None:
        c = conn()
        close_conn = True

    prod = c.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
    if not prod:
        if close_conn:
            c.close()
        return None

    purchases = c.execute("""
        SELECT id, purchase_date, supplier, qty, bp, total
        FROM purchases
        WHERE product_id=?
        ORDER BY purchase_date ASC, id ASC
    """, (product_id,)).fetchall()

    try:
        adjustments = c.execute("""
            SELECT id, adjustment_date, old_stock, new_stock, difference, reason
            FROM stock_adjustments
            WHERE product_id=?
            ORDER BY adjustment_date ASC, id ASC
        """, (product_id,)).fetchall()
        net_adj = sum(a["difference"] for a in adjustments)
    except sqlite3.OperationalError:
        adjustments = []
        net_adj = 0.0

    n = len(purchases)
    unit = prod["pack_size"] if prod["pack_size"] and prod["pack_size"] > 0 else 1
    sp = prod["sp"] or 0.0

    if n >= 2:
        sold_batches = purchases[:n-1]
        active_batches = purchases[n-1:]
        stock_sold = sum(p["qty"] for p in sold_batches)
        base_current = sum(p["qty"] for p in active_batches)
        current_stock = max(0.0, base_current + net_adj)
        sold_cost = sum((p["total"] if (p["total"] and p["total"] > 0) else p["qty"] * (p["bp"] or 0.0)) for p in sold_batches)
        raw_active_cost = sum((p["total"] if (p["total"] and p["total"] > 0) else p["qty"] * (p["bp"] or 0.0)) for p in active_batches)
        current_cost = (current_stock * (prod["bp"] or 0.0)) if net_adj != 0 else raw_active_cost
        total_cost_bought = sold_cost + raw_active_cost
        profit_sold = sum((p["qty"] * sp) - (p["total"] if (p["total"] and p["total"] > 0) else p["qty"] * (p["bp"] or 0.0)) for p in sold_batches)
    elif n == 1:
        sold_batches = []
        active_batches = purchases
        stock_sold = 0.0
        base_current = sum(p["qty"] for p in purchases)
        current_stock = max(0.0, base_current + net_adj)
        sold_cost = 0.0
        total_cost_bought = sum((p["total"] if (p["total"] and p["total"] > 0) else p["qty"] * (p["bp"] or 0.0)) for p in purchases)
        current_cost = (current_stock * (prod["bp"] or 0.0)) if net_adj != 0 else total_cost_bought
        profit_sold = 0.0
    else:
        sold_batches = []
        active_batches = []
        stock_sold = 0.0
        base_current = float(prod["stock"] or 0.0)
        current_stock = max(0.0, base_current + net_adj) if net_adj != 0 else base_current
        sold_cost = 0.0
        current_cost = current_stock * (prod["bp"] or 0.0)
        total_cost_bought = current_cost
        profit_sold = 0.0

    expected_rev = (current_stock * sp) if (sp > 0 and current_stock > 0) else 0.0
    expected_profit = (expected_rev - current_cost) if (sp > 0 and current_stock > 0) else 0.0
    total_potential_profit = profit_sold + expected_profit
    total_potential_rev = ((stock_sold + current_stock) * sp) if sp > 0 else 0.0

    result = {
        "product_id": prod["id"],
        "name": prod["name"],
        "category": prod["category"] or "",
        "unit": unit,
        "bp": prod["bp"] or 0.0,
        "sp": sp,
        "stock_sold": stock_sold,
        "current_stock": current_stock,
        "total_cost_bought": total_cost_bought,
        "current_cost": current_cost,
        "sold_cost": sold_cost,
        "profit_sold": profit_sold,
        "expected_profit": expected_profit,
        "expected_revenue": expected_rev,
        "total_potential_profit": total_potential_profit,
        "total_potential_revenue": total_potential_rev,
        "total_bought": stock_sold + current_stock,
        "purchase_count": n,
        "sold_batches": sold_batches,
        "active_batches": active_batches,
        "net_adjustment": net_adj,
        "adjustments": [dict(a) for a in adjustments],
    }

    if close_conn:
        c.close()

    return result

def compute_all_products_inventory(c=None, sync_stock_to_db=False):
    """
    Computes stock sold, current active stock, and profit of stock sold across all products.
    Optionally syncs products.stock in SQLite to the calculated current_stock.
    """
    close_conn = False
    if c is None:
        c = conn()
        close_conn = True

    products = c.execute("SELECT * FROM products ORDER BY name").fetchall()
    all_purchases = c.execute("""
        SELECT id, product_id, purchase_date, supplier, qty, bp, total
        FROM purchases
        ORDER BY purchase_date ASC, id ASC
    """).fetchall()

    try:
        all_adjustments = c.execute("""
            SELECT id, product_id, adjustment_date, old_stock, new_stock, difference, reason
            FROM stock_adjustments
            ORDER BY adjustment_date ASC, id ASC
        """).fetchall()
    except sqlite3.OperationalError:
        all_adjustments = []

    from collections import defaultdict
    purchases_by_prod = defaultdict(list)
    for pu in all_purchases:
        purchases_by_prod[pu["product_id"]].append(pu)

    adjustments_by_prod = defaultdict(list)
    for a in all_adjustments:
        adjustments_by_prod[a["product_id"]].append(a)

    results = []
    updates = []
    for prod in products:
        pid = prod["id"]
        purs = purchases_by_prod.get(pid, [])
        adjs = adjustments_by_prod.get(pid, [])
        net_adj = sum(a["difference"] for a in adjs)
        n = len(purs)
        unit = prod["pack_size"] if prod["pack_size"] and prod["pack_size"] > 0 else 1
        sp = prod["sp"] or 0.0

        if n >= 2:
            sold_batches = purs[:n-1]
            active_batches = purs[n-1:]
            stock_sold = sum(p["qty"] for p in sold_batches)
            base_current = sum(p["qty"] for p in active_batches)
            current_stock = max(0.0, base_current + net_adj)
            sold_cost = sum((p["total"] if (p["total"] and p["total"] > 0) else p["qty"] * (p["bp"] or 0.0)) for p in sold_batches)
            raw_active_cost = sum((p["total"] if (p["total"] and p["total"] > 0) else p["qty"] * (p["bp"] or 0.0)) for p in active_batches)
            current_cost = (current_stock * (prod["bp"] or 0.0)) if net_adj != 0 else raw_active_cost
            total_cost_bought = sold_cost + raw_active_cost
            profit_sold = sum((p["qty"] * sp) - (p["total"] if (p["total"] and p["total"] > 0) else p["qty"] * (p["bp"] or 0.0)) for p in sold_batches)
        elif n == 1:
            sold_batches = []
            active_batches = purs
            stock_sold = 0.0
            base_current = sum(p["qty"] for p in purs)
            current_stock = max(0.0, base_current + net_adj)
            sold_cost = 0.0
            total_cost_bought = sum((p["total"] if (p["total"] and p["total"] > 0) else p["qty"] * (p["bp"] or 0.0)) for p in purs)
            current_cost = (current_stock * (prod["bp"] or 0.0)) if net_adj != 0 else total_cost_bought
            profit_sold = 0.0
        else:
            sold_batches = []
            active_batches = []
            stock_sold = 0.0
            base_current = float(prod["stock"] or 0.0)
            current_stock = max(0.0, base_current + net_adj) if net_adj != 0 else base_current
            sold_cost = 0.0
            current_cost = current_stock * (prod["bp"] or 0.0)
            total_cost_bought = current_cost
            profit_sold = 0.0

        expected_rev = (current_stock * sp) if (sp > 0 and current_stock > 0) else 0.0
        expected_profit = (expected_rev - current_cost) if (sp > 0 and current_stock > 0) else 0.0
        total_potential_profit = profit_sold + expected_profit
        total_potential_rev = ((stock_sold + current_stock) * sp) if sp > 0 else 0.0

        results.append({
            "product_id": pid,
            "name": prod["name"],
            "category": prod["category"] or "",
            "unit": unit,
            "bp": prod["bp"] or 0.0,
            "sp": sp,
            "stock_sold": stock_sold,
            "current_stock": current_stock,
            "total_cost_bought": total_cost_bought,
            "current_cost": current_cost,
            "sold_cost": sold_cost,
            "profit_sold": profit_sold,
            "expected_profit": expected_profit,
            "expected_revenue": expected_rev,
            "total_potential_profit": total_potential_profit,
            "total_potential_revenue": total_potential_rev,
            "total_bought": stock_sold + current_stock,
            "purchase_count": n,
            "sold_batches": sold_batches,
            "active_batches": active_batches,
            "net_adjustment": net_adj,
            "adjustments": [dict(a) for a in adjs],
        })
        if sync_stock_to_db and abs((prod["stock"] or 0.0) - current_stock) > 0.001:
            updates.append((current_stock, pid))

    if sync_stock_to_db and updates:
        try:
            c.executemany("UPDATE products SET stock=? WHERE id=?", updates)
            c.commit()
        except sqlite3.OperationalError:
            pass

    if close_conn:
        c.close()

    return results

# ==================== MODERN UI COMPONENTS ====================

class PageHeader(QWidget):
    """Clean page header with a title and descriptive subtitle."""
    def __init__(self, title, subtitle):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 12)
        layout.setSpacing(3)
        t = QLabel(title)
        t.setObjectName("pageTitle")
        t.setWordWrap(True)
        s = QLabel(subtitle)
        s.setObjectName("pageSubtitle")
        s.setWordWrap(True)
        layout.addWidget(t)
        layout.addWidget(s)

class Card(QFrame):
    """Modern dashboard KPI card with color-coded accent and clean typography."""
    def __init__(self, title, value="KSh 0.00", accent="indigo", subtitle="Today"):
        super().__init__()
        self.setObjectName("kpiCard")
        self.setProperty("accent", accent)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)
        
        top_row = QHBoxLayout()
        self.title_lbl = QLabel(title.upper())
        self.title_lbl.setObjectName("cardTitle")
        self.title_lbl.setWordWrap(True)
        self.badge_lbl = QLabel(subtitle)
        self.badge_lbl.setObjectName("cardBadge")
        self.badge_lbl.setWordWrap(True)
        self.badge_lbl.setMaximumWidth(125)
        top_row.addWidget(self.title_lbl, 1)
        top_row.addWidget(self.badge_lbl, 0, Qt.AlignRight | Qt.AlignVCenter)
        
        self.value = QLabel(value)
        self.value.setObjectName("cardValue")
        self.value.setWordWrap(True)
        
        layout.addLayout(top_row)
        layout.addWidget(self.value)

    def set_value(self, val):
        self.value.setText(str(val))

    def set_subtitle(self, sub):
        self.badge_lbl.setText(str(sub))


class PageTable(QTableWidget):
    """Table designed to integrate seamlessly into a full-page scroll area without a separate inner vertical scrollbar."""
    def __init__(self, rows=0, cols=0, parent=None):
        super().__init__(rows, cols, parent)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

    def wheelEvent(self, event):
        # Forward wheel events to enclosing full page scroll area so the whole page scrolls
        event.ignore()

    def fit_to_content(self, min_h=180):
        header_h = self.horizontalHeader().height() if self.horizontalHeader().isVisible() else 0
        if header_h <= 0:
            header_h = 38
        row_total = 0
        for i in range(self.rowCount()):
            rh = self.rowHeight(i)
            row_total += rh if rh > 0 else 36
        total_h = header_h + row_total + (self.frameWidth() * 2) + 12
        self.setFixedHeight(max(min_h, total_h))
        self.updateGeometry()

# ==================== VIEWS ====================

class DashboardMetricCard(QFrame):
    """
    Luxury branded KPI Card for Dashboard matching user mockup:
    - Deep maroon circular icon badge
    - Clean uppercase label (e.g. GRAND TOTAL SALES)
    - High-contrast large currency value
    - Subtle upward trend watermark curve in background
    """
    def __init__(self, title: str, icon_symbol: str = "🛒", default_val: str = "KSh 0.00"):
        super().__init__()
        self.setObjectName("dashboardKpiCard")
        self.setStyleSheet("""
            QFrame#dashboardKpiCard {
                background-color: #ffffff;
                border: 1.5px solid #F3D5D8;
                border-radius: 14px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(12)

        # Circular Badge (Maroon #800816)
        self.badge = QLabel(icon_symbol)
        self.badge.setFixedSize(48, 48)
        self.badge.setAlignment(Qt.AlignCenter)
        self.badge.setStyleSheet("""
            background-color: #800816;
            color: #ffffff;
            font-size: 20px;
            border-radius: 24px;
        """)
        layout.addWidget(self.badge, 0, Qt.AlignVCenter)

        # Text column
        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        text_col.setAlignment(Qt.AlignVCenter)

        self.title_lbl = QLabel(title.upper())
        self.title_lbl.setStyleSheet("""
            font-size: 11px;
            font-weight: 700;
            color: #64748b;
            letter-spacing: 0.5px;
        """)
        text_col.addWidget(self.title_lbl)

        self.value = QLabel(default_val)
        self.value.setWordWrap(True)
        self.value.setStyleSheet("""
            font-size: 17px;
            font-weight: 800;
            color: #0f172a;
        """)
        text_col.addWidget(self.value)
        layout.addLayout(text_col, 1)

        # Compatibility alias
        self.badge_lbl = QLabel("")

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()
        pen = QPen(QColor(225, 29, 72, 35), 2.5)
        painter.setPen(pen)
        # Soft curve
        path = QPainterPath()
        path.moveTo(w - 75, h - 14)
        path.quadTo(w - 45, h - 22, w - 20, h - 48)
        painter.drawPath(path)
        # Arrowhead
        arr = QPainterPath()
        arr.moveTo(w - 34, h - 48)
        arr.lineTo(w - 18, h - 50)
        arr.lineTo(w - 20, h - 34)
        painter.drawPath(arr)


class DashboardBanner(QFrame):
    """
    Curved top header banner matching user mockup:
    - Deep crimson gradient
    - Trending chart icon + 'Dashboard' + 'Overview of your store performance'
    - Theme toggle & Fullscreen toggle buttons
    """
    def __init__(self, main_win):
        super().__init__()
        self.main_win = main_win
        self.setObjectName("dashHeaderBanner")
        self.setFixedHeight(68)
        self.setStyleSheet("""
            QFrame#dashHeaderBanner {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6B0813, stop:0.55 #850C19, stop:1 #4E030B);
                border-radius: 14px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 0, 18, 0)
        layout.setSpacing(14)

        # Left Icon
        icon_lbl = QLabel("📈")
        icon_lbl.setStyleSheet("font-size: 24px; color: #ffffff;")
        layout.addWidget(icon_lbl)

        # Title & Subtitle
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title_box.setAlignment(Qt.AlignVCenter)
        t = QLabel("Dashboard")
        t.setStyleSheet("font-size: 19px; font-weight: 800; color: #ffffff; letter-spacing: 0.3px;")
        sub = QLabel("Overview of your store performance")
        sub.setStyleSheet("font-size: 12px; color: #fecdd3; font-weight: 500;")
        title_box.addWidget(t)
        title_box.addWidget(sub)
        layout.addLayout(title_box, 1)

        # Right Action Buttons: Theme toggle & Fullscreen toggle
        right_box = QHBoxLayout()
        right_box.setSpacing(12)
        right_box.setAlignment(Qt.AlignVCenter)

        btn_theme = QPushButton("☀️")
        btn_theme.setCursor(Qt.PointingHandCursor)
        btn_theme.setToolTip("Store Lighting")
        btn_theme.setStyleSheet("background: transparent; border: none; font-size: 16px; color: #ffffff;")

        divider = QLabel("|")
        divider.setStyleSheet("color: rgba(255, 255, 255, 0.4); font-size: 14px;")

        btn_fs = QPushButton("⛶")
        btn_fs.setCursor(Qt.PointingHandCursor)
        btn_fs.setToolTip("Toggle Fullscreen (F11)")
        btn_fs.setStyleSheet("background: transparent; border: none; font-size: 16px; color: #ffffff; font-weight: bold;")
        btn_fs.clicked.connect(self.toggle_fullscreen)

        right_box.addWidget(btn_theme)
        right_box.addWidget(divider)
        right_box.addWidget(btn_fs)
        layout.addLayout(right_box)

    def toggle_fullscreen(self):
        if self.main_win.isFullScreen():
            self.main_win.showNormal()
        else:
            self.main_win.showFullScreen()


class DecorativeWaveCard(QFrame):
    """Decorative accent card on row 2 matching the mockup layout."""
    def __init__(self):
        super().__init__()
        self.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ffffff, stop:0.45 #fdf2f4, stop:1 #fecdd3);
                border: 1.5px solid #F3D5D8;
                border-radius: 14px;
            }
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        lbl = QLabel("📈  Real-time POS tracking & automated store analytics")
        lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #881337;")
        layout.addWidget(lbl)


class DatePeriodFilterController:
    """Coordinates toggling between a From/To range and a single specific date."""
    def __init__(
        self,
        from_edit,
        to_edit,
        single_edit,
        range_widgets,
        single_widgets,
        on_change,
        single_btn=None,
        active_color="#4f46e5",
    ):
        self.from_edit = from_edit
        self.to_edit = to_edit
        self.single_edit = single_edit
        self.range_widgets = list(range_widgets)
        self.single_widgets = list(single_widgets)
        self.on_change = on_change
        self.single_btn = single_btn
        self.active_color = active_color
        self.single_mode = False
        self._saved_range = None

        self.single_edit.dateChanged.connect(self._on_single_date_changed)
        if self.single_btn is not None:
            self.single_btn.toggled.connect(self._on_single_btn_toggled)
        self._apply_visibility()

    def _style_single_btn(self):
        if self.single_btn is None:
            return
        if self.single_mode:
            self.single_btn.setStyleSheet(
                f"background-color: {self.active_color}; color: #ffffff; font-weight: 700; "
                f"font-size: 11px; border: 1.5px solid {self.active_color}; border-radius: 7px; padding: 4px 10px;"
            )
        else:
            self.single_btn.setStyleSheet(
                "background-color: #ffffff; color: #334155; font-weight: 600; "
                "font-size: 11px; border: 1.5px solid #cbd5e1; border-radius: 7px; padding: 4px 10px;"
            )

    def _apply_visibility(self):
        for w in self.range_widgets:
            w.setVisible(not self.single_mode)
        for w in self.single_widgets:
            w.setVisible(self.single_mode)
        self._style_single_btn()

    def _sync_range_to_single(self):
        d = self.single_edit.date()
        self.from_edit.blockSignals(True)
        self.to_edit.blockSignals(True)
        self.from_edit.setDate(d)
        self.to_edit.setDate(d)
        self.from_edit.blockSignals(False)
        self.to_edit.blockSignals(False)

    def _on_single_date_changed(self):
        if self.single_mode:
            self._sync_range_to_single()
            if self.on_change:
                self.on_change()

    def _on_single_btn_toggled(self, checked):
        self.set_single_mode(checked, trigger_change=True)

    def set_single_mode(self, enabled: bool, trigger_change: bool = False, restore_range: bool = True):
        enabled = bool(enabled)
        if enabled and not self.single_mode:
            self._saved_range = (self.from_edit.date(), self.to_edit.date())
        elif not enabled and self.single_mode and restore_range and self._saved_range is not None:
            saved_from, saved_to = self._saved_range
            self.from_edit.blockSignals(True)
            self.to_edit.blockSignals(True)
            self.from_edit.setDate(saved_from)
            self.to_edit.setDate(saved_to)
            self.from_edit.blockSignals(False)
            self.to_edit.blockSignals(False)
            self._saved_range = None

        self.single_mode = enabled
        if self.single_btn is not None:
            self.single_btn.blockSignals(True)
            self.single_btn.setChecked(self.single_mode)
            self.single_btn.blockSignals(False)
        if self.single_mode:
            self._sync_range_to_single()
        self._apply_visibility()
        if trigger_change and self.on_change:
            self.on_change()


class Dashboard(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.build()
        self.refresh()

    def build(self):
        # Outer scroll area with soft blush background (#FDF4F5)
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: #FDF4F5; border: none; }")
        self.scroll.verticalScrollBar().setSingleStep(25)
        
        self.content = QWidget()
        self.content.setObjectName("dashContent")
        self.content.setStyleSheet("QWidget#dashContent { background-color: #FDF4F5; }")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(14)
        
        # 1. Top Header Banner
        self.banner = DashboardBanner(self.main)
        layout.addWidget(self.banner)

        # 2. KPI Metric Cards (Responsive Grid matching mockup)
        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(14)
        cards_grid.setVerticalSpacing(12)

        self.card_sales = DashboardMetricCard("Grand Total Sales", "🛒", "KSh 0.00")
        self.card_cash = DashboardMetricCard("Grand Total Cash Sales", "👛", "KSh 0.00")
        self.card_mpesa = DashboardMetricCard("Grand Total M-Pesa Sales", "💳", "KSh 0.00")
        self.wave_card = DecorativeWaveCard()

        cards_grid.addWidget(self.card_sales, 0, 0)
        cards_grid.addWidget(self.card_cash, 0, 1)
        cards_grid.addWidget(self.card_mpesa, 1, 0)
        cards_grid.addWidget(self.wave_card, 1, 1)
        layout.addLayout(cards_grid)

        # 3. Sales Trend History Card Container
        chart_card = QFrame()
        chart_card.setObjectName("chartCardBox")
        chart_card.setStyleSheet("""
            QFrame#chartCardBox {
                background-color: #ffffff;
                border: 1.5px solid #F3D5D8;
                border-radius: 16px;
            }
        """)
        chart_card_layout = QVBoxLayout(chart_card)
        chart_card_layout.setContentsMargins(0, 0, 0, 16)
        chart_card_layout.setSpacing(12)

        # 3a. Solid Crimson Header Bar
        chart_header_bar = QFrame()
        chart_header_bar.setStyleSheet("""
            background-color: #8B0014;
            border-top-left-radius: 15px;
            border-top-right-radius: 15px;
            padding: 10px 18px;
        """)
        ch_layout = QHBoxLayout(chart_header_bar)
        ch_layout.setContentsMargins(18, 10, 18, 10)
        ch_layout.setSpacing(10)

        chart_title = QLabel("📈  Sales Trend History")
        chart_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #ffffff;")
        ch_layout.addWidget(chart_title, 1)

        btn_view_report = QPushButton("View Report →")
        btn_view_report.setCursor(Qt.PointingHandCursor)
        btn_view_report.setStyleSheet("""
            QPushButton {
                background-color: rgba(255, 255, 255, 0.15);
                color: #ffffff;
                font-size: 12px;
                font-weight: 600;
                border: 1px solid rgba(255, 255, 255, 0.4);
                border-radius: 6px;
                padding: 5px 12px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.25);
            }
        """)
        btn_view_report.clicked.connect(lambda: self.main.switch_tab(7))
        ch_layout.addWidget(btn_view_report)
        chart_card_layout.addWidget(chart_header_bar)

        # 3b. Inner Controls (Filter Toolbar)
        filter_container = QWidget()
        filter_layout = QVBoxLayout(filter_container)
        filter_layout.setContentsMargins(18, 4, 18, 4)
        filter_layout.setSpacing(10)

        # Row 1: Period Filter
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        lbl_pf = QLabel("Period Filter:")
        lbl_pf.setStyleSheet("font-size: 13px; font-weight: 700; color: #1e293b;")
        row1.addWidget(lbl_pf)

        self.btn_7days = QPushButton("📅 7 Days")
        self.btn_7days.setCursor(Qt.PointingHandCursor)
        self.btn_7days.setProperty("active", "true")
        self.btn_7days.clicked.connect(self.select_7days)
        row1.addWidget(self.btn_7days)

        self.btn_month = QPushButton("📅 Month")
        self.btn_month.setCursor(Qt.PointingHandCursor)
        self.btn_month.setProperty("active", "false")
        self.btn_month.clicked.connect(self.select_this_month)
        row1.addWidget(self.btn_month)

        self.btn_all = QPushButton("🌐 All")
        self.btn_all.setCursor(Qt.PointingHandCursor)
        self.btn_all.setProperty("active", "false")
        self.btn_all.clicked.connect(self.select_all_time)
        row1.addWidget(self.btn_all)

        self.btn_custom = QPushButton("📆 Custom Range")
        self.btn_custom.setCursor(Qt.PointingHandCursor)
        self.btn_custom.setProperty("active", "false")
        self.btn_custom.clicked.connect(self.select_custom_range)
        row1.addWidget(self.btn_custom)

        self.btn_single_date = QPushButton("📌 Specific Date")
        self.btn_single_date.setCursor(Qt.PointingHandCursor)
        self.btn_single_date.setProperty("active", "false")
        self.btn_single_date.clicked.connect(self.select_single_date)
        row1.addWidget(self.btn_single_date)
        row1.addStretch()
        filter_layout.addLayout(row1)

        # Row 2: Custom From / To OR Single Specific Date
        row2 = QHBoxLayout()
        row2.setSpacing(10)

        lbl_from = QLabel("Custom From:")
        lbl_from.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569;")
        row2.addWidget(lbl_from)

        date_style = """
            QDateEdit {
                background-color: #ffffff;
                border: 1.5px solid #cbd5e1;
                border-radius: 7px;
                padding: 5px 8px;
                font-size: 12px;
                font-weight: 600;
                color: #1e293b;
            }
            QDateEdit:focus {
                border-color: #8B0014;
            }
        """
        self.dt_from = QDateEdit(QDate.currentDate().addDays(-6))
        self.dt_from.setCalendarPopup(True)
        self.dt_from.setDisplayFormat("dd/MM/yyyy")
        self.dt_from.setFixedWidth(120)
        self.dt_from.setStyleSheet(date_style)
        row2.addWidget(self.dt_from)

        lbl_to = QLabel("To:")
        lbl_to.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569;")
        row2.addWidget(lbl_to)

        self.dt_to = QDateEdit(QDate.currentDate())
        self.dt_to.setCalendarPopup(True)
        self.dt_to.setDisplayFormat("dd/MM/yyyy")
        self.dt_to.setFixedWidth(120)
        self.dt_to.setStyleSheet(date_style)
        row2.addWidget(self.dt_to)

        lbl_single = QLabel("Specific Date:")
        lbl_single.setStyleSheet("font-size: 12px; font-weight: 600; color: #475569;")
        row2.addWidget(lbl_single)

        self.dt_single = QDateEdit(QDate.currentDate())
        self.dt_single.setCalendarPopup(True)
        self.dt_single.setDisplayFormat("dd/MM/yyyy")
        self.dt_single.setFixedWidth(125)
        self.dt_single.setStyleSheet(date_style)
        row2.addWidget(self.dt_single)

        self.btn_apply = QPushButton("⚡ Apply")
        self.btn_apply.setCursor(Qt.PointingHandCursor)
        self.btn_apply.setStyleSheet("""
            QPushButton {
                background-color: #8B0014;
                color: #ffffff;
                font-size: 12px;
                font-weight: 700;
                border: none;
                border-radius: 7px;
                padding: 6px 18px;
            }
            QPushButton:hover {
                background-color: #6E000F;
            }
            QPushButton:pressed {
                background-color: #55000B;
            }
        """)
        self.btn_apply.clicked.connect(self.apply_custom_filter)
        row2.addWidget(self.btn_apply)
        row2.addStretch()
        filter_layout.addLayout(row2)

        self.date_ctrl = DatePeriodFilterController(
            self.dt_from,
            self.dt_to,
            self.dt_single,
            [lbl_from, self.dt_from, lbl_to, self.dt_to],
            [lbl_single, self.dt_single],
            self.render_chart_and_table,
            active_color="#8B0014",
        )
        self.set_active_button("7days")
        chart_card_layout.addWidget(filter_container)

        # 3c. Embedded Matplotlib Chart Canvas
        self.fig = Figure(figsize=(5.5, 3.2), dpi=100)
        self.fig.patch.set_facecolor('#ffffff')
        self.canvas = FigureCanvasQTAgg(self.fig)
        self.canvas.setMinimumHeight(280)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        chart_card_layout.addWidget(self.canvas)

        # 3d. Section header for History Table below graph
        table_hdr_box = QHBoxLayout()
        table_hdr_box.setContentsMargins(18, 6, 18, 0)
        table_hdr = QLabel("Recorded Sales History Table")
        table_hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #1e293b;")
        table_hdr_box.addWidget(table_hdr)
        chart_card_layout.addLayout(table_hdr_box)

        table_container = QWidget()
        tc_layout = QVBoxLayout(table_container)
        tc_layout.setContentsMargins(18, 0, 18, 4)
        self.chart_table = PageTable(0, 5)
        self.chart_table.setHorizontalHeaderLabels(["Date", "Cash in Hand", "Money for Stock", "M-Pesa Sales", "Total Sales"])
        self.chart_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.chart_table.setAlternatingRowColors(True)
        self.chart_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tc_layout.addWidget(self.chart_table)
        chart_card_layout.addWidget(table_container)

        layout.addWidget(chart_card)

        note = QLabel("ℹ️ Automatic Tracking: Daily sales are recorded as Cash + M-Pesa. Individual inventory tracking is managed via Purchases and Stock counts.")
        note.setObjectName("infoBanner")
        note.setWordWrap(True)
        layout.addWidget(note)

        self.scroll.setWidget(self.content)
        outer_layout.addWidget(self.scroll)

    def select_7days(self):
        self.date_ctrl.set_single_mode(False, restore_range=False)
        today = QDate.currentDate()
        self.dt_from.setDate(today.addDays(-6))
        self.dt_to.setDate(today)
        self.set_active_button("7days")
        self.render_chart_and_table()

    def select_this_month(self):
        self.date_ctrl.set_single_mode(False, restore_range=False)
        today = QDate.currentDate()
        self.dt_from.setDate(QDate(today.year(), today.month(), 1))
        self.dt_to.setDate(today)
        self.set_active_button("month")
        self.render_chart_and_table()

    def select_all_time(self):
        self.date_ctrl.set_single_mode(False, restore_range=False)
        c = conn()
        first_row = c.execute("SELECT MIN(sales_date) as first_d FROM daily_sales").fetchone()
        c.close()
        today = QDate.currentDate()
        if first_row and first_row["first_d"]:
            f_d = datetime.strptime(first_row["first_d"], "%Y-%m-%d").date()
            self.dt_from.setDate(QDate(f_d.year, f_d.month, f_d.day))
        else:
            self.dt_from.setDate(today.addDays(-30))
        self.dt_to.setDate(today)
        self.set_active_button("all")
        self.render_chart_and_table()

    def select_custom_range(self):
        self.date_ctrl.set_single_mode(False)
        self.set_active_button("custom")
        self.render_chart_and_table()

    def select_single_date(self):
        self.set_active_button("single")
        self.date_ctrl.set_single_mode(True, trigger_change=True)

    def apply_custom_filter(self):
        if self.date_ctrl.single_mode:
            self.date_ctrl._sync_range_to_single()
            self.set_active_button("single")
        else:
            self.set_active_button("custom")
        self.render_chart_and_table()

    def set_active_button(self, mode):
        active_style = "background-color: #8B0014; color: #ffffff; font-weight: 700; font-size: 12px; border: 1.5px solid #8B0014; border-radius: 7px; padding: 6px 14px;"
        inactive_style = "background-color: #ffffff; color: #334155; font-weight: 600; font-size: 12px; border: 1.5px solid #cbd5e1; border-radius: 7px; padding: 6px 14px;"
        buttons = [
            ("7days", self.btn_7days),
            ("month", self.btn_month),
            ("all", self.btn_all),
            ("custom", self.btn_custom),
            ("single", self.btn_single_date),
        ]
        for key, btn in buttons:
            is_active = (mode == key)
            btn.setProperty("active", "true" if is_active else "false")
            btn.setStyleSheet(active_style if is_active else inactive_style)

    def refresh(self):
        self.render_chart_and_table()

    def render_chart_and_table(self):
        s_date = self.dt_from.date().toPython()
        e_date = self.dt_to.date().toPython()
        if s_date > e_date:
            s_date, e_date = e_date, s_date
            self.dt_from.setDate(QDate(s_date.year, s_date.month, s_date.day))
            self.dt_to.setDate(QDate(e_date.year, e_date.month, e_date.day))

        c = conn()
        # Defensive schema guarantee: ensure table exists before querying
        c.execute("""
            CREATE TABLE IF NOT EXISTS daily_sales(
                id INTEGER PRIMARY KEY AUTOINCREMENT, sales_date TEXT UNIQUE NOT NULL,
                cash REAL DEFAULT 0, mpesa REAL DEFAULT 0, total REAL DEFAULT 0,
                stock_spent REAL DEFAULT 0
            )
        """)
        rows = c.execute(
            "SELECT sales_date, cash, COALESCE(stock_spent, 0) as stock_spent, mpesa, total FROM daily_sales WHERE sales_date >= ? AND sales_date <= ? ORDER BY sales_date ASC",
            (s_date.isoformat(), e_date.isoformat())
        ).fetchall()
        c.close()

        # Update KPI cards to accurately match the active filtered period
        period_total = sum(r["total"] for r in rows)
        period_cash_in_hand = sum(r["cash"] for r in rows)
        period_stock_spent = sum(r["stock_spent"] for r in rows)
        period_cash = period_cash_in_hand + period_stock_spent
        period_mpesa = sum(r["mpesa"] for r in rows)
        self.card_sales.value.setText(money(period_total))
        self.card_cash.value.setText(money(period_cash))
        self.card_mpesa.value.setText(money(period_mpesa))

        num_days = (e_date - s_date).days + 1
        row_map = {r["sales_date"]: (r["cash"] + r["stock_spent"], r["mpesa"], r["total"]) for r in rows}

        dates_labels = []
        cash_vals = []
        mpesa_vals = []
        total_vals = []

        if num_days <= 35:
            # Continuous timeline with 0s for missing days
            cur = s_date
            while cur <= e_date:
                iso = cur.isoformat()
                c_val, m_val, t_val = row_map.get(iso, (0.0, 0.0, 0.0))
                cash_vals.append(c_val)
                mpesa_vals.append(m_val)
                total_vals.append(t_val)
                dates_labels.append(cur.strftime("%b %d"))
                cur += timedelta(days=1)
        else:
            # For wider ranges, show days that have records
            if rows:
                for r in rows:
                    dt = datetime.strptime(r["sales_date"], "%Y-%m-%d").date()
                    dates_labels.append(dt.strftime("%b %d"))
                    cash_vals.append(r["cash"] + r["stock_spent"])
                    mpesa_vals.append(r["mpesa"])
                    total_vals.append(r["total"])
            else:
                dates_labels = [s_date.strftime("%b %d"), e_date.strftime("%b %d")]
                cash_vals = [0.0, 0.0]
                mpesa_vals = [0.0, 0.0]
                total_vals = [0.0, 0.0]

        # Draw Matplotlib Chart with Cash (Blue), M-Pesa (Green), and Total Sales (Line)
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        ax.set_facecolor('#ffffff')

        has_sales = any(v > 0 for v in total_vals) or any(v > 0 for v in cash_vals) or any(v > 0 for v in mpesa_vals)
        if not has_sales:
            ax.text(0.5, 0.5, "No sales recorded for the selected date range",
                    ha='center', va='center', fontsize=12, color='#64748b', transform=ax.transAxes)
            ax.set_xticks([])
            ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_visible(False)
        else:
            x = np.arange(len(dates_labels))
            n_dates = len(dates_labels)
            w = 0.35 if n_dates > 1 else 0.25

            # 1. Bar 1: Cash Sales (Blue)
            ax.bar(x - w / 2, cash_vals, width=w, color='#2563eb', label='Cash Sales (Blue)', alpha=0.92, zorder=2)

            # 2. Bar 2: M-Pesa Sales (Green)
            ax.bar(x + w / 2, mpesa_vals, width=w, color='#10b981', label='M-Pesa Sales (Green)', alpha=0.92, zorder=2)

            # 3. Line Graph: Total Sales per Day
            lwidth = 2.4 if n_dates <= 30 else 2.0
            msize = 5.0 if n_dates <= 20 else (3.8 if n_dates <= 45 else 2.8)
            ax.plot(x, total_vals, color='#4f46e5', marker='o', linewidth=lwidth, markersize=msize,
                    label='Total Sales (Line)', markeredgecolor='#ffffff', markeredgewidth=1.0,
                    markerfacecolor='#4f46e5', zorder=3)

            # Dynamic date label sizing and rotation so labels never stack together
            if n_dates <= 8:
                fsize = 9.0
                rot = 0
                step = 1
            elif n_dates <= 14:
                fsize = 8.5
                rot = 25
                step = 1
            elif n_dates <= 22:
                fsize = 8.0
                rot = 35
                step = 1
            elif n_dates <= 32:
                fsize = 7.0
                rot = 45
                step = 1
            elif n_dates <= 48:
                fsize = 6.0
                rot = 55
                step = 1
            elif n_dates <= 70:
                fsize = 5.5
                rot = 60
                step = 1
            else:
                fsize = 6.0
                rot = 55
                step = max(1, int(np.ceil(n_dates / 50)))

            if step > 1:
                ticks_to_show = x[::step]
                labels_to_show = [dates_labels[i] for i in ticks_to_show]
            else:
                ticks_to_show = x
                labels_to_show = dates_labels

            ax.set_xticks(ticks_to_show)
            ax.set_xticklabels(
                labels_to_show,
                rotation=rot,
                ha='right' if rot > 0 else 'center',
                fontsize=fsize,
                color='#334155'
            )

            max_val = max(max(total_vals), max(cash_vals), max(mpesa_vals))
            ax.set_ylim(0, max_val * 1.25 if max_val > 0 else 1000)

            def currency_fmt(val, pos):
                if val >= 1_000_000:
                    return f"KSh {val*1e-6:.1f}M"
                elif val >= 1_000:
                    return f"KSh {int(val):,}"
                else:
                    return f"KSh {int(val)}"
            ax.yaxis.set_major_formatter(currency_fmt)
            ax.tick_params(axis='y', colors='#64748b', labelsize=9)

            # Clean styling
            ax.grid(axis='y', linestyle='--', alpha=0.35, color='#cbd5e1', zorder=1)
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['left'].set_visible(False)
            ax.spines['bottom'].set_color('#e2e8f0')

            # Legend cleanly above plot area on single row
            ax.legend(loc='upper right', frameon=True, facecolor='#ffffff', edgecolor='#e2e8f0',
                      fontsize=9, labelcolor='#334155', ncol=3)

        self.fig.tight_layout()
        self.canvas.draw()

        # Update history table below graph (ordered by date descending)
        table_rows = sorted(rows, key=lambda r: r["sales_date"], reverse=True)
        self.chart_table.setRowCount(len(table_rows))
        for i, row in enumerate(table_rows):
            vals = [
                row["sales_date"],
                money(row["cash"]),
                money(row["stock_spent"]),
                money(row["mpesa"]),
                money(row["total"])
            ]
            for j, val in enumerate(vals):
                item = QTableWidgetItem(str(val))
                if j > 0:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                else:
                    item.setTextAlignment(Qt.AlignCenter)
                self.chart_table.setItem(i, j, item)
        self.chart_table.fit_to_content()
        self.content.adjustSize()



class DailySales(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.build()
        self.refresh()

    def build(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")
        self.scroll.verticalScrollBar().setSingleStep(25)

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        layout.addWidget(PageHeader("Daily Sales Register", "Log daily Cash in hand, money used for stock, and M-Pesa to calculate accurate store revenue"))

        form_box = QGroupBox("Record Sales Entry")
        form_box_layout = QVBoxLayout(form_box)
        form_box_layout.setContentsMargins(20, 22, 20, 18)
        form_box_layout.setSpacing(14)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)

        self.d = QDateEdit(QDate.currentDate())
        self.d.setCalendarPopup(True)
        self.cash = QDoubleSpinBox()
        self.cash.setMaximum(999999999)
        self.cash.setDecimals(2)
        self.cash.setPrefix("KSh ")
        self.cash.setToolTip("Physical cash counted in drawer / till at closing")

        self.stock_val = 0.0
        self.stock_display = QLabel("KSh 0.00 (None)")
        self.stock_display.setStyleSheet("font-size: 13px; font-weight: 600; color: #64748b; padding: 5px 10px; background: #f8fafc; border-radius: 6px; border: 1.5px solid #e2e8f0;")
        self.stock_display.setToolTip("Automatically tracked from purchases marked 'Paid with Money in Hand' on this date")

        self.mp = QDoubleSpinBox()
        self.mp.setMaximum(999999999)
        self.mp.setDecimals(2)
        self.mp.setPrefix("KSh ")
        self.mp.setToolTip("Total M-Pesa collections for the day")

        self.cash_calc_display = QLabel("KSh 0.00")
        self.cash_calc_display.setStyleSheet("font-size: 14px; font-weight: 700; color: #059669; padding: 4px 8px; background: #ecfdf5; border-radius: 6px; border: 1px solid #a7f3d0;")

        self.total_display = QLabel("KSh 0.00")
        self.total_display.setObjectName("totalBanner")

        self.d.dateChanged.connect(self.on_date_changed)
        self.cash.valueChanged.connect(self.calc)
        self.mp.valueChanged.connect(self.calc)

        grid.addWidget(QLabel("Sales Date:"), 0, 0)
        grid.addWidget(self.d, 0, 1)

        grid.addWidget(QLabel("Cash in Hand / Drawer:"), 1, 0)
        grid.addWidget(self.cash, 1, 1)

        grid.addWidget(QLabel("Money Used for Stock:"), 2, 0)
        grid.addWidget(self.stock_display, 2, 1)

        grid.addWidget(QLabel("Total Cash Generated:"), 3, 0)
        grid.addWidget(self.cash_calc_display, 3, 1)

        grid.addWidget(QLabel("M-Pesa Sales:"), 4, 0)
        grid.addWidget(self.mp, 4, 1)

        grid.addWidget(QLabel("Combined Total Sales:"), 5, 0)
        grid.addWidget(self.total_display, 5, 1)

        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)

        form_box_layout.addLayout(grid)

        tip_banner = QLabel("💡 <b>Automatic Tracking:</b> Any purchases marked as <b>'Paid with Money in Hand'</b> on this date are automatically tracked and added to your Total Daily Sales (Cash in Hand + Money for Stock + M-Pesa), so you never have to calculate or type it manually!")
        tip_banner.setStyleSheet("background: #eff6ff; border-left: 4px solid #2563eb; color: #1e40af; padding: 8px 12px; border-radius: 4px; font-size: 12px;")
        tip_banner.setWordWrap(True)
        tip_banner.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        form_box_layout.addWidget(tip_banner)

        btn_row = QHBoxLayout()
        del_btn = QPushButton("🗑️ Delete Day")
        del_btn.setObjectName("secondaryBtn")
        del_btn.clicked.connect(self.delete_entry)
        btn_row.addWidget(del_btn)
        btn_row.addStretch()
        save_btn = QPushButton("💾 Save / Update Record")
        save_btn.setObjectName("primaryBtn")
        save_btn.clicked.connect(self.save)
        btn_row.addWidget(save_btn)
        form_box_layout.addLayout(btn_row)

        layout.addWidget(form_box)

        history_header = QLabel("Recorded Sales History (Click a row to edit or delete)")
        history_header.setStyleSheet("font-size: 15px; font-weight: 700; color: #1e293b; margin-top: 6px;")
        history_header.setWordWrap(True)
        layout.addWidget(history_header)

        self.t = PageTable(0, 5)
        self.t.setHorizontalHeaderLabels(["Date", "Cash in Hand", "Money for Stock", "M-Pesa Sales", "Total Sales"])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.t.setAlternatingRowColors(True)
        self.t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.itemClicked.connect(self.on_table_click)
        layout.addWidget(self.t)

        self.scroll.setWidget(self.content)
        outer_layout.addWidget(self.scroll)
        self.on_date_changed()

    def on_date_changed(self):
        d_str = self.d.date().toString("yyyy-MM-dd")
        c = conn()
        pur_stock = c.execute("SELECT COALESCE(SUM(total), 0) FROM purchases WHERE purchase_date=? AND paid_from_cash=1", (d_str,)).fetchone()[0]
        r = c.execute("SELECT sales_date, cash, COALESCE(stock_spent, 0) as stock_spent, mpesa, total FROM daily_sales WHERE sales_date=?", (d_str,)).fetchone()
        c.close()
        if pur_stock > 0:
            self.stock_val = float(pur_stock)
        elif r and r["stock_spent"] > 0:
            self.stock_val = float(r["stock_spent"])
        else:
            self.stock_val = 0.0

        if r:
            self.cash.blockSignals(True)
            self.mp.blockSignals(True)
            self.cash.setValue(float(r["cash"] or 0))
            self.mp.setValue(float(r["mpesa"] or 0))
            self.cash.blockSignals(False)
            self.mp.blockSignals(False)
        else:
            self.cash.blockSignals(True)
            self.mp.blockSignals(True)
            self.cash.setValue(0.0)
            self.mp.setValue(0.0)
            self.cash.blockSignals(False)
            self.mp.blockSignals(False)
        self.calc()

    def on_table_click(self, item):
        row = item.row()
        d_item = self.t.item(row, 0)
        if not d_item:
            return
        d_str = d_item.text()
        c = conn()
        pur_stock = c.execute("SELECT COALESCE(SUM(total), 0) FROM purchases WHERE purchase_date=? AND paid_from_cash=1", (d_str,)).fetchone()[0]
        r = c.execute("SELECT sales_date, cash, COALESCE(stock_spent, 0) as stock_spent, mpesa, total FROM daily_sales WHERE sales_date=?", (d_str,)).fetchone()
        c.close()
        if r:
            dt = datetime.strptime(r["sales_date"], "%Y-%m-%d").date()
            self.d.blockSignals(True)
            self.d.setDate(QDate(dt.year, dt.month, dt.day))
            self.d.blockSignals(False)
            self.cash.blockSignals(True)
            self.mp.blockSignals(True)
            self.cash.setValue(float(r["cash"] or 0))
            self.mp.setValue(float(r["mpesa"] or 0))
            self.cash.blockSignals(False)
            self.mp.blockSignals(False)
            if pur_stock > 0:
                self.stock_val = float(pur_stock)
            else:
                self.stock_val = float(r["stock_spent"] or 0)
            self.calc()

    def delete_entry(self):
        d_str = self.d.date().toString("yyyy-MM-dd")
        c = conn()
        r = c.execute("SELECT sales_date, cash, COALESCE(stock_spent, 0) as stock_spent, mpesa, total FROM daily_sales WHERE sales_date=?", (d_str,)).fetchone()
        c.close()
        if not r:
            QMessageBox.information(self, "No Record Found", f"No record exists for date {d_str} to delete.")
            return
        stock_val = float(r["stock_spent"] or 0)
        confirm = QMessageBox.question(
            self, "Confirm Delete Record",
            f"Are you sure you want to delete the daily sales record for {d_str}?\n\n"
            f"• Cash in Hand: {money(r['cash'])}\n"
            f"• Money Used for Stock (Auto): {money(stock_val)}\n"
            f"• M-Pesa: {money(r['mpesa'])}\n"
            f"• Total Sales: {money(r['total'])}\n\n"
            "This action cannot be undone.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            c = conn()
            c.execute("DELETE FROM daily_sales WHERE sales_date=?", (d_str,))
            c.commit()
            c.close()
            self.cash.setValue(0)
            self.mp.setValue(0)
            self.stock_val = 0.0
            self.calc()
            self.refresh()
            self.main.refresh_all()
            QMessageBox.information(self, "Deleted", f"Record for {d_str} was successfully removed.")

    def calc(self):
        c_val = self.cash.value()
        s_val = getattr(self, "stock_val", 0.0)
        m_val = self.mp.value()
        total_cash = c_val + s_val
        total_sales = total_cash + m_val
        if s_val > 0:
            self.stock_display.setText(f"{money(s_val)} (⚡ Auto)")
            self.stock_display.setStyleSheet("font-size: 13px; font-weight: 700; color: #047857; padding: 5px 10px; background: #ecfdf5; border-radius: 6px; border: 1.5px solid #a7f3d0;")
        else:
            self.stock_display.setText("KSh 0.00 (None)")
            self.stock_display.setStyleSheet("font-size: 13px; font-weight: 600; color: #64748b; padding: 5px 10px; background: #f8fafc; border-radius: 6px; border: 1.5px solid #e2e8f0;")
        self.cash_calc_display.setText(money(total_cash))
        self.total_display.setText(money(total_sales))

    def save(self):
        d = self.d.date().toString("yyyy-MM-dd")
        cash = self.cash.value()
        mp = self.mp.value()
        c = conn()
        pur_stock = c.execute("SELECT COALESCE(SUM(total), 0) FROM purchases WHERE purchase_date=? AND paid_from_cash=1", (d,)).fetchone()[0]
        if pur_stock > 0:
            stock = float(pur_stock)
        else:
            stock = getattr(self, "stock_val", 0.0)
        self.stock_val = stock
        total = cash + stock + mp
        c.execute("""INSERT INTO daily_sales(sales_date, cash, mpesa, total, stock_spent) VALUES(?,?,?,?,?)
        ON CONFLICT(sales_date) DO UPDATE SET
            cash=excluded.cash,
            mpesa=excluded.mpesa,
            total=excluded.total,
            stock_spent=excluded.stock_spent""", (d, cash, mp, total, stock))
        c.commit()
        c.close()
        self.refresh()
        self.main.refresh_all()
        msg = (
            f"Sales for {d} successfully recorded!\n\n"
            f"• Cash in Hand: {money(cash)}\n"
            f"• Money Used for Stock (Auto): {money(stock)}\n"
            f"• M-Pesa Sales: {money(mp)}\n"
            f"─────────────────────\n"
            f"• Total Store Sales: {money(total)}"
        )
        QMessageBox.information(self, "Saved", msg)

    def refresh(self):
        self.on_date_changed()
        c = conn()
        rows = c.execute("SELECT sales_date, cash, COALESCE(stock_spent, 0) as stock_spent, mpesa, total FROM daily_sales ORDER BY sales_date DESC").fetchall()
        c.close()
        self.t.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                r["sales_date"],
                money(r["cash"]),
                money(r["stock_spent"]),
                money(r["mpesa"]),
                money(r["total"])
            ]
            for j, val in enumerate(vals):
                item = QTableWidgetItem(str(val))
                if j > 0:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                else:
                    item.setTextAlignment(Qt.AlignCenter)
                self.t.setItem(i, j, item)
        self.t.fit_to_content()
        self.content.adjustSize()


class StockAdjustDialog(QDialog):
    """Modern clean dialog for physical stock counts and adjustments."""
    def __init__(self, product_name, current_stock, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Stock Adjustment — {product_name}")
        self.setFixedWidth(460)
        screen = self.screen() if hasattr(self, "screen") and self.screen() else QApplication.primaryScreen()
        avail_h = screen.availableGeometry().height() if screen else 720
        dialog_max_h = max(300, min(480, int(avail_h * 0.88)))
        self.setMaximumHeight(dialog_max_h)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)
        
        title = QLabel(f"Adjust Stock: {product_name}")
        title.setStyleSheet("font-size: 16px; font-weight: 700; color: #0f172a;")
        layout.addWidget(title)
        
        cur_box = QFrame()
        cur_box.setStyleSheet("background: #f1f5f9; border-radius: 8px; padding: 10px;")
        cur_layout = QHBoxLayout(cur_box)
        cur_label = QLabel(f"Current Recorded Stock: <b>{current_stock:g} units</b>")
        cur_label.setStyleSheet("font-size: 14px; color: #334155;")
        cur_layout.addWidget(cur_label)
        layout.addWidget(cur_box)
        
        form = QFormLayout()
        form.setSpacing(12)
        
        self.new_stock = QDoubleSpinBox()
        self.new_stock.setMaximum(999999)
        self.new_stock.setDecimals(2)
        self.new_stock.setValue(current_stock)
        self.new_stock.setSuffix(" units")
        
        self.diff_label = QLabel("Difference: 0 units")
        self.diff_label.setStyleSheet("font-weight: 600; color: #64748b;")
        
        def update_diff():
            diff = self.new_stock.value() - current_stock
            if diff > 0:
                self.diff_label.setText(f"Difference: +{diff:g} units (Addition)")
                self.diff_label.setStyleSheet("font-weight: 600; color: #059669;")
            elif diff < 0:
                self.diff_label.setText(f"Difference: {diff:g} units (Reduction)")
                self.diff_label.setStyleSheet("font-weight: 600; color: #e11d48;")
            else:
                self.diff_label.setText("Difference: 0 units (No Change)")
                self.diff_label.setStyleSheet("font-weight: 600; color: #64748b;")
        
        self.new_stock.valueChanged.connect(update_diff)
        
        self.reason = QLineEdit()
        self.reason.setPlaceholderText("e.g. Physical inventory count, damaged goods, shrinkage")
        
        form.addRow("Actual Stock Count:", self.new_stock)
        form.addRow("", self.diff_label)
        form.addRow("Reason for Adjustment:", self.reason)
        layout.addLayout(form)
        
        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

class ProductEditor(QDialog):
    """Modern modal dialog for adding and editing products."""
    def __init__(self, parent=None, product=None):
        super().__init__(parent)
        self.product = product
        self._calc_lock = False
        self.setWindowTitle("Edit Product" if product else "Add New Product")

        screen = self.screen() if hasattr(self, "screen") and self.screen() else QApplication.primaryScreen()
        avail_geo = screen.availableGeometry() if screen else None
        avail_w = avail_geo.width() if avail_geo else 1280
        avail_h = avail_geo.height() if avail_geo else 720
        dialog_w = min(avail_w - 24, max(560, min(700, int(avail_w * 0.90))))
        dialog_max_h = max(380, min(720, int(avail_h * 0.88)))

        self.setMinimumWidth(min(580, dialog_w))
        self.setMaximumHeight(dialog_max_h)
        
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(22, 16, 22, 16)
        root_layout.setSpacing(10)
        
        t = QLabel("Edit Product Details" if product else "Add New Product to Catalog")
        t.setStyleSheet("font-size: 16px; font-weight: 700; color: #0f172a;")
        t.setWordWrap(True)
        sub = QLabel("Configure product name, category, pack unit size, stock, and pricing")
        sub.setStyleSheet("font-size: 12px; color: #64748b; margin-bottom: 2px;")
        sub.setWordWrap(True)
        root_layout.addWidget(t)
        root_layout.addWidget(sub)

        sep_top = QFrame()
        sep_top.setFrameShape(QFrame.HLine)
        sep_top.setFrameShadow(QFrame.Sunken)
        sep_top.setStyleSheet("color: #e2e8f0; margin-bottom: 2px;")
        root_layout.addWidget(sep_top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
        """)

        scroll_content = QWidget()
        scroll_content.setObjectName("productEditorScrollContent")
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(2, 2, 10, 2)
        scroll_layout.setSpacing(10)
        
        f = QFormLayout()
        f.setSpacing(10)
        f.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        f.setRowWrapPolicy(QFormLayout.DontWrapRows)
        
        self.name = QLineEdit()
        self.name.setPlaceholderText("Product name & size (e.g. Kabras Sugar 1KG)")
        if product:
            self.name.setText(product["name"] or "")
            
        self.cat = QLineEdit()
        self.cat.setPlaceholderText("Category (e.g. Flour, Sugar, Cooking Oil)")
        if product:
            self.cat.setText(product["category"] or "")

        self.pack = QSpinBox()
        self.pack.setMaximum(100000)
        self.pack.setMinimum(1)
        init_pack = 1
        if product:
            if "unit" in product and product["unit"]:
                init_pack = int(product["unit"])
            elif "pack_size" in product and product["pack_size"]:
                init_pack = int(product["pack_size"])
        self.pack.setValue(init_pack)
        self.pack.setToolTip("Number of individual units contained in one pack (e.g. if one pack contains 12 pieces, Unit = 12)")
        
        self.bp = QDoubleSpinBox()
        self.bp.setMaximum(999999)
        self.bp.setDecimals(2)
        self.bp.setPrefix("KSh ")
        if product:
            self.bp.setValue(float(product["bp"] or 0))

        self.sp = QDoubleSpinBox()
        self.sp.setMaximum(999999)
        self.sp.setDecimals(2)
        self.sp.setPrefix("KSh ")
        if product:
            self.sp.setValue(float(product["sp"] or 0))

        self.reorder = QDoubleSpinBox()
        self.reorder.setMaximum(999999)
        self.reorder.setDecimals(2)
        if product:
            reorder_val = product["reorder_level"] if "reorder_level" in product and product["reorder_level"] else 0
            self.reorder.setValue(float(reorder_val or 0))

        f.addRow("Product Name *:", self.name)
        f.addRow("Category:", self.cat)
        f.addRow("Unit (Units per Pack) *:", self.pack)

        if not product:
            self.stock_date = QDateEdit(QDate.currentDate())
            self.stock_date.setCalendarPopup(True)
            self.stock_date.setDisplayFormat("dd/MM/yyyy")
            f.addRow("Purchase / Stock Date *:", self.stock_date)

            stock_layout = QHBoxLayout()
            stock_layout.setSpacing(8)
            self.stock = QDoubleSpinBox()
            self.stock.setMaximum(999999)
            self.stock.setDecimals(2)
            self.stock.setValue(0)
            self.stock.setSuffix(" units")

            self.stock_pack_lbl = QLabel("(= 0 pk)")
            self.stock_pack_lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #4338ca; background: #e0e7ff; padding: 3px 8px; border-radius: 4px;")
            stock_layout.addWidget(self.stock, 1)
            stock_layout.addWidget(self.stock_pack_lbl)
            f.addRow("Initial Stock (Units):", stock_layout)

            self.stock_cost = QDoubleSpinBox()
            self.stock_cost.setMaximum(999999999)
            self.stock_cost.setDecimals(2)
            self.stock_cost.setPrefix("KSh ")
            self.stock_cost.setValue(0)
            self.stock_cost.setToolTip("Total cost paid for the initial stock. The system will divide this cost by units to generate the Buying Price (BP).")
            f.addRow("Cost of Stock:", self.stock_cost)

            paid_box = QVBoxLayout()
            paid_box.setSpacing(3)
            self.btn_paid_from_cash = QPushButton("💵 Initial Stock Paid with Money in Hand: NO")
            self.btn_paid_from_cash.setCheckable(True)
            self.btn_paid_from_cash.setCursor(Qt.PointingHandCursor)
            self.paid_note = QLabel("Click above if paid from cash drawer (counts in Daily Sales)")
            self.paid_note.setWordWrap(True)
            def update_editor_paid_style():
                if self.btn_paid_from_cash.isChecked():
                    self.btn_paid_from_cash.setText("✅ Initial Stock Paid with Money in Hand: YES")
                    self.btn_paid_from_cash.setStyleSheet(
                        "background-color: #ecfdf5; color: #047857; font-weight: 700; "
                        "border: 2px solid #10b981; border-radius: 8px; padding: 6px 12px; font-size: 12px;"
                    )
                    self.paid_note.setText("Counts toward stock spent in Daily Sales")
                    self.paid_note.setStyleSheet("font-size: 11px; color: #047857; font-weight: 600;")
                else:
                    self.btn_paid_from_cash.setText("💵 Initial Stock Paid with Money in Hand: NO")
                    self.btn_paid_from_cash.setStyleSheet(
                        "background-color: #f8fafc; color: #64748b; font-weight: 600; "
                        "border: 1.5px dashed #cbd5e1; border-radius: 8px; padding: 6px 12px; font-size: 12px;"
                    )
                    self.paid_note.setText("Click above if paid from cash drawer (counts in Daily Sales)")
                    self.paid_note.setStyleSheet("font-size: 11px; color: #64748b; font-weight: 500;")
            self.btn_paid_from_cash.toggled.connect(lambda _: update_editor_paid_style())
            update_editor_paid_style()
            paid_box.addWidget(self.btn_paid_from_cash)
            paid_box.addWidget(self.paid_note)
            f.addRow("Paid with Cash?:", paid_box)

        bp_box = QVBoxLayout()
        bp_box.setSpacing(3)
        bp_box.addWidget(self.bp)
        if not product:
            self.bp_note = QLabel("💡 Auto-generated: Cost of Stock ÷ Units")
            self.bp_note.setStyleSheet("font-size: 11px; color: #64748b; font-weight: 500;")
            self.bp_note.setWordWrap(True)
            bp_box.addWidget(self.bp_note)
        f.addRow("Buying Price (BP):", bp_box)

        f.addRow("Selling Price (SP):", self.sp)
        f.addRow("Reorder Level:", self.reorder)
        scroll_layout.addLayout(f)

        if not product:
            self.stock.valueChanged.connect(self.update_stock_pack_label)
            self.stock.valueChanged.connect(self.calc_bp)
            self.stock_cost.valueChanged.connect(self.calc_bp)
            self.bp.valueChanged.connect(self.on_bp_changed)
            self.pack.valueChanged.connect(self.update_stock_pack_label)
            self.pack.valueChanged.connect(self.calc_bp)
            self.update_stock_pack_label()

        scroll.setWidget(scroll_content)
        root_layout.addWidget(scroll, 1)

        sep_btm = QFrame()
        sep_btm.setFrameShape(QFrame.HLine)
        sep_btm.setFrameShadow(QFrame.Sunken)
        sep_btm.setStyleSheet("color: #e2e8f0; margin-top: 2px;")
        root_layout.addWidget(sep_btm)
        
        b = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        b.accepted.connect(self.accept)
        b.rejected.connect(self.reject)
        root_layout.addWidget(b)

        scroll_content.adjustSize()
        preferred_h = scroll_content.sizeHint().height() + 165
        self.resize(dialog_w, min(dialog_max_h, max(400, preferred_h)))

    def update_stock_pack_label(self):
        p = self.pack.value() if hasattr(self, "pack") else 1
        s = self.stock.value() if hasattr(self, "stock") else 0
        if hasattr(self, "stock_pack_lbl"):
            if p > 0:
                pk_count = s / p
                if pk_count == int(pk_count):
                    self.stock_pack_lbl.setText(f"= {int(pk_count)} pk")
                else:
                    self.stock_pack_lbl.setText(f"= {pk_count:.1f} pk")
            else:
                self.stock_pack_lbl.setText(f"= {s:g} units")

    def calc_bp(self):
        if self._calc_lock:
            return
        units = self.stock.value() if hasattr(self, "stock") else 0
        cost = self.stock_cost.value() if hasattr(self, "stock_cost") else 0
        pack = self.pack.value() if hasattr(self, "pack") else 1

        effective_units = units if units > 0 else (pack if cost > 0 else 0)

        if effective_units > 0 and cost > 0:
            self._calc_lock = True
            computed_bp = cost / effective_units
            self.bp.setValue(computed_bp)
            if hasattr(self, "bp_note"):
                if units > 0:
                    self.bp_note.setText(f"⚡ Auto BP: KSh {cost:,.2f} ÷ {units:g} units = KSh {computed_bp:,.2f}/unit")
                else:
                    self.bp_note.setText(f"⚡ Auto BP: KSh {cost:,.2f} ÷ {pack} units (1 pk) = KSh {computed_bp:,.2f}/unit")
                self.bp_note.setStyleSheet("font-size: 11px; color: #16a34a; font-weight: 600;")
            self._calc_lock = False
        else:
            if hasattr(self, "bp_note"):
                self.bp_note.setText("💡 Auto-generated: Cost of Stock ÷ Units")
                self.bp_note.setStyleSheet("font-size: 11px; color: #64748b; font-weight: 500;")

    def on_bp_changed(self):
        if self._calc_lock:
            return
        units = self.stock.value() if hasattr(self, "stock") else 0
        bp_val = self.bp.value()
        if units > 0 and hasattr(self, "stock_cost"):
            self._calc_lock = True
            self.stock_cost.setValue(bp_val * units)
            if hasattr(self, "bp_note"):
                self.bp_note.setText(f"⚡ Stock Cost synced: {units:g} units × KSh {bp_val:,.2f} = KSh {bp_val * units:,.2f}")
                self.bp_note.setStyleSheet("font-size: 11px; color: #2563eb; font-weight: 600;")
            self._calc_lock = False

    def data(self):
        stock_val = self.stock.value() if hasattr(self, "stock") else 0.0
        cost_val = self.stock_cost.value() if hasattr(self, "stock_cost") else 0.0
        paid_from_cash = 1 if (hasattr(self, "btn_paid_from_cash") and self.btn_paid_from_cash.isChecked()) else 0
        stock_date_str = self.stock_date.date().toString("yyyy-MM-dd") if hasattr(self, "stock_date") else date.today().isoformat()
        return (
            self.name.text().strip(),
            self.cat.text().strip(),
            self.bp.value(),
            self.sp.value(),
            stock_val,
            self.pack.value(),
            self.reorder.value(),
            cost_val,
            paid_from_cash,
            stock_date_str
        )


class DeleteProductDialog(QDialog):
    """Confirmation dialog when deleting a product that already has bought stock."""

    def __init__(self, pid, name, purchase_count, total_qty, total_spent, other_products, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Delete Product & Bought Stock")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(18, 18, 18, 18)

        warn = QLabel(
            f"⚠️ <b>{name}</b> has <b>{purchase_count}</b> purchase record(s) "
            f"(Total Qty: <b>{total_qty:g}</b>, Total Spent: <b>{money(total_spent)}</b>).<br><br>"
            "Choose what to do with the already bought stock:"
        )
        warn.setWordWrap(True)
        warn.setStyleSheet("font-size: 13px; color: #1e293b;")
        layout.addWidget(warn)

        self.rb_relocate = QRadioButton("Move (relocate) bought stock to another product, then delete this one")
        self.rb_relocate.setChecked(True)
        self.rb_delete_all = QRadioButton("Delete this product AND all its bought stock permanently")

        if not other_products:
            self.rb_relocate.setEnabled(False)
            self.rb_delete_all.setChecked(True)

        layout.addWidget(self.rb_relocate)

        self.target_combo = QComboBox()
        self.target_combo.setEditable(True)
        self.target_combo.setInsertPolicy(QComboBox.NoInsert)
        self.target_combo.lineEdit().setPlaceholderText("Search or select target product...")
        for op in other_products:
            cat = f" ({op['category']})" if op["category"] else ""
            self.target_combo.addItem(f"{op['name']}{cat}", op["id"])
        self.target_combo.setEnabled(bool(other_products))
        layout.addWidget(self.target_combo)

        layout.addWidget(self.rb_delete_all)

        self.rb_relocate.toggled.connect(lambda checked: self.target_combo.setEnabled(checked and bool(other_products)))

        btns = QHBoxLayout()
        btns.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.setObjectName("secondaryBtn")
        btn_cancel.clicked.connect(self.reject)
        btn_ok = QPushButton("Confirm")
        btn_ok.setObjectName("dangerBtn")
        btn_ok.clicked.connect(self.accept)
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_ok)
        layout.addLayout(btns)

    def get_choice(self):
        if self.rb_relocate.isChecked():
            idx = self.target_combo.currentIndex()
            target_id = self.target_combo.itemData(idx) if idx >= 0 else None
            return "relocate", target_id
        return "delete_all", None


class ProductCycleDialog(QDialog):
    """Detailed purchase cycle inspection dialog for a product."""
    def __init__(self, product_data, parent=None):
        super().__init__(parent)
        self.product = product_data
        self.setWindowTitle(f"Purchase Cycles & Stock Breakdown — {product_data['name']}")
        screen = self.screen() if hasattr(self, "screen") and self.screen() else QApplication.primaryScreen()
        avail_h = screen.availableGeometry().height() if screen else 720
        dialog_h = max(380, min(530, int(avail_h * 0.88)))
        self.resize(800, dialog_h)
        self.setMaximumHeight(int(avail_h * 0.92))
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)
        
        # Header
        top_box = QHBoxLayout()
        header_text = QVBoxLayout()
        t = QLabel(f"📦  {product_data['name']}")
        t.setStyleSheet("font-size: 18px; font-weight: 800; color: #0f172a;")
        unit = product_data["unit"]
        sub = QLabel(
            f"Category: <b>{product_data['category'] or 'General'}</b> • "
            f"Unit (Pack Size): <b>{unit} pcs/pack</b> • "
            f"Total Price Bought: <b>{money(product_data.get('total_cost_bought', 0))}</b> • "
            f"Buying Price: <b>{money(product_data['bp'])}</b> • "
            f"Selling Price: <b>{money(product_data['sp'])}</b>"
        )
        sub.setStyleSheet("font-size: 12px; color: #64748b;")
        header_text.addWidget(t)
        header_text.addWidget(sub)
        top_box.addLayout(header_text)
        top_box.addStretch()
        layout.addLayout(top_box)
        
        # Summary KPI cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        
        sold_u = product_data["stock_sold"]
        curr_u = product_data["current_stock"]
        profit_val = product_data["profit_sold"]
        n_batches = product_data["purchase_count"]
        n_sold = len(product_data["sold_batches"])
        n_active = len(product_data["active_batches"])
        total_spent = product_data.get("total_cost_bought", 0.0)
        
        card1 = Card("Total Purchases", f"{n_batches} Batches", accent="cyan", subtitle=f"{money(total_spent)} spent ({sold_u + curr_u:g}u)")
        card2 = Card("Stock Sold", f"{sold_u:g} units", accent="indigo", subtitle=f"{n_sold} batch{'es' if n_sold!=1 else ''} sold")
        card3 = Card("Current Stock", f"{curr_u:g} units", accent="emerald", subtitle=f"{n_active} active batch{'es' if n_active!=1 else ''}")
        card4 = Card("Profit Realized", money(profit_val), accent="amber", subtitle="From sold stock")
        exp_prof_val = product_data.get("expected_profit", 0.0)
        card5 = Card("Profit If All Sold", money(exp_prof_val), accent="emerald", subtitle="From active stock")
        
        for c_card in [card1, card2, card3, card4, card5]:
            kpi_row.addWidget(c_card)
        layout.addLayout(kpi_row)
        
        # Rule Explanation banner
        rule_banner = QLabel(
            "ℹ️ <b>Purchase Cycle Logic:</b> When a new stock is bought, the previous stock is considered fully sold/depleted, "
            "increasing Stock Sold and realizing profit. The latest purchase remains in active Current Stock."
        )
        rule_banner.setObjectName("infoBanner")
        rule_banner.setWordWrap(True)
        layout.addWidget(rule_banner)
        
        # Table of Purchases
        table_lbl = QLabel("Purchase Batches Chronological Order:")
        table_lbl.setStyleSheet("font-weight: 700; color: #334155; margin-top: 4px;")
        layout.addWidget(table_lbl)
        
        table = PageTable(0, 8)
        table.setHorizontalHeaderLabels([
            "Batch #", "Purchase Date", "Supplier", "Packs", "Units (Qty)", "Buying Price", "Batch Total", "Status & Profit"
        ])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        table.setAlternatingRowColors(True)
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        
        all_purchases = product_data["sold_batches"] + product_data["active_batches"]
        all_purchases = sorted(all_purchases, key=lambda x: (x["purchase_date"], x["id"]))
        
        table.setRowCount(len(all_purchases))
        for idx, pu in enumerate(all_purchases):
            batch_num = idx + 1
            is_sold = (batch_num <= n_batches - 1)
            packs = (pu["qty"] / unit) if unit > 0 else pu["qty"]
            
            if is_sold:
                cost = pu["total"] if pu["total"] > 0 else (pu["qty"] * pu["bp"])
                sp_used = product_data["sp"]
                p_profit = (pu["qty"] * sp_used) - cost
                status_text = f"✅ SOLD (+{money(p_profit)})"
                status_color = "#059669"
            else:
                cost = pu["total"] if pu["total"] > 0 else (pu["qty"] * pu["bp"])
                sp_used = product_data["sp"]
                b_profit = (pu["qty"] * sp_used) - cost if sp_used > 0 else 0.0
                status_text = f"📦 ACTIVE (+{money(b_profit)} if sold)" if sp_used > 0 else "📦 ACTIVE (Current Stock)"
                status_color = "#2563eb"
                
            row_items = [
                f"Batch #{batch_num}",
                pu["purchase_date"],
                pu["supplier"] or "Direct",
                f"{packs:g} pk" if unit > 1 else "—",
                f"{pu['qty']:g}",
                money(pu["bp"]),
                money(pu["total"]),
                status_text
            ]
            
            for col_idx, val in enumerate(row_items):
                item = QTableWidgetItem(val)
                if col_idx in [0, 1, 3, 4]:
                    item.setTextAlignment(Qt.AlignCenter)
                elif col_idx in [5, 6]:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                elif col_idx == 7:
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setFont(QFont("Segoe UI", 9, QFont.Bold))
                    item.setForeground(QColor(status_color))
                table.setItem(idx, col_idx, item)
                
        table.fit_to_content(min_h=160)
        layout.addWidget(table)

        if product_data.get("adjustments"):
            adj_box = QFrame()
            adj_box.setStyleSheet("background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 14px;")
            adj_layout = QVBoxLayout(adj_box)
            adj_layout.setSpacing(4)
            adj_title = QLabel(f"⚖️ <b>Manual Stock Count / Adjustments ({product_data['net_adjustment']:+g} units net):</b>")
            adj_title.setStyleSheet("color: #334155; font-size: 12px;")
            adj_layout.addWidget(adj_title)
            for a in product_data["adjustments"]:
                line = QLabel(f"• <b>{a['adjustment_date']}</b>: Counted from {a['old_stock']:g} to <b>{a['new_stock']:g} units</b> ({a['difference']:+g} units) — <i>{a['reason']}</i>")
                line.setStyleSheet("color: #64748b; font-size: 11px;")
                adj_layout.addWidget(line)
            layout.addWidget(adj_box)
        
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        close_btn = QPushButton("Close")
        close_btn.setObjectName("secondaryBtn")
        close_btn.clicked.connect(self.accept)
        btn_box.addWidget(close_btn)
        layout.addLayout(btn_box)


class Products(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self._cached_inventory = []
        self.build()
        self.refresh()

    def build(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")
        self.scroll.verticalScrollBar().setSingleStep(25)

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        layout.addWidget(PageHeader(
            "Product & Stock Inventory",
            "Automatic purchase-cycle inventory: tracks Units per pack, Stock Sold, Current Stock, Expected Profit, and Profit of Stock Sold"
        ))

        # KPI Metric Cards Grid (2x2 Grid for responsive fitting)
        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(12)
        cards_grid.setVerticalSpacing(10)

        self.card_stock_val = Card("Total Stock Bought", "KSh 0.00", accent="amber", subtitle="Spend")
        self.card_total_sell_price = Card("Total Selling Price", "KSh 0.00", accent="indigo", subtitle="Value")
        self.card_profit_all_sold = Card("Expected Profit", "KSh 0.00", accent="emerald", subtitle="Projected")
        self.card_profit_sold = Card("Profit of Stock Sold", "KSh 0.00", accent="cyan", subtitle="Realized")

        cards_grid.addWidget(self.card_stock_val, 0, 0)
        cards_grid.addWidget(self.card_total_sell_price, 0, 1)
        cards_grid.addWidget(self.card_profit_sold, 1, 0)
        cards_grid.addWidget(self.card_profit_all_sold, 1, 1)
        layout.addLayout(cards_grid)

        # Dedicated Top Section: Top 20 Best-Selling Products Performance & Profit Category
        layout.addWidget(self.build_top_sales_section())

        # Informational Banner explaining the exact automated purchase-cycle logic
        self.info_status = QLabel(
            "ℹ️ <b>Automated Purchase-Cycle Stock Logic:</b> "
            "Stock and sales are calculated automatically based on purchase cycles without manual counting: "
            "When a product is first purchased, that stock remains active in <b>Current Stock</b>. "
            "When a new stock purchase is recorded, the previous stock is assumed fully sold/depleted, "
            "automatically increasing <b>Stock Sold</b> and computing <b>Profit of Stock Sold</b>. "
            "The latest purchase becomes active Current Stock, and the cycle continues automatically."
        )
        self.info_status.setObjectName("infoBanner")
        self.info_status.setWordWrap(True)
        layout.addWidget(self.info_status)

        # Search, Filter and Action Bar
        filter_bar = QHBoxLayout()
        filter_bar.setSpacing(10)

        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍  Search products by name or category...")
        self.search.textChanged.connect(self.filter_table)

        self.cat_filter = QComboBox()
        self.cat_filter.addItem("All Categories")
        self.cat_filter.currentIndexChanged.connect(self.filter_table)

        self.sold_filter = QCheckBox("Sold items only")
        self.sold_filter.stateChanged.connect(self.filter_table)

        filter_bar.addWidget(self.search, 2)
        filter_bar.addWidget(self.cat_filter, 1)
        filter_bar.addWidget(self.sold_filter)
        layout.addLayout(filter_bar)

        btn_bar = QHBoxLayout()
        btn_bar.setSpacing(8)

        add = QPushButton("➕ Add Product")
        add.setObjectName("primaryBtn")
        add.clicked.connect(self.add)

        edit = QPushButton("✏️ Edit")
        edit.setObjectName("secondaryBtn")
        edit.clicked.connect(self.edit_selected)

        cycles = QPushButton("📜 Cycles")
        cycles.setObjectName("secondaryBtn")
        cycles.setToolTip("View purchase cycles for selected product")
        cycles.clicked.connect(self.view_cycles)

        adj = QPushButton("⚖️ Adjust")
        adj.setObjectName("secondaryBtn")
        adj.setToolTip("Stock count and adjustments")
        adj.clicked.connect(self.adjust)

        delete_btn = QPushButton("🗑️ Delete")
        delete_btn.setObjectName("dangerBtn")
        delete_btn.setToolTip("Delete selected product or relocate its bought stock to another product")
        delete_btn.clicked.connect(self.delete_selected)

        btn_bar.addWidget(add)
        btn_bar.addWidget(edit)
        btn_bar.addWidget(cycles)
        btn_bar.addWidget(adj)
        btn_bar.addWidget(delete_btn)
        btn_bar.addStretch()
        layout.addLayout(btn_bar)

        # The Inventory Table (10 columns: Product, Category, Unit, Buying Price, Selling Price, Stock Sold, Current Stock, Total Price of Stock Bought, Profit of Stock Sold, Profit If All Sold)
        self.t = PageTable(0, 10)
        self.t.setHorizontalHeaderLabels([
            "Product",
            "Category",
            "Unit",
            "Buying Price",
            "Selling Price",
            "Stock Sold",
            "Current Stock",
            "Total Price of Stock Bought",
            "Profit of Stock Sold",
            "Expected Profit"
        ])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.t.setAlternatingRowColors(True)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.setSortingEnabled(True)
        self.t.setContextMenuPolicy(Qt.CustomContextMenu)
        self.t.customContextMenuRequested.connect(self.on_context_menu)
        self.t.doubleClicked.connect(self.view_cycles)
        layout.addWidget(self.t)

        self.scroll.setWidget(self.content)
        outer_layout.addWidget(self.scroll)

    def build_top_sales_section(self):
        self.top_sales_section = QFrame()
        self.top_sales_section.setObjectName("topSalesSection")
        sec_layout = QVBoxLayout(self.top_sales_section)
        sec_layout.setContentsMargins(18, 16, 18, 16)
        sec_layout.setSpacing(12)

        # Header Row 1: Title, Subtitle, Badge, and Collapse button
        row1 = QHBoxLayout()
        row1.setSpacing(10)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        t_lbl = QLabel("🏆 Top 20 Products — Highest Total Stock Bought in KSh")
        t_lbl.setStyleSheet("font-size: 15px; font-weight: 800; color: #1e1b4b; letter-spacing: 0.3px;")
        t_lbl.setWordWrap(True)
        s_lbl = QLabel("Products categorized by highest all-time purchase spend in KSh — whole stock bought, stock sold, realized profit, and expected profit")
        s_lbl.setStyleSheet("font-size: 12px; color: #4338ca;")
        s_lbl.setWordWrap(True)
        title_box.addWidget(t_lbl)
        title_box.addWidget(s_lbl)
        row1.addLayout(title_box, 1)

        self.top_badge = QLabel("⭐ Top 20")
        self.top_badge.setStyleSheet("background: #e0e7ff; color: #3730a3; font-size: 11px; font-weight: 700; padding: 4px 8px; border-radius: 10px; border: 1px solid #c7d2fe;")
        row1.addWidget(self.top_badge)

        self.btn_toggle_top = QPushButton("▲ Collapse")
        self.btn_toggle_top.setObjectName("secondaryBtn")
        self.btn_toggle_top.setFixedHeight(28)
        self.btn_toggle_top.setStyleSheet("padding: 2px 8px; font-size: 11px; font-weight: 600;")
        self.btn_toggle_top.clicked.connect(self.toggle_top_table)
        row1.addWidget(self.btn_toggle_top)

        sec_layout.addLayout(row1)

        # Header Row 2: Category Filter & Rank By Selector
        row2 = QHBoxLayout()
        row2.setSpacing(10)

        lbl_cat = QLabel("Category:")
        lbl_cat.setStyleSheet("font-size: 11px; font-weight: 700; color: #3730a3;")
        row2.addWidget(lbl_cat)

        self.top_cat_filter = QComboBox()
        self.top_cat_filter.addItem("All Categories")
        self.top_cat_filter.setMinimumWidth(120)
        self.top_cat_filter.currentIndexChanged.connect(self.refresh_top_sales_table)
        row2.addWidget(self.top_cat_filter)

        row2.addSpacing(14)

        lbl_sort = QLabel("Rank by:")
        lbl_sort.setStyleSheet("font-size: 11px; font-weight: 700; color: #3730a3;")
        row2.addWidget(lbl_sort)

        self.top_sort_combo = QComboBox()
        self.top_sort_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.top_sort_combo.setMinimumContentsLength(16)
        self.top_sort_combo.addItem("Highest Total Stock Bought (KSh)")
        self.top_sort_combo.addItem("Most Sales (Units)")
        self.top_sort_combo.addItem("Sales Value (KSh)")
        self.top_sort_combo.addItem("Highest Profit Made (KSh)")
        self.top_sort_combo.currentIndexChanged.connect(self.refresh_top_sales_table)
        row2.addWidget(self.top_sort_combo)
        row2.addStretch()

        sec_layout.addLayout(row2)

        # Top 20 Table Container (can be collapsed / expanded)
        self.top_table_container = QWidget()
        top_tbl_lay = QVBoxLayout(self.top_table_container)
        top_tbl_lay.setContentsMargins(0, 4, 0, 0)
        top_tbl_lay.setSpacing(6)

        self.top_table = PageTable(0, 10)
        self.top_table.setHorizontalHeaderLabels([
            "Rank",
            "Product",
            "Category",
            "Total Stock Bought (All-Time)",
            "Stock Sold (Units)",
            "Sales Revenue",
            "Profit Made So Far",
            "Expected Profit",
            "Current Stock",
            "Return on Spend"
        ])
        self.top_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.top_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.top_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.top_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.top_table.setAlternatingRowColors(True)
        self.top_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.top_table.setSortingEnabled(True)
        self.top_table.doubleClicked.connect(self.view_cycles_for_top_table)
        top_tbl_lay.addWidget(self.top_table)

        sec_layout.addWidget(self.top_table_container)
        return self.top_sales_section

    def toggle_top_table(self):
        is_vis = self.top_table_container.isVisible()
        self.top_table_container.setVisible(not is_vis)
        self.btn_toggle_top.setText("▼ Expand Table" if is_vis else "▲ Collapse Table")
        if not is_vis:
            self.top_table.fit_to_content(min_h=120)
        self.content.adjustSize()

    def view_cycles_for_top_table(self):
        r = self.top_table.currentRow()
        if r < 0:
            return
        item_prod = self.top_table.item(r, 1)
        pid = item_prod.data(Qt.UserRole + 1) if item_prod else None
        if not pid:
            return
        p_data = compute_product_cycle_stock(pid)
        if p_data:
            dlg = ProductCycleDialog(p_data, self)
            dlg.exec()

    def refresh_top_sales_table(self):
        if not hasattr(self, "_cached_inventory") or not self._cached_inventory:
            return

        cat_choice = self.top_cat_filter.currentText()
        sort_mode = self.top_sort_combo.currentIndex()

        # Filter by category if selected
        candidates = []
        for p in self._cached_inventory:
            if cat_choice != "All Categories" and p["category"] != cat_choice:
                continue
            candidates.append(p)

        # Categorize by selected rank mode
        if sort_mode == 0:
            # 0: Highest Total Stock Bought in KSh all-time (requested default)
            candidates.sort(
                key=lambda x: (
                    x.get("total_cost_bought", 0.0),
                    x.get("stock_sold", 0.0),
                    x.get("profit_sold", 0.0)
                ),
                reverse=True
            )
        elif sort_mode == 1:
            # 1: Most Sales (Units)
            candidates.sort(
                key=lambda x: (
                    x.get("stock_sold", 0.0),
                    x.get("stock_sold", 0.0) * (x.get("sp") or 0.0),
                    x.get("total_cost_bought", 0.0)
                ),
                reverse=True
            )
        elif sort_mode == 2:
            # 2: Sales Value (KSh)
            candidates.sort(
                key=lambda x: (
                    x.get("stock_sold", 0.0) * (x.get("sp") or 0.0),
                    x.get("stock_sold", 0.0),
                    x.get("total_cost_bought", 0.0)
                ),
                reverse=True
            )
        elif sort_mode == 3:
            # 3: Highest Profit Made (KSh)
            candidates.sort(
                key=lambda x: (
                    x.get("profit_sold", 0.0),
                    x.get("total_cost_bought", 0.0),
                    x.get("stock_sold", 0.0)
                ),
                reverse=True
            )

        # Categorize only 20 items in that list
        top20 = candidates[:20]

        self.top_badge.setText(f"⭐ Top {len(top20)} Items Categorized")

        # Populate top table
        self.top_table.setSortingEnabled(False)
        self.top_table.setRowCount(len(top20))

        for idx, p in enumerate(top20):
            rank_num = idx + 1
            if rank_num == 1:
                rank_str = "🥇 1"
            elif rank_num == 2:
                rank_str = "🥈 2"
            elif rank_num == 3:
                rank_str = "🥉 3"
            else:
                rank_str = f"#{rank_num}"

            # 0: Rank
            item_rank = NumericTableWidgetItem(rank_str)
            item_rank.setData(Qt.UserRole, rank_num)
            item_rank.setTextAlignment(Qt.AlignCenter)
            item_rank.setFont(QFont("Segoe UI", 9, QFont.Bold))
            self.top_table.setItem(idx, 0, item_rank)

            # 1: Product Name
            item_name = NumericTableWidgetItem(p["name"])
            item_name.setData(Qt.UserRole, p["name"].lower())
            item_name.setData(Qt.UserRole + 1, p["product_id"])
            item_name.setFont(QFont("Segoe UI", 9, QFont.Bold))
            item_name.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self.top_table.setItem(idx, 1, item_name)

            # 2: Category
            cat_str = p["category"] or "—"
            item_cat = NumericTableWidgetItem(cat_str)
            item_cat.setData(Qt.UserRole, cat_str.lower())
            item_cat.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            item_cat.setForeground(QColor("#475569"))
            self.top_table.setItem(idx, 2, item_cat)

            # 3: Total Stock Bought Cost ("highest total stock bought in ksh all time")
            cost_bought = p.get("total_cost_bought", 0.0)
            item_cost = NumericTableWidgetItem(money(cost_bought))
            item_cost.setData(Qt.UserRole, cost_bought)
            item_cost.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item_cost.setFont(QFont("Segoe UI", 9, QFont.Bold))
            item_cost.setForeground(QColor("#1d4ed8"))
            tot_bought = p.get("total_bought", 0.0)
            item_cost.setToolTip(
                f"Total spend to buy all {tot_bought:g} units: {money(cost_bought)}\n"
                f"• Cost of depleted/sold stock: {money(p.get('sold_cost', 0.0))}\n"
                f"• Cost of active stock on hand: {money(p.get('current_cost', 0.0))}"
            )
            self.top_table.setItem(idx, 3, item_cost)

            # 4: Stock Sold (Units)
            sold_qty = p.get("stock_sold", 0.0)
            item_sold = NumericTableWidgetItem(f"{sold_qty:g}")
            item_sold.setData(Qt.UserRole, sold_qty)
            item_sold.setTextAlignment(Qt.AlignCenter)
            item_sold.setFont(QFont("Segoe UI", 9, QFont.Bold))
            if sold_qty > 0:
                item_sold.setForeground(QColor("#4338ca"))
                unit = p.get("unit", 1)
                item_sold.setToolTip(f"{sold_qty:g} units sold ({(sold_qty/unit):g} packs of {unit}) across {len(p.get('sold_batches', []))} depleted batches")
            else:
                item_sold.setForeground(QColor("#94a3b8"))
                item_sold.setToolTip("No stock sold yet")
            self.top_table.setItem(idx, 4, item_sold)

            # 5: Sales Revenue
            rev_val = sold_qty * (p.get("sp") or 0.0)
            item_rev = NumericTableWidgetItem(money(rev_val))
            item_rev.setData(Qt.UserRole, rev_val)
            item_rev.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item_rev.setFont(QFont("Segoe UI", 9, QFont.Bold))
            item_rev.setForeground(QColor("#0f172a"))
            item_rev.setToolTip(f"{sold_qty:g} units × {money(p.get('sp', 0.0))} Selling Price = {money(rev_val)}")
            self.top_table.setItem(idx, 5, item_rev)

            # 6: Profit Made So Far ("and the profit it has made so far")
            profit_so_far = p.get("profit_sold", 0.0)
            item_p_sold = NumericTableWidgetItem(money(profit_so_far))
            item_p_sold.setData(Qt.UserRole, profit_so_far)
            item_p_sold.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item_p_sold.setFont(QFont("Segoe UI", 9, QFont.Bold))
            if profit_so_far > 0:
                item_p_sold.setForeground(QColor("#059669"))
                item_p_sold.setToolTip(f"Realized profit from {sold_qty:g} units sold: {money(profit_so_far)}")
            elif profit_so_far < 0:
                item_p_sold.setForeground(QColor("#ef4444"))
                item_p_sold.setToolTip(f"Realized loss: {money(profit_so_far)}")
            else:
                item_p_sold.setForeground(QColor("#94a3b8"))
                item_p_sold.setToolTip("KSh 0.00 realized profit")
            self.top_table.setItem(idx, 6, item_p_sold)

            # 7: Expected Profit / Profit If All Sold
            profit_all = p.get("total_potential_profit", 0.0)
            item_tot_p = NumericTableWidgetItem(money(profit_all))
            item_tot_p.setData(Qt.UserRole, profit_all)
            item_tot_p.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item_tot_p.setFont(QFont("Segoe UI", 9, QFont.Bold))
            if profit_all > 0:
                item_tot_p.setForeground(QColor("#059669"))
                item_tot_p.setToolTip(
                    f"Total profit if all {tot_bought:g} units bought are sold: {money(profit_all)}\n"
                    f"• Realized profit: {money(profit_so_far)}\n"
                    f"• Expected from active stock: {money(p.get('expected_profit', 0.0))}"
                )
            elif profit_all < 0:
                item_tot_p.setForeground(QColor("#ef4444"))
                item_tot_p.setToolTip(f"⚠️ Total projected loss: {money(profit_all)}")
            else:
                item_tot_p.setForeground(QColor("#64748b"))
                item_tot_p.setToolTip("Breakeven: KSh 0.00")
            self.top_table.setItem(idx, 7, item_tot_p)

            # 8: Current Stock
            curr_stock = p.get("current_stock", 0.0)
            item_curr = NumericTableWidgetItem(f"{curr_stock:g}")
            item_curr.setData(Qt.UserRole, curr_stock)
            item_curr.setTextAlignment(Qt.AlignCenter)
            item_curr.setFont(QFont("Segoe UI", 9, QFont.Bold))
            if curr_stock > 0:
                item_curr.setForeground(QColor("#059669"))
                item_curr.setToolTip(f"{curr_stock:g} units on hand across active batches")
            else:
                item_curr.setForeground(QColor("#ef4444"))
                item_curr.setToolTip("Out of stock")
            self.top_table.setItem(idx, 8, item_curr)

            # 9: Return on Total Spend
            if cost_bought > 0:
                roi = (profit_all / cost_bought) * 100.0
                roi_str = f"{roi:+.1f}%"
            else:
                roi = 0.0
                roi_str = "—"
            item_roi = NumericTableWidgetItem(roi_str)
            item_roi.setData(Qt.UserRole, roi)
            item_roi.setTextAlignment(Qt.AlignCenter)
            item_roi.setFont(QFont("Segoe UI", 9, QFont.Bold))
            if roi > 0:
                item_roi.setForeground(QColor("#7c3aed"))
            elif roi < 0:
                item_roi.setForeground(QColor("#ef4444"))
            else:
                item_roi.setForeground(QColor("#64748b"))
            self.top_table.setItem(idx, 9, item_roi)

        self.top_table.setSortingEnabled(True)
        self.top_table.sortItems(0, Qt.AscendingOrder)
        if self.top_table_container.isVisible():
            self.top_table.fit_to_content(min_h=120)
        self.content.adjustSize()

    def refresh(self):
        inventory = compute_all_products_inventory(sync_stock_to_db=True)
        self._cached_inventory = inventory

        # Update categories dropdown
        current_cat = self.cat_filter.currentText()
        cats = sorted(list({p["category"] for p in inventory if p["category"]}))
        self.cat_filter.blockSignals(True)
        self.cat_filter.clear()
        self.cat_filter.addItem("All Categories")
        for c_name in cats:
            self.cat_filter.addItem(c_name)
        idx = self.cat_filter.findText(current_cat)
        if idx >= 0:
            self.cat_filter.setCurrentIndex(idx)
        self.cat_filter.blockSignals(False)

        # Update Grand KPI totals
        total_sold = sum(p["stock_sold"] for p in inventory)
        total_curr = sum(p["current_stock"] for p in inventory)
        total_profit = sum(p["profit_sold"] for p in inventory)
        total_bought_cost = sum(p.get("total_cost_bought", 0.0) for p in inventory)
        total_curr_val = sum(p.get("current_cost", 0.0) for p in inventory if p["current_stock"] > 0)
        n_items = len(inventory)

        total_exp_rev = sum(p.get("expected_revenue", 0.0) for p in inventory)
        total_exp_profit = sum(p.get("expected_profit", 0.0) for p in inventory)
        total_tot_profit = sum(p.get("total_potential_profit", 0.0) for p in inventory)
        total_tot_rev = sum(p.get("total_potential_revenue", 0.0) for p in inventory)
        tot_units = total_sold + total_curr
        tot_margin = (total_tot_profit / total_tot_rev * 100.0) if total_tot_rev > 0 else 0.0
        tot_markup = (total_tot_profit / total_bought_cost * 100.0) if total_bought_cost > 0 else 0.0

        total_selling_price = total_tot_rev
        self.card_total_sell_price.value.setText(money(total_selling_price))
        self.card_total_sell_price.badge_lbl.setText(f"{n_items} Products")

        self.card_profit_sold.value.setText(money(total_profit))
        self.card_profit_sold.badge_lbl.setText("Realized")

        self.card_stock_val.value.setText(money(total_bought_cost))
        self.card_stock_val.badge_lbl.setText(f"Active Cost: {money(total_curr_val)}")

        self.card_profit_all_sold.value.setText(money(total_tot_profit))
        self.card_profit_all_sold.badge_lbl.setText(f"{tot_units:,.0f} Total Units")

        # Update categories in Top 20 category filter
        top_cat_current = self.top_cat_filter.currentText()
        self.top_cat_filter.blockSignals(True)
        self.top_cat_filter.clear()
        self.top_cat_filter.addItem("All Categories")
        for c_name in cats:
            self.top_cat_filter.addItem(c_name)
        top_idx = self.top_cat_filter.findText(top_cat_current)
        if top_idx >= 0:
            self.top_cat_filter.setCurrentIndex(top_idx)
        self.top_cat_filter.blockSignals(False)

        # Refresh Top 20 Best Selling table & KPI chips
        self.refresh_top_sales_table()

        if hasattr(self, "purchases_chart"):
            self.purchases_chart.set_data(self._all_purchases)
        if hasattr(self, "t_daily_summary"):
            self.refresh_daily_summary()

        self.filter_table()

    def toggle_daily_summary(self, checked):
        self.daily_summary_box.setVisible(checked)
        self.btn_toggle_daily_summary.setText(
            "▼ Daily Purchases & Profit Summary" if checked else "▶ Daily Purchases & Profit Summary"
        )

    def refresh_daily_summary(self):
        d_from = self.ds_from.date().toString("yyyy-MM-dd")
        d_to = self.ds_to.date().toString("yyyy-MM-dd")
        if d_from > d_to:
            d_from, d_to = d_to, d_from

        by_date = {}
        for r in getattr(self, "_all_purchases", []):
            dt = str(r["purchase_date"] or "")
            if not (d_from <= dt <= d_to):
                continue
            tot = float(r["total"] or 0)
            qty = float(r["qty"] or 0)
            bp = float(r["bp"] or 0)
            sp = float(r["sp"] or 0)
            profit = max(0.0, (sp - bp) * qty)
            if dt not in by_date:
                by_date[dt] = [0.0, 0.0]
            by_date[dt][0] += tot
            by_date[dt][1] += profit

        dates = sorted(by_date.keys(), reverse=True)
        self.t_daily_summary.setRowCount(len(dates))
        for idx, dt in enumerate(dates):
            pur, prof = by_date[dt]
            it_d = QTableWidgetItem(dt)
            it_d.setTextAlignment(Qt.AlignCenter)
            it_p = NumericTableWidgetItem(money(pur))
            it_p.setData(Qt.UserRole, pur)
            it_p.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            it_pr = NumericTableWidgetItem(money(prof))
            it_pr.setData(Qt.UserRole, prof)
            it_pr.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.t_daily_summary.setItem(idx, 0, it_d)
            self.t_daily_summary.setItem(idx, 1, it_p)
            self.t_daily_summary.setItem(idx, 2, it_pr)

    def filter_table(self):
        q = self.search.text().lower().strip()
        selected_cat = self.cat_filter.currentText()
        only_sold = self.sold_filter.isChecked()

        filtered = []
        for p in self._cached_inventory:
            if q and (q not in p["name"].lower() and q not in p["category"].lower()):
                continue
            if selected_cat != "All Categories" and p["category"] != selected_cat:
                continue
            if only_sold and p["stock_sold"] <= 0:
                continue
            filtered.append(p)

        self.t.setSortingEnabled(False)
        self.t.setRowCount(len(filtered))

        for i, p in enumerate(filtered):
            unit = p["unit"]
            stock_sold = p["stock_sold"]
            curr_stock = p["current_stock"]
            total_bought_val = p.get("total_cost_bought", 0.0)
            profit_sold = p["profit_sold"]

            # 0: Product Name
            item0 = NumericTableWidgetItem(p["name"])
            item0.setData(Qt.UserRole, p["name"].lower())
            item0.setData(Qt.UserRole + 1, p["product_id"])
            item0.setFont(QFont("Segoe UI", 9, QFont.Bold))
            item0.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self.t.setItem(i, 0, item0)

            # 1: Category
            item1 = NumericTableWidgetItem(p["category"] or "—")
            item1.setData(Qt.UserRole, (p["category"] or "").lower())
            item1.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            item1.setForeground(QColor("#475569"))
            self.t.setItem(i, 1, item1)

            # 2: Unit (pack size)
            item2 = NumericTableWidgetItem(str(unit))
            item2.setData(Qt.UserRole, unit)
            item2.setTextAlignment(Qt.AlignCenter)
            item2.setFont(QFont("Segoe UI", 9, QFont.Bold))
            item2.setToolTip(f"1 Pack = {unit} individual units")
            self.t.setItem(i, 2, item2)

            # 3: Buying Price
            item3 = NumericTableWidgetItem(money(p["bp"]))
            item3.setData(Qt.UserRole, p["bp"])
            item3.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.t.setItem(i, 3, item3)

            # 4: Selling Price
            item4 = NumericTableWidgetItem(money(p["sp"]))
            item4.setData(Qt.UserRole, p["sp"])
            item4.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.t.setItem(i, 4, item4)

            # 5: Stock Sold
            sold_str = f"{stock_sold:g}"
            item5 = NumericTableWidgetItem(sold_str)
            item5.setData(Qt.UserRole, stock_sold)
            item5.setTextAlignment(Qt.AlignCenter)
            item5.setFont(QFont("Segoe UI", 9, QFont.Bold))
            if stock_sold > 0:
                item5.setForeground(QColor("#4338ca"))
                packs_sold = (stock_sold / unit) if unit > 0 else stock_sold
                item5.setToolTip(f"{stock_sold:g} individual units sold ({packs_sold:g} packs) across {len(p['sold_batches'])} depleted batches")
            else:
                item5.setForeground(QColor("#94a3b8"))
                item5.setToolTip("No stock sold yet (only 1 purchase recorded)")
            self.t.setItem(i, 5, item5)

            # 6: Current Stock
            curr_str = f"{curr_stock:g}"
            item6 = NumericTableWidgetItem(curr_str)
            item6.setData(Qt.UserRole, curr_stock)
            item6.setTextAlignment(Qt.AlignCenter)
            item6.setFont(QFont("Segoe UI", 9, QFont.Bold))
            if curr_stock > 0:
                item6.setForeground(QColor("#059669"))
                packs_curr = (curr_stock / unit) if unit > 0 else curr_stock
                item6.setToolTip(f"{curr_stock:g} individual units on hand ({packs_curr:g} packs) across {len(p['active_batches'])} active batches")
            else:
                item6.setForeground(QColor("#ef4444"))
                item6.setToolTip("Out of stock")
            self.t.setItem(i, 6, item6)

            # 7: Total Price of Stock Bought
            item7 = NumericTableWidgetItem(money(total_bought_val))
            item7.setData(Qt.UserRole, total_bought_val)
            item7.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item7.setFont(QFont("Segoe UI", 9, QFont.Bold))
            item7.setForeground(QColor("#0284c7"))
            item7.setToolTip(
                f"Total price of stock bought: {money(total_bought_val)} ({p['total_bought']:g} units total)\n"
                f"• Active Stock Cost: {money(p.get('current_cost', 0.0))}\n"
                f"• Sold/Depleted Stock Cost: {money(p.get('sold_cost', 0.0))}"
            )
            self.t.setItem(i, 7, item7)

            # 8: Profit of Stock Sold
            item8 = NumericTableWidgetItem(money(profit_sold))
            item8.setData(Qt.UserRole, profit_sold)
            item8.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item8.setFont(QFont("Segoe UI", 9, QFont.Bold))
            if profit_sold > 0:
                item8.setForeground(QColor("#059669"))
                item8.setToolTip(f"Realized profit from {stock_sold:g} sold units: {money(profit_sold)}")
            elif profit_sold < 0:
                item8.setForeground(QColor("#ef4444"))
                item8.setToolTip(f"Loss realized: {money(profit_sold)}")
            else:
                item8.setForeground(QColor("#94a3b8"))
                item8.setToolTip("KSh 0.00 realized profit")
            self.t.setItem(i, 8, item8)

            # 9: Profit If All Sold (All-Time Total Stock Bought)
            tot_profit = p.get("total_potential_profit", 0.0)
            tot_rev = p.get("total_potential_revenue", 0.0)
            tot_bought = p.get("total_bought", 0.0)
            tot_cost = p.get("total_cost_bought", 0.0)
            item9 = NumericTableWidgetItem(money(tot_profit))
            item9.setData(Qt.UserRole, tot_profit)
            item9.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            item9.setFont(QFont("Segoe UI", 9, QFont.Bold))
            if tot_bought <= 0 and curr_stock <= 0:
                item9.setForeground(QColor("#94a3b8"))
                item9.setToolTip(f"No stock recorded ({tot_bought:g} units bought)")
            elif p["sp"] <= 0:
                item9.setForeground(QColor("#d97706"))
                item9.setToolTip("⚠️ Selling Price (SP) is KSh 0.00. Set SP to calculate profit.")
            elif tot_profit > 0:
                item9.setForeground(QColor("#059669"))
                tot_margin = (tot_profit / tot_rev * 100.0) if tot_rev > 0 else 0.0
                item9.setToolTip(
                    f"Total profit if ALL {tot_bought:g} units bought are sold: {money(tot_profit)}\n"
                    f"• Total Stock Bought: {tot_bought:g} units ({money(tot_cost)})\n"
                    f"• Total Selling Value: {money(tot_rev)}\n"
                    f"• Realized Profit (Depleted): {money(p.get('profit_sold', 0.0))}\n"
                    f"• Active Stock Expected Profit: {money(p.get('expected_profit', 0.0))}\n"
                    f"• Overall Profit Margin: {tot_margin:.1f}%"
                )
            elif tot_profit < 0:
                item9.setForeground(QColor("#ef4444"))
                item9.setToolTip(f"⚠️ Total projected loss: {money(tot_profit)} (SP {money(p['sp'])} is below effective purchase cost)")
            else:
                item9.setForeground(QColor("#64748b"))
                item9.setToolTip(f"Breakeven: {money(0.00)} profit")
            self.t.setItem(i, 9, item9)

        self.t.setSortingEnabled(True)
        self.t.fit_to_content()
        self.content.adjustSize()

    def get_selected_product_id(self):
        r = self.t.currentRow()
        if r < 0:
            return None
        item0 = self.t.item(r, 0)
        return item0.data(Qt.UserRole + 1) if item0 else None

    def view_cycles(self):
        pid = self.get_selected_product_id()
        if not pid:
            QMessageBox.information(self, "Select Product", "Please select a product row from the table first.")
            return
        p_data = compute_product_cycle_stock(pid)
        if p_data:
            dlg = ProductCycleDialog(p_data, self)
            dlg.exec()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.width() < 1050
        # In compact mode, hide secondary columns (Category, Unit, BP, Stock Sold, Total Bought, Profit Sold)
        for col in (1, 2, 3, 5, 7, 8):
            self.t.setColumnHidden(col, compact)

    def on_context_menu(self, pos):
        row = self.t.rowAt(pos.y())
        if row < 0:
            item = self.t.itemAt(pos)
            if not item:
                return
            row = item.row()
        self.t.selectRow(row)
        pid = self.get_selected_product_id()
        if not pid:
            return
        menu = QMenu(self)
        act_edit = menu.addAction("✏️ Edit Product")
        act_cycles = menu.addAction("📜 View Cycles")
        act_adjust = menu.addAction("⚖️ Adjust Stock")
        menu.addSeparator()
        act_del = menu.addAction("🗑️ Delete Product")
        action = menu.exec(self.t.viewport().mapToGlobal(pos))
        if action == act_edit:
            self.edit_selected()
        elif action == act_cycles:
            self.view_cycles()
        elif action == act_adjust:
            self.adjust()
        elif action == act_del:
            self.delete_selected()

    def delete_selected(self):
        pid = self.get_selected_product_id()
        if not pid:
            QMessageBox.information(self, "Select Product", "Please select a product row from the table first.")
            return

        c = conn()
        p = c.execute("SELECT id, name, stock FROM products WHERE id=?", (pid,)).fetchone()
        if not p:
            c.close()
            return

        stats = c.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(qty), 0) AS tot_qty, COALESCE(SUM(total), 0) AS tot_spent "
            "FROM purchases WHERE product_id=?",
            (pid,)
        ).fetchone()
        purchase_count = int(stats["cnt"] or 0)
        total_qty = float(stats["tot_qty"] or 0)
        total_spent = float(stats["tot_spent"] or 0)
        other_products = c.execute(
            "SELECT id, name, category FROM products WHERE id != ? ORDER BY name ASC",
            (pid,)
        ).fetchall()
        c.close()

        if purchase_count == 0 and float(p["stock"] or 0) <= 0:
            reply = QMessageBox.question(
                self,
                "Confirm Delete",
                f"Are you sure you want to delete '{p['name']}'?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return
            c = conn()
            c.execute("DELETE FROM stock_adjustments WHERE product_id=?", (pid,))
            c.execute("DELETE FROM products WHERE id=?", (pid,))
            c.commit()
            c.close()
            self.main.refresh_all()
            return

        dlg = DeleteProductDialog(pid, p["name"], purchase_count, total_qty, total_spent, other_products, self)
        if not dlg.exec():
            return

        action, target_id = dlg.get_choice()
        if action == "relocate":
            if not target_id:
                QMessageBox.warning(self, "Select Target Product", "Please select a valid target product from the list.")
                return
            c = conn()
            c.execute("UPDATE purchases SET product_id=? WHERE product_id=?", (target_id, pid))
            c.execute("UPDATE stock_adjustments SET product_id=? WHERE product_id=?", (target_id, pid))
            c.execute("DELETE FROM products WHERE id=?", (pid,))
            sync_daily_sales_stock_spent(c)
            c.commit()
            c.close()
        else:
            c = conn()
            c.execute("DELETE FROM purchases WHERE product_id=?", (pid,))
            c.execute("DELETE FROM stock_adjustments WHERE product_id=?", (pid,))
            c.execute("DELETE FROM products WHERE id=?", (pid,))
            sync_daily_sales_stock_spent(c)
            c.commit()
            c.close()

        self.main.refresh_all()

    def edit_selected(self):
        pid = self.get_selected_product_id()
        if not pid:
            QMessageBox.information(self, "Select Product", "Please select a product row from the table first.")
            return
        c = conn()
        p = c.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        c.close()
        if not p:
            return
        dlg = ProductEditor(self, product=dict(p))
        if dlg.exec():
            d = dlg.data()
            name, cat, bp, sp, _, pack_size, reorder, *rest = d
            if not name:
                QMessageBox.warning(self, "Invalid Name", "Product name cannot be empty.")
                return
            c = conn()
            try:
                c.execute("""
                    UPDATE products 
                    SET name=?, category=?, bp=?, sp=?, pack_size=?, reorder_level=?
                    WHERE id=?
                """, (name, cat, bp, sp, pack_size, reorder, pid))
                c.commit()
                c.close()
                self.refresh()
                self.main.refresh_all()
                QMessageBox.information(self, "Product Updated", f"Product '{name}' was updated successfully!")
            except sqlite3.IntegrityError:
                c.close()
                QMessageBox.warning(self, "Duplicate", "Another product already uses this name.")
            except Exception as e:
                c.close()
                QMessageBox.critical(self, "Error Updating Product", f"Could not update product:\n{str(e)}")

    def add(self):
        dlg = ProductEditor(self)
        if dlg.exec():
            d = dlg.data()
            name, cat, bp, sp, init_stock, pack_size, reorder, *rest = d
            cost_val = rest[0] if len(rest) > 0 else 0.0
            paid_from_cash = rest[1] if len(rest) > 1 else 0
            stock_date_str = rest[2] if len(rest) > 2 else date.today().isoformat()
            if not name:
                QMessageBox.warning(self, "Invalid Name", "Product name cannot be empty.")
                return
            c = conn()
            try:
                cur = c.execute("""
                    INSERT INTO products(name, category, bp, sp, stock, pack_size, reorder_level)
                    VALUES(?,?,?,?,?,?,?)
                """, (name, cat, bp, sp, init_stock, pack_size, reorder))
                pid = cur.lastrowid
                if init_stock > 0 and bp > 0:
                    batch_total = cost_val if (cost_val and cost_val > 0) else (init_stock * bp)
                    c.execute("""
                        INSERT INTO purchases(purchase_date, product_id, supplier, qty, bp, total, receipt, notes, paid_from_cash)
                        VALUES(?,?,?,?,?,?,?,?,?)
                    """, (stock_date_str, pid, "Initial Inventory", init_stock, bp, batch_total, "", "Initial stock", paid_from_cash))
                    if paid_from_cash:
                        sync_daily_sales_stock_spent(c, stock_date_str)
                c.commit()
                c.close()
                self.refresh()
                self.main.refresh_all()
                QMessageBox.information(self, "Product Added", f"Product '{name}' was successfully added to the catalog!")
            except sqlite3.IntegrityError:
                c.close()
                QMessageBox.warning(self, "Duplicate", f"A product with the name '{name}' already exists.")
            except Exception as e:
                c.close()
                QMessageBox.critical(self, "Error Adding Product", f"Could not add product:\n{str(e)}")

    def adjust(self):
        pid = self.get_selected_product_id()
        if not pid:
            QMessageBox.information(self, "Select Product", "Please click on a product row in the table first.")
            return

        p_data = compute_product_cycle_stock(pid)
        if not p_data:
            return

        current_stock = p_data["current_stock"]
        dlg = StockAdjustDialog(p_data["name"], current_stock, self)
        if dlg.exec():
            new_stock = dlg.new_stock.value()
            diff = new_stock - current_stock
            if abs(diff) < 0.001:
                return
            reason = dlg.reason.text().strip() or "Manual adjustment"
            c = conn()
            c.execute("""INSERT INTO stock_adjustments(adjustment_date,product_id,old_stock,new_stock,difference,reason)
            VALUES(?,?,?,?,?,?)""", (date.today().isoformat(), pid, current_stock, new_stock, diff, reason))
            c.execute("UPDATE products SET stock=? WHERE id=?", (new_stock, pid))
            c.commit()
            c.close()
            self.refresh()
            self.main.refresh_all()
            diff_sign = f"+{diff:g}" if diff > 0 else f"{diff:g}"
            QMessageBox.information(
                self, 
                "Stock Updated", 
                f"Stock for '{p_data['name']}' updated from {current_stock:g} to {new_stock:g} units ({diff_sign} units)."
            )


class EditPurchaseDialog(QDialog):
    """Modern modal dialog for editing an existing purchase batch."""
    def __init__(self, purchase_data, parent=None):
        super().__init__(parent)
        self.p_data = purchase_data
        self.purchase_id = purchase_data["id"]
        self._calc_in_progress = False
        self._delete_requested = False
        self.setWindowTitle(f"Edit Purchase Batch #{self.purchase_id} — {purchase_data.get('product_name', 'Item')}")

        screen = self.screen() if hasattr(self, "screen") and self.screen() else QApplication.primaryScreen()
        avail_h = screen.availableGeometry().height() if screen else 720
        dialog_max_h = max(380, min(680, int(avail_h * 0.88)))

        self.setFixedWidth(580)
        self.setMaximumHeight(dialog_max_h)
        self.resize(580, dialog_max_h)
        self.build_ui()

    def build_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(22, 16, 22, 16)
        root_layout.setSpacing(10)

        # 1. Header (pinned at top)
        hdr = QHBoxLayout()
        icon = QLabel("✏️")
        icon.setStyleSheet("font-size: 24px;")
        t_box = QVBoxLayout()
        t1 = QLabel(f"Edit Purchase Batch #{self.purchase_id}")
        t1.setStyleSheet("font-size: 16px; font-weight: 800; color: #0f172a;")
        t2 = QLabel("Modify purchase date, product, supplier, quantity, prices, or payment info.")
        t2.setStyleSheet("font-size: 12px; color: #64748b;")
        t_box.addWidget(t1)
        t_box.addWidget(t2)
        hdr.addWidget(icon)
        hdr.addLayout(t_box)
        hdr.addStretch()
        root_layout.addLayout(hdr)

        sep_top = QFrame()
        sep_top.setFrameShape(QFrame.HLine)
        sep_top.setFrameShadow(QFrame.Sunken)
        sep_top.setStyleSheet("color: #e2e8f0; margin-bottom: 2px;")
        root_layout.addWidget(sep_top)

        # 2. Scrollable Body
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
        """)

        scroll_content = QWidget()
        scroll_content.setObjectName("editPurchaseScrollContent")
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(2, 2, 8, 2)
        scroll_layout.setSpacing(10)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        # 1. Purchase Date
        self.d = QDateEdit()
        self.d.setCalendarPopup(True)
        init_date_str = self.p_data.get("purchase_date")
        if init_date_str:
            try:
                dt = datetime.strptime(init_date_str, "%Y-%m-%d").date()
                self.d.setDate(QDate(dt.year, dt.month, dt.day))
            except Exception:
                self.d.setDate(QDate.currentDate())
        else:
            self.d.setDate(QDate.currentDate())

        # 2. Product Selector
        self.product = QComboBox()
        self.product.setEditable(True)
        self.product.setInsertPolicy(QComboBox.NoInsert)
        self.product.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        c = conn()
        prods = c.execute("SELECT id, name, pack_size, sp, bp FROM products ORDER BY name").fetchall()
        c.close()

        target_idx = 0
        self._prod_meta = {}
        for idx, r in enumerate(prods):
            self.product.addItem(r["name"], r["id"])
            self._prod_meta[r["id"]] = {
                "unit": r["pack_size"] if r["pack_size"] and r["pack_size"] > 0 else 1,
                "sp": float(r["sp"] or 0),
                "bp": float(r["bp"] or 0)
            }
            if r["id"] == self.p_data.get("product_id"):
                target_idx = idx

        self.product.setCurrentIndex(target_idx)
        self.product.currentIndexChanged.connect(self.on_product_change)

        completer = self.product.completer()
        if completer:
            completer.setFilterMode(Qt.MatchContains)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            completer.setCompletionMode(QCompleter.PopupCompletion)

        # 3. Supplier
        self.supplier = QLineEdit(self.p_data.get("supplier") or "")
        self.supplier.setPlaceholderText("Supplier or distributor name")

        # 4. Pack & Unit Quantities
        curr_prod_id = self.product.currentData()
        unit_val = self._prod_meta.get(curr_prod_id, {}).get("unit", 1) or 1
        self.unit_val = unit_val

        self.packs = QDoubleSpinBox()
        self.packs.setMaximum(999999)
        self.packs.setDecimals(1)
        self.packs.setSuffix(" pk")
        self.packs.setMinimumWidth(80)

        self.unit_info = QLabel(f"Unit: {self.unit_val} pcs/pk")
        self.unit_info.setStyleSheet("font-weight: 700; color: #4338ca; background: #e0e7ff; padding: 3px 8px; border-radius: 4px; font-size: 11px;")

        self.qty = QDoubleSpinBox()
        self.qty.setMaximum(999999)
        self.qty.setDecimals(2)
        self.qty.setSuffix(" units")
        self.qty.setMinimumWidth(90)

        init_qty = float(self.p_data.get("qty") or 0)
        self.qty.setValue(init_qty)
        self.packs.setValue(init_qty / self.unit_val if self.unit_val > 0 else init_qty)

        qty_pack_box = QHBoxLayout()
        qty_pack_box.setSpacing(8)
        qty_pack_box.addWidget(self.packs, 1)
        qty_pack_box.addWidget(self.unit_info)
        eq_lbl = QLabel("=")
        eq_lbl.setStyleSheet("font-weight: 700; color: #64748b;")
        qty_pack_box.addWidget(eq_lbl)
        qty_pack_box.addWidget(self.qty, 1)

        # 5. Batch Price (Total)
        self.batch_price = QDoubleSpinBox()
        self.batch_price.setMaximum(999999999)
        self.batch_price.setDecimals(2)
        self.batch_price.setPrefix("KSh ")
        init_total = float(self.p_data.get("total") or 0)
        self.batch_price.setValue(init_total)

        # 6. BP / Piece (Read-only auto-calculated)
        self.bp = QDoubleSpinBox()
        self.bp.setMaximum(999999)
        self.bp.setDecimals(2)
        self.bp.setPrefix("KSh ")
        self.bp.setReadOnly(True)
        self.bp.setStyleSheet("background-color: #f1f5f9; color: #1e293b; font-weight: 700; border: 1.5px solid #cbd5e1;")
        init_bp = float(self.p_data.get("bp") or (init_total / init_qty if init_qty > 0 else 0))
        self.bp.setValue(init_bp)

        # 7. Selling Price (SP)
        self.sp = QDoubleSpinBox()
        self.sp.setMaximum(999999)
        self.sp.setDecimals(2)
        self.sp.setPrefix("KSh ")
        init_sp = float(self.p_data.get("sp") or self._prod_meta.get(curr_prod_id, {}).get("sp", 0))
        self.sp.setValue(init_sp)

        # Profit section directly alongside Selling Price (SP)
        self.lbl_profit = QLabel("Profit: +0.00 KSh")
        self.lbl_profit.setStyleSheet("""
            color: #15803d;
            background-color: #ecfdf5;
            border: 1px solid #a7f3d0;
            border-radius: 6px;
            padding: 3px 8px;
            font-size: 11px;
            font-weight: 700;
        """)

        sp_container = QHBoxLayout()
        sp_container.setContentsMargins(0, 0, 0, 0)
        sp_container.setSpacing(8)
        sp_container.addWidget(self.sp, 1)
        sp_container.addWidget(self.lbl_profit)

        # 8. Receipt File
        self.receipt = QLineEdit(self.p_data.get("receipt") or "")
        self.receipt.setPlaceholderText("No receipt attached")
        self.receipt.setReadOnly(True)
        btn_receipt = QPushButton("📎 Browse")
        btn_receipt.setObjectName("secondaryBtn")
        btn_receipt.clicked.connect(self.browse_receipt)
        btn_open_rec = QPushButton("🔍 Open")
        btn_open_rec.setObjectName("secondaryBtn")
        btn_open_rec.clicked.connect(self.open_receipt)
        btn_clear_rec = QPushButton("✕ Clear")
        btn_clear_rec.setObjectName("secondaryBtn")
        btn_clear_rec.clicked.connect(lambda: self.receipt.clear())

        rec_layout = QHBoxLayout()
        rec_layout.setSpacing(6)
        rec_layout.addWidget(self.receipt, 1)
        rec_layout.addWidget(btn_receipt)
        rec_layout.addWidget(btn_open_rec)
        rec_layout.addWidget(btn_clear_rec)

        # 9. Notes
        self.notes = QLineEdit(self.p_data.get("notes") or "")
        self.notes.setPlaceholderText("Optional batch notes or description")

        # 10. Paid with Money in Hand button
        self.btn_paid_from_cash = QPushButton()
        self.btn_paid_from_cash.setCheckable(True)
        self.btn_paid_from_cash.setCursor(Qt.PointingHandCursor)
        init_paid_cash = bool(self.p_data.get("paid_from_cash", 0))
        self.btn_paid_from_cash.setChecked(init_paid_cash)
        self.update_paid_button_style()
        self.btn_paid_from_cash.toggled.connect(self.update_paid_button_style)

        # Wire calculations
        self.packs.valueChanged.connect(self.calc_qty_from_packs)
        self.qty.valueChanged.connect(self.calc_packs_from_qty)
        self.batch_price.valueChanged.connect(self.calc_bp)
        self.qty.valueChanged.connect(self.calc_bp)
        self.sp.valueChanged.connect(self.calc_profit)
        self.bp.valueChanged.connect(self.calc_profit)

        form.addRow("Purchase Date:", self.d)
        form.addRow("Product:", self.product)
        form.addRow("Batch Total (Cost):", self.batch_price)
        form.addRow("Quantity (Units & Packs):", qty_pack_box)
        form.addRow("Auto BP / Piece:", self.bp)
        form.addRow("Selling Price (SP):", sp_container)
        form.addRow("Supplier:", self.supplier)
        form.addRow("Paid from Sales?:", self.btn_paid_from_cash)
        form.addRow("Receipt File:", rec_layout)
        form.addRow("Notes:", self.notes)

        self.calc_profit()

        scroll_layout.addLayout(form)
        scroll.setWidget(scroll_content)
        root_layout.addWidget(scroll, 1)

        sep_btm = QFrame()
        sep_btm.setFrameShape(QFrame.HLine)
        sep_btm.setFrameShadow(QFrame.Sunken)
        sep_btm.setStyleSheet("color: #e2e8f0; margin-top: 2px;")
        root_layout.addWidget(sep_btm)

        # Action Buttons (Sticky Footer - Always Visible!)
        btn_row = QHBoxLayout()
        self.btn_del = QPushButton("🗑️ Delete Batch")
        self.btn_del.setStyleSheet("""
            QPushButton {
                background-color: #fee2e2;
                color: #b91c1c;
                font-weight: 700;
                border: 1px solid #fecaca;
                border-radius: 7px;
                padding: 8px 14px;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #fecaca; color: #991b1b; }
        """)
        self.btn_del.setCursor(Qt.PointingHandCursor)
        self.btn_del.clicked.connect(self.request_delete)
        btn_row.addWidget(self.btn_del)
        btn_row.addStretch()

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setObjectName("secondaryBtn")
        self.btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(self.btn_cancel)

        self.btn_save = QPushButton("💾 Save Changes")
        self.btn_save.setObjectName("primaryBtn")
        self.btn_save.setDefault(True)
        self.btn_save.clicked.connect(self.accept)
        btn_row.addWidget(self.btn_save)

        root_layout.addLayout(btn_row)

    def calc_qty_from_packs(self):
        if self._calc_in_progress:
            return
        unit = getattr(self, "unit_val", 1) or 1
        self._calc_in_progress = True
        self.qty.setValue(self.packs.value() * unit)
        self._calc_in_progress = False
        self.calc_bp()

    def calc_packs_from_qty(self):
        if self._calc_in_progress:
            return
        unit = getattr(self, "unit_val", 1) or 1
        self._calc_in_progress = True
        if unit > 0:
            self.packs.setValue(self.qty.value() / unit)
        self._calc_in_progress = False
        self.calc_bp()

    def calc_bp(self):
        q = self.qty.value()
        batch_total = self.batch_price.value()
        if q > 0 and batch_total > 0:
            self.bp.setValue(batch_total / q)
        else:
            self.bp.setValue(0.0)
        self.calc_profit()

    def calc_profit(self):
        if not hasattr(self, "lbl_profit"):
            return
        sp = self.sp.value()
        bp = self.bp.value()
        qty = self.qty.value()
        batch_total = self.batch_price.value()

        if sp <= 0 and bp <= 0:
            self.lbl_profit.setText("Profit: KSh 0.00")
            self.lbl_profit.setStyleSheet("""
                color: #64748b;
                background-color: #f1f5f9;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 3px 10px;
                font-size: 12px;
                font-weight: 700;
            """)
            return

        unit_profit = sp - bp
        if qty > 0:
            total_profit = (sp * qty) - batch_total if batch_total > 0 else (unit_profit * qty)
        else:
            total_profit = unit_profit

        def fmt_val(v):
            if abs(v - round(v)) < 0.005:
                return f"{int(round(v)):,}"
            return f"{v:,.2f}"

        if total_profit > 0 or (total_profit == 0 and unit_profit >= 0):
            if qty > 1:
                txt = f"Profit: +{fmt_val(total_profit)} KSh (+{fmt_val(unit_profit)}/unit)"
            else:
                txt = f"Profit: +{fmt_val(total_profit)} KSh"
            self.lbl_profit.setText(txt)
            self.lbl_profit.setStyleSheet("""
                color: #15803d;
                background-color: #ecfdf5;
                border: 1px solid #a7f3d0;
                border-radius: 6px;
                padding: 3px 10px;
                font-size: 12px;
                font-weight: 700;
            """)
        else:
            loss_val = abs(total_profit)
            if qty > 1:
                txt = f"Loss: -{fmt_val(loss_val)} KSh (-{fmt_val(abs(unit_profit))}/unit)"
            else:
                txt = f"Loss: -{fmt_val(loss_val)} KSh"
            self.lbl_profit.setText(txt)
            self.lbl_profit.setStyleSheet("""
                color: #dc2626;
                background-color: #fef2f2;
                border: 1px solid #fecaca;
                border-radius: 6px;
                padding: 3px 10px;
                font-size: 12px;
                font-weight: 700;
            """)

    def on_product_change(self):
        pid = self.product.currentData()
        if pid and pid in self._prod_meta:
            meta = self._prod_meta[pid]
            unit = meta["unit"] or 1
            self.unit_val = unit
            self.unit_info.setText(f"Unit: {unit} pcs/pk")
            if self.packs.value() > 0:
                self._calc_in_progress = True
                self.qty.setValue(self.packs.value() * unit)
                self._calc_in_progress = False
                self.calc_bp()

    def update_paid_button_style(self):
        if self.btn_paid_from_cash.isChecked():
            self.btn_paid_from_cash.setText("✅ Paid with Money in Hand: YES (Counts in Daily Sales)")
            self.btn_paid_from_cash.setStyleSheet(
                "background-color: #ecfdf5; color: #047857; font-weight: 700; "
                "border: 2px solid #10b981; border-radius: 8px; padding: 6px 12px; font-size: 12px;"
            )
        else:
            self.btn_paid_from_cash.setText("💵 Paid with Money in Hand: NO (Click if paid using cash drawer)")
            self.btn_paid_from_cash.setStyleSheet(
                "background-color: #f8fafc; color: #64748b; font-weight: 600; "
                "border: 1.5px dashed #cbd5e1; border-radius: 8px; padding: 6px 12px; font-size: 12px;"
            )

    def browse_receipt(self):
        f, _ = QFileDialog.getOpenFileName(self, "Select Receipt File", "", "Documents & Images (*.png *.jpg *.jpeg *.webp *.pdf)")
        if f:
            target = RECEIPTS_DIR / (datetime.now().strftime("%Y%m%d_%H%M%S_") + Path(f).name)
            shutil.copy2(f, target)
            self.receipt.setText(str(target))

    def open_receipt(self):
        path_str = self.receipt.text().strip()
        if path_str and Path(path_str).exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(path_str))
        else:
            QMessageBox.information(self, "No Receipt", "No receipt file is currently attached to this batch.")

    def request_delete(self):
        self._delete_requested = True
        self.accept()


class PurchasesProfitChartWidget(QWidget):
    """Stacked bar chart: Blue = Purchase Amount (KSh), Green top section = Expected Profit (KSh)."""
    date_clicked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = []  # list of (label, purchase_total, profit_total)
        self.selected_date = None
        self._bar_rects = []  # list of (QRectF, date_str)
        self.setMinimumHeight(230)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Click any day bar to view purchases & profit breakdown for that day (click again to clear)")

    def set_data(self, rows):
        # Aggregate by date ascending (up to last 14 days for readability)
        by_date = {}
        for r in rows:
            dt = str(r["purchase_date"] or "")
            tot = float(r["total"] or 0)
            qty = float(r["qty"] or 0)
            bp = float(r["bp"] or 0)
            sp = float(r["sp"] or 0)
            profit = max(0.0, (sp - bp) * qty)
            if dt not in by_date:
                by_date[dt] = [0.0, 0.0]
            by_date[dt][0] += tot
            by_date[dt][1] += profit
        sorted_dates = sorted(by_date.keys())[-14:]
        self.data = [(d, by_date[d][0], by_date[d][1]) for d in sorted_dates]
        if self.selected_date and all(d != self.selected_date for d, _, _ in self.data):
            self.selected_date = None
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            pos = event.position()
            for rect, dt in self._bar_rects:
                if rect.contains(pos):
                    self.selected_date = None if self.selected_date == dt else dt
                    self.update()
                    self.date_clicked.emit(self.selected_date or "")
                    return
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        painter.fillRect(0, 0, w, h, QColor("#ffffff"))
        self._bar_rects = []

        if not self.data:
            painter.setPen(QColor("#64748b"))
            painter.drawText(self.rect(), Qt.AlignCenter, "No purchase data for chart")
            return

        pad_l, pad_r, pad_t, pad_b = 58, 16, 26, 36
        chart_w = max(10, w - pad_l - pad_r)
        chart_h = max(10, h - pad_t - pad_b)

        max_val = max((p + pr for _, p, pr in self.data), default=1.0)
        if max_val <= 0:
            max_val = 1.0

        # Legend
        painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
        painter.fillRect(pad_l, 6, 12, 12, QColor("#2563eb"))
        painter.setPen(QColor("#1e293b"))
        painter.drawText(pad_l + 16, 16, "Purchases (KSh)")
        painter.fillRect(pad_l + 125, 6, 12, 12, QColor("#16a34a"))
        painter.drawText(pad_l + 141, 16, "Profit (KSh)")

        # Y-axis grid lines and amount labels
        painter.setFont(QFont("Segoe UI", 7))
        for step in range(5):
            frac = step / 4.0
            y_tick = int(pad_t + chart_h - frac * chart_h)
            val_tick = max_val * frac
            painter.setPen(QColor("#e2e8f0") if step > 0 else QColor("#cbd5e1"))
            painter.drawLine(pad_l, y_tick, pad_l + chart_w, y_tick)
            painter.setPen(QColor("#64748b"))
            lbl_y = f"{val_tick:,.0f}"
            painter.drawText(2, y_tick - 8, pad_l - 6, 16, Qt.AlignRight | Qt.AlignVCenter, lbl_y)

        # Y-axis line
        painter.setPen(QColor("#cbd5e1"))
        painter.drawLine(pad_l, pad_t, pad_l, pad_t + chart_h)

        n = len(self.data)
        slot_w = chart_w / max(1, n)
        bar_w = max(10.0, min(48.0, slot_w * 0.62))

        for i, (label, pur, prof) in enumerate(self.data):
            combined = pur + prof
            total_h = (combined / max_val) * chart_h
            pur_h = (pur / combined) * total_h if combined > 0 else 0.0
            prof_h = total_h - pur_h

            x = pad_l + i * slot_w + (slot_w - bar_w) / 2.0
            y_base = pad_t + chart_h

            hit_rect = QRectF(pad_l + i * slot_w, pad_t, slot_w, chart_h + pad_b)
            self._bar_rects.append((hit_rect, label))

            is_sel = (self.selected_date == label)
            if is_sel:
                painter.fillRect(QRectF(x - 5, pad_t, bar_w + 10, chart_h + 22), QColor("#eef2ff"))

            # Blue purchase bar
            if pur_h > 0:
                painter.fillRect(int(x), int(y_base - pur_h), int(bar_w), int(pur_h), QColor("#2563eb"))
                if pur_h >= 14:
                    painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
                    painter.setPen(QColor("#ffffff"))
                    painter.drawText(int(x - 4), int(y_base - pur_h), int(bar_w + 8), int(pur_h), Qt.AlignCenter, f"{pur:,.0f}")

            # Green profit bar on top
            if prof_h > 0:
                gy = y_base - pur_h - prof_h
                painter.fillRect(int(x), int(gy), int(bar_w), int(prof_h), QColor("#16a34a"))

                # Show profit amount above the green bar
                txt = f"{prof:,.0f}"
                painter.setFont(QFont("Segoe UI", 8, QFont.Bold))
                painter.setPen(QColor("#15803d"))
                painter.drawText(int(x - 10), int(gy - 16), int(bar_w + 20), 15, Qt.AlignCenter, txt)

            if is_sel and total_h > 0:
                painter.setPen(QPen(QColor("#1e1b4b"), 2))
                painter.drawRect(int(x - 1), int(y_base - total_h - 1), int(bar_w + 2), int(total_h + 2))

            # X-axis date label
            painter.setFont(QFont("Segoe UI", 7, QFont.Bold if is_sel else QFont.Normal))
            painter.setPen(QColor("#4338ca") if is_sel else QColor("#475569"))
            short_lbl = label[-5:] if len(label) >= 5 else label
            painter.drawText(int(x - 6), int(y_base + 4), int(bar_w + 12), 20, Qt.AlignCenter, short_lbl)


class Purchases(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self._calc_in_progress = False
        self.unit_val = 1
        self._graph_selected_date = None
        self.build()
        self.refresh()

    def build(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")
        self.scroll.verticalScrollBar().setSingleStep(25)

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        hdr_row = QHBoxLayout()
        hdr_row.addWidget(PageHeader(
            "Purchases & Inbound Stock",
            "Receive new product batches, record pack & unit quantities, update buying/selling prices, and auto-update stock cycles"
        ), 1)
        self.btn_scan_receipt = QPushButton("🧾 AI Scan Receipt")
        self.btn_scan_receipt.setObjectName("secondaryBtn")
        self.btn_scan_receipt.setCursor(Qt.PointingHandCursor)
        self.btn_scan_receipt.setToolTip("Upload a receipt photo and extract purchase items automatically with AI")
        self.btn_scan_receipt.clicked.connect(self.open_scan_receipt_dialog)
        hdr_row.addWidget(self.btn_scan_receipt, 0, Qt.AlignVCenter)

        self.btn_top_add_stock = QPushButton("➕ Add Stock")
        self.btn_top_add_stock.setObjectName("primaryBtn")
        self.btn_top_add_stock.setCursor(Qt.PointingHandCursor)
        self.btn_top_add_stock.setToolTip("Create a new product with initial inventory and stock date")
        self.btn_top_add_stock.clicked.connect(self.add_product_dialog)
        hdr_row.addWidget(self.btn_top_add_stock, 0, Qt.AlignVCenter)
        layout.addLayout(hdr_row)

        # KPI Metric Cards Grid (Responsive 2-column Grid)
        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(12)
        cards_grid.setVerticalSpacing(10)

        self.card_total_bought = Card("Total Stock Bought", "KSh 0.00", accent="indigo", subtitle="Spend")
        self.card_total_batches = Card("Total Batches Received", "0 Batches", accent="cyan", subtitle="Batches")
        cards_grid.addWidget(self.card_total_bought, 0, 0)
        cards_grid.addWidget(self.card_total_batches, 0, 1)
        layout.addLayout(cards_grid)

        self.purchases_chart = PurchasesProfitChartWidget(self)
        self.purchases_chart.date_clicked.connect(self.on_graph_date_clicked)
        layout.addWidget(self.purchases_chart)

        g = QGroupBox("Receive Stock / Purchase Batch")
        form_layout = QVBoxLayout(g)
        form_layout.setContentsMargins(12, 14, 12, 12)
        form_layout.setSpacing(10)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)

        self.d = QDateEdit(QDate.currentDate())
        self.d.setCalendarPopup(True)

        # Searchable Product Selector with Pure White Background & Black Text
        self.product = QComboBox()
        self.product.setEditable(True)
        self.product.setInsertPolicy(QComboBox.NoInsert)
        self.product.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.product.setMinimumContentsLength(10)
        if self.product.lineEdit():
            self.product.lineEdit().setPlaceholderText("🔍 Type to search or select product...")
            self.product.lineEdit().setStyleSheet("""
                QLineEdit {
                    background-color: #ffffff;
                    color: #0f172a;
                    font-size: 13px;
                    font-weight: 600;
                    border: none;
                    padding: 0px 4px;
                }
            """)
        self.product.view().setStyleSheet("""
            QListView, QAbstractItemView {
                background-color: #ffffff;
                color: #0f172a;
                border: 1.5px solid #cbd5e1;
                border-radius: 8px;
                padding: 4px;
                outline: none;
                font-size: 13px;
            }
            QListView::item {
                background-color: #ffffff;
                color: #0f172a;
                padding: 8px 12px;
                border-radius: 5px;
                min-height: 24px;
            }
            QListView::item:hover {
                background-color: #f1f5f9;
                color: #0f172a;
            }
            QListView::item:selected {
                background-color: #e0e7ff;
                color: #1e1b4b;
                font-weight: 600;
            }
        """)
        pal = self.product.view().palette()
        pal.setColor(QPalette.Base, QColor("#ffffff"))
        pal.setColor(QPalette.Window, QColor("#ffffff"))
        pal.setColor(QPalette.Text, QColor("#0f172a"))
        pal.setColor(QPalette.WindowText, QColor("#0f172a"))
        self.product.view().setPalette(pal)

        completer = self.product.completer()
        if completer:
            completer.setFilterMode(Qt.MatchContains)
            completer.setCaseSensitivity(Qt.CaseInsensitive)
            completer.setCompletionMode(QCompleter.PopupCompletion)
            completer.popup().setStyleSheet("""
                QListView, QAbstractItemView {
                    background-color: #ffffff;
                    color: #0f172a;
                    border: 1.5px solid #cbd5e1;
                    border-radius: 8px;
                    padding: 4px;
                    outline: none;
                    font-size: 13px;
                }
                QListView::item {
                    background-color: #ffffff;
                    color: #0f172a;
                    padding: 8px 12px;
                    border-radius: 5px;
                    min-height: 24px;
                }
                QListView::item:hover {
                    background-color: #f1f5f9;
                    color: #0f172a;
                }
                QListView::item:selected {
                    background-color: #e0e7ff;
                    color: #1e1b4b;
                    font-weight: 600;
                }
            """)
            completer_pal = completer.popup().palette()
            completer_pal.setColor(QPalette.Base, QColor("#ffffff"))
            completer_pal.setColor(QPalette.Window, QColor("#ffffff"))
            completer_pal.setColor(QPalette.Text, QColor("#0f172a"))
            completer_pal.setColor(QPalette.WindowText, QColor("#0f172a"))
            completer.popup().setPalette(completer_pal)
            completer.activated.connect(self._on_completer_activated)

        self.product.currentIndexChanged.connect(self.on_product_change)

        # Product Selector + Add Product Button
        prod_layout = QHBoxLayout()
        prod_layout.setSpacing(6)
        prod_layout.addWidget(self.product, 1)

        self.btn_add_prod = QPushButton("➕ Add")
        self.btn_add_prod.setObjectName("secondaryBtn")
        self.btn_add_prod.setCursor(Qt.PointingHandCursor)
        self.btn_add_prod.setFixedWidth(65)
        self.btn_add_prod.setToolTip("Add a brand new product to the catalog")
        self.btn_add_prod.clicked.connect(self.add_product_dialog)
        prod_layout.addWidget(self.btn_add_prod)
        
        self.supplier = QLineEdit()
        self.supplier.setPlaceholderText("Supplier or distributor name")
        
        # Dual Pack & Unit SpinBoxes
        self.packs = QDoubleSpinBox()
        self.packs.setMaximum(999999)
        self.packs.setDecimals(1)
        self.packs.setSuffix(" pk")

        self.unit_info = QLabel("Unit: 1 pc/pk")
        self.unit_info.setStyleSheet("font-weight: 700; color: #4338ca; background: #e0e7ff; padding: 2px 5px; border-radius: 4px; font-size: 11px;")

        self.qty = QDoubleSpinBox()
        self.qty.setMaximum(999999)
        self.qty.setDecimals(2)
        self.qty.setSuffix(" units")

        qty_pack_box = QHBoxLayout()
        qty_pack_box.setSpacing(6)
        qty_pack_box.addWidget(self.packs, 1)
        qty_pack_box.addWidget(self.unit_info)
        eq_lbl = QLabel("=")
        eq_lbl.setStyleSheet("font-weight: 700; color: #64748b;")
        qty_pack_box.addWidget(eq_lbl)
        qty_pack_box.addWidget(self.qty, 1)
        
        self.batch_price = QDoubleSpinBox()
        self.batch_price.setMaximum(999999999)
        self.batch_price.setDecimals(2)
        self.batch_price.setPrefix("KSh ")
        
        self.bp = QDoubleSpinBox()
        self.bp.setMaximum(999999)
        self.bp.setDecimals(2)
        self.bp.setPrefix("KSh ")
        self.bp.setReadOnly(True)
        self.bp.setStyleSheet("background-color: #f1f5f9; color: #1e293b; font-weight: 700; border: 1.5px solid #cbd5e1;")
        
        self.sp = QDoubleSpinBox()
        self.sp.setMaximum(999999)
        self.sp.setDecimals(2)
        self.sp.setPrefix("KSh ")

        self.receipt = QLineEdit()
        self.receipt.setPlaceholderText("No receipt attached")
        self.receipt.setReadOnly(True)
        rb = QPushButton("📎 Attach")
        rb.setObjectName("secondaryBtn")
        rb.setToolTip("Select and attach a receipt file")
        rb.clicked.connect(self.attach)

        receipt_box = QHBoxLayout()
        receipt_box.setSpacing(6)
        receipt_box.addWidget(self.receipt, 1)
        receipt_box.addWidget(rb)

        # Wire pack/unit bidirectional sync and auto-calculation
        self.packs.valueChanged.connect(self.calc_qty_from_packs)
        self.qty.valueChanged.connect(self.calc_packs_from_qty)
        self.batch_price.valueChanged.connect(self.calc_bp)
        self.qty.valueChanged.connect(self.calc_bp)
        self.sp.valueChanged.connect(self.calc_profit)
        self.bp.valueChanged.connect(self.calc_profit)

        # Profit section directly below Selling Price (SP)
        self.lbl_profit = QLabel("Profit: +0.00 KSh")
        self.lbl_profit.setStyleSheet("""
            color: #15803d;
            background-color: #ecfdf5;
            border: 1px solid #a7f3d0;
            border-radius: 6px;
            padding: 3px 10px;
            font-size: 12px;
            font-weight: 700;
        """)

        profit_box = QHBoxLayout()
        profit_box.setContentsMargins(0, 4, 0, 0)
        profit_box.setSpacing(6)
        profit_box.addWidget(self.lbl_profit)
        profit_box.addStretch()

        sp_container = QVBoxLayout()
        sp_container.setContentsMargins(0, 0, 0, 0)
        sp_container.setSpacing(2)
        sp_container.addWidget(self.sp)
        sp_container.addLayout(profit_box)

        lbl_sp = QLabel("Selling Price (SP):")
        lbl_sp.setStyleSheet("padding-top: 6px;")

        # Form Layout: 2 Clean Responsive Columns
        grid.addWidget(QLabel("Purchase Date:"), 0, 0)
        grid.addWidget(self.d, 0, 1)

        grid.addWidget(QLabel("Product:"), 1, 0)
        grid.addLayout(prod_layout, 1, 1)

        grid.addWidget(QLabel("Supplier:"), 2, 0)
        grid.addWidget(self.supplier, 2, 1)

        grid.addWidget(QLabel("Batch Price (Total):"), 3, 0)
        grid.addWidget(self.batch_price, 3, 1)

        packs_layout = QHBoxLayout()
        packs_layout.setSpacing(6)
        packs_layout.addWidget(self.packs, 1)
        packs_layout.addWidget(self.unit_info)
        grid.addWidget(QLabel("Packs:"), 4, 0)
        grid.addLayout(packs_layout, 4, 1)

        grid.addWidget(QLabel("Total Units:"), 5, 0)
        grid.addWidget(self.qty, 5, 1)

        grid.addWidget(QLabel("Auto BP / Piece:"), 6, 0)
        grid.addWidget(self.bp, 6, 1)

        grid.addWidget(lbl_sp, 7, 0, Qt.AlignTop)
        grid.addLayout(sp_container, 7, 1)

        grid.addWidget(QLabel("Receipt File:"), 8, 0)
        grid.addLayout(receipt_box, 8, 1)

        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)

        self.calc_profit()

        form_layout.addLayout(grid)

        # Action Buttons Row (Paid with cash toggle + Save button)
        action_btn_row = QHBoxLayout()
        action_btn_row.setSpacing(12)

        self.btn_paid_from_cash = QPushButton("💵 Paid with Money in Hand: NO")
        self.btn_paid_from_cash.setCheckable(True)
        self.btn_paid_from_cash.setCursor(Qt.PointingHandCursor)
        self.btn_paid_from_cash.setToolTip("Click if paid using cash in drawer to count in Daily Sales")
        self.btn_paid_from_cash.toggled.connect(self.update_paid_button_style)
        self.update_paid_button_style()
        action_btn_row.addWidget(self.btn_paid_from_cash)

        action_btn_row.addStretch()

        save = QPushButton("📥 Save Purchase")
        save.setObjectName("primaryBtn")
        save.setCursor(Qt.PointingHandCursor)
        save.setToolTip("Record purchase batch and auto-update stock inventory")
        save.clicked.connect(self.save)
        action_btn_row.addWidget(save)

        form_layout.addLayout(action_btn_row)

        layout.addWidget(g)

        # Purchases Log with Search Filter & Action Buttons
        log_header_row = QHBoxLayout()
        history_header = QLabel("Purchases Log")
        history_header.setStyleSheet("font-size: 15px; font-weight: 700; color: #1e293b; margin-top: 6px;")
        history_header.setWordWrap(True)

        log_header_row.addWidget(history_header)
        log_header_row.addStretch()
        layout.addLayout(log_header_row)

        log_actions_box = QVBoxLayout()
        log_actions_box.setSpacing(8)

        log_actions_row = QHBoxLayout()
        log_actions_row.setSpacing(10)
        self.btn_new_stock = QPushButton("➕ Add Stock")
        self.btn_new_stock.setObjectName("primaryBtn")
        self.btn_new_stock.setCursor(Qt.PointingHandCursor)
        self.btn_new_stock.setToolTip("Create a new product with initial inventory and custom stock date")
        self.btn_new_stock.clicked.connect(self.add_product_dialog)

        self.btn_edit_selected = QPushButton("✏️ Edit Batch")
        self.btn_edit_selected.setObjectName("secondaryBtn")
        self.btn_edit_selected.setCursor(Qt.PointingHandCursor)
        self.btn_edit_selected.setToolTip("Click a row in the table and click here to edit, or double-click any row")
        self.btn_edit_selected.clicked.connect(self.edit_selected_purchase)

        self.btn_delete_selected = QPushButton("🗑️ Delete Batch")
        self.btn_delete_selected.setObjectName("dangerBtn")
        self.btn_delete_selected.setCursor(Qt.PointingHandCursor)
        self.btn_delete_selected.setToolTip("Click a row in the table and click here to delete the purchase batch")
        self.btn_delete_selected.clicked.connect(self.delete_selected_purchase)

        log_actions_row.addWidget(self.btn_new_stock)
        log_actions_row.addWidget(self.btn_edit_selected)
        log_actions_row.addWidget(self.btn_delete_selected)
        log_actions_row.addStretch()
        log_actions_box.addLayout(log_actions_row)

        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍  Search purchases log by product, supplier, or date...")
        self.search.textChanged.connect(self.filter_table)
        log_actions_box.addWidget(self.search)
        layout.addLayout(log_actions_box)

        hint_lbl = QLabel("💡 <b>Tip:</b> Click <b>'✏️ Edit Selected Batch'</b> above (or double-click any row) to modify purchase date, quantities, batch price, or payment source.")
        hint_lbl.setStyleSheet("font-size: 12px; color: #64748b; margin-bottom: 2px;")
        hint_lbl.setWordWrap(True)
        layout.addWidget(hint_lbl)

        # Date Filter Bar for Purchases Period ("just below the purchases log section")
        date_filter_box = QFrame()
        date_filter_box.setObjectName("purchasesDateFilterCard")
        date_filter_box.setStyleSheet("""
            QFrame#purchasesDateFilterCard {
                background: #ffffff;
                border: 1.5px solid #cbd5e1;
                border-radius: 10px;
                padding: 4px;
            }
        """)
        df_layout = QVBoxLayout(date_filter_box)
        df_layout.setContentsMargins(12, 10, 12, 10)
        df_layout.setSpacing(8)

        df_row1 = QHBoxLayout()
        df_row1.setSpacing(10)

        lbl_df_title = QLabel("📅 <b>Purchases Period:</b>")
        lbl_df_title.setStyleSheet("font-size: 13px; color: #1e293b;")
        df_row1.addWidget(lbl_df_title)

        btn_reset_dates = QPushButton("↺ Reset")
        btn_reset_dates.setObjectName("secondaryBtn")
        btn_reset_dates.setStyleSheet("padding: 4px 10px; font-size: 11px; font-weight: 600;")
        btn_reset_dates.clicked.connect(self.reset_filter_dates)
        df_row1.addWidget(btn_reset_dates)

        btn_all_time = QPushButton("🌐 All")
        btn_all_time.setObjectName("secondaryBtn")
        btn_all_time.setStyleSheet("padding: 4px 10px; font-size: 11px; font-weight: 600;")
        btn_all_time.clicked.connect(self.set_all_time_filter)
        df_row1.addWidget(btn_all_time)

        self.btn_purchases_single = QPushButton("📌 Specific Date")
        self.btn_purchases_single.setCheckable(True)
        self.btn_purchases_single.setCursor(Qt.PointingHandCursor)
        df_row1.addWidget(self.btn_purchases_single)
        df_row1.addStretch()
        df_layout.addLayout(df_row1)

        df_row2 = QHBoxLayout()
        df_row2.setSpacing(8)

        lbl_from = QLabel("From:")
        lbl_from.setStyleSheet("font-size: 12px; color: #475569; font-weight: 600;")
        df_row2.addWidget(lbl_from)

        self.purchases_from = QDateEdit(QDate(2026, 10, 26))
        self.purchases_from.setCalendarPopup(True)
        self.purchases_from.setDisplayFormat("dd/MM/yyyy")
        self.purchases_from.setFixedWidth(115)
        self.purchases_from.dateChanged.connect(self.filter_table)
        df_row2.addWidget(self.purchases_from)

        lbl_to = QLabel("To:")
        lbl_to.setStyleSheet("font-size: 12px; color: #475569; font-weight: 600;")
        df_row2.addWidget(lbl_to)

        self.purchases_to = QDateEdit(QDate.currentDate())
        self.purchases_to.setCalendarPopup(True)
        self.purchases_to.setDisplayFormat("dd/MM/yyyy")
        self.purchases_to.setFixedWidth(115)
        self.purchases_to.dateChanged.connect(self.filter_table)
        df_row2.addWidget(self.purchases_to)

        lbl_single = QLabel("Specific Date:")
        lbl_single.setStyleSheet("font-size: 12px; color: #475569; font-weight: 600;")
        df_row2.addWidget(lbl_single)

        self.purchases_single = QDateEdit(QDate.currentDate())
        self.purchases_single.setCalendarPopup(True)
        self.purchases_single.setDisplayFormat("dd/MM/yyyy")
        self.purchases_single.setFixedWidth(125)
        df_row2.addWidget(self.purchases_single)
        df_row2.addStretch()
        df_layout.addLayout(df_row2)

        self.purchases_date_ctrl = DatePeriodFilterController(
            self.purchases_from,
            self.purchases_to,
            self.purchases_single,
            [lbl_from, self.purchases_from, lbl_to, self.purchases_to],
            [lbl_single, self.purchases_single],
            self.filter_table,
            single_btn=self.btn_purchases_single,
        )

        self.lbl_purchases_period_info = QLabel("Showing stock bought from 26/10/2026 to current date")
        self.lbl_purchases_period_info.setStyleSheet("font-size: 11px; color: #059669; font-weight: 600;")
        self.lbl_purchases_period_info.setWordWrap(True)
        df_layout.addWidget(self.lbl_purchases_period_info)

        layout.addWidget(date_filter_box)

        self.t = PageTable(0, 9)
        self.t.setHorizontalHeaderLabels(["Date", "Product", "Batch Total", "Quantity (Units & Packs)", "SP / Piece", "BP / Piece", "Supplier", "Paid From", "Receipt"])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.t.setAlternatingRowColors(True)
        self.t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.setSelectionMode(QAbstractItemView.SingleSelection)
        self.t.itemDoubleClicked.connect(self.on_table_double_click)
        self.t.setContextMenuPolicy(Qt.CustomContextMenu)
        self.t.customContextMenuRequested.connect(self.on_context_menu)

        self.graph_filter_bar = QFrame()
        self.graph_filter_bar.setStyleSheet(
            "QFrame { background: #eef2ff; border: 1.5px solid #c7d2fe; border-radius: 8px; padding: 6px 12px; }"
        )
        gf_lay = QHBoxLayout(self.graph_filter_bar)
        gf_lay.setContentsMargins(6, 4, 6, 4)
        self.lbl_graph_filter = QLabel("")
        self.lbl_graph_filter.setStyleSheet(
            "color: #1e1b4b; font-size: 13px; font-weight: 700; border: none; background: transparent;"
        )
        gf_lay.addWidget(self.lbl_graph_filter, 1)
        self.btn_clear_graph_filter = QPushButton("✕ Show All Purchases")
        self.btn_clear_graph_filter.setCursor(Qt.PointingHandCursor)
        self.btn_clear_graph_filter.setStyleSheet(
            "background: #ffffff; color: #4338ca; border: 1px solid #c7d2fe; border-radius: 6px; padding: 4px 10px; font-size: 12px; font-weight: 700;"
        )
        self.btn_clear_graph_filter.clicked.connect(self.clear_graph_date)
        gf_lay.addWidget(self.btn_clear_graph_filter)
        self.graph_filter_bar.hide()
        layout.addWidget(self.graph_filter_bar)

        layout.addWidget(self.t)

        self.scroll.setWidget(self.content)
        outer_layout.addWidget(self.scroll)

        # Explicit tab order down the vertical workflow
        self.setTabOrder(self.d, self.product)
        self.setTabOrder(self.product, self.batch_price)
        self.setTabOrder(self.batch_price, self.packs)
        self.setTabOrder(self.packs, self.qty)
        self.setTabOrder(self.qty, self.bp)
        self.setTabOrder(self.bp, self.sp)
        self.setTabOrder(self.sp, self.supplier)
        self.setTabOrder(self.supplier, self.btn_paid_from_cash)
        self.setTabOrder(self.btn_paid_from_cash, save)

        self.load_products()

    def update_paid_button_style(self):
        if hasattr(self, "btn_paid_from_cash"):
            if self.btn_paid_from_cash.isChecked():
                self.btn_paid_from_cash.setText("✅ Drawer Cash: YES")
                self.btn_paid_from_cash.setStyleSheet(
                    "background-color: #ecfdf5; color: #047857; font-weight: 700; "
                    "border: 2px solid #10b981; border-radius: 8px; padding: 6px 12px; font-size: 13px;"
                )
            else:
                self.btn_paid_from_cash.setText("💵 Drawer Cash: NO")
                self.btn_paid_from_cash.setStyleSheet(
                    "background-color: #f8fafc; color: #64748b; font-weight: 600; "
                    "border: 1.5px dashed #cbd5e1; border-radius: 8px; padding: 6px 12px; font-size: 13px;"
                )

    def _on_completer_activated(self, text):
        idx = self.product.findText(text, Qt.MatchFixedString)
        if idx >= 0:
            self.product.setCurrentIndex(idx)

    def add_product_dialog(self):
        dlg = ProductEditor(self)
        if dlg.exec():
            d = dlg.data()
            name, cat, bp, sp, init_stock, pack_size, reorder, *rest = d
            cost_val = rest[0] if len(rest) > 0 else 0.0
            paid_from_cash = rest[1] if len(rest) > 1 else 0
            stock_date_str = rest[2] if len(rest) > 2 else date.today().isoformat()
            if not name:
                QMessageBox.warning(self, "Invalid Name", "Product name cannot be empty.")
                return
            c = conn()
            try:
                cur = c.execute("""
                    INSERT INTO products(name, category, bp, sp, stock, pack_size, reorder_level)
                    VALUES(?,?,?,?,?,?,?)
                """, (name, cat, bp, sp, init_stock, pack_size, reorder))
                pid = cur.lastrowid
                if init_stock > 0 and bp > 0:
                    batch_total = cost_val if (cost_val and cost_val > 0) else (init_stock * bp)
                    c.execute("""
                        INSERT INTO purchases(purchase_date, product_id, supplier, qty, bp, total, receipt, notes, paid_from_cash)
                        VALUES(?,?,?,?,?,?,?,?,?)
                    """, (stock_date_str, pid, "Initial Inventory", init_stock, bp, batch_total, "", "Initial stock", paid_from_cash))
                    if paid_from_cash:
                        sync_daily_sales_stock_spent(c, stock_date_str)
                c.commit()
                c.close()
                self.main.refresh_all()
                self.load_products(select_id=pid)
                if sp > 0:
                    self.sp.setValue(sp)
                if bp > 0 and init_stock > 0:
                    self.packs.setValue(1)
                    self.qty.setValue(pack_size)
                    self.batch_price.setValue(bp * pack_size)
                    self.bp.setValue(bp)
                QMessageBox.information(self, "Product Added", f"Product '{name}' was added to catalog and selected!")
            except sqlite3.IntegrityError:
                c.close()
                QMessageBox.warning(self, "Duplicate", f"A product with the name '{name}' already exists.")
            except Exception as e:
                c.close()
                QMessageBox.critical(self, "Error Adding Product", f"Could not add product:\n{str(e)}")

    def calc_qty_from_packs(self):
        if self._calc_in_progress:
            return
        unit = getattr(self, "unit_val", 1) or 1
        self._calc_in_progress = True
        self.qty.setValue(self.packs.value() * unit)
        self._calc_in_progress = False
        self.calc_bp()

    def calc_packs_from_qty(self):
        if self._calc_in_progress:
            return
        unit = getattr(self, "unit_val", 1) or 1
        self._calc_in_progress = True
        if unit > 0:
            self.packs.setValue(self.qty.value() / unit)
        self._calc_in_progress = False
        self.calc_bp()

    def calc_bp(self):
        q = self.qty.value()
        batch_total = self.batch_price.value()
        if q > 0 and batch_total > 0:
            self.bp.setValue(batch_total / q)
        else:
            self.bp.setValue(0.0)
        self.calc_profit()

    def calc_profit(self):
        if not hasattr(self, "lbl_profit"):
            return
        sp = self.sp.value()
        bp = self.bp.value()
        qty = self.qty.value()
        batch_total = self.batch_price.value()

        if sp <= 0 and bp <= 0:
            self.lbl_profit.setText("Profit: KSh 0.00")
            self.lbl_profit.setStyleSheet("""
                color: #64748b;
                background-color: #f1f5f9;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 3px 10px;
                font-size: 12px;
                font-weight: 700;
            """)
            return

        unit_profit = sp - bp
        if qty > 0:
            total_profit = (sp * qty) - batch_total if batch_total > 0 else (unit_profit * qty)
        else:
            total_profit = unit_profit

        def fmt_val(v):
            if abs(v - round(v)) < 0.005:
                return f"{int(round(v)):,}"
            return f"{v:,.2f}"

        if total_profit > 0 or (total_profit == 0 and unit_profit >= 0):
            if qty > 1:
                txt = f"Profit: +{fmt_val(total_profit)} KSh (+{fmt_val(unit_profit)}/unit)"
            else:
                txt = f"Profit: +{fmt_val(total_profit)} KSh"
            self.lbl_profit.setText(txt)
            self.lbl_profit.setStyleSheet("""
                color: #15803d;
                background-color: #ecfdf5;
                border: 1px solid #a7f3d0;
                border-radius: 6px;
                padding: 3px 10px;
                font-size: 12px;
                font-weight: 700;
            """)
        else:
            loss_val = abs(total_profit)
            if qty > 1:
                txt = f"Loss: -{fmt_val(loss_val)} KSh (-{fmt_val(abs(unit_profit))}/unit)"
            else:
                txt = f"Loss: -{fmt_val(loss_val)} KSh"
            self.lbl_profit.setText(txt)
            self.lbl_profit.setStyleSheet("""
                color: #dc2626;
                background-color: #fef2f2;
                border: 1px solid #fecaca;
                border-radius: 6px;
                padding: 3px 10px;
                font-size: 12px;
                font-weight: 700;
            """)

    def on_product_change(self):
        pid = self.product.currentData()
        if pid:
            c = conn()
            p = c.execute("SELECT sp, bp, pack_size FROM products WHERE id=?", (pid,)).fetchone()
            c.close()
            if p:
                unit = p["pack_size"] if p["pack_size"] and p["pack_size"] > 0 else 1
                self.unit_val = unit
                self.unit_info.setText(f"Unit: {unit} pcs/pk")
                self.sp.setValue(p["sp"] or 0)
                if self.packs.value() > 0:
                    self._calc_in_progress = True
                    self.qty.setValue(self.packs.value() * unit)
                    self._calc_in_progress = False
                    self.calc_bp()
                else:
                    self.calc_profit()

    def load_products(self, select_id=None):
        self.product.blockSignals(True)
        self.product.clear()
        c = conn()
        target_idx = 0
        for idx, r in enumerate(c.execute("SELECT id, name FROM products ORDER BY name")):
            self.product.addItem(r["name"], r["id"])
            if select_id is not None and r["id"] == select_id:
                target_idx = idx
        c.close()
        self.product.blockSignals(False)
        if self.product.count() > 0:
            self.product.setCurrentIndex(target_idx)
            self.on_product_change()

    def open_scan_receipt_dialog(self):
        dlg = ScanReceiptDialog(self.main, self)
        if dlg.exec():
            self.refresh()
            self.main.refresh_all()

    def attach(self):
        f, _ = QFileDialog.getOpenFileName(self, "Select Receipt File", "", "Documents & Images (*.png *.jpg *.jpeg *.webp *.pdf)")
        if f:
            target = RECEIPTS_DIR / (datetime.now().strftime("%Y%m%d_%H%M%S_") + Path(f).name)
            shutil.copy2(f, target)
            self.receipt.setText(str(target))

    def save(self):
        text = self.product.currentText().strip()
        idx = self.product.findText(text, Qt.MatchFixedString)
        if idx >= 0:
            pid = self.product.itemData(idx)
        else:
            pid = self.product.currentData()

        if not text or pid is None:
            QMessageBox.warning(self, "Select Product", "Please select a product from the list or click '➕ Add Product' to create it.")
            return

        if idx < 0 and text:
            reply = QMessageBox.question(
                self, "Product Not Found",
                f"The product '{text}' is not in your catalog.\n\nWould you like to add it as a new product now?",
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.Yes:
                self.add_product_dialog()
            return

        q = self.qty.value()
        batch_total = self.batch_price.value()
        bp = self.bp.value()
        sp = self.sp.value()
        if q <= 0:
            QMessageBox.warning(self, "Invalid Quantity", "Please enter a quantity greater than 0.")
            return
        if batch_total <= 0:
            QMessageBox.warning(self, "Invalid Price", "Please enter the price of the whole product greater than 0.")
            return

        d = self.d.date().toString("yyyy-MM-dd")
        paid_from_cash = 1 if (hasattr(self, "btn_paid_from_cash") and self.btn_paid_from_cash.isChecked()) else 0
        c = conn()
        c.execute("""INSERT INTO purchases(purchase_date,product_id,supplier,qty,bp,total,receipt,paid_from_cash)
        VALUES(?,?,?,?,?,?,?,?)""", (d, pid, self.supplier.text().strip(), q, bp, batch_total, self.receipt.text().strip(), paid_from_cash))

        if sp > 0:
            c.execute("UPDATE products SET bp=?,sp=? WHERE id=?", (bp, sp, pid))
        else:
            c.execute("UPDATE products SET bp=? WHERE id=?", (bp, pid))

        # Always keep daily sales stock_spent accurately in sync with cash purchases for date d
        sync_daily_sales_stock_spent(c, d)

        c.commit()
        c.close()

        if hasattr(self, "btn_paid_from_cash"):
            self.btn_paid_from_cash.setChecked(False)
            self.update_paid_button_style()

        # Refresh all views and recalculate inventory purchase cycles automatically
        self.refresh()
        self.main.products.refresh()
        self.main.sales.refresh()
        self.main.refresh_all()

        unit = getattr(self, "unit_val", 1) or 1
        packs_note = f" ({q/unit:g} packs of {unit} units)" if unit > 1 else ""
        source_note = "💵 Paid from Money in Hand (added to Daily Sales)" if paid_from_cash else "External / Supplier payment"
        QMessageBox.information(
            self, "Purchase Saved",
            f"Batch saved successfully!\n\n"
            f"• Quantity Added: {q:g} units{packs_note}\n"
            f"• Batch Total: {money(batch_total)}\n"
            f"• Auto Unit BP: {money(bp)}\n"
            f"• Unit SP: {money(sp)}\n"
            f"• Payment: {source_note}\n\n"
            f"Stock Sold & Current Stock updated automatically according to purchase cycles!"
        )
        self.packs.setValue(0)
        self.qty.setValue(0)
        self.batch_price.setValue(0)
        self.bp.setValue(0)
        self.supplier.clear()
        self.receipt.clear()

    def refresh(self):
        c = conn()
        self._all_purchases = c.execute("""SELECT pu.*, p.name, p.sp, p.pack_size 
        FROM purchases pu JOIN products p ON p.id=pu.product_id
        ORDER BY pu.purchase_date DESC, pu.id DESC""").fetchall()
        c.close()

        total_bought_all = sum(r["total"] for r in self._all_purchases if r["total"])
        total_batches_all = len(self._all_purchases)
        total_units_all = sum(r["qty"] for r in self._all_purchases if r["qty"])

        if hasattr(self, "card_total_bought"):
            self.card_total_bought.value.setText(money(total_bought_all))
            self.card_total_bought.badge_lbl.setText(f"{total_batches_all} Batches")

            self.card_total_batches.value.setText(f"{total_batches_all} Batches")
            self.card_total_batches.badge_lbl.setText("Recorded")

        if hasattr(self, "purchases_chart"):
            self.purchases_chart.set_data(self._all_purchases)

        self.filter_table()

    def reset_filter_dates(self):
        if hasattr(self, "purchases_from") and hasattr(self, "purchases_to"):
            if hasattr(self, "purchases_date_ctrl"):
                self.purchases_date_ctrl.set_single_mode(False, restore_range=False)
            self.purchases_from.blockSignals(True)
            self.purchases_to.blockSignals(True)
            self.purchases_from.setDate(QDate(2026, 10, 26))
            self.purchases_to.setDate(QDate.currentDate())
            self.purchases_from.blockSignals(False)
            self.purchases_to.blockSignals(False)
            self.filter_table()

    def set_all_time_filter(self):
        if hasattr(self, "purchases_from") and hasattr(self, "purchases_to"):
            if hasattr(self, "purchases_date_ctrl"):
                self.purchases_date_ctrl.set_single_mode(False, restore_range=False)
            self.purchases_from.blockSignals(True)
            self.purchases_to.blockSignals(True)
            self.purchases_from.setDate(QDate(2020, 1, 1))
            self.purchases_to.setDate(QDate.currentDate())
            self.purchases_from.blockSignals(False)
            self.purchases_to.blockSignals(False)
            self.filter_table()

    def on_graph_date_clicked(self, date_str: str):
        self._graph_selected_date = date_str.strip() or None
        self.filter_table()

    def clear_graph_date(self):
        self._graph_selected_date = None
        if hasattr(self, "purchases_chart"):
            self.purchases_chart.selected_date = None
            self.purchases_chart.update()
        self.filter_table()

    def filter_table(self):
        q = self.search.text().lower().strip() if hasattr(self, "search") else ""
        rows = getattr(self, "_all_purchases", [])
        graph_dt = getattr(self, "_graph_selected_date", None)

        from_str = self.purchases_from.date().toString("yyyy-MM-dd") if hasattr(self, "purchases_from") else None
        to_str = self.purchases_to.date().toString("yyyy-MM-dd") if hasattr(self, "purchases_to") else None
        from_disp = self.purchases_from.date().toString("dd/MM/yyyy") if hasattr(self, "purchases_from") else ""
        to_disp = self.purchases_to.date().toString("dd/MM/yyyy") if hasattr(self, "purchases_to") else ""

        filtered = []
        for r in rows:
            p_date = str(r["purchase_date"] or "")
            if graph_dt:
                if p_date != graph_dt:
                    continue
            else:
                if from_str and p_date < from_str:
                    continue
                if to_str and p_date > to_str:
                    continue
            if q and (q not in (r["name"] or "").lower() and q not in (r["supplier"] or "").lower() and q not in p_date.lower()):
                continue
            filtered.append(r)

        total_filtered = sum(r["total"] for r in filtered if r["total"])
        total_units_filtered = sum(r["qty"] for r in filtered if r["qty"])

        if hasattr(self, "lbl_purchases_period_info"):
            if graph_dt:
                g_disp = datetime.strptime(graph_dt, "%Y-%m-%d").strftime("%d/%m/%Y")
                self.lbl_purchases_period_info.setText(
                    f"Showing stock bought on <b>{g_disp}</b> (graph bar selected) • Total: <b>{money(total_filtered)}</b> ({len(filtered)} batches, {total_units_filtered:g} units)"
                )
            else:
                if from_str and to_str and from_str == to_str:
                    period_desc = f"on <b>{from_disp}</b>"
                    avg_str = ""
                else:
                    period_desc = f"from <b>{from_disp}</b> to <b>{to_disp}</b>"
                    avg_str = ""
                    if from_str and to_str:
                        eff_from = from_str
                        if from_str == "2020-01-01" and filtered:
                            dates_in_filtered = [str(r["purchase_date"] or "")[:10] for r in filtered if r["purchase_date"]]
                            if dates_in_filtered:
                                eff_from = min(dates_in_filtered)
                        d1 = date.fromisoformat(eff_from)
                        d2 = date.fromisoformat(to_str)
                        period_days = max(1, (d2 - d1).days + 1)
                        avg_per_day = total_filtered / period_days
                        avg_str = f" • Avg/Day: <b>{money(avg_per_day)}</b>"
                self.lbl_purchases_period_info.setText(
                    f"Showing stock bought {period_desc} • Total: <b>{money(total_filtered)}</b>{avg_str} ({len(filtered)} batches, {total_units_filtered:g} units)"
                )

        if graph_dt:
            total_profit_filtered = 0.0
            for r in filtered:
                sp_v = float(r["sp"] or 0)
                bp_v = float(r["bp"] or 0)
                qty_v = float(r["qty"] or 0)
                tot_v = float(r["total"] or 0)
                if sp_v > 0:
                    total_profit_filtered += ((sp_v * qty_v) - tot_v) if tot_v > 0 else ((sp_v - bp_v) * qty_v)

            if hasattr(self, "graph_filter_bar"):
                self.lbl_graph_filter.setText(
                    f"📊 Purchases on {graph_dt} • {len(filtered)} batch(es) • Total: {money(total_filtered)} • Batch Profit: {money(total_profit_filtered)}"
                )
                self.graph_filter_bar.show()

            self.t.setColumnCount(10)
            self.t.setHorizontalHeaderLabels([
                "Date", "Product", "Batch Total", "Unit Price (BP)",
                "Profit / Unit", "Total Batch Profit",
                "Quantity (Units & Packs)", "SP / Piece", "Supplier", "Paid From"
            ])
            self.t.setRowCount(len(filtered))
            for i, r in enumerate(filtered):
                unit = r["pack_size"] if r["pack_size"] and r["pack_size"] > 0 else 1
                qty_val = float(r["qty"] or 0)
                qty_str = f"{qty_val:g} ({qty_val/unit:g} pk)" if unit > 1 else f"{qty_val:g} units"

                sp_v = float(r["sp"] or 0)
                bp_v = float(r["bp"] or 0)
                tot_v = float(r["total"] or 0)
                if sp_v > 0:
                    unit_profit = sp_v - bp_v
                    batch_profit = ((sp_v * qty_val) - tot_v) if tot_v > 0 else (unit_profit * qty_val)
                else:
                    unit_profit = 0.0
                    batch_profit = 0.0

                def _fmt_profit(val):
                    if val > 0:
                        return f"+{money(val)}"
                    if val < 0:
                        return f"-{money(abs(val))}"
                    return money(0.0)

                paid_cash = bool(r["paid_from_cash"]) if "paid_from_cash" in r.keys() else False
                vals = [
                    r["purchase_date"],
                    r["name"],
                    money(tot_v),
                    money(bp_v),
                    _fmt_profit(unit_profit),
                    _fmt_profit(batch_profit),
                    qty_str,
                    money(sp_v),
                    r["supplier"] or "-",
                    "💵 Money in Hand" if paid_cash else "—",
                ]
                for j, v in enumerate(vals):
                    item = QTableWidgetItem(str(v))
                    if j == 0:
                        item.setData(Qt.UserRole, r["id"])
                    if j in [2, 3, 4, 5, 7]:
                        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    elif j in [0, 6, 9]:
                        item.setTextAlignment(Qt.AlignCenter)
                    if j == 4:
                        if unit_profit > 0:
                            item.setForeground(QColor("#15803d"))
                            item.setFont(QFont("Segoe UI", 9, QFont.Bold))
                        elif unit_profit < 0:
                            item.setForeground(QColor("#dc2626"))
                            item.setFont(QFont("Segoe UI", 9, QFont.Bold))
                        else:
                            item.setForeground(QColor("#64748b"))
                    elif j == 5:
                        if batch_profit > 0:
                            item.setForeground(QColor("#15803d"))
                            item.setFont(QFont("Segoe UI", 9, QFont.Bold))
                        elif batch_profit < 0:
                            item.setForeground(QColor("#dc2626"))
                            item.setFont(QFont("Segoe UI", 9, QFont.Bold))
                        else:
                            item.setForeground(QColor("#64748b"))
                    elif j == 9:
                        if paid_cash:
                            item.setForeground(QColor("#047857"))
                            item.setFont(QFont("Segoe UI", 9, QFont.Bold))
                        else:
                            item.setForeground(QColor("#94a3b8"))
                    self.t.setItem(i, j, item)

            self.t.fit_to_content()
            self.content.adjustSize()
            return

        if hasattr(self, "graph_filter_bar"):
            self.graph_filter_bar.hide()

        self.t.setColumnCount(9)
        self.t.setHorizontalHeaderLabels(["Date", "Product", "Batch Total", "Quantity (Units & Packs)", "SP / Piece", "BP / Piece", "Supplier", "Paid From", "Receipt"])
        self.t.setRowCount(len(filtered))
        for i, r in enumerate(filtered):
            unit = r["pack_size"] if r["pack_size"] and r["pack_size"] > 0 else 1
            qty_val = r["qty"]
            if unit > 1:
                qty_str = f"{qty_val:g} ({qty_val/unit:g} pk)"
            else:
                qty_str = f"{qty_val:g} units"

            paid_cash = bool(r["paid_from_cash"]) if "paid_from_cash" in r.keys() else False
            vals = [
                r["purchase_date"],
                r["name"],
                money(r["total"]),
                qty_str,
                money(r["sp"] or 0),
                money(r["bp"]),
                r["supplier"] or "-",
                "💵 Money in Hand" if paid_cash else "—",
                "📎 Attached" if r["receipt"] else "-"
            ]
            for j, v in enumerate(vals):
                item = QTableWidgetItem(str(v))
                if j == 0:
                    item.setData(Qt.UserRole, r["id"])
                if j in [2, 4, 5]:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                elif j in [0, 3, 7, 8]:
                    item.setTextAlignment(Qt.AlignCenter)
                if j == 7:
                    if paid_cash:
                        item.setForeground(QColor("#047857"))
                        item.setFont(QFont("Segoe UI", 9, QFont.Bold))
                        item.setToolTip("This purchase was paid using cash in hand and is automatically tracked in Daily Sales.")
                    else:
                        item.setForeground(QColor("#94a3b8"))
                self.t.setItem(i, j, item)

        self.t.fit_to_content()
        self.content.adjustSize()

    def get_selected_purchase_id(self):
        selected_indexes = self.t.selectionModel().selectedRows()
        if not selected_indexes:
            return None
        row = selected_indexes[0].row()
        item = self.t.item(row, 0)
        if item:
            return item.data(Qt.UserRole)
        return None

    def edit_selected_purchase(self):
        pid = self.get_selected_purchase_id()
        if not pid:
            QMessageBox.information(self, "Select Purchase", "Please click on a purchase row in the table first to select it.")
            return
        self.open_edit_dialog(pid)

    def delete_selected_purchase(self):
        pid = self.get_selected_purchase_id()
        if not pid:
            QMessageBox.information(self, "Select Purchase", "Please click on a purchase row in the table first to select it.")
            return
        self.delete_purchase(pid)

    def on_table_double_click(self, item):
        if not item:
            return
        row = item.row()
        first_item = self.t.item(row, 0)
        if first_item:
            pid = first_item.data(Qt.UserRole)
            if pid:
                self.open_edit_dialog(pid)

    def on_context_menu(self, pos):
        row = self.t.rowAt(pos.y())
        if row < 0:
            item = self.t.itemAt(pos)
            if not item:
                return
            row = item.row()
        self.t.selectRow(row)
        first_item = self.t.item(row, 0)
        if not first_item:
            return
        pid = first_item.data(Qt.UserRole)
        if not pid:
            return

        menu = QMenu(self)
        act_edit = menu.addAction("✏️ Edit Purchase Batch")
        act_del = menu.addAction("🗑️ Delete Purchase Batch")
        action = menu.exec(self.t.viewport().mapToGlobal(pos))
        if action == act_edit:
            self.open_edit_dialog(pid)
        elif action == act_del:
            self.delete_purchase(pid)

    def open_edit_dialog(self, purchase_id):
        c = conn()
        p = c.execute("""
            SELECT pu.*, pr.name AS product_name, pr.sp AS current_sp, pr.pack_size
            FROM purchases pu
            JOIN products pr ON pr.id = pu.product_id
            WHERE pu.id = ?
        """, (purchase_id,)).fetchone()
        c.close()

        if not p:
            QMessageBox.warning(self, "Not Found", f"Purchase batch #{purchase_id} was not found.")
            return

        dlg = EditPurchaseDialog(dict(p), parent=self)
        if dlg.exec():
            if getattr(dlg, "_delete_requested", False):
                self.delete_purchase(purchase_id)
                return

            new_date = dlg.d.date().toString("yyyy-MM-dd")
            new_pid = dlg.product.currentData()
            new_supplier = dlg.supplier.text().strip()
            new_qty = dlg.qty.value()
            new_total = dlg.batch_price.value()
            new_bp = dlg.bp.value()
            new_sp = dlg.sp.value()
            new_paid_from_cash = 1 if dlg.btn_paid_from_cash.isChecked() else 0
            new_receipt = dlg.receipt.text().strip()
            new_notes = dlg.notes.text().strip()

            if new_qty <= 0:
                QMessageBox.warning(self, "Invalid Quantity", "Quantity must be greater than 0.")
                return
            if new_total <= 0:
                QMessageBox.warning(self, "Invalid Total", "Batch total price must be greater than 0.")
                return

            old_date = p["purchase_date"]
            c = conn()
            c.execute("""
                UPDATE purchases
                SET purchase_date=?, product_id=?, supplier=?, qty=?, bp=?, total=?, receipt=?, notes=?, paid_from_cash=?
                WHERE id=?
            """, (new_date, new_pid, new_supplier, new_qty, new_bp, new_total, new_receipt, new_notes, new_paid_from_cash, purchase_id))

            if new_sp > 0:
                c.execute("UPDATE products SET sp=?, bp=? WHERE id=?", (new_sp, new_bp, new_pid))
            else:
                c.execute("UPDATE products SET bp=? WHERE id=?", (new_bp, new_pid))

            # Sync daily sales for both old date and new date
            sync_daily_sales_stock_spent(c, old_date)
            if new_date != old_date:
                sync_daily_sales_stock_spent(c, new_date)

            c.commit()
            c.close()

            self.refresh()
            self.main.products.refresh()
            self.main.sales.refresh()
            self.main.refresh_all()

            source_note = "Paid from Sales / Cash in Hand" if new_paid_from_cash else "External / Supplier Payment"
            QMessageBox.information(
                self, "Purchase Updated",
                f"Purchase batch #{purchase_id} successfully updated!\n\n"
                f"• Date: {new_date}\n"
                f"• Quantity: {new_qty:g} units\n"
                f"• Batch Total: {money(new_total)}\n"
                f"• Auto BP: {money(new_bp)}\n"
                f"• SP: {money(new_sp)}\n"
                f"• Payment: {source_note}\n\n"
                "Daily sales and inventory cycles have been automatically synchronized."
            )

    def delete_purchase(self, purchase_id):
        c = conn()
        p = c.execute("""
            SELECT pu.*, pr.name AS product_name
            FROM purchases pu
            JOIN products pr ON pr.id = pu.product_id
            WHERE pu.id = ?
        """, (purchase_id,)).fetchone()
        c.close()

        if not p:
            return

        confirm = QMessageBox.question(
            self, "Confirm Delete Batch",
            f"Are you sure you want to permanently delete this purchase batch?\n\n"
            f"• Product: {p['product_name']}\n"
            f"• Date: {p['purchase_date']}\n"
            f"• Quantity: {p['qty']:g} units\n"
            f"• Batch Total: {money(p['total'])}\n\n"
            "Inventory stock and daily sales will be automatically recalculated.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            p_date = p["purchase_date"]
            c = conn()
            c.execute("DELETE FROM purchases WHERE id=?", (purchase_id,))
            sync_daily_sales_stock_spent(c, p_date)
            c.commit()
            c.close()

            self.refresh()
            self.main.products.refresh()
            self.main.sales.refresh()
            self.main.refresh_all()
            QMessageBox.information(self, "Batch Deleted", f"Purchase batch #{purchase_id} ({p['product_name']}) was successfully removed.")




def _load_receipt_ocr_module():
    """Loads pwa/receipt_ocr.py dynamically so desktop & PWA share identical OCR/matching logic."""
    import importlib.util
    ocr_path = APP_DIR / "pwa" / "receipt_ocr.py"
    if not ocr_path.exists():
        return None
    spec = importlib.util.spec_from_file_location("pwa_receipt_ocr", str(ocr_path))
    if not spec or not spec.loader:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ScanReceiptWorker(QThread):
    finished_ok = Signal(dict)
    failed_err = Signal(str)

    def __init__(self, image_path: str, db_products: list[dict], parent=None):
        super().__init__(parent)
        self.image_path = image_path
        self.db_products = db_products

    def run(self):
        try:
            with open(self.image_path, "rb") as f:
                raw_bytes = f.read()

            ocr_mod = _load_receipt_ocr_module()
            filename = Path(self.image_path).name

            if ocr_mod is not None:
                opt_bytes, mime_type, err = ocr_mod.validate_and_optimize_image(raw_bytes, filename)
                if err:
                    self.failed_err.emit(err)
                    return
                if ocr_mod._get_gemini_api_key():
                    parsed, ai_err = ocr_mod.extract_receipt_with_ai(opt_bytes, mime_type)
                    if ai_err:
                        self.failed_err.emit(ai_err)
                        return
                    matched = ocr_mod.match_products(parsed.get("items", []), self.db_products)
                    calc_total = round(sum(float(i.get("total") or 0) for i in matched), 2)
                    rec_total = float(parsed.get("receipt_total") or 0)
                    self.finished_ok.emit({
                        "supplier": str(parsed.get("supplier") or "").strip(),
                        "purchase_date": str(parsed.get("purchase_date") or "").strip() or date.today().isoformat(),
                        "receipt_total": rec_total,
                        "calculated_total": calc_total,
                        "items": matched,
                    })
                    return
            else:
                opt_bytes = raw_bytes

            # Fall back to configured PWA cloud server /api/receipts/scan
            cfg = app_config.load_config()
            base_url = (cfg.get("pwa_url") or cfg.get("server_url") or "").strip().rstrip("/")
            if not base_url.startswith("http"):
                self.failed_err.emit("No local GEMINI_API_KEY and no cloud PWA URL configured in config.json.")
                return

            b64 = base64.b64encode(opt_bytes).decode("utf-8")
            payload = json.dumps({
                "image_base64": b64,
                "filename": filename or "receipt.jpg",
                "auth_token": "pwa_session_auth_ok",
            }).encode("utf-8")
            req = urllib.request.Request(
                f"{base_url}/api/receipts/scan",
                data=payload,
                headers={"Content-Type": "application/json", "Authorization": "Bearer pwa_session_auth_ok"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                err_txt = e.read().decode("utf-8", errors="ignore")
                try:
                    err_msg = json.loads(err_txt).get("error") or f"HTTP {e.code}"
                except Exception:
                    err_msg = f"HTTP {e.code}: {err_txt[:200]}"
                self.failed_err.emit(err_msg)
                return

            if not data.get("success"):
                self.failed_err.emit(data.get("error") or "Failed to scan receipt.")
                return

            # Re-match against desktop SQLite products
            raw_items = [
                {
                    "name": it.get("matched_product_name") or it.get("extracted_name") or "",
                    "qty": it.get("qty", 0),
                    "unit_price": it.get("unit_price", 0),
                    "total": it.get("total", 0),
                }
                for it in (data.get("items") or [])
            ]
            if ocr_mod is not None:
                matched = ocr_mod.match_products(raw_items, self.db_products)
            else:
                matched = [
                    {
                        "extracted_name": it["name"],
                        "matched_product_id": None,
                        "matched_product_name": "",
                        "is_matched": False,
                        "qty": float(it["qty"] or 0),
                        "unit_price": float(it["unit_price"] or 0),
                        "total": float(it["total"] or 0),
                    }
                    for it in raw_items
                ]

            self.finished_ok.emit({
                "supplier": str(data.get("supplier") or "").strip(),
                "purchase_date": str(data.get("purchase_date") or "").strip() or date.today().isoformat(),
                "receipt_total": float(data.get("receipt_total") or 0),
                "calculated_total": round(sum(float(i.get("total") or 0) for i in matched), 2),
                "items": matched,
            })
        except Exception as exc:
            self.failed_err.emit(str(exc))


class ScanReceiptDialog(QDialog):
    """Desktop AI Receipt Scanner & Batch Purchase Importer."""
    def __init__(self, main_win, parent=None):
        super().__init__(parent or main_win)
        self.main_win = main_win
        self.selected_file = None
        self.scanned_items = []
        self.detected_total = 0.0
        self.worker = None
        self._product_names = []
        self.setWindowTitle("AI Receipt Scanner")
        screen = self.screen() if hasattr(self, "screen") and self.screen() else QApplication.primaryScreen()
        avail_h = screen.availableGeometry().height() if screen else 760
        avail_w = screen.availableGeometry().width() if screen else 1100
        self.resize(min(860, int(avail_w * 0.85)), min(680, int(avail_h * 0.88)))
        self.setup_ui()

    def setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        ico = QLabel("🧾")
        ico.setStyleSheet("font-size: 26px;")
        tbox = QVBoxLayout()
        t1 = QLabel("AI Receipt Scanner")
        t1.setStyleSheet("font-size: 17px; font-weight: 800; color: #0f172a;")
        t2 = QLabel("Upload a supplier receipt photo to automatically extract items, match products, and record purchases.")
        t2.setStyleSheet("font-size: 12px; color: #64748b;")
        tbox.addWidget(t1)
        tbox.addWidget(t2)
        hdr.addWidget(ico)
        hdr.addLayout(tbox, 1)
        root.addLayout(hdr)

        # Upload Bar
        up_box = QFrame()
        up_box.setObjectName("scanUploadBox")
        up_box.setStyleSheet("""
            QFrame#scanUploadBox {
                background: #f8fafc;
                border: 1.5px dashed #cbd5e1;
                border-radius: 10px;
                padding: 10px;
            }
        """)
        up_lay = QHBoxLayout(up_box)
        up_lay.setSpacing(12)

        self.preview_lbl = QLabel("No image")
        self.preview_lbl.setFixedSize(72, 72)
        self.preview_lbl.setAlignment(Qt.AlignCenter)
        self.preview_lbl.setStyleSheet("background: #e2e8f0; color: #64748b; border: none; border-radius: 6px; font-size: 11px;")
        up_lay.addWidget(self.preview_lbl)

        info_col = QVBoxLayout()
        self.lbl_file = QLabel("Select a JPG, PNG, or WEBP receipt photo to scan.")
        self.lbl_file.setStyleSheet("font-size: 12px; color: #475569; font-weight: 600; border: none; background: transparent;")
        self.lbl_status = QLabel("")
        self.lbl_status.setStyleSheet("font-size: 12px; color: #4f46e5; font-weight: 700; border: none; background: transparent;")
        self.lbl_status.setWordWrap(True)
        info_col.addWidget(self.lbl_file)
        info_col.addWidget(self.lbl_status)
        up_lay.addLayout(info_col, 1)

        self.btn_browse = QPushButton("📷 Choose Image...")
        self.btn_browse.setObjectName("secondaryBtn")
        self.btn_browse.setCursor(Qt.PointingHandCursor)
        self.btn_browse.clicked.connect(self.browse_image)
        up_lay.addWidget(self.btn_browse)

        self.btn_extract = QPushButton("✨ Extract with AI")
        self.btn_extract.setObjectName("primaryBtn")
        self.btn_extract.setStyleSheet("""
            QPushButton {
                background-color: #4f46e5;
                color: #ffffff;
                font-weight: 700;
                border: none;
                border-radius: 8px;
                padding: 8px 16px;
            }
            QPushButton:hover { background-color: #4338ca; }
            QPushButton:disabled { background-color: #cbd5e1; color: #64748b; }
        """)
        self.btn_extract.setCursor(Qt.PointingHandCursor)
        self.btn_extract.setEnabled(False)
        self.btn_extract.clicked.connect(self.start_scan)
        up_lay.addWidget(self.btn_extract)

        root.addWidget(up_box)

        # Metadata Row
        meta_row = QHBoxLayout()
        meta_row.setSpacing(10)
        meta_row.addWidget(QLabel("Date:"))
        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd/MM/yyyy")
        meta_row.addWidget(self.date_edit)

        meta_row.addWidget(QLabel("Supplier:"))
        self.supplier_edit = QLineEdit()
        self.supplier_edit.setPlaceholderText("Supplier name")
        meta_row.addWidget(self.supplier_edit, 1)

        self.chk_paid_cash = QCheckBox("💵 Paid from Daily Sales Cash")
        meta_row.addWidget(self.chk_paid_cash)
        root.addLayout(meta_row)

        # Editable Review Table
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Product Name", "Match", "Qty", "Unit BP (KSh)", "Total (KSh)", "Actions"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemDoubleClicked.connect(lambda item: self.edit_row(item.row()))
        root.addWidget(self.table, 1)

        # Totals & Options Bar
        tot_row = QHBoxLayout()
        self.lbl_receipt_total = QLabel("Receipt Total: KSh 0.00")
        self.lbl_receipt_total.setStyleSheet("font-size: 13px; font-weight: 700; color: #334155;")
        self.lbl_calc_total = QLabel("Calculated Total: KSh 0.00")
        self.lbl_calc_total.setStyleSheet("font-size: 13px; font-weight: 800; color: #0f172a;")
        self.lbl_discrepancy = QLabel("")
        self.lbl_discrepancy.setStyleSheet("font-size: 12px; font-weight: 700; color: #d97706;")
        tot_row.addWidget(self.lbl_receipt_total)
        tot_row.addSpacing(16)
        tot_row.addWidget(self.lbl_calc_total)
        tot_row.addSpacing(12)
        tot_row.addWidget(self.lbl_discrepancy, 1)

        self.chk_attach_photo = QCheckBox("📎 Save photo to Receipts tab")
        self.chk_attach_photo.setChecked(True)
        tot_row.addWidget(self.chk_attach_photo)
        root.addLayout(tot_row)

        # Footer Buttons
        btn_row = QHBoxLayout()
        btn_add_row = QPushButton("➕ Add Row")
        btn_add_row.setObjectName("secondaryBtn")
        btn_add_row.clicked.connect(self.add_blank_row)
        btn_row.addWidget(btn_add_row)

        btn_ai_key = QPushButton("🔑 Set Gemini API Key")
        btn_ai_key.setObjectName("secondaryBtn")
        btn_ai_key.setToolTip("Optional: Save a local Gemini API key so desktop scanning works directly without PythonAnywhere")
        btn_ai_key.clicked.connect(self.configure_gemini_key)
        btn_row.addWidget(btn_ai_key)
        btn_row.addStretch()

        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        self.btn_save = QPushButton("📥 Confirm & Save Purchases")
        self.btn_save.setObjectName("primaryBtn")
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.setEnabled(False)
        self.btn_save.clicked.connect(self.save_purchases)
        btn_row.addWidget(self.btn_save)
        root.addLayout(btn_row)

    def configure_gemini_key(self):
        from PySide6.QtWidgets import QInputDialog
        settings_path = DATA_DIR / "sync_settings.json"
        existing = {}
        if settings_path.exists():
            try:
                existing = json.loads(settings_path.read_text(encoding="utf-8"))
            except Exception:
                existing = {}
        cur_key = str(existing.get("gemini_api_key", "") or "")
        key, ok = QInputDialog.getText(
            self,
            "Set Local Gemini API Key",
            "Paste your Google Gemini API key (saved locally in data/sync_settings.json):",
            text=cur_key,
        )
        if not ok:
            return
        existing["gemini_api_key"] = key.strip()
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
        if key.strip():
            QMessageBox.information(self, "Saved", "Local Gemini API key saved! Click 'Extract with AI' to scan directly.")
        else:
            QMessageBox.information(self, "Cleared", "Local Gemini API key cleared. Desktop scanner will use PythonAnywhere.")

    def browse_image(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "Select Receipt Photo", "",
            "Images (*.png *.jpg *.jpeg *.webp)"
        )
        if not f:
            return
        self.selected_file = f
        p = Path(f)
        self.lbl_file.setText(f"✓ {p.name}")
        self.lbl_file.setStyleSheet("font-size: 12px; color: #059669; font-weight: 700; border: none; background: transparent;")
        self.lbl_status.setText("")
        pix = QPixmap(f)
        if not pix.isNull():
            self.preview_lbl.setPixmap(pix.scaled(72, 72, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.btn_extract.setEnabled(True)

    def start_scan(self):
        if not self.selected_file:
            return
        self.btn_extract.setEnabled(False)
        self.btn_browse.setEnabled(False)
        self.btn_save.setEnabled(False)
        self.lbl_status.setStyleSheet("font-size: 12px; color: #4f46e5; font-weight: 700; border: none; background: transparent;")
        self.lbl_status.setText("⏳ Analyzing receipt with Gemini AI...")

        c = conn()
        db_products = [dict(r) for r in c.execute("SELECT id, name, category, bp, sp, stock FROM products ORDER BY name ASC").fetchall()]
        c.close()
        self._product_names = [p["name"] for p in db_products]

        self.worker = ScanReceiptWorker(self.selected_file, db_products, self)
        self.worker.finished_ok.connect(self.on_scan_success)
        self.worker.failed_err.connect(self.on_scan_error)
        self.worker.start()

    def on_scan_error(self, msg: str):
        self.btn_extract.setEnabled(True)
        self.btn_browse.setEnabled(True)
        self.lbl_status.setStyleSheet("font-size: 12px; color: #dc2626; font-weight: 700; border: none; background: transparent;")
        if msg.strip() == "AI service error (HTTP 400). Please try again.":
            msg = (
                "PythonAnywhere server returned the old 'HTTP 400' error.\n\n"
                "Please update & reload the PWA on PythonAnywhere (git pull in ~/pwa and click Reload in the Web tab), "
                "and check that GEMINI_API_KEY is valid on PythonAnywhere."
            )
        self.lbl_status.setText(f"❌ {msg.splitlines()[0]}")
        QMessageBox.warning(self, "Receipt Scan Error", msg)

    def on_scan_success(self, data: dict):
        self.btn_extract.setEnabled(True)
        self.btn_browse.setEnabled(True)
        self.lbl_status.setStyleSheet("font-size: 12px; color: #059669; font-weight: 700; border: none; background: transparent;")
        items = data.get("items") or []
        self.lbl_status.setText(f"✅ Extracted {len(items)} item(s). Review below and save.")

        d_str = data.get("purchase_date") or ""
        if d_str:
            try:
                d_obj = datetime.strptime(d_str, "%Y-%m-%d").date()
                self.date_edit.setDate(QDate(d_obj.year, d_obj.month, d_obj.day))
            except Exception:
                pass
        self.supplier_edit.setText(data.get("supplier") or "")
        self.detected_total = float(data.get("receipt_total") or 0)
        self.lbl_receipt_total.setText(f"Receipt Total: {money(self.detected_total)}")

        self.scanned_items = items
        self.populate_table()
        self.btn_save.setEnabled(len(self.scanned_items) > 0)

    def add_blank_row(self):
        self.scanned_items.append({
            "extracted_name": "",
            "matched_product_name": "",
            "is_matched": False,
            "qty": 1.0,
            "unit_price": 0.0,
            "total": 0.0,
        })
        self.populate_table()
        self.btn_save.setEnabled(True)

    def populate_table(self):
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        existing_low = {n.lower(): n for n in self._product_names}

        for row_idx, item in enumerate(self.scanned_items):
            self.table.insertRow(row_idx)
            name = (item.get("matched_product_name") if item.get("is_matched") else item.get("extracted_name")) or ""
            is_matched = name.strip().lower() in existing_low

            self.table.setItem(row_idx, 0, QTableWidgetItem(name))
            badge_item = QTableWidgetItem("✓ Matched" if is_matched else "⚠ New")
            badge_item.setFlags(badge_item.flags() & ~Qt.ItemIsEditable)
            badge_item.setForeground(QColor("#059669" if is_matched else "#d97706"))
            self.table.setItem(row_idx, 1, badge_item)

            self.table.setItem(row_idx, 2, QTableWidgetItem(f"{float(item.get('qty') or 0):g}"))
            self.table.setItem(row_idx, 3, QTableWidgetItem(f"{float(item.get('unit_price') or 0):.2f}"))
            self.table.setItem(row_idx, 4, QTableWidgetItem(f"{float(item.get('total') or 0):.2f}"))

            act_widget = QWidget()
            act_lay = QHBoxLayout(act_widget)
            act_lay.setContentsMargins(4, 2, 4, 2)
            act_lay.setSpacing(6)

            btn_edit = QPushButton("✏️ Edit")
            btn_edit.setCursor(Qt.PointingHandCursor)
            btn_edit.setToolTip("Edit this item (or double-click the row)")
            btn_edit.setStyleSheet("color: #4f46e5; font-weight: 700; border: 1px solid #c7d2fe; background: #eef2ff; border-radius: 5px; padding: 3px 8px; font-size: 11px;")
            btn_edit.clicked.connect(lambda _, r=row_idx: self.edit_row(r))
            act_lay.addWidget(btn_edit)

            btn_del = QPushButton("✕")
            btn_del.setCursor(Qt.PointingHandCursor)
            btn_del.setToolTip("Remove this item")
            btn_del.setStyleSheet("color: #dc2626; font-weight: 700; border: 1px solid #fecaca; background: #fef2f2; border-radius: 5px; padding: 3px 7px; font-size: 11px;")
            btn_del.clicked.connect(lambda _, r=row_idx: self.remove_row(r))
            act_lay.addWidget(btn_del)

            self.table.setCellWidget(row_idx, 5, act_widget)

        self.table.blockSignals(False)
        self.update_totals()

    def edit_row(self, row_idx: int):
        if not (0 <= row_idx < len(self.scanned_items)):
            return
        item = self.scanned_items[row_idx]
        cur_name = (item.get("matched_product_name") if item.get("is_matched") else item.get("extracted_name")) or ""

        dlg = QDialog(self)
        dlg.setWindowTitle("Edit Scanned Item")
        dlg.setMinimumWidth(420)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        cmb_name = QComboBox()
        cmb_name.setEditable(True)
        cmb_name.setInsertPolicy(QComboBox.NoInsert)
        for pn in self._product_names:
            cmb_name.addItem(pn)
        if cmb_name.completer():
            cmb_name.completer().setFilterMode(Qt.MatchContains)
            cmb_name.completer().setCaseSensitivity(Qt.CaseInsensitive)
        cmb_name.setEditText(cur_name)
        form.addRow("Product Name:", cmb_name)

        sp_qty = QDoubleSpinBox()
        sp_qty.setRange(0.0, 999999.0)
        sp_qty.setDecimals(2)
        sp_qty.setValue(float(item.get("qty") or 0))
        form.addRow("Quantity:", sp_qty)

        sp_bp = QDoubleSpinBox()
        sp_bp.setRange(0.0, 999999.0)
        sp_bp.setDecimals(2)
        sp_bp.setPrefix("KSh ")
        sp_bp.setValue(float(item.get("unit_price") or 0))
        form.addRow("Unit BP:", sp_bp)

        sp_tot = QDoubleSpinBox()
        sp_tot.setRange(0.0, 999999999.0)
        sp_tot.setDecimals(2)
        sp_tot.setPrefix("KSh ")
        sp_tot.setValue(float(item.get("total") or 0))
        form.addRow("Total:", sp_tot)

        syncing = {"active": False}

        def _sync_total():
            if syncing["active"]:
                return
            syncing["active"] = True
            sp_tot.setValue(round(sp_qty.value() * sp_bp.value(), 2))
            syncing["active"] = False

        def _sync_bp():
            if syncing["active"]:
                return
            q = sp_qty.value()
            if q > 0:
                syncing["active"] = True
                sp_bp.setValue(round(sp_tot.value() / q, 2))
                syncing["active"] = False

        sp_qty.valueChanged.connect(_sync_total)
        sp_bp.valueChanged.connect(_sync_total)
        sp_tot.valueChanged.connect(_sync_bp)

        lay.addLayout(form)

        btns = QHBoxLayout()
        btns.addStretch()
        b_cancel = QPushButton("Cancel")
        b_cancel.clicked.connect(dlg.reject)
        btns.addWidget(b_cancel)
        b_ok = QPushButton("💾 Save Item")
        b_ok.setObjectName("primaryBtn")
        b_ok.setDefault(True)
        b_ok.clicked.connect(dlg.accept)
        btns.addWidget(b_ok)
        lay.addLayout(btns)

        if dlg.exec():
            new_name = cmb_name.currentText().strip()
            existing_low = {n.lower(): n for n in self._product_names}
            matched = new_name.lower() in existing_low
            self.scanned_items[row_idx]["extracted_name"] = new_name
            self.scanned_items[row_idx]["matched_product_name"] = existing_low.get(new_name.lower(), "")
            self.scanned_items[row_idx]["is_matched"] = matched
            self.scanned_items[row_idx]["qty"] = sp_qty.value()
            self.scanned_items[row_idx]["unit_price"] = sp_bp.value()
            self.scanned_items[row_idx]["total"] = sp_tot.value()
            self.populate_table()

    def remove_row(self, row_idx: int):
        if 0 <= row_idx < len(self.scanned_items):
            self.scanned_items.pop(row_idx)
            self.populate_table()
            self.btn_save.setEnabled(len(self.scanned_items) > 0)

    def on_table_item_changed(self, item: QTableWidgetItem):
        r = item.row()
        col = item.column()
        if not (0 <= r < len(self.scanned_items)):
            return
        self.table.blockSignals(True)
        try:
            if col == 0:
                val = item.text().strip()
                existing_low = {n.lower(): n for n in self._product_names}
                matched = val.lower() in existing_low
                self.scanned_items[r]["extracted_name"] = val
                self.scanned_items[r]["matched_product_name"] = existing_low.get(val.lower(), "")
                self.scanned_items[r]["is_matched"] = matched
                b_item = self.table.item(r, 1)
                if b_item:
                    b_item.setText("✓ Matched" if matched else "⚠ New")
                    b_item.setForeground(QColor("#059669" if matched else "#d97706"))
            elif col in (2, 3):
                q = float(self.table.item(r, 2).text() or 0)
                bp = float(self.table.item(r, 3).text() or 0)
                tot = round(q * bp, 2)
                self.scanned_items[r]["qty"] = q
                self.scanned_items[r]["unit_price"] = bp
                self.scanned_items[r]["total"] = tot
                self.table.item(r, 4).setText(f"{tot:.2f}")
            elif col == 4:
                tot = float(item.text() or 0)
                self.scanned_items[r]["total"] = tot
        except ValueError:
            pass
        finally:
            self.table.blockSignals(False)
            self.update_totals()

    def update_totals(self):
        calc = round(sum(float(i.get("total") or 0) for i in self.scanned_items), 2)
        self.lbl_calc_total.setText(f"Calculated Total: {money(calc)}")
        if self.detected_total > 0 and abs(calc - self.detected_total) > 1.0:
            diff = calc - self.detected_total
            self.lbl_discrepancy.setText(f"⚠️ Discrepancy: {money(diff)}")
        else:
            self.lbl_discrepancy.setText("")

    def save_purchases(self):
        if not self.scanned_items:
            QMessageBox.warning(self, "No Items", "No receipt items to save.")
            return

        p_date = self.date_edit.date().toString("yyyy-MM-dd")
        supplier = self.supplier_edit.text().strip()
        paid_from_cash = 1 if self.chk_paid_cash.isChecked() else 0

        receipt_dest = ""
        if self.chk_attach_photo.isChecked() and self.selected_file and Path(self.selected_file).exists():
            src_path = Path(self.selected_file)
            dest_filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S_')}{src_path.name}"
            dest_path = RECEIPTS_DIR / dest_filename
            try:
                shutil.copy2(self.selected_file, dest_path)
                receipt_dest = str(dest_path)
            except Exception:
                receipt_dest = ""

        c = conn()
        saved = 0
        try:
            if receipt_dest:
                c.execute("""
                    INSERT INTO receipt_photos (receipt_date, file_path, filename, title, created_at)
                    VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (p_date, receipt_dest, Path(receipt_dest).name, f"AI Receipt - {supplier}" if supplier else "AI Scanned Receipt"))

            for row_idx in range(self.table.rowCount()):
                name = (self.table.item(row_idx, 0).text() or "").strip()
                if not name:
                    continue
                try:
                    qty = float(self.table.item(row_idx, 2).text() or 0)
                    bp = float(self.table.item(row_idx, 3).text() or 0)
                    tot = float(self.table.item(row_idx, 4).text() or 0)
                except ValueError:
                    continue
                if qty <= 0:
                    continue
                if tot <= 0 and bp > 0:
                    tot = round(qty * bp, 2)
                if bp <= 0 and tot > 0:
                    bp = round(tot / qty, 2)

                prod = c.execute("SELECT id FROM products WHERE LOWER(name) = LOWER(?)", (name,)).fetchone()
                if prod:
                    pid = prod["id"]
                    c.execute("UPDATE products SET bp = ? WHERE id = ?", (bp, pid))
                else:
                    cur = c.execute("""
                        INSERT INTO products(name, category, bp, sp, stock, pack_size, reorder_level)
                        VALUES(?, 'General', ?, 0, ?, 1, 5)
                    """, (name, bp, qty))
                    pid = cur.lastrowid

                c.execute("""
                    INSERT INTO purchases(purchase_date, product_id, supplier, qty, bp, total, receipt, notes, paid_from_cash)
                    VALUES(?, ?, ?, ?, ?, ?, ?, 'Scanned Receipt', ?)
                """, (p_date, pid, supplier, qty, bp, tot, receipt_dest, paid_from_cash))
                saved += 1

            sync_daily_sales_stock_spent(c, p_date)
            c.commit()
        except Exception as e:
            c.rollback()
            c.close()
            QMessageBox.critical(self, "Save Error", f"Could not save receipt purchases:\n{e}")
            return
        c.close()

        QMessageBox.information(self, "Saved", f"Successfully saved {saved} purchase item(s) from the receipt!")
        self.accept()


class AddReceiptPhotoDialog(QDialog):
    def __init__(self, parent=None, default_date=None):
        super().__init__(parent)
        self.setWindowTitle("Attach Receipt Photo")
        screen = self.screen() if hasattr(self, "screen") and self.screen() else QApplication.primaryScreen()
        avail_h = screen.availableGeometry().height() if screen else 720
        dialog_max_h = max(380, min(560, int(avail_h * 0.88)))
        self.setFixedWidth(540)
        self.setMaximumHeight(dialog_max_h)
        self.resize(540, dialog_max_h)
        self.default_date = default_date
        self.selected_file = None
        self.setup_ui()

    def setup_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(22, 16, 22, 16)
        root_layout.setSpacing(10)

        hdr = QHBoxLayout()
        icon = QLabel("🧾")
        icon.setStyleSheet("font-size: 24px;")
        t_box = QVBoxLayout()
        t1 = QLabel("Attach Receipt Photo")
        t1.setStyleSheet("font-size: 16px; font-weight: 800; color: #0f172a;")
        t2 = QLabel("Select receipt date and attach the photo of the receipt.")
        t2.setStyleSheet("font-size: 12px; color: #64748b;")
        t_box.addWidget(t1)
        t_box.addWidget(t2)
        hdr.addWidget(icon)
        hdr.addLayout(t_box, 1)
        root_layout.addLayout(hdr)

        sep_top = QFrame()
        sep_top.setFrameShape(QFrame.HLine)
        sep_top.setFrameShadow(QFrame.Sunken)
        sep_top.setStyleSheet("color: #e2e8f0; margin-bottom: 2px;")
        root_layout.addWidget(sep_top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
            QScrollArea > QWidget > QWidget {
                background: transparent;
            }
        """)

        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(2, 2, 8, 2)
        scroll_layout.setSpacing(10)

        form = QFormLayout()
        form.setSpacing(10)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("dd/MM/yyyy")
        if self.default_date:
            try:
                d_obj = datetime.strptime(self.default_date, "%Y-%m-%d").date()
                self.date_edit.setDate(QDate(d_obj.year, d_obj.month, d_obj.day))
            except Exception:
                self.date_edit.setDate(QDate.currentDate())
        else:
            self.date_edit.setDate(QDate.currentDate())
        form.addRow("Receipt Date *:", self.date_edit)

        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("Optional note / title (e.g. Bread invoice, Flour invoice)")
        form.addRow("Title / Note:", self.title_input)
        scroll_layout.addLayout(form)

        # File picker box
        pick_box = QFrame()
        pick_box.setStyleSheet("background: #f8fafc; border: 1.5px dashed #cbd5e1; border-radius: 10px; padding: 14px;")
        pb_layout = QVBoxLayout(pick_box)
        pb_layout.setAlignment(Qt.AlignCenter)
        pb_layout.setSpacing(8)

        self.btn_browse = QPushButton("📷 Choose Receipt Photo...")
        self.btn_browse.setObjectName("primaryBtn")
        self.btn_browse.setCursor(Qt.PointingHandCursor)
        self.btn_browse.clicked.connect(self.browse_photo)
        pb_layout.addWidget(self.btn_browse, 0, Qt.AlignCenter)

        self.lbl_filename = QLabel("No photo selected yet")
        self.lbl_filename.setStyleSheet("color: #64748b; font-size: 12px;")
        self.lbl_filename.setAlignment(Qt.AlignCenter)
        pb_layout.addWidget(self.lbl_filename)

        self.preview_lbl = QLabel()
        self.preview_lbl.setAlignment(Qt.AlignCenter)
        self.preview_lbl.setMaximumHeight(160)
        self.preview_lbl.hide()
        pb_layout.addWidget(self.preview_lbl)

        scroll_layout.addWidget(pick_box)
        scroll.setWidget(scroll_content)
        root_layout.addWidget(scroll, 1)

        sep_btm = QFrame()
        sep_btm.setFrameShape(QFrame.HLine)
        sep_btm.setFrameShadow(QFrame.Sunken)
        sep_btm.setStyleSheet("color: #e2e8f0; margin-top: 2px;")
        root_layout.addWidget(sep_btm)

        btn_box = QHBoxLayout()
        btn_box.addStretch()
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_box.addWidget(btn_cancel)

        self.btn_save = QPushButton("💾 Save Receipt Photo")
        self.btn_save.setObjectName("primaryBtn")
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.setDefault(True)
        self.btn_save.clicked.connect(self.save_receipt)
        btn_box.addWidget(self.btn_save)
        root_layout.addLayout(btn_box)

    def browse_photo(self):
        f, _ = QFileDialog.getOpenFileName(
            self, "Select Receipt Photo", "",
            "Images & Documents (*.png *.jpg *.jpeg *.webp *.pdf)"
        )
        if f:
            self.selected_file = f
            p = Path(f)
            self.lbl_filename.setText(f"✓ {p.name}")
            self.lbl_filename.setStyleSheet("color: #059669; font-weight: 700; font-size: 12px;")
            if p.suffix.lower() in [".png", ".jpg", ".jpeg", ".webp"]:
                pix = QPixmap(f)
                if not pix.isNull():
                    scaled = pix.scaledToHeight(170, Qt.SmoothTransformation)
                    self.preview_lbl.setPixmap(scaled)
                    self.preview_lbl.show()

    def save_receipt(self):
        if not self.selected_file:
            QMessageBox.warning(self, "No Photo Selected", "Please click 'Choose Receipt Photo' to attach an image.")
            return

        r_date = self.date_edit.date().toString("yyyy-MM-dd")
        title = self.title_input.text().strip()
        src_path = Path(self.selected_file)
        dest_filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S_')}{src_path.name}"
        dest_path = RECEIPTS_DIR / dest_filename

        try:
            shutil.copy2(self.selected_file, dest_path)
            c = conn()
            c.execute("""
                INSERT INTO receipt_photos (receipt_date, file_path, filename, title, created_at)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (r_date, str(dest_path), dest_filename, title if title else "Receipt Photo"))
            c.commit()
            c.close()
            QMessageBox.information(self, "Receipt Saved", f"Receipt photo attached for {r_date} successfully!")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Error Saving", f"Failed to save receipt photo:\n{e}")


class Receipts(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self._selected_date = None
        self._all_dates = []
        self.build()
        self.refresh()

    def build(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        # Header with Top Action Button
        header_row = QHBoxLayout()
        header_row.addWidget(PageHeader(
            "Receipts",
            "Select any date to view attached receipt photos, or press Add Receipt to attach a new photo."
        ), 1)

        self.btn_scan_receipt = QPushButton("🧾 AI Scan Receipt")
        self.btn_scan_receipt.setObjectName("secondaryBtn")
        self.btn_scan_receipt.setCursor(Qt.PointingHandCursor)
        self.btn_scan_receipt.setToolTip("Scan a receipt photo with AI to automatically extract and record purchases")
        self.btn_scan_receipt.clicked.connect(self.open_scan_receipt_dialog)
        header_row.addWidget(self.btn_scan_receipt, 0, Qt.AlignVCenter)

        self.btn_new_receipt = QPushButton("➕ Add Receipt")
        self.btn_new_receipt.setObjectName("primaryBtn")
        self.btn_new_receipt.setCursor(Qt.PointingHandCursor)
        self.btn_new_receipt.clicked.connect(lambda: self.open_add_receipt_dialog())
        header_row.addWidget(self.btn_new_receipt, 0, Qt.AlignVCenter)
        layout.addLayout(header_row)

        # Master-Detail Split Container
        split_layout = QHBoxLayout()
        split_layout.setSpacing(18)

        # LEFT COLUMN: List of Dates
        left_box = QFrame()
        left_box.setObjectName("filterCard")
        left_box.setMinimumWidth(240)
        left_box.setMaximumWidth(320)
        lb_layout = QVBoxLayout(left_box)
        lb_layout.setContentsMargins(14, 14, 14, 14)
        lb_layout.setSpacing(10)

        days_hdr = QHBoxLayout()
        days_title = QLabel("📅 <b>Receipt Dates</b>")
        days_title.setStyleSheet("font-size: 14px; color: #1e293b;")
        days_hdr.addWidget(days_title)
        days_hdr.addStretch()
        self.lbl_dates_count = QLabel("0 Dates")
        self.lbl_dates_count.setStyleSheet("background: #e2e8f0; color: #334155; font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 4px;")
        days_hdr.addWidget(self.lbl_dates_count)
        lb_layout.addLayout(days_hdr)

        self.search_days = QLineEdit()
        self.search_days.setPlaceholderText("🔍 Filter dates (e.g. 2026-10)...")
        self.search_days.textChanged.connect(self.filter_dates)
        lb_layout.addWidget(self.search_days)

        self.dates_list = QListWidget()
        self.dates_list.setStyleSheet("""
            QListWidget {
                border: 1px solid #cbd5e1;
                border-radius: 8px;
                background: #ffffff;
                outline: none;
                font-size: 13px;
            }
            QListWidget::item {
                padding: 10px 12px;
                border-bottom: 1px solid #f1f5f9;
                border-radius: 6px;
                margin: 2px 4px;
            }
            QListWidget::item:hover {
                background: #f8fafc;
            }
            QListWidget::item:selected {
                background: #4f46e5;
                color: #ffffff;
                font-weight: 700;
            }
        """)
        self.dates_list.itemSelectionChanged.connect(self.on_date_selected)
        lb_layout.addWidget(self.dates_list, 1)

        split_layout.addWidget(left_box, 0)

        # RIGHT COLUMN: Photos for Selected Day
        right_box = QFrame()
        right_box.setObjectName("pageContent")
        rb_layout = QVBoxLayout(right_box)
        rb_layout.setContentsMargins(0, 0, 0, 0)
        rb_layout.setSpacing(14)

        # Day Header Banner
        self.day_header_card = QFrame()
        self.day_header_card.setStyleSheet("background: #ffffff; border: 1.5px solid #cbd5e1; border-radius: 10px; padding: 14px;")
        dh_layout = QHBoxLayout(self.day_header_card)
        dh_layout.setContentsMargins(14, 10, 14, 10)

        dh_left = QVBoxLayout()
        self.lbl_selected_day_title = QLabel("Select a date from the list to view receipts")
        self.lbl_selected_day_title.setStyleSheet("font-size: 16px; font-weight: 800; color: #0f172a;")
        self.lbl_selected_day_title.setWordWrap(True)
        self.lbl_selected_day_sub = QLabel("Photo receipts attached for the selected date")
        self.lbl_selected_day_sub.setStyleSheet("font-size: 12px; color: #64748b;")
        self.lbl_selected_day_sub.setWordWrap(True)
        dh_left.addWidget(self.lbl_selected_day_title)
        dh_left.addWidget(self.lbl_selected_day_sub)
        dh_layout.addLayout(dh_left, 1)

        self.btn_add_to_day = QPushButton("📷 Add Photo")
        self.btn_add_to_day.setObjectName("secondaryBtn")
        self.btn_add_to_day.setCursor(Qt.PointingHandCursor)
        self.btn_add_to_day.clicked.connect(lambda: self.open_add_receipt_dialog(self._selected_date))
        dh_layout.addWidget(self.btn_add_to_day, 0, Qt.AlignVCenter)
        rb_layout.addWidget(self.day_header_card)

        # Container for Photos (Scrollable)
        self.photos_scroll = QScrollArea()
        self.photos_scroll.setWidgetResizable(True)
        self.photos_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.photos_scroll.setFrameShape(QFrame.NoFrame)
        self.photos_scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        self.photos_container = QWidget()
        self.photos_layout = QVBoxLayout(self.photos_container)
        self.photos_layout.setContentsMargins(0, 0, 0, 0)
        self.photos_layout.setSpacing(18)
        self.photos_scroll.setWidget(self.photos_container)
        rb_layout.addWidget(self.photos_scroll, 1)

        split_layout.addWidget(right_box, 1)
        layout.addLayout(split_layout, 1)

        self.scroll.setWidget(self.content)
        outer_layout.addWidget(self.scroll)

    def refresh(self):
        c = conn()
        photo_dates = [r[0] for r in c.execute("SELECT DISTINCT receipt_date FROM receipt_photos ORDER BY receipt_date DESC").fetchall()]
        other_dates = [r[0] for r in c.execute("SELECT DISTINCT sales_date FROM daily_sales ORDER BY sales_date DESC LIMIT 30").fetchall()]
        c.close()

        all_dates_set = set(photo_dates)
        all_dates_set.add(date.today().isoformat())
        all_dates_set.update(other_dates)

        self._all_dates = sorted(list(all_dates_set), reverse=True)
        self.filter_dates()

    def filter_dates(self):
        q = self.search_days.text().strip().lower()
        filtered = [d for d in self._all_dates if q in d.lower()] if q else self._all_dates

        c = conn()
        counts_dict = dict(c.execute("SELECT receipt_date, COUNT(*) FROM receipt_photos GROUP BY receipt_date").fetchall())
        c.close()

        self.lbl_dates_count.setText(f"{len(filtered)} Dates")
        self.dates_list.blockSignals(True)
        self.dates_list.clear()

        selected_row = -1
        for idx, d in enumerate(filtered):
            cnt = counts_dict.get(d, 0)
            try:
                d_obj = datetime.strptime(d, "%Y-%m-%d")
                d_text = d_obj.strftime("%a, %d %b %Y")
            except Exception:
                d_text = d

            photo_badge = f"📸 {cnt} photo{'s' if cnt != 1 else ''}" if cnt > 0 else "No photo"
            item = QListWidgetItem(f"{d_text}  ({photo_badge})")
            item.setData(Qt.UserRole, d)
            self.dates_list.addItem(item)

            if self._selected_date and d == self._selected_date:
                selected_row = idx

        self.dates_list.blockSignals(False)

        if selected_row >= 0:
            self.dates_list.setCurrentRow(selected_row)
            self.show_photos_for_date(self._selected_date)
        elif len(filtered) > 0:
            self.dates_list.setCurrentRow(0)
            self.show_photos_for_date(filtered[0])
        else:
            self.show_photos_for_date(None)

    def on_date_selected(self):
        item = self.dates_list.currentItem()
        if item:
            d = item.data(Qt.UserRole)
            self.show_photos_for_date(d)

    def show_photos_for_date(self, p_date):
        self._selected_date = p_date
        while self.photos_layout.count():
            it = self.photos_layout.takeAt(0)
            w = it.widget()
            if w:
                w.deleteLater()

        if not p_date:
            empty = QLabel("No date selected.")
            empty.setStyleSheet("font-size: 14px; color: #64748b; padding: 40px; text-align: center;")
            empty.setAlignment(Qt.AlignCenter)
            self.photos_layout.addWidget(empty)
            return

        try:
            d_obj = datetime.strptime(p_date, "%Y-%m-%d")
            formatted_date_str = d_obj.strftime("%A, %d %B %Y")
        except Exception:
            formatted_date_str = p_date

        c = conn()
        photos = c.execute("SELECT id, receipt_date, file_path, filename, title, created_at FROM receipt_photos WHERE receipt_date = ? ORDER BY id DESC", (p_date,)).fetchall()
        c.close()

        self.lbl_selected_day_title.setText(f"📅 Receipt Photos: {formatted_date_str}")
        self.lbl_selected_day_sub.setText(f"{len(photos)} receipt photo(s) recorded for this date")

        if not photos:
            empty_card = QFrame()
            empty_card.setStyleSheet("background: #ffffff; border: 1.5px dashed #cbd5e1; border-radius: 12px; padding: 40px;")
            ec_layout = QVBoxLayout(empty_card)
            ec_layout.setAlignment(Qt.AlignCenter)
            ec_layout.setSpacing(12)

            ico = QLabel("📷")
            ico.setStyleSheet("font-size: 40px;")
            ico.setAlignment(Qt.AlignCenter)
            ec_layout.addWidget(ico)

            lbl = QLabel(f"No receipt photos attached for {formatted_date_str}")
            lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #475569;")
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setWordWrap(True)
            ec_layout.addWidget(lbl)

            btn_attach = QPushButton("➕ Attach Photo")
            btn_attach.setObjectName("primaryBtn")
            btn_attach.setCursor(Qt.PointingHandCursor)
            btn_attach.clicked.connect(lambda: self.open_add_receipt_dialog(p_date))
            ec_layout.addWidget(btn_attach, 0, Qt.AlignCenter)

            self.photos_layout.addWidget(empty_card)
            self.photos_layout.addStretch()
            return

        for ph in photos:
            card = QFrame()
            card.setStyleSheet("background: #ffffff; border: 1.5px solid #e2e8f0; border-radius: 12px; padding: 18px;")
            c_box = QVBoxLayout(card)
            c_box.setSpacing(12)

            hdr = QHBoxLayout()
            t_lbl = QLabel(f"<b>{ph['title'] or 'Receipt Photo'}</b>")
            t_lbl.setStyleSheet("font-size: 15px; color: #0f172a;")
            hdr.addWidget(t_lbl)
            hdr.addStretch()

            btn_open = QPushButton("🔍 Open Full Size")
            btn_open.setObjectName("secondaryBtn")
            btn_open.setCursor(Qt.PointingHandCursor)
            btn_open.clicked.connect(lambda _, fp=ph['file_path']: self.open_file(fp))
            hdr.addWidget(btn_open)

            btn_del = QPushButton("🗑️ Remove")
            btn_del.setCursor(Qt.PointingHandCursor)
            btn_del.setStyleSheet("color: #ef4444; border: 1px solid #fca5a5; background: #fef2f2; border-radius: 6px; padding: 4px 10px; font-size: 12px;")
            btn_del.clicked.connect(lambda _, pid=ph['id']: self.delete_photo(pid))
            hdr.addWidget(btn_del)
            c_box.addLayout(hdr)

            # Photo preview
            img_lbl = QLabel()
            img_lbl.setAlignment(Qt.AlignCenter)
            img_lbl.setStyleSheet("border: 1px solid #cbd5e1; border-radius: 8px; background: #f8fafc; padding: 8px;")
            fp = ph['file_path']
            if fp and Path(fp).exists():
                pix = QPixmap(fp)
                if not pix.isNull():
                    scaled = pix.scaledToWidth(680, Qt.SmoothTransformation)
                    img_lbl.setPixmap(scaled)
                else:
                    img_lbl.setText("📄 Document Attached (Click 'Open Full Size' to view)")
            else:
                img_lbl.setText("⚠️ File not found on disk")
            c_box.addWidget(img_lbl)

            self.photos_layout.addWidget(card)

        self.photos_layout.addStretch()

    def open_scan_receipt_dialog(self):
        dlg = ScanReceiptDialog(self.main, self)
        if dlg.exec():
            self.refresh()
            self.main.refresh_all()

    def open_add_receipt_dialog(self, preselected_date=None):
        dlg = AddReceiptPhotoDialog(self, default_date=preselected_date or self._selected_date)
        if dlg.exec():
            self.refresh()

    def delete_photo(self, photo_id):
        res = QMessageBox.question(self, "Confirm Delete", "Are you sure you want to remove this receipt photo?", QMessageBox.Yes | QMessageBox.No)
        if res == QMessageBox.Yes:
            c = conn()
            c.execute("DELETE FROM receipt_photos WHERE id = ?", (photo_id,))
            c.commit()
            c.close()
            self.refresh()

    def open_file(self, file_path):
        try:
            if sys.platform == "win32":
                os.startfile(file_path)
            else:
                subprocess.Popen(["xdg-open", file_path])
        except Exception as e:
            QMessageBox.warning(self, "Could not open file", f"Error opening receipt file:\n{e}")



class Expenses(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.build()
        self.refresh()

    def build(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")
        self.scroll.verticalScrollBar().setSingleStep(25)

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        layout.addWidget(PageHeader("Operating Expenses", "Track operational expenses like electricity, rent, transport, wages, and maintenance"))

        g = QGroupBox("Record New Expense")
        form_layout = QVBoxLayout(g)
        form_layout.setContentsMargins(20, 22, 20, 18)
        form_layout.setSpacing(14)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)

        self.d = QDateEdit(QDate.currentDate())
        self.d.setCalendarPopup(True)
        self.cat = QComboBox()
        self.cat.addItems(["Transport", "Electricity", "Rent", "Supplies", "Wages", "Repairs", "Other"])
        self.amount = QDoubleSpinBox()
        self.amount.setMaximum(999999999)
        self.amount.setDecimals(2)
        self.amount.setPrefix("KSh ")
        self.desc = QLineEdit()
        self.desc.setPlaceholderText("Notes or payee details (optional)")

        grid.addWidget(QLabel("Date:"), 0, 0)
        grid.addWidget(self.d, 0, 1)
        grid.addWidget(QLabel("Category:"), 1, 0)
        grid.addWidget(self.cat, 1, 1)
        grid.addWidget(QLabel("Amount:"), 2, 0)
        grid.addWidget(self.amount, 2, 1)
        grid.addWidget(QLabel("Description:"), 3, 0)
        grid.addWidget(self.desc, 3, 1)
        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)

        form_layout.addLayout(grid)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        save = QPushButton("💸 Save Expense")
        save.setObjectName("primaryBtn")
        save.clicked.connect(self.save)
        btn_row.addWidget(save)
        form_layout.addLayout(btn_row)

        layout.addWidget(g)

        history_header = QLabel("Expense History")
        history_header.setStyleSheet("font-size: 15px; font-weight: 700; color: #1e293b; margin-top: 6px;")
        history_header.setWordWrap(True)
        layout.addWidget(history_header)

        self.t = PageTable(0, 4)
        self.t.setHorizontalHeaderLabels(["Date", "Category", "Amount", "Description"])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.t.setAlternatingRowColors(True)
        self.t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.t)

        self.scroll.setWidget(self.content)
        outer_layout.addWidget(self.scroll)

    def save(self):
        if self.amount.value() <= 0:
            QMessageBox.warning(self, "Invalid Amount", "Please enter an expense amount greater than 0.")
            return
        c = conn()
        c.execute("INSERT INTO expenses(expense_date,category,amount,description) VALUES(?,?,?,?)",
                  (self.d.date().toString("yyyy-MM-dd"), self.cat.currentText(), self.amount.value(), self.desc.text()))
        c.commit()
        c.close()
        self.amount.setValue(0)
        self.desc.clear()
        self.refresh()
        self.main.refresh_all()
        QMessageBox.information(self, "Saved", "Expense logged successfully!")

    def refresh(self):
        c = conn()
        rows = c.execute("SELECT * FROM expenses ORDER BY expense_date DESC, id DESC").fetchall()
        c.close()
        self.t.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate([r["expense_date"], r["category"], money(r["amount"]), r["description"] or "-"]):
                item = QTableWidgetItem(str(v))
                if j == 2:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    item.setForeground(QColor("#e11d48"))
                elif j == 0:
                    item.setTextAlignment(Qt.AlignCenter)
                self.t.setItem(i, j, item)
        self.t.fit_to_content()
        self.content.adjustSize()


class Reports(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.build()
        self.refresh()

    def build(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")
        self.scroll.verticalScrollBar().setSingleStep(25)

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        layout.addWidget(PageHeader("Financial & Performance Reports", "Compare total aggregate sales, expenses, and daily stock purchases to determine net profit"))

        bar_card = QFrame()
        bar_card.setObjectName("filterCard")
        bar_layout = QVBoxLayout(bar_card)
        bar_layout.setContentsMargins(14, 10, 14, 10)
        bar_layout.setSpacing(8)

        self.preset = QComboBox()
        self.preset.addItems(["Last 7 Days", "This Month", "Day 1 to Today", "Specific Date", "Custom Range"])
        self.preset.currentIndexChanged.connect(self.on_preset_changed)

        self.btn_reports_single = QPushButton("📌 Specific Date")
        self.btn_reports_single.setCheckable(True)
        self.btn_reports_single.setCursor(Qt.PointingHandCursor)

        self.start = QDateEdit(QDate.currentDate().addDays(-6))
        self.end = QDateEdit(QDate.currentDate())
        self.reports_single = QDateEdit(QDate.currentDate())
        for de in (self.start, self.end, self.reports_single):
            de.setCalendarPopup(True)
            de.setDisplayFormat("dd/MM/yyyy")
            de.setFixedWidth(120)
        self.start.dateChanged.connect(self.on_custom_range_edited)
        self.end.dateChanged.connect(self.on_custom_range_edited)

        go = QPushButton("🔄 Refresh")
        go.setObjectName("secondaryBtn")
        go.clicked.connect(self.refresh)

        period_lbl = QLabel("Period Preset:")
        period_lbl.setStyleSheet("font-weight: 600; color: #475569;")
        from_lbl = QLabel("From:")
        from_lbl.setStyleSheet("font-weight: 600; color: #475569;")
        to_lbl = QLabel("To:")
        to_lbl.setStyleSheet("font-weight: 600; color: #475569;")
        single_lbl = QLabel("Specific Date:")
        single_lbl.setStyleSheet("font-weight: 600; color: #475569;")

        bar_row1 = QHBoxLayout()
        bar_row1.setSpacing(10)
        bar_row1.addWidget(period_lbl)
        bar_row1.addWidget(self.preset)
        bar_row1.addWidget(self.btn_reports_single)
        bar_row1.addStretch()
        bar_layout.addLayout(bar_row1)

        bar_row2 = QHBoxLayout()
        bar_row2.setSpacing(10)
        bar_row2.addWidget(from_lbl)
        bar_row2.addWidget(self.start)
        bar_row2.addWidget(to_lbl)
        bar_row2.addWidget(self.end)
        bar_row2.addWidget(single_lbl)
        bar_row2.addWidget(self.reports_single)
        bar_row2.addWidget(go)
        bar_row2.addStretch()
        bar_layout.addLayout(bar_row2)

        self.reports_date_ctrl = DatePeriodFilterController(
            self.start,
            self.end,
            self.reports_single,
            [from_lbl, self.start, to_lbl, self.end],
            [single_lbl, self.reports_single],
            self._on_date_ctrl_change,
            single_btn=self.btn_reports_single,
        )
        layout.addWidget(bar_card)

        self.cards = [
            Card("Total Sales", "KSh 0.00", accent="indigo", subtitle="Period Gross"),
            Card("Cash Portion", "KSh 0.00", accent="emerald", subtitle="Physical"),
            Card("M-Pesa Portion", "KSh 0.00", accent="mpesa", subtitle="Mobile"),
            Card("Total Expenses", "KSh 0.00", accent="rose", subtitle="Period Outflow"),
            Card("Net Margin", "KSh 0.00", accent="cyan", subtitle="After Expenses"),
            Card("Total Stock Bought", "KSh 0.00", accent="amber", subtitle="Period Stock"),
            Card("Avg Stock Bought / Day", "KSh 0.00", accent="purple", subtitle="Daily Average"),
        ]

        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(12)
        cards_grid.setVerticalSpacing(10)
        cards_grid.addWidget(self.cards[0], 0, 0)
        cards_grid.addWidget(self.cards[4], 0, 1)
        cards_grid.addWidget(self.cards[1], 1, 0)
        cards_grid.addWidget(self.cards[2], 1, 1)
        cards_grid.addWidget(self.cards[3], 2, 0)
        cards_grid.addWidget(self.cards[5], 2, 1)
        cards_grid.addWidget(self.cards[6], 3, 0, 1, 2)
        layout.addLayout(cards_grid)

        table_header = QLabel("Daily Performance Breakdown")
        table_header.setStyleSheet("font-size: 15px; font-weight: 700; color: #1e293b; margin-top: 6px;")
        table_header.setWordWrap(True)
        layout.addWidget(table_header)

        self.t = PageTable(0, 6)
        self.t.setHorizontalHeaderLabels(["Date", "Cash Sales", "M-Pesa Sales", "Total Sales", "Expenses", "Stock Bought"])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.t.setAlternatingRowColors(True)
        self.t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        layout.addWidget(self.t)

        self.scroll.setWidget(self.content)
        outer_layout.addWidget(self.scroll)

    def on_preset_changed(self, idx):
        if hasattr(self, "reports_date_ctrl"):
            if idx == 3:
                self.reports_date_ctrl.set_single_mode(True, trigger_change=False)
            else:
                self.reports_date_ctrl.set_single_mode(False, trigger_change=False, restore_range=(idx == 4))
        self.refresh()

    def _on_date_ctrl_change(self):
        self.preset.blockSignals(True)
        if self.reports_date_ctrl.single_mode:
            self.preset.setCurrentIndex(3)
        elif self.preset.currentIndex() == 3:
            self.preset.setCurrentIndex(4)
        self.preset.blockSignals(False)
        self.refresh()

    def on_custom_range_edited(self):
        if hasattr(self, "reports_date_ctrl") and self.reports_date_ctrl.single_mode:
            return
        if self.preset.currentIndex() != 4:
            self.preset.blockSignals(True)
            self.preset.setCurrentIndex(4)
            self.preset.blockSignals(False)
        self.refresh()

    def refresh(self):
        today = date.today()
        idx = self.preset.currentIndex()
        c = conn()
        if idx == 0:
            s = today - timedelta(days=6)
            e = today
        elif idx == 1:
            s = today.replace(day=1)
            e = today
        elif idx == 2:
            first_row = c.execute("SELECT MIN(sales_date) as first_d FROM daily_sales").fetchone()
            if first_row and first_row["first_d"]:
                s = datetime.strptime(first_row["first_d"], "%Y-%m-%d").date()
            else:
                s = today.replace(day=1)
            e = today
        elif idx == 3:
            s = self.reports_single.date().toPython()
            e = s
        else:
            s = self.start.date().toPython()
            e = self.end.date().toPython()
            if s > e:
                s, e = e, s

        self.start.blockSignals(True)
        self.end.blockSignals(True)
        self.start.setDate(QDate(s.year, s.month, s.day))
        self.end.setDate(QDate(e.year, e.month, e.day))
        self.start.blockSignals(False)
        self.end.blockSignals(False)

        sales = c.execute("""
            SELECT 
                COALESCE(SUM(cash + COALESCE(stock_spent, 0)), 0) cash,
                COALESCE(SUM(mpesa), 0) mp,
                COALESCE(SUM(total), 0) total
            FROM daily_sales
            WHERE sales_date BETWEEN ? AND ?
        """, (s.isoformat(), e.isoformat())).fetchone()
        exp = c.execute("SELECT COALESCE(SUM(amount),0) x FROM expenses WHERE expense_date BETWEEN ? AND ?", (s.isoformat(), e.isoformat())).fetchone()["x"]
        stock_agg = c.execute("""
            SELECT COALESCE(SUM(total), 0) AS total_stock,
                   COUNT(DISTINCT purchase_date) AS active_days
            FROM purchases
            WHERE purchase_date BETWEEN ? AND ?
        """, (s.isoformat(), e.isoformat())).fetchone()
        total_stock = float(stock_agg["total_stock"] or 0.0)
        active_stock_days = int(stock_agg["active_days"] or 0)
        num_days = max(1, (e - s).days + 1)
        avg_stock_per_day = total_stock / num_days

        rows = c.execute("""
            SELECT
                dt AS sales_date,
                COALESCE((SELECT SUM(d.cash + COALESCE(d.stock_spent, 0)) FROM daily_sales d WHERE d.sales_date = dt), 0) AS cash,
                COALESCE((SELECT SUM(d.mpesa) FROM daily_sales d WHERE d.sales_date = dt), 0) AS mpesa,
                COALESCE((SELECT SUM(d.total) FROM daily_sales d WHERE d.sales_date = dt), 0) AS total,
                COALESCE((SELECT SUM(x.amount) FROM expenses x WHERE x.expense_date = dt), 0) AS ex,
                COALESCE((SELECT SUM(p.total) FROM purchases p WHERE p.purchase_date = dt), 0) AS stock_bought
            FROM (
                SELECT sales_date AS dt FROM daily_sales WHERE sales_date BETWEEN ? AND ?
                UNION
                SELECT expense_date AS dt FROM expenses WHERE expense_date BETWEEN ? AND ?
                UNION
                SELECT purchase_date AS dt FROM purchases WHERE purchase_date BETWEEN ? AND ?
            )
            ORDER BY dt DESC
        """, (s.isoformat(), e.isoformat(), s.isoformat(), e.isoformat(), s.isoformat(), e.isoformat())).fetchall()
        c.close()

        vals = [sales["total"], sales["cash"], sales["mp"], exp, sales["total"] - exp, total_stock, avg_stock_per_day]
        for card, v in zip(self.cards, vals):
            card.value.setText(money(v))
        self.cards[6].set_subtitle(f"{num_days}d ({active_stock_days} active)" if num_days > 1 else "Selected Day")

        self.t.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [r["sales_date"], money(r["cash"]), money(r["mpesa"]), money(r["total"]), money(r["ex"]), money(r["stock_bought"])]
            for j, v in enumerate(vals):
                item = QTableWidgetItem(str(v))
                if j > 0:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                else:
                    item.setTextAlignment(Qt.AlignCenter)
                self.t.setItem(i, j, item)
        self.t.fit_to_content()
        self.content.adjustSize()


# ==================== LOANS & CAPITAL ====================

class Loans(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.editing_id = None
        self.build()
        self.refresh()

    def build(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")
        self.scroll.verticalScrollBar().setSingleStep(25)

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        layout.addWidget(PageHeader("Loan & Capital Management", "Track borrowed capital for stock, loan recovery repayments, and shop sales reinvested into inventory"))

        # Top 3 KPI Summary Cards (Responsive 2-column Grid)
        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(12)
        cards_grid.setVerticalSpacing(10)
        self.card_owed = Card("Outstanding Loan Owed", "KSh 0.00", accent="rose", subtitle="Debt")
        self.card_repaid = Card("Total Loan Repaid", "KSh 0.00", accent="emerald", subtitle="Repaid")
        self.card_reinvested = Card("Sales Reinvested in Stock", "KSh 0.00", accent="indigo", subtitle="Reinvested")
        self.cards = [self.card_owed, self.card_repaid, self.card_reinvested]

        cards_grid.addWidget(self.card_owed, 0, 0)
        cards_grid.addWidget(self.card_repaid, 0, 1)
        cards_grid.addWidget(self.card_reinvested, 1, 0, 1, 2)
        layout.addLayout(cards_grid)

        # Form Box
        form_box = QGroupBox("Record Loan & Capital Movement")
        form_box_layout = QVBoxLayout(form_box)
        form_box_layout.setContentsMargins(20, 22, 20, 18)
        form_box_layout.setSpacing(14)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)

        # Movement type selector
        self.tx_type = QComboBox()
        self.tx_type.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.tx_type.setMinimumContentsLength(20)
        self.tx_type.addItems([
            "📥  Debit — Loan Received (Capital In to Buy Stock)",
            "📤  Credit — Loan Repayment (Money Paid Out to Recover Loan)",
            "🔄  Sales Reinvestment — Sales to Stock (Shop Revenue Used to Buy Stock)"
        ])
        self.tx_type.currentIndexChanged.connect(self.on_type_change)

        self.d = QDateEdit(QDate.currentDate())
        self.d.setCalendarPopup(True)

        self.amount = QDoubleSpinBox()
        self.amount.setMaximum(999999999)
        self.amount.setDecimals(2)
        self.amount.setPrefix("KSh ")

        self.lender_label = QLabel("Lender / Loan Source:")
        self.lender = QLineEdit()
        self.lender.setPlaceholderText("e.g. Bank, SACCO, Personal Lender")

        self.method_label = QLabel("Payment Channel:")
        self.method = QComboBox()
        self.method.addItems(["Cash", "M-Pesa", "Bank Transfer", "Cheque", "Other"])

        self.notes_label = QLabel("Purpose / Notes:")
        self.notes = QLineEdit()
        self.notes.setPlaceholderText("e.g. Bulk flour/sugar stock purchase")

        grid.addWidget(QLabel("Movement Type:"), 0, 0)
        grid.addWidget(self.tx_type, 0, 1)

        grid.addWidget(QLabel("Date:"), 1, 0)
        grid.addWidget(self.d, 1, 1)

        grid.addWidget(QLabel("Amount:"), 2, 0)
        grid.addWidget(self.amount, 2, 1)

        grid.addWidget(self.lender_label, 3, 0)
        grid.addWidget(self.lender, 3, 1)

        grid.addWidget(self.method_label, 4, 0)
        grid.addWidget(self.method, 4, 1)

        grid.addWidget(self.notes_label, 5, 0)
        grid.addWidget(self.notes, 5, 1)

        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)

        form_box_layout.addLayout(grid)

        # Action buttons
        btn_row = QHBoxLayout()
        self.del_btn = QPushButton("🗑️  Delete")
        self.del_btn.setObjectName("secondaryBtn")
        self.del_btn.clicked.connect(self.delete_entry)
        btn_row.addWidget(self.del_btn)

        self.clear_btn = QPushButton("↺  Clear")
        self.clear_btn.setObjectName("secondaryBtn")
        self.clear_btn.clicked.connect(self.reset_form)
        btn_row.addWidget(self.clear_btn)

        btn_row.addStretch()

        self.save_btn = QPushButton("💾  Record Entry")
        self.save_btn.setObjectName("primaryBtn")
        self.save_btn.clicked.connect(self.save)
        btn_row.addWidget(self.save_btn)

        form_box_layout.addLayout(btn_row)
        layout.addWidget(form_box)

        # Ledger Section
        ledger_header_row = QHBoxLayout()
        ledger_header = QLabel("Loan & Capital Ledger (Click a row to edit or delete)")
        ledger_header.setStyleSheet("font-size: 15px; font-weight: 700; color: #1e293b;")
        ledger_header.setWordWrap(True)
        ledger_header_row.addWidget(ledger_header)
        ledger_header_row.addStretch()

        filter_lbl = QLabel("Filter:")
        filter_lbl.setStyleSheet("font-weight: 600; color: #475569;")
        ledger_header_row.addWidget(filter_lbl)

        self.table_filter = QComboBox()
        self.table_filter.addItems([
            "All Transactions",
            "📥 Debit (Loans Received)",
            "📤 Credit (Repayments)",
            "🔄 Sales Reinvested in Stock"
        ])
        self.table_filter.currentIndexChanged.connect(self.refresh_table)
        ledger_header_row.addWidget(self.table_filter)

        layout.addLayout(ledger_header_row)

        self.t = PageTable(0, 6)
        self.t.setHorizontalHeaderLabels(["Date", "Type", "Lender / Source", "Payment Channel", "Amount", "Purpose / Notes"])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.t.setAlternatingRowColors(True)
        self.t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.itemClicked.connect(self.on_table_click)
        layout.addWidget(self.t)

        self.scroll.setWidget(self.content)
        outer_layout.addWidget(self.scroll)

    def on_type_change(self):
        idx = self.tx_type.currentIndex()
        if idx == 0:  # Debit
            self.lender_label.setText("Lender / Loan Source:")
            self.lender.setPlaceholderText("e.g. Bank, SACCO, Personal Lender")
            self.notes_label.setText("Purpose / Restocking Details:")
            self.notes.setPlaceholderText("e.g. Bulk flour/sugar stock purchase")
            self.save_btn.setText("💾  Record Loan In")
        elif idx == 1:  # Credit
            self.lender_label.setText("Lender Being Repaid:")
            self.lender.setPlaceholderText("e.g. Equity Bank, SACCO loan #2")
            self.notes_label.setText("Repayment Notes / Ref:")
            self.notes.setPlaceholderText("e.g. Monthly installment, partial recovery")
            self.save_btn.setText("💾  Record Repayment")
        else:  # Sales Reinvestment
            self.lender_label.setText("Source / Channel:")
            self.lender.setPlaceholderText("e.g. Weekend Cash Sales, M-Pesa Revenue")
            self.notes_label.setText("Stock Restocked / Details:")
            self.notes.setPlaceholderText("e.g. Purchased 10 bags sugar from shop sales")
            self.save_btn.setText("💾  Record Reinvestment")

    def reset_form(self):
        self.editing_id = None
        self.d.setDate(QDate.currentDate())
        self.amount.setValue(0)
        self.lender.clear()
        self.notes.clear()
        self.method.setCurrentIndex(0)
        self.tx_type.setCurrentIndex(0)
        self.on_type_change()

    def on_table_click(self, item):
        row = item.row()
        item0 = self.t.item(row, 0)
        if not item0:
            return
        tx_id = item0.data(Qt.UserRole)
        if not tx_id:
            return
        c = conn()
        r = c.execute("SELECT * FROM loan_transactions WHERE id=?", (tx_id,)).fetchone()
        c.close()
        if r:
            self.editing_id = r["id"]
            dt = datetime.strptime(r["tx_date"], "%Y-%m-%d").date()
            self.d.setDate(QDate(dt.year, dt.month, dt.day))
            if r["tx_type"] == "DEBIT":
                self.tx_type.setCurrentIndex(0)
            elif r["tx_type"] == "CREDIT":
                self.tx_type.setCurrentIndex(1)
            else:
                self.tx_type.setCurrentIndex(2)
            self.on_type_change()
            self.amount.setValue(r["amount"])
            self.lender.setText(r["lender"])
            self.notes.setText(r["notes"])
            idx = self.method.findText(r["payment_method"])
            if idx >= 0:
                self.method.setCurrentIndex(idx)
            self.save_btn.setText("💾  Update Record")

    def save(self):
        amt = self.amount.value()
        if amt <= 0:
            QMessageBox.warning(self, "Invalid Amount", "Please enter an amount greater than 0.")
            return

        idx = self.tx_type.currentIndex()
        if idx == 0:
            tx_type = "DEBIT"
        elif idx == 1:
            tx_type = "CREDIT"
        else:
            tx_type = "REINVESTMENT"

        d = self.d.date().toString("yyyy-MM-dd")
        lender = self.lender.text().strip()
        method = self.method.currentText()
        notes = self.notes.text().strip()

        c = conn()
        if self.editing_id:
            c.execute("""UPDATE loan_transactions SET tx_date=?, tx_type=?, lender=?, amount=?, payment_method=?, notes=?
            WHERE id=?""", (d, tx_type, lender, amt, method, notes, self.editing_id))
            action_text = "updated"
        else:
            c.execute("""INSERT INTO loan_transactions(tx_date, tx_type, lender, amount, payment_method, notes)
            VALUES(?,?,?,?,?,?)""", (d, tx_type, lender, amt, method, notes))
            action_text = "recorded"
        c.commit()
        c.close()

        self.reset_form()
        self.refresh()
        QMessageBox.information(self, "Success", f"Transaction successfully {action_text}!")

    def delete_entry(self):
        if not self.editing_id:
            QMessageBox.information(self, "Select Record", "Please click on a record in the ledger table first to select it for deletion.")
            return
        c = conn()
        r = c.execute("SELECT * FROM loan_transactions WHERE id=?", (self.editing_id,)).fetchone()
        c.close()
        if not r:
            return
        confirm = QMessageBox.question(
            self, "Confirm Delete",
            f"Are you sure you want to delete this {r['tx_type']} transaction of {money(r['amount'])}?\n\nThis cannot be undone.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            c = conn()
            c.execute("DELETE FROM loan_transactions WHERE id=?", (self.editing_id,))
            c.commit()
            c.close()
            self.reset_form()
            self.refresh()
            QMessageBox.information(self, "Deleted", "Transaction successfully deleted.")

    def refresh(self):
        # 1. Update Top 3 Cards
        c = conn()
        debit = c.execute("SELECT COALESCE(SUM(amount), 0) val FROM loan_transactions WHERE tx_type='DEBIT'").fetchone()["val"]
        credit = c.execute("SELECT COALESCE(SUM(amount), 0) val FROM loan_transactions WHERE tx_type='CREDIT'").fetchone()["val"]
        reinvest = c.execute("SELECT COALESCE(SUM(amount), 0) val FROM loan_transactions WHERE tx_type='REINVESTMENT'").fetchone()["val"]
        c.close()

        owed = debit - credit
        self.card_owed.value.setText(money(max(0, owed)))
        self.card_repaid.value.setText(money(credit))
        self.card_reinvested.value.setText(money(reinvest))

        # 2. Refresh Table
        self.refresh_table()

    def refresh_table(self):
        idx = self.table_filter.currentIndex()
        c = conn()
        if idx == 1:
            rows = c.execute("SELECT * FROM loan_transactions WHERE tx_type='DEBIT' ORDER BY tx_date DESC, id DESC").fetchall()
        elif idx == 2:
            rows = c.execute("SELECT * FROM loan_transactions WHERE tx_type='CREDIT' ORDER BY tx_date DESC, id DESC").fetchall()
        elif idx == 3:
            rows = c.execute("SELECT * FROM loan_transactions WHERE tx_type='REINVESTMENT' ORDER BY tx_date DESC, id DESC").fetchall()
        else:
            rows = c.execute("SELECT * FROM loan_transactions ORDER BY tx_date DESC, id DESC").fetchall()
        c.close()

        self.t.setRowCount(len(rows))
        for i, r in enumerate(rows):
            type_label = "📥 Loan In (Debit)" if r["tx_type"] == "DEBIT" else ("📤 Repayment (Credit)" if r["tx_type"] == "CREDIT" else "🔄 Sales to Stock")
            vals = [
                r["tx_date"],
                type_label,
                r["lender"] or "-",
                r["payment_method"] or "-",
                money(r["amount"]),
                r["notes"] or "-"
            ]
            for j, v in enumerate(vals):
                item = QTableWidgetItem(str(v))
                if j == 0:
                    item.setData(Qt.UserRole, r["id"])
                    item.setTextAlignment(Qt.AlignCenter)
                elif j == 1:
                    item.setTextAlignment(Qt.AlignCenter)
                    if r["tx_type"] == "DEBIT":
                        item.setForeground(QColor("#2563eb"))
                    elif r["tx_type"] == "CREDIT":
                        item.setForeground(QColor("#059669"))
                    else:
                        item.setForeground(QColor("#4f46e5"))
                elif j == 4:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    item.setFont(QFont("Segoe UI", 9, QFont.Bold))
                self.t.setItem(i, j, item)
        self.t.fit_to_content()
        self.content.adjustSize()


def setup_app_theme(app=None):
    """Enforces a clean, professional, high-contrast light theme immune to OS dark mode artifacts."""
    if app is None:
        app = QApplication.instance()
    if not app:
        return
    app.setStyle("Fusion")
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor("#f8fafc"))
    pal.setColor(QPalette.WindowText, QColor("#0f172a"))
    pal.setColor(QPalette.Base, QColor("#ffffff"))
    pal.setColor(QPalette.AlternateBase, QColor("#f1f5f9"))
    pal.setColor(QPalette.ToolTipBase, QColor("#0f172a"))
    pal.setColor(QPalette.ToolTipText, QColor("#ffffff"))
    pal.setColor(QPalette.Text, QColor("#0f172a"))
    pal.setColor(QPalette.Button, QColor("#ffffff"))
    pal.setColor(QPalette.ButtonText, QColor("#0f172a"))
    pal.setColor(QPalette.BrightText, QColor("#ffffff"))
    pal.setColor(QPalette.Link, QColor("#4f46e5"))
    pal.setColor(QPalette.Highlight, QColor("#4f46e5"))
    pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    app.setPalette(pal)



# ==================== CLOUD & PWA SYNC TAB ====================

class CloudSync(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.settings_file = DATA_DIR / "sync_settings.json"
        self.server_url = "http://localhost:5000"
        self.sync_token = "neema_secret_token_789"
        self.auto_sync = True
        self.last_sync_time = "Never"
        self._push_running = False
        self._push_queued = False
        self.load_settings()
        self.build()
        self.refresh()

    @staticmethod
    def _clean_http_url(url: str) -> str:
        raw = str(url or "").strip().rstrip("/")
        if raw.lower().startswith(("http://", "https://")):
            return raw
        return ""

    def load_settings(self):
        # 1. Always preserve data/sync_settings.json for PWA URL (never let config.json local update paths overwrite it)
        sync_url = ""
        if self.settings_file.exists():
            try:
                with open(self.settings_file, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    sync_url = self._clean_http_url(d.get("server_url", ""))
                    if d.get("sync_token"):
                        self.sync_token = str(d.get("sync_token")).strip()
                    if "auto_sync" in d:
                        self.auto_sync = bool(d.get("auto_sync"))
                    self.last_sync_time = d.get("last_sync_time", "Never")
            except Exception:
                pass

        # 2. Fall back to config.json only for PWA-specific keys or valid HTTP URLs (ignore local folder paths)
        cfg = app_config.load_config()
        cfg_pwa_url = self._clean_http_url(cfg.get("pwa_url") or cfg.get("server_url", ""))
        if sync_url:
            self.server_url = sync_url
        elif cfg_pwa_url:
            self.server_url = cfg_pwa_url

        if not self.sync_token and cfg.get("sync_token"):
            self.sync_token = str(cfg.get("sync_token")).strip()

    def save_settings(self):
        raw_url = self.url_input.text().strip().rstrip("/")
        if raw_url and not raw_url.lower().startswith(("http://", "https://")):
            # Do not accept local filesystem paths like C:\... as PWA URL
            if ":\\" in raw_url or ":/" in raw_url or raw_url.startswith(("/", "\\")):
                QMessageBox.warning(
                    self,
                    "Invalid Server URL",
                    "Please enter your live PWA web address (for example:\n"
                    "https://yourname.pythonanywhere.com\nor http://localhost:5000),\n"
                    "not a local folder path."
                )
                return
            scheme = "http://" if raw_url.lower().startswith(("localhost", "127.0.0.1")) else "https://"
            raw_url = scheme + raw_url
            self.url_input.setText(raw_url)

        self.server_url = raw_url or "http://localhost:5000"
        self.sync_token = self.token_input.text().strip() or "neema_secret_token_789"
        self.auto_sync = self.auto_sync_check.isChecked()
        try:
            # Keep config.json 'server_url' free for UpdateCenter; save PWA URL under 'pwa_url'
            app_config.save_config({
                "pwa_url": self.server_url,
                "sync_token": self.sync_token,
                "auto_sync": self.auto_sync
            })
            with open(self.settings_file, "w", encoding="utf-8") as f:
                json.dump({
                    "server_url": self.server_url,
                    "sync_token": self.sync_token,
                    "auto_sync": self.auto_sync,
                    "last_sync_time": self.last_sync_time
                }, f, indent=2)
            QMessageBox.information(self, "Settings Saved", "Cloud sync configuration saved successfully! Syncing now...")
            self.refresh()
            self.async_auto_push()
        except Exception as e:
            QMessageBox.warning(self, "Save Failed", f"Failed to save settings: {e}")

    def save_settings_silent(self):
        clean_url = self._clean_http_url(self.server_url)
        if not clean_url:
            return
        try:
            app_config.save_config({
                "pwa_url": clean_url,
                "sync_token": self.sync_token,
                "auto_sync": self.auto_sync
            })
            with open(self.settings_file, "w", encoding="utf-8") as f:
                json.dump({
                    "server_url": clean_url,
                    "sync_token": self.sync_token,
                    "auto_sync": self.auto_sync,
                    "last_sync_time": self.last_sync_time
                }, f, indent=2)
        except Exception:
            pass

    def build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        layout.addWidget(PageHeader(
            "Cloud, PWA & Excel Sync",
            "Two-way Excel workbook sync (Products, Purchases, Daily Sales, Collected Money) and PythonAnywhere PWA sync"
        ))

        # Excel Workbook Two-Way Sync Card
        excel_box = QGroupBox("📊 Excel Workbook Two-Way Sync (data/neema_shop.xlsx)")
        excel_layout = QVBoxLayout(excel_box)
        excel_layout.setContentsMargins(18, 16, 18, 16)
        excel_layout.setSpacing(10)

        excel_info = QLabel(
            f"<b>Workbook Path:</b> <code>{EXCEL_FILE}</code><br>"
            "Synced sheets: <b>Products</b>, <b>Purchases</b>, <b>Daily Sales</b>, <b>Collected Money</b>. "
            "Changes saved in this app automatically update the Excel file, and edits saved in Excel automatically sync back into the database."
        )
        excel_info.setStyleSheet("background: #eff6ff; border-left: 4px solid #2563eb; color: #1e3a8a; padding: 10px 14px; border-radius: 6px; font-size: 12px;")
        excel_info.setWordWrap(True)
        excel_layout.addWidget(excel_info)

        excel_btn_row = QHBoxLayout()
        excel_btn_row.setSpacing(10)

        self.btn_open_excel = QPushButton("📊 Open Excel Sheet")
        self.btn_open_excel.setObjectName("primaryBtn")
        self.btn_open_excel.setCursor(Qt.PointingHandCursor)
        self.btn_open_excel.clicked.connect(self.open_excel_file)

        self.btn_import_excel = QPushButton("📥 Import from Excel")
        self.btn_import_excel.setObjectName("secondaryBtn")
        self.btn_import_excel.setCursor(Qt.PointingHandCursor)
        self.btn_import_excel.setToolTip("Read edits or new rows from data/neema_shop.xlsx into the database")
        self.btn_import_excel.clicked.connect(self.import_from_excel_manual)

        self.btn_export_excel = QPushButton("📤 Export to Excel")
        self.btn_export_excel.setObjectName("secondaryBtn")
        self.btn_export_excel.setCursor(Qt.PointingHandCursor)
        self.btn_export_excel.setToolTip("Write latest database records to data/neema_shop.xlsx")
        self.btn_export_excel.clicked.connect(self.export_to_excel_manual)

        self.btn_open_data_dir = QPushButton("📂 Open Data Folder")
        self.btn_open_data_dir.setObjectName("secondaryBtn")
        self.btn_open_data_dir.setCursor(Qt.PointingHandCursor)
        self.btn_open_data_dir.clicked.connect(self.open_excel_folder)

        excel_btn_row.addWidget(self.btn_open_excel)
        excel_btn_row.addWidget(self.btn_import_excel)
        excel_btn_row.addWidget(self.btn_export_excel)
        excel_btn_row.addWidget(self.btn_open_data_dir)
        excel_btn_row.addStretch()
        excel_layout.addLayout(excel_btn_row)

        self.excel_status_lbl = QLabel("⚡ Two-way Excel sync active.")
        self.excel_status_lbl.setStyleSheet("color: #059669; font-size: 12px; font-weight: 600;")
        self.excel_status_lbl.setWordWrap(True)
        excel_layout.addWidget(self.excel_status_lbl)
        layout.addWidget(excel_box)

        # KPI Status Cards
        cards_row = QHBoxLayout()
        cards_row.setSpacing(14)
        self.card_status = Card("Cloud Connection", "Offline", accent="indigo", subtitle="Server PWA")
        self.card_pending = Card("Pending in Cloud Queue", "0 Updates", accent="amber", subtitle="Waiting to Merge")
        self.card_last_sync = Card("Last Synced", self.last_sync_time, accent="emerald", subtitle="Desktop & Cloud")
        cards_row.addWidget(self.card_status, 1)
        cards_row.addWidget(self.card_pending, 1)
        cards_row.addWidget(self.card_last_sync, 1)
        layout.addLayout(cards_row)

        # Quick Actions Card
        actions_box = QGroupBox("Synchronization Actions")
        actions_layout = QVBoxLayout(actions_box)
        actions_layout.setContentsMargins(18, 16, 18, 16)
        actions_layout.setSpacing(12)

        auto_notice = QLabel("⚡ <b>Automatic Background Sync:</b> All sales, purchases, and products updated in this desktop app are automatically synchronized to your PWA in the background. No manual push needed.")
        auto_notice.setStyleSheet("background: #ecfdf5; border-left: 4px solid #10b981; color: #047857; padding: 10px 14px; border-radius: 6px; font-size: 12px;")
        auto_notice.setWordWrap(True)
        actions_layout.addWidget(auto_notice)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(12)

        self.btn_pull = QPushButton("📥 Pull from PWA")
        self.btn_pull.setStyleSheet("""
            QPushButton {
                background-color: #059669;
                color: #ffffff;
                font-weight: 700;
                border: none;
                border-radius: 8px;
                padding: 10px 18px;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #047857; }
            QPushButton:pressed { background-color: #065f46; }
        """)
        self.btn_pull.setToolTip("Pulls sales & stock updates recorded on mobile PWA and merges into your local database")
        self.btn_pull.clicked.connect(self.pull_data)

        self.btn_push = QPushButton("🚀 Push Updates to PWA")
        self.btn_push.setObjectName("primaryBtn")
        self.btn_push.setCursor(Qt.PointingHandCursor)
        self.btn_push.setToolTip("Immediately pushes all Products, Sales, Purchases, and Collected Money to your PWA server")
        self.btn_push.clicked.connect(self.push_data)

        self.btn_test = QPushButton("🔄 Test Connection")
        self.btn_test.setObjectName("secondaryBtn")
        self.btn_test.clicked.connect(self.refresh)

        btn_row.addWidget(self.btn_push)
        btn_row.addWidget(self.btn_pull)
        btn_row.addWidget(self.btn_test)
        btn_row.addStretch()
        actions_layout.addLayout(btn_row)

        self.action_status_lbl = QLabel("⚡ Automatic sync active.")
        self.action_status_lbl.setStyleSheet("color: #10b981; font-size: 12px; font-weight: 500;")
        self.action_status_lbl.setWordWrap(True)
        actions_layout.addWidget(self.action_status_lbl)
        layout.addWidget(actions_box)

        # Pending Remote Queue Preview Table
        recent_sync_hdr = QLabel("Recent Cloud Sync Activity / Remote Queue")
        recent_sync_hdr.setStyleSheet("font-size: 14px; font-weight: 700; color: #1e293b; margin-top: 6px;")
        recent_sync_hdr.setWordWrap(True)
        layout.addWidget(recent_sync_hdr)
        self.table = PageTable(0, 5)
        self.table.setHorizontalHeaderLabels(["Type", "Date", "Item / Details", "Amount", "Status"])
        layout.addWidget(self.table)

        # Configuration Box
        config_box = QGroupBox("PythonAnywhere / Server Configuration")
        config_layout = QGridLayout(config_box)
        config_layout.setContentsMargins(18, 16, 18, 16)
        config_layout.setHorizontalSpacing(14)
        config_layout.setVerticalSpacing(10)

        config_layout.addWidget(QLabel("Server URL:"), 0, 0)
        self.url_input = QLineEdit(self.server_url)
        self.url_input.setPlaceholderText("https://yourname.pythonanywhere.com or http://localhost:5000")
        config_layout.addWidget(self.url_input, 0, 1)

        config_layout.addWidget(QLabel("Sync Token:"), 1, 0)
        self.token_input = QLineEdit(self.sync_token)
        self.token_input.setEchoMode(QLineEdit.PasswordEchoOnEdit)
        config_layout.addWidget(self.token_input, 1, 1)

        self.auto_sync_check = QCheckBox("Auto-sync on application launch")
        self.auto_sync_check.setChecked(self.auto_sync)
        config_layout.addWidget(self.auto_sync_check, 2, 1)

        self.btn_save_config = QPushButton("💾 Save Server Settings")
        self.btn_save_config.setObjectName("secondaryBtn")
        self.btn_save_config.clicked.connect(self.save_settings)
        config_layout.addWidget(self.btn_save_config, 3, 1, Qt.AlignLeft)

        layout.addWidget(config_box)

        self.scroll.setWidget(self.content)
        outer.addWidget(self.scroll)

    def set_excel_status(self, msg, color="#059669"):
        if hasattr(self, "excel_status_lbl"):
            self.excel_status_lbl.setText(msg)
            self.excel_status_lbl.setStyleSheet(f"color: {color}; font-size: 12px; font-weight: 600;")

    def open_excel_file(self):
        mw = self.window()
        if not EXCEL_FILE.exists() and hasattr(mw, "sync_excel_export"):
            mw.sync_excel_export(silent=False)
        if EXCEL_FILE.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(EXCEL_FILE)))
        else:
            QMessageBox.warning(self, "Excel File Unavailable", f"Could not find or create:\n{EXCEL_FILE}")

    def open_excel_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA_DIR)))

    def import_from_excel_manual(self):
        mw = self.window()
        if not hasattr(mw, "sync_excel_import"):
            return
        ok, stats = mw.sync_excel_import(interactive=True)
        if not ok:
            QMessageBox.warning(self, "Excel Import Failed", stats.get("error", "Could not import from Excel."))
            return
        total = stats.get("total_changes", 0)
        if total == 0:
            QMessageBox.information(self, "Excel Up to Date", "No new changes detected in data/neema_shop.xlsx.")
        else:
            msg = (
                f"Imported {total} change(s) from Excel:\n"
                f"• Products: +{stats['products_inserted']} new, {stats['products_updated']} updated\n"
                f"• Purchases: +{stats['purchases_inserted']} new, {stats['purchases_updated']} updated\n"
                f"• Daily Sales: +{stats['sales_inserted']} new, {stats['sales_updated']} updated\n"
                f"• Collected Money: +{stats['collected_inserted']} new, {stats['collected_updated']} updated"
            )
            if stats.get("warnings"):
                msg += "\n\nWarnings:\n" + "\n".join(stats["warnings"][:5])
            QMessageBox.information(self, "Excel Import Complete", msg)

    def export_to_excel_manual(self):
        mw = self.window()
        if not hasattr(mw, "sync_excel_export"):
            return
        ok, msg = mw.sync_excel_export(silent=False)
        if ok:
            QMessageBox.information(self, "Exported to Excel", f"Saved latest records to:\n{EXCEL_FILE}\n\n{msg}")
        else:
            QMessageBox.warning(self, "Export Pending", msg)

    def refresh(self):
        ok, res = cloud_sync.test_connection(self.server_url)
        if ok and isinstance(res, dict):
            self.card_status.set_value("Online")
            self.card_status.set_subtitle("Server alive")
            pending_cnt = res.get("pending_updates", 0)
            self.card_pending.set_value(f"{pending_cnt} Updates")
            self.card_pending.set_subtitle("Ready to merge" if pending_cnt > 0 else "All synced")
            self.action_status_lbl.setText(f"Connected to {self.server_url} (Pending remote updates: {pending_cnt}).")
            self.action_status_lbl.setStyleSheet("color: #10b981; font-weight: 600; font-size: 12px;")
        else:
            self.card_status.set_value("Offline")
            self.card_status.set_subtitle("Unreachable")
            self.action_status_lbl.setText(f"Could not reach server at {self.server_url}. Make sure server is running.")
            self.action_status_lbl.setStyleSheet("color: #ef4444; font-weight: 500; font-size: 12px;")

    def async_auto_push(self):
        """Silently and asynchronously pushes latest desktop data to PWA in the background."""
        target_url = self._clean_http_url(self.server_url)
        token = self.sync_token
        if not target_url:
            if hasattr(self, "action_status_lbl"):
                self.action_status_lbl.setText(
                    f"⚠️ PWA sync paused: configure an http(s) URL under Server Configuration (current value: {self.server_url})."
                )
                self.action_status_lbl.setStyleSheet("color: #d97706; font-weight: 600; font-size: 12px;")
            return

        if self._push_running:
            self._push_queued = True
            return

        self._push_running = True
        self._push_queued = False

        import threading
        def worker():
            ok, msg = False, "Unknown sync error"
            try:
                ok, msg = cloud_sync.push_desktop_to_pwa(DB, target_url, token)
            except Exception as ex:
                ok, msg = False, str(ex)

            def finish_on_ui():
                self._push_running = False
                if ok:
                    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                    self.last_sync_time = now_str
                    self.save_settings_silent()
                    if hasattr(self, "card_status"):
                        self.card_status.set_value("Online")
                        self.card_status.set_subtitle("Server alive")
                    if hasattr(self, "card_last_sync"):
                        self.card_last_sync.set_value(now_str)
                    if hasattr(self, "action_status_lbl"):
                        self.action_status_lbl.setText(f"⚡ PWA auto-synced at {now_str} ({msg})")
                        self.action_status_lbl.setStyleSheet("color: #10b981; font-weight: 600; font-size: 12px;")
                else:
                    if hasattr(self, "card_status"):
                        self.card_status.set_value("Offline")
                        self.card_status.set_subtitle("Sync unreachable")
                    if hasattr(self, "action_status_lbl"):
                        self.action_status_lbl.setText(f"⚠️ PWA Auto-Sync did not reach {target_url}: {msg}")
                        self.action_status_lbl.setStyleSheet("color: #d97706; font-weight: 600; font-size: 12px;")

                if self._push_queued:
                    self._push_queued = False
                    QTimer.singleShot(250, self.async_auto_push)

            QTimer.singleShot(0, finish_on_ui)

        threading.Thread(target=worker, daemon=True).start()

    def async_startup_sync(self):
        """On launch: pulls any pending mobile PWA updates first, then pushes desktop state to PWA."""
        if not self.auto_sync:
            return
        target_url = self._clean_http_url(self.server_url)
        token = self.sync_token
        if not target_url:
            self.async_auto_push()
            return

        import threading
        def worker():
            ok, items = False, []
            try:
                ok, items = cloud_sync.pull_pending_from_pwa(target_url, token)
            except Exception:
                ok, items = False, []

            def on_ui():
                if ok and isinstance(items, list) and len(items) > 0:
                    apply_ok, _cnt, _msg = cloud_sync.apply_pwa_updates_to_desktop(DB, items, target_url, token)
                    if apply_ok and _cnt > 0:
                        self.main.refresh_all()
                        return
                self.async_auto_push()

            QTimer.singleShot(0, on_ui)

        threading.Thread(target=worker, daemon=True).start()

    def push_data(self):
        """Triggers automatic background sync to PWA."""
        self.async_auto_push()

    def pull_data(self):
        self.action_status_lbl.setText("Checking for remote entries from mobile PWA...")
        self.action_status_lbl.setStyleSheet("color: #4f46e5; font-weight: 600; font-size: 12px;")
        QApplication.processEvents()

        ok, items = cloud_sync.pull_pending_from_pwa(self.server_url, self.sync_token)
        if not ok:
            self.action_status_lbl.setText(f"❌ Update Failed: {items}")
            self.action_status_lbl.setStyleSheet("color: #ef4444; font-weight: 600; font-size: 12px;")
            QMessageBox.warning(self, "Pull Failed", f"Could not connect to PWA:\n\n{items}")
            return

        if not items:
            self.action_status_lbl.setText("Cloud queue is clean. No pending updates from PWA.")
            self.action_status_lbl.setStyleSheet("color: #64748b; font-size: 12px;")
            QMessageBox.information(self, "All Up to Date", "No pending entries in the cloud queue waiting to be merged.")
            self.refresh()
            return

        # Apply updates to local DB
        apply_ok, count, apply_msg = cloud_sync.apply_pwa_updates_to_desktop(DB, items, self.server_url, self.sync_token)
        if apply_ok:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            self.last_sync_time = now_str
            self.card_last_sync.set_value(now_str)
            self.save_settings_silent()

            # Populate preview table
            self.table.setRowCount(len(items))
            for row_idx, it in enumerate(items):
                t = it.get("type", "").upper()
                d = it.get("data", {})
                dt = str(d.get("date") or (it.get("created_at") or "")[:10] or datetime.now().strftime("%Y-%m-%d"))

                if t == "SALES":
                    cash_val = float(d.get("cash", 0))
                    stock_val = float(d.get("stock_spent", 0))
                    mpesa_val = float(d.get("mpesa", 0))
                    amt = float(d.get("total", cash_val + stock_val + mpesa_val))
                    if stock_val > 0:
                        detail = f"Sales (Cash: {money(cash_val)} | Stock: {money(stock_val)} | MPesa: {money(mpesa_val)})"
                    else:
                        detail = f"Sales (Cash: {money(cash_val)} | MPesa: {money(mpesa_val)})"
                elif t in ("STOCK", "PRODUCT", "NEW_PRODUCT"):
                    item_name = d.get("name") or d.get("item") or "Product"
                    qty = float(d.get("qty", d.get("stock", 0)) or 0)
                    bp = float(d.get("bp", 0) or 0)
                    amt = float(d.get("total", d.get("cost_of_good", qty * bp)) or (qty * bp))
                    detail = f"{item_name} (Qty: {qty:g} @ {money(bp)})"
                elif t == "RECEIPT":
                    receipt_no = d.get("receipt", "")
                    supplier = d.get("supplier", "")
                    items_list = d.get("items", [])
                    amt = sum(float(x.get("total", 0)) for x in items_list)
                    detail = f"Receipt {receipt_no} from {supplier} ({len(items_list)} items)"
                elif t == "RECEIPT_PHOTO":
                    amt = 0.0
                    title = d.get("title") or d.get("filename") or "Receipt Photo"
                    detail = f"Photo: {title}"
                elif t in ("COLLECTED_MONEY", "COLLECTED MONEY"):
                    cash_coll = float(d.get("cash_collected", 0) or 0)
                    mpesa_s = float(d.get("mpesa_sales", 0) or 0)
                    amt = float(d.get("total_collected", cash_coll + mpesa_s) or 0)
                    detail = f"Collected Money (Cash: {money(cash_coll)} | MPesa: {money(mpesa_s)})"
                else:
                    amt = float(d.get("total", d.get("amount", 0)) or 0)
                    detail = str(d.get("item") or d.get("name") or d.get("title") or t)

                type_item = QTableWidgetItem(t)
                date_item = QTableWidgetItem(dt)
                detail_item = QTableWidgetItem(detail)
                amt_item = NumericTableWidgetItem(money(amt))
                amt_item.setData(Qt.UserRole, amt)
                amt_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                status_item = QTableWidgetItem("Merged & Saved ✅")
                status_item.setTextAlignment(Qt.AlignCenter)

                self.table.setItem(row_idx, 0, type_item)
                self.table.setItem(row_idx, 1, date_item)
                self.table.setItem(row_idx, 2, detail_item)
                self.table.setItem(row_idx, 3, amt_item)
                self.table.setItem(row_idx, 4, status_item)

            if hasattr(self.table, "fit_to_content"):
                self.table.fit_to_content()

            self.action_status_lbl.setText(f"✅ Success: {apply_msg}")
            self.action_status_lbl.setStyleSheet("color: #10b981; font-weight: 600; font-size: 12px;")

            # Refresh all tabs across Neema Shop desktop!
            self.main.refresh_all()

            QMessageBox.information(self, "Updates Applied", f"Successfully updated and saved into desktop database!\n\n{apply_msg}")
            self.refresh()
        else:
            self.action_status_lbl.setText(f"❌ Error applying updates: {apply_msg}")
            self.action_status_lbl.setStyleSheet("color: #ef4444; font-weight: 600; font-size: 12px;")
            QMessageBox.critical(self, "Apply Failed", f"Failed to merge updates into desktop database:\n\n{apply_msg}")


# ==================== COLLECTED MONEY & STOCK FUNDING ====================

class CollectedMoney(QWidget):
    def __init__(self, main):
        super().__init__()
        self.main = main
        self.selected_id = None
        self.build()
        self.refresh()

    def build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        layout.addWidget(PageHeader(
            "Collected Money & Stock Funding",
            "Track daily cash taken from sales drawer combined with M-Pesa revenue, and monitor funds available for stock purchases"
        ))

        # Summary Period Filter Bar
        filter_box = QFrame()
        filter_box.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1.5px solid #cbd5e1;
                border-radius: 10px;
                padding: 4px 12px;
            }
        """)
        filter_layout = QVBoxLayout(filter_box)
        filter_layout.setContentsMargins(12, 10, 12, 10)
        filter_layout.setSpacing(8)

        filter_row1 = QHBoxLayout()
        filter_row1.setSpacing(10)

        lbl_filter_title = QLabel("📅 <b>Figures Period:</b>")
        lbl_filter_title.setStyleSheet("font-size: 13px; color: #1e293b;")
        filter_row1.addWidget(lbl_filter_title)

        btn_reset_dates = QPushButton("↺ Reset to 26/10/2026")
        btn_reset_dates.setObjectName("secondaryBtn")
        btn_reset_dates.setStyleSheet("padding: 4px 10px; font-size: 11px; font-weight: 600;")
        btn_reset_dates.clicked.connect(self.reset_filter_dates)
        filter_row1.addWidget(btn_reset_dates)

        self.btn_cm_single = QPushButton("📌 Specific Date")
        self.btn_cm_single.setCheckable(True)
        self.btn_cm_single.setCursor(Qt.PointingHandCursor)
        filter_row1.addWidget(self.btn_cm_single)
        filter_row1.addStretch()
        filter_layout.addLayout(filter_row1)

        filter_row2 = QHBoxLayout()
        filter_row2.setSpacing(8)

        lbl_from = QLabel("From:")
        lbl_from.setStyleSheet("font-size: 12px; color: #475569; font-weight: 600;")
        filter_row2.addWidget(lbl_from)

        self.filter_from = QDateEdit(QDate(2026, 10, 26))
        self.filter_from.setCalendarPopup(True)
        self.filter_from.setDisplayFormat("dd/MM/yyyy")
        self.filter_from.setFixedWidth(115)
        self.filter_from.dateChanged.connect(self.refresh)
        filter_row2.addWidget(self.filter_from)

        lbl_to = QLabel("To:")
        lbl_to.setStyleSheet("font-size: 12px; color: #475569; font-weight: 600;")
        filter_row2.addWidget(lbl_to)

        self.filter_to = QDateEdit(QDate.currentDate())
        self.filter_to.setCalendarPopup(True)
        self.filter_to.setDisplayFormat("dd/MM/yyyy")
        self.filter_to.setFixedWidth(115)
        self.filter_to.dateChanged.connect(self.refresh)
        filter_row2.addWidget(self.filter_to)

        lbl_single = QLabel("Specific Date:")
        lbl_single.setStyleSheet("font-size: 12px; color: #475569; font-weight: 600;")
        filter_row2.addWidget(lbl_single)

        self.filter_single = QDateEdit(QDate.currentDate())
        self.filter_single.setCalendarPopup(True)
        self.filter_single.setDisplayFormat("dd/MM/yyyy")
        self.filter_single.setFixedWidth(125)
        filter_row2.addWidget(self.filter_single)
        filter_row2.addStretch()
        filter_layout.addLayout(filter_row2)

        self.cm_date_ctrl = DatePeriodFilterController(
            self.filter_from,
            self.filter_to,
            self.filter_single,
            [lbl_from, self.filter_from, lbl_to, self.filter_to],
            [lbl_single, self.filter_single],
            self.refresh,
            single_btn=self.btn_cm_single,
        )

        self.lbl_period_info = QLabel("Showing figures from 26/10/2026 to current date")
        self.lbl_period_info.setStyleSheet("font-size: 11px; color: #059669; font-weight: 600;")
        self.lbl_period_info.setWordWrap(True)
        filter_layout.addWidget(self.lbl_period_info)

        layout.addWidget(filter_box)

        # Top 3 KPI Summary Cards (Responsive 2-column Grid)
        cards_grid = QGridLayout()
        cards_grid.setHorizontalSpacing(12)
        cards_grid.setVerticalSpacing(10)
        self.card_total_collected = Card("Total Money Collected", "KSh 0.00", accent="indigo", subtitle="Collected")
        self.card_used_stock = Card("Total Money Used for Stock", "KSh 0.00", accent="rose", subtitle="Purchases")
        self.card_balance = Card("Remaining Balance", "KSh 0.00", accent="emerald", subtitle="Available")

        cards_grid.addWidget(self.card_total_collected, 0, 0)
        cards_grid.addWidget(self.card_used_stock, 0, 1)
        cards_grid.addWidget(self.card_balance, 1, 0, 1, 2)
        layout.addLayout(cards_grid)

        # Daily Input Box
        form_box = QGroupBox("Daily Money Collection Input")
        form_layout = QVBoxLayout(form_box)
        form_layout.setContentsMargins(20, 22, 20, 18)
        form_layout.setSpacing(14)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(12)

        # Date Picker
        grid.addWidget(QLabel("Date:"), 0, 0)
        self.d = QDateEdit(QDate.currentDate())
        self.d.setCalendarPopup(True)
        self.d.dateChanged.connect(self.on_date_change)
        grid.addWidget(self.d, 0, 1)

        # Cash Collected / Deposited for Day
        grid.addWidget(QLabel("Cash Collected:"), 1, 0)
        self.cash_input = QDoubleSpinBox()
        self.cash_input.setMaximum(999999999)
        self.cash_input.setDecimals(2)
        self.cash_input.setPrefix("KSh ")
        self.cash_input.setToolTip("Cash taken from the sales drawer and set aside/deposited for stock")
        self.cash_input.valueChanged.connect(self.calc_day_total)
        grid.addWidget(self.cash_input, 1, 1)

        # M-Pesa Sales for Day (Auto-populated from daily sales, but editable!)
        grid.addWidget(QLabel("M-Pesa Sales (Auto):"), 2, 0)
        self.mpesa_input = QDoubleSpinBox()
        self.mpesa_input.setMaximum(999999999)
        self.mpesa_input.setDecimals(2)
        self.mpesa_input.setPrefix("KSh ")
        self.mpesa_input.setToolTip("Auto-populated from Daily Sales for this date, but fully editable if needed")
        self.mpesa_input.valueChanged.connect(self.calc_day_total)
        grid.addWidget(self.mpesa_input, 2, 1)

        # Total for Day Display
        grid.addWidget(QLabel("Total Collected:"), 3, 0)
        self.lbl_day_total = QLabel("KSh 0.00")
        self.lbl_day_total.setStyleSheet("font-size: 15px; font-weight: 800; color: #4338ca; padding: 4px 8px; background: #e0e7ff; border-radius: 6px;")
        grid.addWidget(self.lbl_day_total, 3, 1)

        # Notes / Reference
        grid.addWidget(QLabel("Notes / Ref:"), 4, 0)
        self.notes_input = QLineEdit()
        self.notes_input.setPlaceholderText("e.g. Bank slip #1024, collected by manager, etc.")
        grid.addWidget(self.notes_input, 4, 1)

        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)

        form_layout.addLayout(grid)

        # Action Buttons Row
        btn_row = QHBoxLayout()
        self.del_btn = QPushButton("🗑️  Delete")
        self.del_btn.setObjectName("secondaryBtn")
        self.del_btn.setEnabled(False)
        self.del_btn.clicked.connect(self.delete_entry)
        btn_row.addWidget(self.del_btn)

        self.clear_btn = QPushButton("↺  Clear")
        self.clear_btn.setObjectName("secondaryBtn")
        self.clear_btn.clicked.connect(self.reset_form)
        btn_row.addWidget(self.clear_btn)

        btn_row.addStretch()

        self.save_btn = QPushButton("💾  Save Record")
        self.save_btn.setObjectName("primaryBtn")
        self.save_btn.clicked.connect(self.save)
        btn_row.addWidget(self.save_btn)

        form_layout.addLayout(btn_row)
        layout.addWidget(form_box)

        # History Table Section
        table_hdr_box = QVBoxLayout()
        table_hdr_box.setSpacing(6)

        table_bar = QHBoxLayout()
        table_bar.setSpacing(10)
        lbl_history = QLabel("Collected Money History")
        lbl_history.setStyleSheet("font-size: 15px; font-weight: 700; color: #1e293b; margin-top: 6px;")
        lbl_history.setWordWrap(True)
        table_bar.addWidget(lbl_history)

        self.lbl_table_summary = QLabel("")
        self.lbl_table_summary.setStyleSheet("background: #f1f5f9; color: #334155; font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 6px; border: 1px solid #cbd5e1;")
        self.lbl_table_summary.setWordWrap(True)
        table_bar.addWidget(self.lbl_table_summary)
        table_bar.addStretch()
        table_hdr_box.addLayout(table_bar)

        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍  Search history by date or notes...")
        self.search.textChanged.connect(self.filter_table)
        table_hdr_box.addWidget(self.search)
        layout.addLayout(table_hdr_box)

        hint_lbl = QLabel("💡 <b>Tip:</b> Click any row to load into the form above to modify or delete. M-Pesa is auto-fetched from Daily Sales.")
        hint_lbl.setStyleSheet("font-size: 12px; color: #64748b; margin-bottom: 2px;")
        hint_lbl.setWordWrap(True)
        layout.addWidget(hint_lbl)

        self.t = PageTable(0, 5)
        self.t.setHorizontalHeaderLabels(["Date", "Cash Deposited / Collected", "M-Pesa Sales", "Total Collected", "Notes / Reference"])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.t.setAlternatingRowColors(True)
        self.t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.itemClicked.connect(self.on_table_click)
        layout.addWidget(self.t)

        self.scroll.setWidget(self.content)
        outer.addWidget(self.scroll)

        # Trigger date load for today
        self.on_date_change()

    def calc_day_total(self):
        tot = self.cash_input.value() + self.mpesa_input.value()
        self.lbl_day_total.setText(money(tot))

    def on_date_change(self):
        dt = self.d.date().toString("yyyy-MM-dd")
        c = conn()
        # Check if record already exists in collected_money
        row = c.execute("SELECT id, cash_collected, mpesa_sales, notes FROM collected_money WHERE deposit_date = ?", (dt,)).fetchone()
        if row:
            self.selected_id = row["id"]
            self.cash_input.blockSignals(True)
            self.mpesa_input.blockSignals(True)
            self.cash_input.setValue(float(row["cash_collected"] or 0))
            self.mpesa_input.setValue(float(row["mpesa_sales"] or 0))
            self.cash_input.blockSignals(False)
            self.mpesa_input.blockSignals(False)
            self.notes_input.setText(row["notes"] or "")
            self.save_btn.setText("💾  Update Record")
            self.del_btn.setEnabled(True)
        else:
            self.selected_id = None
            self.cash_input.setValue(0)
            self.notes_input.clear()
            self.save_btn.setText("💾  Save Record")
            self.del_btn.setEnabled(False)

            # Auto-populate M-Pesa from daily_sales
            sales_row = c.execute("SELECT mpesa FROM daily_sales WHERE sales_date = ?", (dt,)).fetchone()
            mpesa_val = float(sales_row["mpesa"] or 0) if sales_row else 0.0
            self.mpesa_input.blockSignals(True)
            self.mpesa_input.setValue(mpesa_val)
            self.mpesa_input.blockSignals(False)

        c.close()
        self.calc_day_total()

    def save(self):
        dt = self.d.date().toString("yyyy-MM-dd")
        cash = self.cash_input.value()
        mpesa = self.mpesa_input.value()
        total = cash + mpesa
        notes = self.notes_input.text().strip()

        if total <= 0:
            QMessageBox.warning(self, "Invalid Amount", "Please enter cash collected or M-Pesa sales for this day.")
            return

        c = conn()
        c.execute("""
            INSERT INTO collected_money (deposit_date, cash_collected, mpesa_sales, total_collected, notes)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(deposit_date) DO UPDATE SET
                cash_collected = excluded.cash_collected,
                mpesa_sales = excluded.mpesa_sales,
                total_collected = excluded.total_collected,
                notes = excluded.notes
        """, (dt, cash, mpesa, total, notes))
        c.commit()
        c.close()

        QMessageBox.information(self, "Saved", f"Recorded {money(total)} collected for {dt} successfully!")
        self.refresh()

        if hasattr(self.main, "sync_excel_export"):
            self.main.sync_excel_export(silent=True)
        if hasattr(self.main, "cloud_sync") and hasattr(self.main.cloud_sync, "async_auto_push"):
            self.main.cloud_sync.async_auto_push()

    def delete_entry(self):
        dt = self.d.date().toString("yyyy-MM-dd")
        res = QMessageBox.question(self, "Confirm Delete", f"Are you sure you want to delete the collected money record for {dt}?", QMessageBox.Yes | QMessageBox.No)
        if res == QMessageBox.Yes:
            c = conn()
            c.execute("DELETE FROM collected_money WHERE deposit_date = ?", (dt,))
            c.commit()
            c.close()
            QMessageBox.information(self, "Deleted", f"Record for {dt} deleted.")
            self.reset_form()
            self.refresh()
            if hasattr(self.main, "sync_excel_export"):
                self.main.sync_excel_export(silent=True)
            if hasattr(self.main, "cloud_sync") and hasattr(self.main.cloud_sync, "async_auto_push"):
                self.main.cloud_sync.async_auto_push()

    def reset_form(self):
        self.selected_id = None
        self.d.setDate(QDate.currentDate())
        self.cash_input.setValue(0)
        self.notes_input.clear()
        self.del_btn.setEnabled(False)
        self.save_btn.setText("💾  Save Record")
        self.on_date_change()

    def on_table_click(self, item):
        row = item.row()
        dt_item = self.t.item(row, 0)
        if dt_item:
            dt_str = dt_item.text().strip()
            qd = QDate.fromString(dt_str, "yyyy-MM-dd")
            if qd.isValid():
                self.d.setDate(qd)

    def reset_filter_dates(self):
        if hasattr(self, "cm_date_ctrl"):
            self.cm_date_ctrl.set_single_mode(False, restore_range=False)
        self.filter_from.blockSignals(True)
        self.filter_to.blockSignals(True)
        self.filter_from.setDate(QDate(2026, 10, 26))
        self.filter_to.setDate(QDate.currentDate())
        self.filter_from.blockSignals(False)
        self.filter_to.blockSignals(False)
        self.refresh()

    def refresh(self):
        c = conn()
        start_date = self.filter_from.date().toString("yyyy-MM-dd") if hasattr(self, "filter_from") else "2026-10-26"
        end_date = self.filter_to.date().toString("yyyy-MM-dd") if hasattr(self, "filter_to") else date.today().isoformat()

        from_disp = self.filter_from.date().toString("dd/MM/yyyy") if hasattr(self, "filter_from") else "26/10/2026"
        to_disp = self.filter_to.date().toString("dd/MM/yyyy") if hasattr(self, "filter_to") else datetime.now().strftime("%d/%m/%Y")
        is_single = (start_date == end_date)
        if hasattr(self, "lbl_period_info"):
            if is_single:
                self.lbl_period_info.setText(f"Showing figures for {from_disp}")
            else:
                self.lbl_period_info.setText(f"Showing figures from {from_disp} to {to_disp}")

        # 1. Total money collected in period
        tot_collected = c.execute("""
            SELECT COALESCE(SUM(total_collected), 0)
            FROM collected_money
            WHERE deposit_date >= ? AND deposit_date <= ?
        """, (start_date, end_date)).fetchone()[0] or 0.0

        # 2. Total money used for stock in period: purchases where paid_from_cash is 0 (or null)
        tot_stock_used = c.execute("""
            SELECT COALESCE(SUM(total), 0)
            FROM purchases
            WHERE COALESCE(paid_from_cash, 0) = 0
              AND purchase_date >= ? AND purchase_date <= ?
        """, (start_date, end_date)).fetchone()[0] or 0.0

        # 3. Remaining balance
        remaining = float(tot_collected) - float(tot_stock_used)

        self.card_total_collected.set_value(money(tot_collected))
        self.card_used_stock.set_value(money(tot_stock_used))
        self.card_balance.set_value(money(remaining))

        sub_range = from_disp[:5] if is_single else f"{from_disp[:5]} - {to_disp[:5]}"
        self.card_total_collected.set_subtitle(f"Cash + M-Pesa ({sub_range})")
        self.card_used_stock.set_subtitle(f"Stock Purchases ({sub_range})")

        if remaining >= 0:
            self.card_balance.set_subtitle("Positive Balance")
            self.card_balance.setProperty("accent", "emerald")
        else:
            self.card_balance.set_subtitle("Stock Deficit / Overdrawn")
            self.card_balance.setProperty("accent", "rose")

        # Refresh table filtered by date range
        q = """
            SELECT deposit_date, cash_collected, mpesa_sales, total_collected, notes
            FROM collected_money
            WHERE deposit_date >= ? AND deposit_date <= ?
            ORDER BY deposit_date DESC
        """
        rows = c.execute(q, (start_date, end_date)).fetchall()
        c.close()

        self.all_rows = rows
        self.populate_table(rows)
        self.lbl_table_summary.setText(f"{len(rows)} Records in Period • Total Collected: {money(tot_collected)}")

    def populate_table(self, rows):
        self.t.setRowCount(len(rows))
        for row_idx, r in enumerate(rows):
            item_date = QTableWidgetItem(r["deposit_date"])
            item_date.setTextAlignment(Qt.AlignCenter)

            cash_val = float(r["cash_collected"] or 0)
            item_cash = NumericTableWidgetItem(money(cash_val))
            item_cash.setData(Qt.UserRole, cash_val)
            item_cash.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            mpesa_val = float(r["mpesa_sales"] or 0)
            item_mpesa = NumericTableWidgetItem(money(mpesa_val))
            item_mpesa.setData(Qt.UserRole, mpesa_val)
            item_mpesa.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            tot_val = float(r["total_collected"] or 0)
            item_tot = NumericTableWidgetItem(money(tot_val))
            item_tot.setData(Qt.UserRole, tot_val)
            item_tot.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            item_notes = QTableWidgetItem(r["notes"] or "—")

            self.t.setItem(row_idx, 0, item_date)
            self.t.setItem(row_idx, 1, item_cash)
            self.t.setItem(row_idx, 2, item_mpesa)
            self.t.setItem(row_idx, 3, item_tot)
            self.t.setItem(row_idx, 4, item_notes)

        if hasattr(self.t, "fit_to_content"):
            self.t.fit_to_content()

    def filter_table(self, text):
        t = text.strip().lower()
        if not t:
            self.populate_table(getattr(self, "all_rows", []))
            return
        filtered = [
            r for r in getattr(self, "all_rows", [])
            if t in (r["deposit_date"] or "").lower() or t in (r["notes"] or "").lower()
        ]
        self.populate_table(filtered)


class StockSpending(QWidget):
    """Tab showing daily money used to buy stock, split by Daily Sales vs Collected Money."""

    def __init__(self, main):
        super().__init__()
        self.main = main
        self.all_rows = []
        self.build()
        self.refresh()

    def build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        self.content = QWidget()
        self.content.setObjectName("pageContent")
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        layout.addWidget(PageHeader(
            "Stock Spending & Funding Sources",
            "Track how much money is used to buy stock each day, split between Daily Sales and Collected Money"
        ))

        # Date Filter Bar
        filter_box = QFrame()
        filter_box.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1.5px solid #cbd5e1;
                border-radius: 10px;
                padding: 4px 12px;
            }
        """)
        filter_layout = QVBoxLayout(filter_box)
        filter_layout.setContentsMargins(12, 10, 12, 10)
        filter_layout.setSpacing(8)

        filter_row1 = QHBoxLayout()
        filter_row1.setSpacing(10)

        lbl_filter_title = QLabel("📅 <b>Filter Period:</b>")
        lbl_filter_title.setStyleSheet("font-size: 13px; color: #1e293b;")
        filter_row1.addWidget(lbl_filter_title)

        btn_reset_dates = QPushButton("↺ Last 30 Days")
        btn_reset_dates.setObjectName("secondaryBtn")
        btn_reset_dates.setStyleSheet("padding: 4px 10px; font-size: 11px; font-weight: 600;")
        btn_reset_dates.clicked.connect(self.reset_filter_dates)
        filter_row1.addWidget(btn_reset_dates)

        self.btn_single_date = QPushButton("📌 Specific Date")
        self.btn_single_date.setCheckable(True)
        self.btn_single_date.setCursor(Qt.PointingHandCursor)
        self.btn_single_date.toggled.connect(self.on_single_date_toggled)
        filter_row1.addWidget(self.btn_single_date)
        filter_row1.addStretch()
        filter_layout.addLayout(filter_row1)

        filter_row2 = QHBoxLayout()
        filter_row2.setSpacing(8)

        lbl_from = QLabel("From:")
        lbl_from.setStyleSheet("font-size: 12px; color: #475569; font-weight: 600;")
        filter_row2.addWidget(lbl_from)

        self.filter_from = QDateEdit(QDate.currentDate().addDays(-30))
        self.filter_from.setCalendarPopup(True)
        self.filter_from.setDisplayFormat("dd/MM/yyyy")
        self.filter_from.setFixedWidth(120)
        self.filter_from.dateChanged.connect(self.refresh)
        filter_row2.addWidget(self.filter_from)

        self.lbl_to = QLabel("To:")
        self.lbl_to.setStyleSheet("font-size: 12px; color: #475569; font-weight: 600;")
        filter_row2.addWidget(self.lbl_to)

        self.filter_to = QDateEdit(QDate.currentDate())
        self.filter_to.setCalendarPopup(True)
        self.filter_to.setDisplayFormat("dd/MM/yyyy")
        self.filter_to.setFixedWidth(120)
        self.filter_to.dateChanged.connect(self.refresh)
        filter_row2.addWidget(self.filter_to)

        filter_row2.addStretch()
        filter_layout.addLayout(filter_row2)
        layout.addWidget(filter_box)

        # Summary Cards
        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)

        self.card_total = DashboardMetricCard("Total Stock Bought", "🛒", "KSh 0.00")
        self.card_daily_sales = DashboardMetricCard("From Daily Sales", "💵", "KSh 0.00")
        self.card_collected = DashboardMetricCard("From Collected Money", "🏦", "KSh 0.00")

        cards_row.addWidget(self.card_total)
        cards_row.addWidget(self.card_daily_sales)
        cards_row.addWidget(self.card_collected)
        layout.addLayout(cards_row)

        # Table Card
        table_card = QFrame()
        table_card.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1.5px solid #cbd5e1;
                border-radius: 10px;
            }
        """)
        tl = QVBoxLayout(table_card)
        tl.setContentsMargins(14, 14, 14, 14)
        tl.setSpacing(10)

        self.lbl_table_summary = QLabel("0 Days • Total Stock Bought: KSh 0.00")
        self.lbl_table_summary.setStyleSheet("font-size: 13px; font-weight: 600; color: #334155;")
        tl.addWidget(self.lbl_table_summary)

        self.t = PageTable(0, 5)
        self.t.setHorizontalHeaderLabels([
            "Date", "From Daily Sales", "From Collected Money", "Total Stock Bought", "Purchases"
        ])
        self.t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.setMinimumHeight(340)
        tl.addWidget(self.t)

        layout.addWidget(table_card)
        layout.addStretch()

        self.scroll.setWidget(self.content)
        outer.addWidget(self.scroll)

    def on_single_date_toggled(self, checked):
        self.lbl_to.setVisible(not checked)
        self.filter_to.setVisible(not checked)
        self.refresh()

    def reset_filter_dates(self):
        self.btn_single_date.setChecked(False)
        self.filter_from.blockSignals(True)
        self.filter_to.blockSignals(True)
        self.filter_from.setDate(QDate.currentDate().addDays(-30))
        self.filter_to.setDate(QDate.currentDate())
        self.filter_from.blockSignals(False)
        self.filter_to.blockSignals(False)
        self.refresh()

    def refresh(self):
        d_from = self.filter_from.date().toString("yyyy-MM-dd")
        d_to = d_from if self.btn_single_date.isChecked() else self.filter_to.date().toString("yyyy-MM-dd")
        if d_from > d_to:
            d_from, d_to = d_to, d_from

        c = conn()
        rows = c.execute("""
            SELECT
                purchase_date,
                COALESCE(SUM(CASE WHEN COALESCE(paid_from_cash, 0) = 1 THEN total ELSE 0 END), 0) AS from_daily_sales,
                COALESCE(SUM(CASE WHEN COALESCE(paid_from_cash, 0) = 0 THEN total ELSE 0 END), 0) AS from_collected,
                COALESCE(SUM(total), 0) AS total_spent,
                COUNT(*) AS purchase_count
            FROM purchases
            WHERE purchase_date >= ? AND purchase_date <= ?
            GROUP BY purchase_date
            ORDER BY purchase_date DESC
        """, (d_from, d_to)).fetchall()
        c.close()

        tot_daily = sum(float(r["from_daily_sales"] or 0) for r in rows)
        tot_collected = sum(float(r["from_collected"] or 0) for r in rows)
        tot_all = sum(float(r["total_spent"] or 0) for r in rows)

        self.card_total.value.setText(money(tot_all))
        self.card_daily_sales.value.setText(money(tot_daily))
        self.card_collected.value.setText(money(tot_collected))

        self.all_rows = rows
        self.t.setRowCount(len(rows))
        for idx, r in enumerate(rows):
            item_date = QTableWidgetItem(r["purchase_date"])
            item_date.setTextAlignment(Qt.AlignCenter)

            ds_val = float(r["from_daily_sales"] or 0)
            item_ds = NumericTableWidgetItem(money(ds_val))
            item_ds.setData(Qt.UserRole, ds_val)
            item_ds.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            col_val = float(r["from_collected"] or 0)
            item_col = NumericTableWidgetItem(money(col_val))
            item_col.setData(Qt.UserRole, col_val)
            item_col.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            tot_val = float(r["total_spent"] or 0)
            item_tot = NumericTableWidgetItem(money(tot_val))
            item_tot.setData(Qt.UserRole, tot_val)
            item_tot.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            cnt_val = int(r["purchase_count"] or 0)
            item_cnt = NumericTableWidgetItem(str(cnt_val))
            item_cnt.setData(Qt.UserRole, cnt_val)
            item_cnt.setTextAlignment(Qt.AlignCenter)

            self.t.setItem(idx, 0, item_date)
            self.t.setItem(idx, 1, item_ds)
            self.t.setItem(idx, 2, item_col)
            self.t.setItem(idx, 3, item_tot)
            self.t.setItem(idx, 4, item_cnt)

        self.lbl_table_summary.setText(f"{len(rows)} Days • Total Stock Bought: {money(tot_all)}")


# ==================== MAIN WINDOW ====================

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        # Defensive database initialization: guarantees all tables exist before any widget queries them
        try:
            init_db()
        except Exception as e:
            print(f"[Init DB Warning] {e}")

        setup_app_theme(QApplication.instance())
        self.setWindowTitle("Neema Shop — Retail & Inventory Management")
        self.resize(1340, 840)
        self.setMinimumSize(960, 600)
        icon_path = APP_DIR / "pwa" / "static" / "icons" / "logo.png"
        if not icon_path.exists():
            icon_path = APP_DIR / "data" / "logo_splash.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        # Enhanced Stylesheet (QSS)
        self.setStyleSheet("""
        /* Base Window & Global Fonts */
        QWidget {
            font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
            font-size: 13px;
            color: #0f172a;
        }
        QMainWindow, QStackedWidget, QWidget#pageContent {
            background-color: #f8fafc;
        }
        QScrollArea {
            background-color: #f8fafc;
            border: none;
        }
        QScrollArea > QWidget > QWidget {
            background-color: #f8fafc;
        }

        /* Sidebar Styling - Deep Rich Burgundy Gradient Matching Mockup */
        QWidget#sidebar {
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4E030B, stop:0.35 #600713, stop:0.75 #750B17, stop:1 #450309);
            border-right: 1px solid #750B17;
        }
        QWidget#sidebar QLabel {
            color: #ffffff;
        }
        QLabel#brandTitle {
            color: #ffffff;
            font-size: 16px;
            font-weight: 800;
            letter-spacing: 0.5px;
        }
        QLabel#brandSubtitle {
            color: #fbcfe8;
            font-size: 11px;
            font-weight: 500;
        }
        QPushButton#sidebarToggleBtn {
            background-color: #450309;
            color: #fca5a5;
            border: 1px solid #750B17;
            border-radius: 7px;
            font-size: 13px;
            font-weight: bold;
        }
        QPushButton#sidebarToggleBtn:hover {
            background-color: #600713;
            color: #ffffff;
        }
        QPushButton#sidebarToggleBtn:pressed {
            background-color: #8B0014;
            color: #ffffff;
        }
        QPushButton.navBtn {
            background-color: transparent;
            color: #fce7f3;
            border: none;
            border-radius: 10px;
            padding: 10px 14px;
            font-size: 13px;
            font-weight: 500;
            text-align: left;
        }
        QPushButton.navBtn:hover {
            background-color: #680A15;
            color: #ffffff;
        }
        QPushButton.navBtn[active="true"] {
            background-color: #9E0D1E;
            color: #ffffff;
            font-weight: 700;
            border-radius: 10px;
            border-left: none;
        }
        QPushButton.navBtn[minimized="true"] {
            text-align: center;
            padding: 10px 0px;
            font-size: 18px;
            border-radius: 10px;
            border-left: none;
        }
        QPushButton.navBtn[minimized="true"][active="true"] {
            background-color: #9E0D1E;
            border: 2px solid #ffffff;
        }
        QFrame#dbStatusBadge {
            background-color: #450309;
            border: 1px solid #750B17;
            border-radius: 8px;
            padding: 10px 12px;
        }
        QFrame#dbStatusBadge[minimized="true"] {
            padding: 8px 0px;
            border-radius: 8px;
        }
        QLabel#dbStatusText {
            color: #10b981;
            font-size: 11px;
            font-weight: 600;
        }
        QLabel#dbSubtext {
            color: #fca5a5;
            font-size: 10px;
        }

        /* Rich Tooltips */
        QToolTip {
            background-color: #0f172a;
            color: #ffffff;
            border: 1px solid #334155;
            border-radius: 6px;
            padding: 6px 10px;
            font-size: 12px;
            font-weight: 500;
        }

        /* Page Headers */
        QLabel#pageTitle {
            font-size: 21px;
            font-weight: 800;
            color: #0f172a;
        }
        QLabel#pageSubtitle {
            font-size: 13px;
            color: #64748b;
        }

        /* KPI Metric Cards */
        QFrame#kpiCard {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
        }
        QFrame#kpiCard[accent="indigo"] {
            border-top: 4px solid #6366f1;
        }
        QFrame#kpiCard[accent="emerald"] {
            border-top: 4px solid #10b981;
        }
        QFrame#kpiCard[accent="mpesa"] {
            border-top: 4px solid #059669;
        }
        QFrame#kpiCard[accent="rose"] {
            border-top: 4px solid #f43f5e;
        }
        QFrame#kpiCard[accent="cyan"] {
            border-top: 4px solid #0ea5e9;
        }
        QFrame#kpiCard[accent="amber"] {
            border-top: 4px solid #f59e0b;
        }
        QFrame#kpiCard[accent="purple"] {
            border-top: 4px solid #8b5cf6;
        }
        /* Top 20 Best Selling Products Section */
        QFrame#topSalesSection {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ffffff, stop:1 #f8fafc);
            border: 1.5px solid #c7d2fe;
            border-left: 5px solid #4f46e5;
            border-radius: 12px;
        }
        QFrame#topSalesChip {
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
        }
        QFrame#projectedProfitSection {
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ffffff, stop:1 #f0fdf4);
            border: 1.5px solid #a7f3d0;
            border-left: 5px solid #10b981;
            border-radius: 12px;
        }
        QFrame#metricTile {
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 10px;
        }
        QLabel#cardTitle {
            color: #64748b;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.5px;
        }
        QLabel#cardBadge {
            background: #f1f5f9;
            color: #475569;
            border-radius: 4px;
            padding: 2px 6px;
            font-size: 10px;
            font-weight: 600;
        }
        QLabel#cardValue {
            font-size: 22px;
            font-weight: 800;
            color: #0f172a;
        }

        /* Action Buttons */
        QPushButton#primaryBtn {
            background-color: #4f46e5;
            color: #ffffff;
            font-weight: 600;
            border: none;
            border-radius: 8px;
            padding: 10px 18px;
            font-size: 13px;
        }
        QPushButton#primaryBtn:hover {
            background-color: #4338ca;
        }
        QPushButton#primaryBtn:pressed {
            background-color: #3730a3;
        }

        QPushButton#secondaryBtn {
            background-color: #ffffff;
            color: #334155;
            font-weight: 600;
            border: 1.5px solid #cbd5e1;
            border-radius: 8px;
            padding: 9px 16px;
            font-size: 13px;
        }
        QPushButton#secondaryBtn:hover {
            background-color: #f8fafc;
            border-color: #94a3b8;
        }

        /* Chart Filter Buttons */
        QPushButton.chartFilterBtn {
            background-color: #f1f5f9;
            color: #334155;
            font-weight: 600;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            padding: 7px 14px;
            font-size: 12px;
        }
        QPushButton.chartFilterBtn:hover {
            background-color: #e2e8f0;
            color: #0f172a;
        }
        QPushButton.chartFilterBtn[active="true"] {
            background-color: #4f46e5;
            color: #ffffff;
            border-color: #4f46e5;
        }

        /* Form Inputs & Controls */
        QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox, QDateEdit {
            background-color: #ffffff;
            border: 1.5px solid #cbd5e1;
            border-radius: 8px;
            padding: 8px 10px;
            color: #0f172a;
            selection-background-color: #e0e7ff;
            selection-color: #1e1b4b;
        }
        QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus, QDateEdit:focus {
            border: 1.5px solid #4f46e5;
            background-color: #ffffff;
            color: #0f172a;
        }
        QComboBox::drop-down {
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 28px;
            border-left: 1px solid #cbd5e1;
            background-color: #f8fafc;
            border-top-right-radius: 7px;
            border-bottom-right-radius: 7px;
        }
        QComboBox::down-arrow {
            width: 0px;
            height: 0px;
            border-left: 5px solid transparent;
            border-right: 5px solid transparent;
            border-top: 6px solid #475569;
            margin-right: 2px;
        }

        /* Dropdowns, Popups, Completers & Product Lists */
        QComboBox QAbstractItemView,
        QListView,
        QMenu {
            background-color: #ffffff;
            color: #0f172a;
            border: 1.5px solid #cbd5e1;
            border-radius: 8px;
            padding: 4px;
            selection-background-color: #e0e7ff;
            selection-color: #1e1b4b;
            outline: none;
        }
        QComboBox QAbstractItemView::item,
        QListView::item {
            background-color: #ffffff;
            color: #0f172a;
            padding: 8px 12px;
            border-radius: 5px;
            min-height: 24px;
        }
        QComboBox QAbstractItemView::item:hover,
        QListView::item:hover {
            background-color: #f1f5f9;
            color: #0f172a;
        }
        QComboBox QAbstractItemView::item:selected,
        QListView::item:selected {
            background-color: #e0e7ff;
            color: #1e1b4b;
            font-weight: 600;
        }

        /* Form Container GroupBox */
        QGroupBox {
            font-size: 14px;
            font-weight: 700;
            color: #1e293b;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            background-color: #ffffff;
            margin-top: 14px;
            padding-top: 14px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            subcontrol-position: top left;
            left: 16px;
            padding: 0 8px;
            background-color: #ffffff;
        }

        /* Total Banner */
        QLabel#totalBanner {
            font-size: 20px;
            font-weight: 800;
            color: #047857;
            background: #ecfdf5;
            border: 1px solid #a7f3d0;
            border-radius: 8px;
            padding: 6px 14px;
        }

        /* Filter Card in Reports & Products */
        QFrame#filterCard, QFrame#stockInfoCard {
            background-color: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 10px;
        }

        /* CheckBox */
        QCheckBox {
            font-size: 12px;
            font-weight: 600;
            color: #475569;
            spacing: 6px;
        }
        QCheckBox::indicator {
            width: 16px;
            height: 16px;
            border-radius: 4px;
            border: 1.5px solid #cbd5e1;
            background-color: #ffffff;
        }
        QCheckBox::indicator:hover {
            border-color: #4f46e5;
        }
        QCheckBox::indicator:checked {
            background-color: #4f46e5;
            border-color: #4f46e5;
        }

        /* Tables & Grids */
        QTableWidget {
            background-color: #ffffff;
            alternate-background-color: #f8fafc;
            color: #0f172a;
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            gridline-color: #f1f5f9;
            outline: none;
        }
        QTableWidget::item {
            color: #0f172a;
            padding: 9px 12px;
            border-bottom: 1px solid #f1f5f9;
        }
        QTableWidget::item:selected {
            background-color: #e0e7ff;
            color: #1e1b4b;
        }
        QHeaderView::section {
            background-color: #f8fafc;
            color: #475569;
            font-size: 11px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.4px;
            padding: 10px 12px;
            border: none;
            border-bottom: 2px solid #e2e8f0;
        }

        /* Informational Banner */
        QLabel#infoBanner {
            background-color: #f1f5f9;
            color: #475569;
            border-left: 3px solid #64748b;
            padding: 10px 14px;
            border-radius: 6px;
            font-size: 12px;
        }

        /* Dialogs */
        QDialog {
            background-color: #ffffff;
            color: #0f172a;
        }
        QDialog QLabel {
            color: #0f172a;
        }

        /* Modern Executive Scrollbars */
        QScrollBar:vertical {
            background-color: #f1f5f9;
            width: 10px;
            margin: 0px;
            border-radius: 5px;
        }
        QScrollBar::handle:vertical {
            background-color: #cbd5e1;
            min-height: 24px;
            border-radius: 5px;
        }
        QScrollBar::handle:vertical:hover {
            background-color: #94a3b8;
        }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0px;
            border: none;
        }
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
            background: none;
        }
        """)

        # Central Layout
        central = QWidget()
        h_layout = QHBoxLayout(central)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(0)

        # Sidebar State & Animation
        self.sidebar_minimized = False

        # Modern Sidebar
        self.nav = QWidget()
        self.nav.setObjectName("sidebar")
        self.nav.setFixedWidth(252)
        self.nl = QVBoxLayout(self.nav)
        self.nl.setContentsMargins(12, 18, 12, 16)
        self.nl.setSpacing(6)

        # Brand header & Toggle row
        self.header_row = QHBoxLayout()
        self.header_row.setContentsMargins(0, 0, 0, 0)
        self.header_row.setSpacing(6)

        self.brand_box = QWidget()
        bb_layout = QHBoxLayout(self.brand_box)
        bb_layout.setContentsMargins(0, 0, 0, 0)
        bb_layout.setSpacing(8)

        self.brand_icon = QLabel("🛍️")
        self.brand_icon.setStyleSheet("font-size: 24px;")
        self.brand_icon.setCursor(Qt.PointingHandCursor)
        self.brand_icon.setToolTip("Neema Shop Retail & POS")
        self.brand_icon.mousePressEvent = lambda e: self.toggle_sidebar()

        self.brand_text_box = QWidget()
        bt_layout = QVBoxLayout(self.brand_text_box)
        bt_layout.setContentsMargins(0, 0, 0, 0)
        bt_layout.setSpacing(1)
        title = QLabel("NEEMA SHOP")
        title.setObjectName("brandTitle")
        sub = QLabel("Retail & POS System")
        sub.setObjectName("brandSubtitle")
        bt_layout.addWidget(title)
        bt_layout.addWidget(sub)

        bb_layout.addWidget(self.brand_icon)
        bb_layout.addWidget(self.brand_text_box, 1)

        self.sidebar_toggle_btn = QPushButton("◀")
        self.sidebar_toggle_btn.setObjectName("sidebarToggleBtn")
        self.sidebar_toggle_btn.setFixedSize(32, 32)
        self.sidebar_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.sidebar_toggle_btn.setToolTip("Minimize menu (Ctrl+B)")
        self.sidebar_toggle_btn.clicked.connect(self.toggle_sidebar)

        self.header_row.addWidget(self.brand_box, 1)
        self.header_row.addWidget(self.sidebar_toggle_btn, 0, Qt.AlignCenter)
        self.nl.addLayout(self.header_row)
        self.nl.addSpacing(14)

        # Navigation buttons
        self.nav_buttons = []
        self.nav_items_data = [
            ("⊞", "Dashboard", "Ctrl+1"),
            ("💵", "Daily Sales", "Ctrl+2"),
            ("🏦", "Collected Money", "Ctrl+3"),
            ("🛒", "Stock Spending", "Ctrl+Shift+S"),
            ("📦", "Product && Stock Inventory", "Ctrl+4"),
            ("📥", "Purchases", "Ctrl+5"),
            ("🧾", "Receipts", "Ctrl+6"),
            ("💸", "Expenses", "Ctrl+7"),
            ("📈", "Reports", "Ctrl+8"),
            ("🤝", "Loans && Capital", "Ctrl+9"),
            ("🌐", "Cloud, PWA && Excel", "Ctrl+0"),
            ("🔄", "Update", "Ctrl+U"),
        ]

        self.excel_path = EXCEL_FILE
        self._excel_pending_export = False
        self._excel_importing = False
        self._last_seen_excel_mtime = None
        startup_excel_stats = None
        if excel_sync.has_excel_external_changes(DB, self.excel_path):
            ok_imp, st_imp = excel_sync.import_excel_to_db(DB, self.excel_path)
            if ok_imp:
                startup_excel_stats = st_imp

        self.stack = QStackedWidget()
        self.dashboard = Dashboard(self)
        self.sales = DailySales(self)
        self.collected_money = CollectedMoney(self)
        self.stock_spending = StockSpending(self)
        self.products = Products(self)
        self.purchases = Purchases(self)
        self.receipts = Receipts(self)
        self.expenses = Expenses(self)
        self.reports = Reports(self)
        self.loans = Loans(self)
        self.cloud_sync = CloudSync(self)
        self.update_center = UpdateCenter(self)

        for w in [self.dashboard, self.sales, self.collected_money, self.stock_spending, self.products, self.purchases, self.receipts, self.expenses, self.reports, self.loans, self.cloud_sync, self.update_center]:
            self.stack.addWidget(w)

        for idx, (icon, label, shortcut) in enumerate(self.nav_items_data):
            b = QPushButton(f"{icon}  {label}")
            b.setProperty("class", "navBtn")
            b.setProperty("active", "true" if idx == 0 else "false")
            b.setProperty("minimized", "false")
            b.setCursor(Qt.PointingHandCursor)
            clean_name = label.replace("&&", "&")
            b.setToolTip(f"{clean_name} ({shortcut})")
            b.clicked.connect(lambda _, i=idx: self.switch_tab(i))
            self.nl.addWidget(b)
            self.nav_buttons.append(b)

        self.nl.addStretch()

        # Database local status pill
        self.db_badge = QFrame()
        self.db_badge.setObjectName("dbStatusBadge")
        self.db_layout = QVBoxLayout(self.db_badge)
        self.db_layout.setContentsMargins(10, 8, 10, 8)
        self.db_layout.setSpacing(2)
        self.status_lbl = QLabel("●  SQLite Local Database")
        self.status_lbl.setObjectName("dbStatusText")
        self.subtext_lbl = QLabel("Offline ready • Auto-saved")
        self.subtext_lbl.setObjectName("dbSubtext")
        self.db_layout.addWidget(self.status_lbl)
        self.db_layout.addWidget(self.subtext_lbl)
        self.nl.addWidget(self.db_badge)

        h_layout.addWidget(self.nav, 0)
        h_layout.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        # Global Interactive Shortcuts
        QShortcut(QKeySequence("Ctrl+B"), self, self.toggle_sidebar)
        QShortcut(QKeySequence("F11"), self, self.toggle_sidebar)
        QShortcut(QKeySequence("F5"), self, self.refresh_all)
        QShortcut(QKeySequence("Ctrl+R"), self, self.refresh_all)
        QShortcut(QKeySequence("Ctrl+F"), self, self.focus_active_search)
        for idx, (_, _, sc) in enumerate(self.nav_items_data):
            QShortcut(QKeySequence(sc), self, lambda i=idx: self.switch_tab(i))

        # Automatic background PWA sync (startup two-way sync after 2s, then every 5 min)
        self.sync_timer = QTimer(self)
        self.sync_timer.timeout.connect(lambda: self.cloud_sync.async_auto_push() if hasattr(self, "cloud_sync") else None)
        self.sync_timer.start(5 * 60 * 1000)
        QTimer.singleShot(2000, lambda: self.cloud_sync.async_startup_sync() if hasattr(self, "cloud_sync") else None)

        # Two-way Excel sync initialization & watcher
        if startup_excel_stats and startup_excel_stats.get("total_changes", 0) > 0:
            self.cloud_sync.set_excel_status(
                f"✓ Imported {startup_excel_stats['total_changes']} startup change(s) from Excel."
            )
            self.sync_excel_export(silent=True)
        else:
            self.sync_excel_export(silent=True)

        self._excel_import_timer = QTimer(self)
        self._excel_import_timer.setSingleShot(True)
        self._excel_import_timer.timeout.connect(self._check_excel_changes)

        self._excel_watcher = QFileSystemWatcher([str(DATA_DIR)], self)
        self._excel_watcher.directoryChanged.connect(self._schedule_excel_check)

        self._excel_poll_timer = QTimer(self)
        self._excel_poll_timer.timeout.connect(self._on_excel_poll)
        self._excel_poll_timer.start(2500)

    def toggle_sidebar(self):
        self.set_sidebar_minimized(not self.sidebar_minimized)

    def set_sidebar_minimized(self, minimized: bool):
        self.sidebar_minimized = minimized
        target_width = 70 if minimized else 252
        start_width = self.nav.width()

        self.anim1 = QPropertyAnimation(self.nav, b"minimumWidth")
        self.anim1.setDuration(160)
        self.anim1.setStartValue(start_width)
        self.anim1.setEndValue(target_width)
        self.anim1.setEasingCurve(QEasingCurve.InOutQuad)

        self.anim2 = QPropertyAnimation(self.nav, b"maximumWidth")
        self.anim2.setDuration(160)
        self.anim2.setStartValue(start_width)
        self.anim2.setEndValue(target_width)
        self.anim2.setEasingCurve(QEasingCurve.InOutQuad)

        self.anim_group = QParallelAnimationGroup(self)
        self.anim_group.addAnimation(self.anim1)
        self.anim_group.addAnimation(self.anim2)
        self.anim_group.finished.connect(lambda: self.nav.setFixedWidth(target_width))

        if minimized:
            self.brand_box.hide()
            self.header_row.setStretch(0, 0)
            self.header_row.setStretch(1, 1)
            self.sidebar_toggle_btn.setText("▶")
            self.sidebar_toggle_btn.setToolTip("Expand menu (Ctrl+B)")
            self.sidebar_toggle_btn.setFixedSize(46, 32)
            self.nl.setContentsMargins(8, 16, 8, 16)
            for idx, (icon, label, sc) in enumerate(self.nav_items_data):
                b = self.nav_buttons[idx]
                b.setText(icon)
                b.setProperty("minimized", "true")
                clean_name = label.replace("&&", "&")
                b.setToolTip(f"{clean_name} ({sc})")
                b.style().unpolish(b)
                b.style().polish(b)
            self.status_lbl.setText("●")
            self.status_lbl.setAlignment(Qt.AlignCenter)
            self.subtext_lbl.setVisible(False)
            db_tooltip = "SQLite Local Database (Offline ready • Auto-saved)"
            self.db_badge.setToolTip(db_tooltip)
            self.status_lbl.setToolTip(db_tooltip)
            self.db_badge.setProperty("minimized", "true")
            self.db_badge.style().unpolish(self.db_badge)
            self.db_badge.style().polish(self.db_badge)
            self.db_layout.setContentsMargins(0, 8, 0, 8)
        else:
            self.brand_box.show()
            self.header_row.setStretch(0, 1)
            self.header_row.setStretch(1, 0)
            self.sidebar_toggle_btn.setText("◀")
            self.sidebar_toggle_btn.setToolTip("Minimize menu (Ctrl+B)")
            self.sidebar_toggle_btn.setFixedSize(32, 32)
            self.nl.setContentsMargins(12, 18, 12, 16)
            for idx, (icon, label, sc) in enumerate(self.nav_items_data):
                b = self.nav_buttons[idx]
                b.setText(f"{icon}  {label}")
                b.setProperty("minimized", "false")
                clean_name = label.replace("&&", "&")
                b.setToolTip(f"{clean_name} ({sc})")
                b.style().unpolish(b)
                b.style().polish(b)
            self.status_lbl.setText("●  SQLite Local Database")
            self.status_lbl.setAlignment(Qt.AlignLeft)
            self.subtext_lbl.setVisible(True)
            self.db_badge.setToolTip("")
            self.status_lbl.setToolTip("")
            self.db_badge.setProperty("minimized", "false")
            self.db_badge.style().unpolish(self.db_badge)
            self.db_badge.style().polish(self.db_badge)
            self.db_layout.setContentsMargins(10, 8, 10, 8)

        self.anim_group.start()

    def switch_tab(self, index):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", "true" if i == index else "false")
            btn.setProperty("minimized", "true" if self.sidebar_minimized else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        w = self.stack.currentWidget()
        if hasattr(w, "scroll"):
            w.scroll.verticalScrollBar().setValue(0)
        if hasattr(w, "on_date_changed"):
            w.on_date_changed()

    def focus_active_search(self):
        w = self.stack.currentWidget()
        if hasattr(w, "search") and isinstance(w.search, QLineEdit) and w.search.isVisible():
            w.search.setFocus()
            w.search.selectAll()

    def _schedule_excel_check(self, _path=None):
        if hasattr(self, "_excel_import_timer") and not self._excel_importing:
            self._excel_import_timer.start(600)

    def _on_excel_poll(self):
        if self._excel_importing:
            return
        if self._excel_pending_export:
            self.sync_excel_export(silent=True)
            return
        if self.excel_path.exists():
            try:
                cur_mtime = self.excel_path.stat().st_mtime
            except OSError:
                return
            if cur_mtime != self._last_seen_excel_mtime:
                self._check_excel_changes()

    def _check_excel_changes(self):
        if self._excel_importing or not self.excel_path.exists():
            return
        try:
            self._last_seen_excel_mtime = self.excel_path.stat().st_mtime
        except OSError:
            return
        if excel_sync.has_excel_external_changes(DB, self.excel_path):
            ok, stats = self.sync_excel_import(interactive=False)
            if not ok and stats.get("locked"):
                self._last_seen_excel_mtime = None

    def sync_excel_export(self, silent=True):
        ok, msg = excel_sync.export_db_to_excel(DB, self.excel_path)
        if ok:
            self._excel_pending_export = False
            try:
                self._last_seen_excel_mtime = self.excel_path.stat().st_mtime
            except OSError:
                pass
            if hasattr(self, "cloud_sync") and hasattr(self.cloud_sync, "set_excel_status"):
                now_str = datetime.now().strftime("%H:%M:%S")
                self.cloud_sync.set_excel_status(f"✓ Synced to Excel at {now_str} ({msg})", "#059669")
        else:
            if "open/locked" in msg.lower():
                self._excel_pending_export = True
                if hasattr(self, "cloud_sync") and hasattr(self.cloud_sync, "set_excel_status"):
                    self.cloud_sync.set_excel_status(f"⏳ {msg}", "#d97706")
            elif not silent and hasattr(self, "cloud_sync") and hasattr(self.cloud_sync, "set_excel_status"):
                self.cloud_sync.set_excel_status(f"⚠️ {msg}", "#dc2626")
        return ok, msg

    def sync_excel_import(self, interactive=False):
        if self._excel_importing:
            return False, {"error": "Excel import already in progress."}
        self._excel_importing = True
        try:
            ok, stats = excel_sync.import_excel_to_db(DB, self.excel_path)
            if ok:
                try:
                    self._last_seen_excel_mtime = self.excel_path.stat().st_mtime
                except OSError:
                    pass
                total = stats.get("total_changes", 0)
                if total > 0:
                    self.refresh_all(skip_excel_export=True)
                    # Write back newly assigned IDs / recalculated totals if Excel is unlocked
                    self.sync_excel_export(silent=True)
                    if hasattr(self, "cloud_sync") and hasattr(self.cloud_sync, "set_excel_status"):
                        now_str = datetime.now().strftime("%H:%M:%S")
                        self.cloud_sync.set_excel_status(
                            f"✓ Imported {total} Excel change(s) at {now_str} "
                            f"(Products: {stats['products_inserted'] + stats['products_updated']}, "
                            f"Purchases: {stats['purchases_inserted'] + stats['purchases_updated']}, "
                            f"Sales: {stats['sales_inserted'] + stats['sales_updated']}, "
                            f"Collected: {stats['collected_inserted'] + stats['collected_updated']})",
                            "#059669",
                        )
                elif interactive and hasattr(self, "cloud_sync") and hasattr(self.cloud_sync, "set_excel_status"):
                    self.cloud_sync.set_excel_status("✓ Excel checked — database already up to date.", "#059669")
            else:
                if not stats.get("locked") and hasattr(self, "cloud_sync") and hasattr(self.cloud_sync, "set_excel_status"):
                    self.cloud_sync.set_excel_status(f"⚠️ {stats.get('error', 'Excel import failed')}", "#dc2626")
            return ok, stats
        finally:
            self._excel_importing = False

    def refresh_all(self, skip_excel_export=False):
        self.dashboard.refresh()
        self.sales.refresh()
        if hasattr(self, "collected_money"):
            self.collected_money.refresh()
        if hasattr(self, "stock_spending"):
            self.stock_spending.refresh()
        self.products.refresh()
        self.purchases.refresh()
        self.receipts.refresh()
        self.expenses.refresh()
        self.reports.refresh()
        self.loans.refresh()
        self.cloud_sync.refresh()
        if not skip_excel_export and not self._excel_importing and hasattr(self, "sync_excel_export"):
            self.sync_excel_export(silent=True)
        if hasattr(self, "update_center") and hasattr(self.update_center, "check_updates"):
            self.update_center.check_updates()
        if hasattr(self, "cloud_sync") and hasattr(self.cloud_sync, "async_auto_push"):
            self.cloud_sync.async_auto_push()

if __name__ == "__main__":
    init_db()
    bio_auth.init_local_users_table(DB)

    app = QApplication(sys.argv)
    setup_app_theme(app)

    # Set application icon
    app_icon_path = APP_DIR / "pwa" / "static" / "icons" / "logo.png"
    if not app_icon_path.exists():
        app_icon_path = APP_DIR / "data" / "logo_splash.png"
    if app_icon_path.exists():
        app.setWindowIcon(QIcon(str(app_icon_path)))

    # 1. Startup Splash Loading Screen (PowerPoint / Android Studio style)
    splash = NeemaSplashScreen()
    splash.show()
    app.processEvents()

    # Allow startup left-to-right progress line animation to complete while loading
    import time
    start_t = time.time()
    while time.time() - start_t < 1.3:
        app.processEvents()
        time.sleep(0.016)

    # 2. Loading complete -> Dissolve/close loading banner before showing Login page
    splash.close()
    app.processEvents()

    # 3. Local Authentication Dialog (Registration for first-time, Login for returning)
    auth = AuthDialog(db_path=DB)
    if auth.exec() != QDialog.Accepted:
        sys.exit(0)

    # 4. Open Main Application Window
    w = MainWindow()
    w.show()

    sys.exit(app.exec())
