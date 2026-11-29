import sys
from pathlib import Path
from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtGui import QPixmap, QPainter, QColor, QGuiApplication, QPainterPath
from PySide6.QtCore import Qt, QTimer, QRect, QPointF

if getattr(sys, "frozen", False):
    ROOT_DIR = Path(sys.executable).resolve().parent
    if not (ROOT_DIR / "data").exists() and hasattr(sys, "_MEIPASS"):
        ROOT_DIR = Path(sys._MEIPASS)
else:
    ROOT_DIR = Path(__file__).resolve().parent

SPLASH_IMG = ROOT_DIR / "data" / "logo_splash.png"
FALLBACK_IMG = ROOT_DIR / "pwa" / "static" / "icons" / "logo.png"

class NeemaSplashScreen(QWidget):
    """
    Hovering 360x360 splash screen with a clean white background card
    and three animated loading dots in brand maroon (#B51927).
    """
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.SplashScreen)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        # 360px x 360px compact size
        self.SPLASH_SIZE = 360
        self.setFixedSize(self.SPLASH_SIZE, self.SPLASH_SIZE)

        # Center on laptop screen
        screen = QGuiApplication.primaryScreen()
        if screen:
            screen_geo = screen.geometry()
            x = (screen_geo.width() - self.SPLASH_SIZE) // 2
            y = (screen_geo.height() - self.SPLASH_SIZE) // 2
            self.move(x, y)

        # Load white-background logo image scaled cleanly for 360x360
        img_path = str(SPLASH_IMG if SPLASH_IMG.exists() else FALLBACK_IMG)
        self.pixmap = QPixmap(img_path)
        if self.pixmap.isNull():
            self.pixmap = QPixmap(self.SPLASH_SIZE, self.SPLASH_SIZE)
            self.pixmap.fill(QColor(255, 255, 255))
        else:
            self.pixmap = self.pixmap.scaled(self.SPLASH_SIZE, self.SPLASH_SIZE, Qt.KeepAspectRatio, Qt.SmoothTransformation)

        self.status_text = "Initializing Neema Shop..."
        
        # Three animated loading dots state
        self.dot_phase = 0
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self._animate_dots)
        self.anim_timer.start(180)  # Pulse every 180ms

    def _animate_dots(self):
        self.dot_phase = (self.dot_phase + 1) % 3
        self.update()

    def set_status(self, text: str):
        self.status_text = text
        self.update()
        QApplication.processEvents()

    def closeEvent(self, event):
        if hasattr(self, "anim_timer") and self.anim_timer.isActive():
            self.anim_timer.stop()
        super().closeEvent(event)

    def finish(self, target_window=None):
        if hasattr(self, "anim_timer") and self.anim_timer.isActive():
            self.anim_timer.stop()
        self.close()
        if target_window:
            target_window.show()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        # 1. Draw crisp white background card with smooth rounded corners
        card_rect = QRect(4, 4, self.width() - 8, self.height() - 8)
        painter.setBrush(QColor(255, 255, 255))
        painter.setPen(QColor(226, 232, 240))  # Subtle slate-200 border
        painter.drawRoundedRect(card_rect, 16, 16)

        # 2. Clip painter to card so logo fits seamlessly inside
        clip_path = QPainterPath()
        clip_path.addRoundedRect(card_rect, 16, 16)
        painter.setClipPath(clip_path)

        # 3. Draw white-background logo in center
        if not self.pixmap.isNull():
            px = (self.width() - self.pixmap.width()) // 2
            py = (self.height() - self.pixmap.height()) // 2 - 8
            painter.drawPixmap(px, py, self.pixmap)

        painter.setClipping(False)

        # 4. Three loading dots at the bottom in #B51927
        painter.setPen(Qt.NoPen)
        brand_color = QColor("#B51927")
        center_x = self.width() // 2  # 180
        base_y = 322
        dot_spacing = 20

        dot_centers = [
            center_x - dot_spacing,  # 160
            center_x,                # 180
            center_x + dot_spacing   # 200
        ]

        for i, cx in enumerate(dot_centers):
            if i == self.dot_phase:
                # Active pulsing dot
                col = QColor(brand_color)
                col.setAlpha(255)
                painter.setBrush(col)
                # Subtle 2px lift when active
                painter.drawEllipse(QPointF(cx, base_y - 2), 5.5, 5.5)
            else:
                # Inactive / soft dot
                col = QColor(brand_color)
                col.setAlpha(75)
                painter.setBrush(col)
                painter.drawEllipse(QPointF(cx, base_y), 4.2, 4.2)
