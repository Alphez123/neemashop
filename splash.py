import sys
import time
from pathlib import Path
from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtGui import QPixmap, QPainter, QColor, QGuiApplication, QPainterPath, QLinearGradient
from PySide6.QtCore import Qt, QTimer, QRect, QRectF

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
    and a smooth left-to-right loading progress line in brand maroon (#B51927).
    """
    def __init__(self, duration_sec: float = 1.2):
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

        # Left-to-right smooth progress line state
        self._duration_sec = max(0.2, float(duration_sec))
        self._start_time = time.monotonic()
        self.progress = 0.0
        self._manual_progress = False

        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self._animate_progress)
        self.anim_timer.start(16)  # ~60fps smooth fill

    def _animate_progress(self):
        if self._manual_progress:
            return
        elapsed = time.monotonic() - self._start_time
        t = min(1.0, max(0.0, elapsed / self._duration_sec))
        # Smooth ease-out-cubic curve so the bar glides naturally left-to-right
        self.progress = 1.0 - pow(1.0 - t, 3)
        self.update()

    def set_progress(self, value: float):
        """Sets explicit progress between 0.0 and 1.0."""
        self._manual_progress = True
        self.progress = min(1.0, max(0.0, float(value)))
        self.update()
        QApplication.processEvents()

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

        # 4. Left-to-right loading progress line at the bottom in #B51927
        painter.setPen(Qt.NoPen)
        bar_width = 220.0
        bar_height = 5.5
        bar_x = (self.width() - bar_width) / 2.0
        bar_y = 320.0
        radius = bar_height / 2.0

        track_rect = QRectF(bar_x, bar_y, bar_width, bar_height)
        track_path = QPainterPath()
        track_path.addRoundedRect(track_rect, radius, radius)

        # Soft rose/maroon track background
        painter.setBrush(QColor(181, 25, 39, 42))
        painter.drawPath(track_path)

        # Active filling line from left to right
        fill_w = bar_width * max(0.0, min(1.0, self.progress))
        if fill_w > 0.5:
            painter.save()
            painter.setClipPath(track_path)
            fill_rect = QRectF(bar_x, bar_y, fill_w, bar_height)
            grad = QLinearGradient(bar_x, bar_y, bar_x + bar_width, bar_y)
            grad.setColorAt(0.0, QColor("#9E1320"))
            grad.setColorAt(0.65, QColor("#B51927"))
            grad.setColorAt(1.0, QColor("#D42636"))
            painter.setBrush(grad)
            painter.drawRoundedRect(fill_rect, radius, radius)
            painter.restore()
