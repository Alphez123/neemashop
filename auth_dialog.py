import sys
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QMessageBox, QApplication, QStackedWidget,
    QWidget, QScrollArea
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap

import bio_auth

if getattr(sys, "frozen", False):
    ROOT_DIR = Path(sys.executable).resolve().parent
    if not (ROOT_DIR / "pwa").exists() and hasattr(sys, "_MEIPASS"):
        ROOT_DIR = Path(sys._MEIPASS)
else:
    ROOT_DIR = Path(__file__).resolve().parent

LOGO_PATH = ROOT_DIR / "pwa" / "static" / "icons" / "logo.png"
if not LOGO_PATH.exists():
    LOGO_PATH = ROOT_DIR / "data" / "logo_splash.png"

class AuthDialog(QDialog):
    """
    Full-screen desktop authentication window supporting:
    - Returning user login (Username and Password)
    - First-time user registration (Username, Email, Password)
    - Full screen / maximized layout filling the laptop screen with a centered modern card
    """
    def __init__(self, db_path: Path, parent=None):
        super().__init__(parent)
        self.db_path = db_path
        self.authenticated_user = None

        self.setWindowTitle("Neema Shop — Security Login")
        # Standard window controls: Minimize, Maximize, Close
        self.setWindowFlags(Qt.Window | Qt.WindowMinMaxButtonsHint | Qt.WindowCloseButtonHint)
        self.setMinimumSize(800, 520)
        if LOGO_PATH.exists():
            self.setWindowIcon(QIcon(str(LOGO_PATH)))

        self.init_ui()
        # Open maximized to fill laptop screen
        self.showMaximized()

    def init_ui(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #f8fafc;
                font-family: 'Segoe UI', -apple-system, sans-serif;
            }
            QWidget#authContainer {
                background-color: #f8fafc;
            }
            QFrame#cardBox {
                background-color: #ffffff;
                border: 1.5px solid #e2e8f0;
                border-radius: 16px;
            }
            QFrame#cardBox QWidget {
                background-color: transparent;
            }
            QLabel#appTitle {
                font-size: 22px;
                font-weight: 800;
                color: #0f172a;
            }
            QLabel#appSubtitle {
                font-size: 12px;
                color: #64748b;
                font-weight: 500;
            }
            QLabel#formTitle {
                font-size: 15px;
                font-weight: 700;
                color: #1e293b;
            }
            QLabel#formSubtitle {
                font-size: 11px;
                color: #64748b;
            }
            QLineEdit {
                background-color: #f8fafc;
                border: 1.5px solid #cbd5e1;
                border-radius: 8px;
                padding: 10px 14px;
                font-size: 13px;
                color: #0f172a;
            }
            QLineEdit:focus {
                background-color: #ffffff;
                border: 1.5px solid #B51927;
            }
            QPushButton#primaryBtn {
                background-color: #B51927;
                color: #ffffff;
                font-weight: 700;
                font-size: 13px;
                border: none;
                border-radius: 8px;
                padding: 11px 18px;
            }
            QPushButton#primaryBtn:hover {
                background-color: #991520;
            }
            QPushButton#primaryBtn:pressed {
                background-color: #7E1019;
            }
            QPushButton#secondaryBtn {
                background-color: #ffffff;
                color: #334155;
                font-weight: 600;
                font-size: 12px;
                border: 1.5px solid #cbd5e1;
                border-radius: 8px;
                padding: 9px 14px;
            }
            QPushButton#secondaryBtn:hover {
                background-color: #f1f5f9;
                border-color: #94a3b8;
            }
            QLabel#footerText {
                font-size: 11px;
                color: #94a3b8;
            }
        """)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Scroll area guarantees zero clipping regardless of display scaling / resolution
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background-color: #f8fafc; border: none; }")

        container = QWidget()
        container.setObjectName("authContainer")
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(16, 20, 16, 20)
        
        # Center horizontally & vertically
        container_layout.addStretch(1)

        # Centered Login / Register Card (440px wide)
        self.card = QFrame()
        self.card.setObjectName("cardBox")
        self.card.setFixedWidth(440)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(26, 20, 26, 20)
        card_layout.setSpacing(12)

        # 1. Header with Logo & Brand
        header_layout = QVBoxLayout()
        header_layout.setAlignment(Qt.AlignCenter)
        header_layout.setSpacing(4)

        if LOGO_PATH.exists():
            logo_lbl = QLabel()
            logo_pix = QPixmap(str(LOGO_PATH)).scaled(56, 56, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            logo_lbl.setPixmap(logo_pix)
            logo_lbl.setAlignment(Qt.AlignCenter)
            header_layout.addWidget(logo_lbl)

        lbl_app = QLabel("Neema Shop")
        lbl_app.setObjectName("appTitle")
        lbl_app.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(lbl_app)

        lbl_sub = QLabel("Retail & Inventory Management System")
        lbl_sub.setObjectName("appSubtitle")
        lbl_sub.setAlignment(Qt.AlignCenter)
        header_layout.addWidget(lbl_sub)

        card_layout.addLayout(header_layout)

        # Subtle divider line
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setStyleSheet("border: none; background-color: #e2e8f0; max-height: 1px;")
        card_layout.addWidget(divider)

        # 2. Stacked View for Register vs Login
        self.stack = QStackedWidget()
        self.page_register = self.build_register_page()
        self.page_login = self.build_login_page()
        self.stack.addWidget(self.page_register)  # Index 0
        self.stack.addWidget(self.page_login)     # Index 1
        card_layout.addWidget(self.stack)

        # 3. Security Footer
        footer_layout = QVBoxLayout()
        footer_layout.setAlignment(Qt.AlignCenter)
        footer_layout.setSpacing(2)
        lbl_sec = QLabel("🔒 Local Device Authentication • SHA-256 Protected")
        lbl_sec.setObjectName("footerText")
        lbl_sec.setAlignment(Qt.AlignCenter)
        lbl_ver = QLabel("Neema Shop Desktop v1.0.0")
        lbl_ver.setObjectName("footerText")
        lbl_ver.setAlignment(Qt.AlignCenter)
        footer_layout.addWidget(lbl_sec)
        footer_layout.addWidget(lbl_ver)
        card_layout.addLayout(footer_layout)

        container_layout.addWidget(self.card, 0, Qt.AlignCenter)
        container_layout.addStretch(1)

        scroll.setWidget(container)
        root_layout.addWidget(scroll)

        # Determine initial page
        is_returning = bio_auth.has_registered_users(self.db_path)
        if is_returning:
            self.show_login_mode()
        else:
            self.show_register_mode()

    # ==================== LOGIN VIEW ====================
    def build_login_page(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(10)

        # Section Heading
        head_box = QVBoxLayout()
        head_box.setSpacing(2)
        self.lbl_login_title = QLabel("Sign In to Your Store")
        self.lbl_login_title.setObjectName("formTitle")
        self.lbl_login_sub = QLabel("Enter your local credentials to unlock Neema Shop:")
        self.lbl_login_sub.setObjectName("formSubtitle")
        head_box.addWidget(self.lbl_login_title)
        head_box.addWidget(self.lbl_login_sub)
        layout.addLayout(head_box)

        # Username Input
        self.login_user = QLineEdit()
        self.login_user.setPlaceholderText("👤  Username (e.g. alphez, manager)")
        self.login_user.returnPressed.connect(lambda: self.login_pass.setFocus())
        layout.addWidget(self.login_user)

        # Password Input
        self.login_pass = QLineEdit()
        self.login_pass.setPlaceholderText("🔒  Password")
        self.login_pass.setEchoMode(QLineEdit.Password)
        self.login_pass.returnPressed.connect(self.on_password_login)
        layout.addWidget(self.login_pass)

        # Login Button
        self.btn_login = QPushButton("🔑  Login to Neema Shop")
        self.btn_login.setObjectName("primaryBtn")
        self.btn_login.setCursor(Qt.PointingHandCursor)
        self.btn_login.clicked.connect(self.on_password_login)
        layout.addWidget(self.btn_login)

        # Switch to Register
        btn_switch = QPushButton("➕  Register New Local Account")
        btn_switch.setObjectName("secondaryBtn")
        btn_switch.setCursor(Qt.PointingHandCursor)
        btn_switch.clicked.connect(self.show_register_mode)
        layout.addWidget(btn_switch)

        return w

    # ==================== REGISTRATION VIEW ====================
    def build_register_page(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(8)

        # Section Heading
        head_box = QVBoxLayout()
        head_box.setSpacing(2)
        self.lbl_reg_title = QLabel("First-Time Administrator Setup")
        self.lbl_reg_title.setObjectName("formTitle")
        self.lbl_reg_sub = QLabel("Create a local administrator profile to secure this computer:")
        self.lbl_reg_sub.setObjectName("formSubtitle")
        head_box.addWidget(self.lbl_reg_title)
        head_box.addWidget(self.lbl_reg_sub)
        layout.addLayout(head_box)

        # Fields
        self.reg_user = QLineEdit()
        self.reg_user.setPlaceholderText("👤  Username (e.g. admin, manager)")
        layout.addWidget(self.reg_user)

        self.reg_email = QLineEdit()
        self.reg_email.setPlaceholderText("📧  Email Address")
        layout.addWidget(self.reg_email)

        self.reg_pass = QLineEdit()
        self.reg_pass.setPlaceholderText("🔒  Password (minimum 4 characters)")
        self.reg_pass.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.reg_pass)

        self.reg_confirm = QLineEdit()
        self.reg_confirm.setPlaceholderText("🔒  Confirm Password")
        self.reg_confirm.setEchoMode(QLineEdit.Password)
        self.reg_confirm.returnPressed.connect(self.on_register_click)
        layout.addWidget(self.reg_confirm)

        # Register Button
        self.btn_register = QPushButton("🚀  Register & Launch Neema Shop")
        self.btn_register.setObjectName("primaryBtn")
        self.btn_register.setCursor(Qt.PointingHandCursor)
        self.btn_register.clicked.connect(self.on_register_click)
        layout.addWidget(self.btn_register)

        # Back to Login
        btn_back = QPushButton("←  Back to Login")
        btn_back.setObjectName("secondaryBtn")
        btn_back.setCursor(Qt.PointingHandCursor)
        btn_back.clicked.connect(self.show_login_mode)
        layout.addWidget(btn_back)

        return w

    def show_register_mode(self):
        self.stack.setCurrentIndex(0)
        self.reg_user.setFocus()

    def show_login_mode(self):
        self.stack.setCurrentIndex(1)
        primary = bio_auth.get_primary_user(self.db_path)
        if primary:
            self.login_user.setText(primary["username"])
            self.login_pass.setFocus()
        else:
            self.login_user.setFocus()

    def on_password_login(self):
        u = self.login_user.text().strip()
        p = self.login_pass.text()
        if not u or not p:
            QMessageBox.warning(self, "Missing Credentials", "Please enter both username and password.")
            return

        ok, user_data = bio_auth.verify_local_password(self.db_path, u, p)
        if ok and user_data:
            self.authenticated_user = user_data
            self.accept()
        else:
            QMessageBox.critical(self, "Access Denied", "Incorrect username or password. Please try again.")
            self.login_pass.clear()
            self.login_pass.setFocus()

    def on_register_click(self):
        u = self.reg_user.text().strip()
        e = self.reg_email.text().strip()
        p = self.reg_pass.text()
        cp = self.reg_confirm.text()

        if not u:
            QMessageBox.warning(self, "Invalid Username", "Please enter a username.")
            return
        if not e or "@" not in e:
            QMessageBox.warning(self, "Invalid Email", "Please enter a valid email address.")
            return
        if len(p) < 4:
            QMessageBox.warning(self, "Weak Password", "Password must be at least 4 characters long.")
            return
        if p != cp:
            QMessageBox.warning(self, "Password Mismatch", "Passwords do not match. Please verify.")
            return

        ok, msg = bio_auth.register_local_user(self.db_path, u, e, p)
        if ok:
            QMessageBox.information(self, "Registered Successfully", f"Welcome, {u}! Your local account has been created.")
            self.authenticated_user = {"username": u, "email": e}
            self.accept()
        else:
            QMessageBox.critical(self, "Registration Error", msg)

    def reject(self):
        # Prevent accidental Esc key from closing the application
        pass

    def closeEvent(self, event):
        super().reject()
        event.accept()
