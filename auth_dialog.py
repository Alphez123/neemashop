import sys
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QMessageBox, QApplication, QStackedWidget,
    QWidget, QScrollArea, QSizePolicy, QGraphicsDropShadowEffect, QMenu
)
from PySide6.QtCore import Qt, QRectF, QPointF, QPoint, QSize, QEvent
from PySide6.QtGui import (
    QIcon, QPixmap, QImage, QPainter, QPainterPath, QColor,
    QPen, QLinearGradient, QRadialGradient, QFont, QAction
)

import bio_auth
import app_config
from update_center import UpdateCenter

if getattr(sys, "frozen", False):
    ROOT_DIR = Path(sys.executable).resolve().parent
    if not (ROOT_DIR / "pwa").exists() and hasattr(sys, "_MEIPASS"):
        ROOT_DIR = Path(sys._MEIPASS)
else:
    ROOT_DIR = Path(__file__).resolve().parent

LOGO_PATH = ROOT_DIR / "pwa" / "static" / "icons" / "logo.png"
if not LOGO_PATH.exists():
    LOGO_PATH = ROOT_DIR / "data" / "logo_splash.png"


# ==================== BRANDED VECTOR ICON & LOGO HELPERS ====================

def draw_vector_icon(painter: QPainter, icon_name: str, rect: QRectF, color: QColor, stroke_width: float = 1.8):
    """Draws crisp scalable vector line/fill icons matching the login UI mockup."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing)
    pen = QPen(color, stroke_width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)

    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()

    if icon_name == "cart":
        # Shopping cart vector
        path = QPainterPath()
        path.moveTo(x + w * 0.12, y + h * 0.22)
        path.lineTo(x + w * 0.26, y + h * 0.22)
        path.lineTo(x + w * 0.36, y + h * 0.65)
        path.lineTo(x + w * 0.78, y + h * 0.65)
        path.lineTo(x + w * 0.87, y + h * 0.34)
        path.lineTo(x + w * 0.29, y + h * 0.34)
        painter.drawPath(path)
        painter.setBrush(color)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(x + w * 0.41, y + h * 0.80), w * 0.065, h * 0.065)
        painter.drawEllipse(QPointF(x + w * 0.72, y + h * 0.80), w * 0.065, h * 0.065)

    elif icon_name == "shield_check":
        # Shield outline filled with check cutout or solid white shield + dark check
        shield = QPainterPath()
        shield.moveTo(x + w * 0.50, y + h * 0.12)
        shield.lineTo(x + w * 0.82, y + h * 0.25)
        shield.lineTo(x + w * 0.82, y + h * 0.52)
        shield.cubicTo(
            x + w * 0.82, y + h * 0.74,
            x + w * 0.58, y + h * 0.86,
            x + w * 0.50, y + h * 0.90
        )
        shield.cubicTo(
            x + w * 0.42, y + h * 0.86,
            x + w * 0.18, y + h * 0.74,
            x + w * 0.18, y + h * 0.52
        )
        shield.lineTo(x + w * 0.18, y + h * 0.25)
        shield.closeSubpath()
        painter.setBrush(color)
        painter.setPen(Qt.NoPen)
        painter.drawPath(shield)
        # Inner checkmark in deep crimson
        chk_pen = QPen(QColor("#6E0914"), max(1.6, stroke_width * 1.15), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(chk_pen)
        painter.setBrush(Qt.NoBrush)
        chk = QPainterPath()
        chk.moveTo(x + w * 0.35, y + h * 0.52)
        chk.lineTo(x + w * 0.46, y + h * 0.63)
        chk.lineTo(x + w * 0.67, y + h * 0.40)
        painter.drawPath(chk)

    elif icon_name == "headset":
        # Support headphones + mic arc
        arc = QPainterPath()
        arc.moveTo(x + w * 0.20, y + h * 0.54)
        arc.cubicTo(x + w * 0.20, y + h * 0.16, x + w * 0.80, y + h * 0.16, x + w * 0.80, y + h * 0.54)
        painter.drawPath(arc)
        painter.setBrush(color)
        painter.drawRoundedRect(QRectF(x + w * 0.16, y + h * 0.48, w * 0.14, h * 0.26), 2.5, 2.5)
        painter.drawRoundedRect(QRectF(x + w * 0.70, y + h * 0.48, w * 0.14, h * 0.26), 2.5, 2.5)
        mic = QPainterPath()
        mic.moveTo(x + w * 0.78, y + h * 0.74)
        mic.quadTo(x + w * 0.76, y + h * 0.87, x + w * 0.53, y + h * 0.87)
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(mic)

    elif icon_name == "user":
        painter.setBrush(color)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(x + w * 0.50, y + h * 0.32), w * 0.18, h * 0.18)
        body = QPainterPath()
        body.moveTo(x + w * 0.18, y + h * 0.85)
        body.cubicTo(x + w * 0.18, y + h * 0.56, x + w * 0.82, y + h * 0.56, x + w * 0.82, y + h * 0.85)
        body.closeSubpath()
        painter.drawPath(body)

    elif icon_name == "plus":
        p = QPen(color, max(1.8, stroke_width), Qt.SolidLine, Qt.RoundCap)
        painter.setPen(p)
        painter.drawLine(QPointF(x + w * 0.50, y + h * 0.22), QPointF(x + w * 0.50, y + h * 0.78))
        painter.drawLine(QPointF(x + w * 0.22, y + h * 0.50), QPointF(x + w * 0.78, y + h * 0.50))

    elif icon_name == "mail":
        env = QRectF(x + w * 0.14, y + h * 0.24, w * 0.72, h * 0.52)
        painter.drawRoundedRect(env, 2.2, 2.2)
        flap = QPainterPath()
        flap.moveTo(x + w * 0.16, y + h * 0.27)
        flap.lineTo(x + w * 0.50, y + h * 0.54)
        flap.lineTo(x + w * 0.84, y + h * 0.27)
        painter.drawPath(flap)

    elif icon_name == "lock":
        # Shackle
        shackle = QPainterPath()
        shackle.moveTo(x + w * 0.32, y + h * 0.45)
        shackle.lineTo(x + w * 0.32, y + h * 0.32)
        shackle.cubicTo(x + w * 0.32, y + h * 0.13, x + w * 0.68, y + h * 0.13, x + w * 0.68, y + h * 0.32)
        shackle.lineTo(x + w * 0.68, y + h * 0.45)
        painter.drawPath(shackle)
        # Body
        painter.setBrush(color)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(QRectF(x + w * 0.22, y + h * 0.44, w * 0.56, h * 0.42), 2.5, 2.5)
        # Keyhole dot
        painter.setBrush(QColor("#F3F4F6") if color.lightness() < 180 else QColor("#7B0714"))
        painter.drawEllipse(QPointF(x + w * 0.50, y + h * 0.64), w * 0.06, h * 0.07)

    elif icon_name == "lock_solid_crimson":
        shackle = QPainterPath()
        shackle.moveTo(x + w * 0.33, y + h * 0.45)
        shackle.lineTo(x + w * 0.33, y + h * 0.32)
        shackle.cubicTo(x + w * 0.33, y + h * 0.14, x + w * 0.67, y + h * 0.14, x + w * 0.67, y + h * 0.32)
        shackle.lineTo(x + w * 0.67, y + h * 0.45)
        painter.setPen(QPen(color, 1.5, Qt.SolidLine, Qt.RoundCap))
        painter.drawPath(shackle)
        painter.setBrush(color)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(QRectF(x + w * 0.22, y + h * 0.44, w * 0.56, h * 0.42), 2.2, 2.2)

    elif icon_name in ("eye", "eye_off"):
        eye_top = QPainterPath()
        eye_top.moveTo(x + w * 0.12, y + h * 0.50)
        eye_top.cubicTo(x + w * 0.30, y + h * 0.22, x + w * 0.70, y + h * 0.22, x + w * 0.88, y + h * 0.50)
        eye_top.cubicTo(x + w * 0.70, y + h * 0.78, x + w * 0.30, y + h * 0.78, x + w * 0.12, y + h * 0.50)
        painter.drawPath(eye_top)
        painter.drawEllipse(QPointF(x + w * 0.50, y + h * 0.50), w * 0.12, h * 0.12)
        if icon_name == "eye_off":
            painter.drawLine(QPointF(x + w * 0.20, y + h * 0.20), QPointF(x + w * 0.80, y + h * 0.80))

    elif icon_name == "login_arrow":
        # Bracket box on right + arrow entering from left
        box = QPainterPath()
        box.moveTo(x + w * 0.48, y + h * 0.20)
        box.lineTo(x + w * 0.80, y + h * 0.20)
        box.lineTo(x + w * 0.80, y + h * 0.80)
        box.lineTo(x + w * 0.48, y + h * 0.80)
        painter.drawPath(box)
        painter.drawLine(QPointF(x + w * 0.16, y + h * 0.50), QPointF(x + w * 0.62, y + h * 0.50))
        arr = QPainterPath()
        arr.moveTo(x + w * 0.45, y + h * 0.34)
        arr.lineTo(x + w * 0.63, y + h * 0.50)
        arr.lineTo(x + w * 0.45, y + h * 0.66)
        painter.drawPath(arr)

    elif icon_name == "hamburger":
        # Three horizontal rounded menu lines
        line_pen = QPen(color, max(2.0, stroke_width), Qt.SolidLine, Qt.RoundCap)
        painter.setPen(line_pen)
        for fy in (0.27, 0.50, 0.73):
            painter.drawLine(QPointF(x + w * 0.16, y + h * fy), QPointF(x + w * 0.84, y + h * fy))

    elif icon_name == "refresh":
        # Circular arrows refresh/update icon
        arc_rect = QRectF(x + w * 0.18, y + h * 0.18, w * 0.64, h * 0.64)
        painter.drawArc(arc_rect, 35 * 16, 265 * 16)
        # Arrowhead at top-right arc tip
        ah = QPainterPath()
        ah.moveTo(x + w * 0.68, y + h * 0.16)
        ah.lineTo(x + w * 0.83, y + h * 0.27)
        ah.lineTo(x + w * 0.67, y + h * 0.34)
        painter.drawPath(ah)

    painter.restore()


def make_icon_pixmap(icon_name: str, size: int, color: QColor, stroke_width: float = 1.8) -> QPixmap:
    """Renders a high-DPI sharp QIcon/QPixmap from vector geometry."""
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    draw_vector_icon(p, icon_name, QRectF(0, 0, size, size), color, stroke_width)
    p.end()
    return pm


def load_brand_logos() -> tuple[QPixmap, QPixmap]:
    """
    Returns tightly-cropped (color_logo_pixmap, white_on_crimson_logo_pixmap) from logo.png.
    Uses pure Qt QImage bit manipulation so no extra build packages are required.
    """
    if not LOGO_PATH.exists():
        return QPixmap(), QPixmap()

    src = QImage(str(LOGO_PATH)).convertToFormat(QImage.Format_RGBA8888)
    w, h = src.width(), src.height()
    if w <= 0 or h <= 0:
        return QPixmap(), QPixmap()

    # Tight content crop (strip generous outer white margin from 859x859 icon)
    # Content sits cleanly inside proportional margins (~9%, 18%, 82%, 64%)
    raw = bytes(src.constBits())
    min_x, min_y = w, h
    max_x, max_y = 0, 0
    stride = w * 4
    # Sample every 2px for instantaneous bbox lookup
    for yy in range(0, h, 2):
        row_off = yy * stride
        for xx in range(0, w, 2):
            off = row_off + xx * 4
            r, g, b, a = raw[off], raw[off + 1], raw[off + 2], raw[off + 3]
            if a > 25 and (r < 244 or g < 244 or b < 244):
                if xx < min_x:
                    min_x = xx
                if xx > max_x:
                    max_x = xx
                if yy < min_y:
                    min_y = yy
                if yy > max_y:
                    max_y = yy

    if max_x <= min_x or max_y <= min_y:
        cropped = src
    else:
        pad = 6
        cx0 = max(0, min_x - pad)
        cy0 = max(0, min_y - pad)
        cx1 = min(w - 1, max_x + pad)
        cy1 = min(h - 1, max_y + pad)
        cropped = src.copy(cx0, cy0, cx1 - cx0 + 1, cy1 - cy0 + 1)

    # 1. Clean transparent-background color logo (for white card header)
    color_img = cropped.copy()
    cbuf = bytearray(color_img.constBits())
    for i in range(0, len(cbuf), 4):
        r, g, b, a = cbuf[i], cbuf[i + 1], cbuf[i + 2], cbuf[i + 3]
        if a > 0 and r >= 246 and g >= 246 and b >= 246:
            cbuf[i + 3] = 0
    color_out = QImage(bytes(cbuf), color_img.width(), color_img.height(), color_img.bytesPerLine(), QImage.Format_RGBA8888).copy()

    # 2. Pure white logo on transparent background (for dark crimson left hero panel)
    # Dark maroon / red ink becomes crisp white; white background & white 'SHOP' letters become transparent!
    white_img = cropped.copy()
    wbuf = bytearray(white_img.constBits())
    for i in range(0, len(wbuf), 4):
        r, g, b, a = wbuf[i], wbuf[i + 1], wbuf[i + 2], wbuf[i + 3]
        if a == 0:
            continue
        gb_avg = (g + b) >> 1
        if gb_avg >= 238:
            # Outer white canvas, awning white stripes, and 'SHOP' text cutout
            alpha = 0
        else:
            # Dark maroon strokes (gb ~15) -> 255; bright red awning stripes (gb ~55) -> slightly translucent white
            strength = int((242 - gb_avg) * 1.45)
            alpha = min(255, max(0, strength))
        wbuf[i] = 255
        wbuf[i + 1] = 255
        wbuf[i + 2] = 255
        wbuf[i + 3] = (alpha * a) // 255
    white_out = QImage(bytes(wbuf), white_img.width(), white_img.height(), white_img.bytesPerLine(), QImage.Format_RGBA8888).copy()

    return QPixmap.fromImage(color_out), QPixmap.fromImage(white_out)


# ==================== CUSTOM UI WIDGETS ====================

class VectorIconWidget(QWidget):
    """Paints a vector icon cleanly centered inside its bounds."""
    def __init__(self, icon_name: str, color: QColor, icon_size: int = 16, stroke_width: float = 1.8, parent=None):
        super().__init__(parent)
        self.icon_name = icon_name
        self.color = color
        self.icon_size = icon_size
        self.stroke_width = stroke_width
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        painter = QPainter(self)
        s = float(self.icon_size)
        rx = (self.width() - s) / 2.0
        ry = (self.height() - s) / 2.0
        draw_vector_icon(painter, self.icon_name, QRectF(rx, ry, s, s), self.color, self.stroke_width)


class HeroFeatureRow(QWidget):
    """Left hero highlight row: soft translucent crimson circular icon badge + bold title & muted subtitle."""
    def __init__(self, icon_name: str, title: str, subtitle: str, parent=None):
        super().__init__(parent)
        self.icon_name = icon_name
        self.setAttribute(Qt.WA_TranslucentBackground)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        badge = _CircleIconBadge(icon_name, size=42, parent=self)
        layout.addWidget(badge, 0, Qt.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(1)
        text_col.setAlignment(Qt.AlignVCenter)

        t = QLabel(title)
        t.setStyleSheet("font-size: 13.5px; font-weight: 700; color: #FFFFFF; background: transparent;")
        s = QLabel(subtitle)
        s.setStyleSheet("font-size: 11.5px; font-weight: 400; color: rgba(253, 224, 228, 0.86); background: transparent;")
        text_col.addWidget(t)
        text_col.addWidget(s)
        layout.addLayout(text_col, 1)


class _CircleIconBadge(QWidget):
    def __init__(self, icon_name: str, size: int = 42, parent=None):
        super().__init__(parent)
        self.icon_name = icon_name
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(1, 1, self.width() - 2, self.height() - 2)
        p.setBrush(QColor(255, 255, 255, 34))
        p.setPen(QPen(QColor(255, 255, 255, 42), 1.0))
        p.drawEllipse(r)

        icon_dim = self.width() * 0.48
        ix = (self.width() - icon_dim) / 2.0
        iy = (self.height() - icon_dim) / 2.0
        draw_vector_icon(p, self.icon_name, QRectF(ix, iy, icon_dim, icon_dim), QColor("#FFFFFF"), 1.8)


class IconInputField(QFrame):
    """
    Single clean outer rounded boundary matching the uploaded login mockup:
    - Outer rounded frame (#FFFFFF, 1.4px solid #DFE3EA, radius 10px; turns #7B0714 on focus)
    - Left 30x30 grey rounded-square icon badge (#F1F3F5)
    - Borderless QLineEdit seamlessly inside
    - Optional clickable eye toggle on the right for password inputs
    """
    def __init__(self, icon_name: str, placeholder: str = "", is_password: bool = False, parent=None):
        super().__init__(parent)
        self.setFixedHeight(44)
        self._is_focused = False
        self._apply_border_style(False)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(7, 5, 8, 5)
        layout.setSpacing(10)

        # Left icon pill box (#F1F3F5)
        icon_box = QFrame()
        icon_box.setFixedSize(30, 30)
        icon_box.setStyleSheet("QFrame { background-color: #F1F2F4; border: none; border-radius: 7px; }")
        ib_layout = QHBoxLayout(icon_box)
        ib_layout.setContentsMargins(0, 0, 0, 0)
        ib_layout.addWidget(VectorIconWidget(icon_name, QColor("#5F6773"), icon_size=15, stroke_width=1.7))
        layout.addWidget(icon_box, 0, Qt.AlignVCenter)

        # Borderless inner QLineEdit
        self.line_edit = QLineEdit()
        self.line_edit.setPlaceholderText(placeholder)
        self.line_edit.setFrame(False)
        self.line_edit.setStyleSheet("""
            QLineEdit {
                background: transparent;
                border: none;
                padding: 0px;
                font-size: 13.5px;
                color: #1F2937;
                font-weight: 500;
            }
        """)
        self.line_edit.installEventFilter(self)
        layout.addWidget(self.line_edit, 1)

        # Optional password eye toggle
        self.eye_btn = None
        if is_password:
            self.line_edit.setEchoMode(QLineEdit.Password)
            self._pwd_visible = False
            self.eye_btn = QPushButton()
            self.eye_btn.setFixedSize(28, 28)
            self.eye_btn.setCursor(Qt.PointingHandCursor)
            self.eye_btn.setFocusPolicy(Qt.NoFocus)
            self.eye_btn.setStyleSheet("""
                QPushButton {
                    background: transparent;
                    border: none;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background-color: #F3F4F6;
                }
            """)
            self._update_eye_icon()
            self.eye_btn.clicked.connect(self._toggle_password_visibility)
            layout.addWidget(self.eye_btn, 0, Qt.AlignVCenter)

    def _update_eye_icon(self):
        if self.eye_btn:
            name = "eye" if self._pwd_visible else "eye_off"
            pm = make_icon_pixmap(name, 16, QColor("#6B7280"), 1.6)
            self.eye_btn.setIcon(QIcon(pm))
            self.eye_btn.setIconSize(QSize(16, 16))

    def _toggle_password_visibility(self):
        self._pwd_visible = not self._pwd_visible
        self.line_edit.setEchoMode(QLineEdit.Normal if self._pwd_visible else QLineEdit.Password)
        self._update_eye_icon()

    def _apply_border_style(self, focused: bool):
        border_col = "#7B0714" if focused else "#E1E4EA"
        bg_col = "#FFFFFF" if focused else "#FCFCFD"
        self.setStyleSheet(f"""
            IconInputField {{
                background-color: {bg_col};
                border: 1.4px solid {border_col};
                border-radius: 10px;
            }}
        """)

    def eventFilter(self, obj, event):
        if obj is self.line_edit:
            if event.type() == QEvent.FocusIn:
                self._apply_border_style(True)
            elif event.type() == QEvent.FocusOut:
                self._apply_border_style(False)
        return super().eventFilter(obj, event)

    # Proxy helpers for drop-in convenience
    def text(self) -> str:
        return self.line_edit.text()

    def setText(self, val: str):
        self.line_edit.setText(val)

    def clear(self):
        self.line_edit.clear()

    def setFocus(self):
        self.line_edit.setFocus()

    @property
    def returnPressed(self):
        return self.line_edit.returnPressed


class AuthBackgroundCanvas(QWidget):
    """
    Full-window painted canvas matching the exact curved split aesthetic:
    - Left ~42% deep crimson panel with store-shelf depth glow and organic multi-layer S-wave boundary
    - Right ~58% soft blush rose-white background with translucent geometric accents and bottom-right crimson wave
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._corner_widget = None

    def set_corner_widget(self, widget: QWidget):
        """Pins a floating corner widget (such as the top-right 3-line menu button) cleanly."""
        self._corner_widget = widget
        widget.setParent(self)
        self._position_corner_widget()
        widget.raise_()
        widget.show()

    def _position_corner_widget(self):
        if self._corner_widget:
            margin_right = 24
            margin_top = 18
            x = max(8, self.width() - self._corner_widget.width() - margin_right)
            self._corner_widget.move(x, margin_top)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position_corner_widget()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = float(self.width())
        h = float(self.height())
        if w <= 0 or h <= 0:
            return

        # 1. Right Light Blush-White Base Gradient
        bg_grad = QLinearGradient(w * 0.35, 0, w, h)
        bg_grad.setColorAt(0.0, QColor("#FFF9FA"))
        bg_grad.setColorAt(0.55, QColor("#FDF1F3"))
        bg_grad.setColorAt(1.0, QColor("#FAE4E8"))
        p.fillRect(0, 0, int(w), int(h), bg_grad)

        # 2. Subtle translucent geometric circles & diagonal bands on light side
        p.setPen(Qt.NoPen)
        # Soft diagonal white-rose sheen band
        diag = QPainterPath()
        diag.moveTo(w * 0.38, 0)
        diag.lineTo(w * 0.56, 0)
        diag.lineTo(w * 0.85, h)
        diag.lineTo(w * 0.42, h)
        diag.closeSubpath()
        p.setBrush(QColor(255, 255, 255, 115))
        p.drawPath(diag)

        # Faint blush circle peeking top-right
        p.setBrush(QColor(246, 206, 214, 72))
        p.drawEllipse(QPointF(w * 0.99, h * 0.24), h * 0.27, h * 0.27)

        # Second softer blush arc mid-right
        p.setBrush(QColor(249, 224, 229, 85))
        p.drawEllipse(QPointF(w * 0.94, h * 0.58), h * 0.32, h * 0.32)

        # 3. Outer Lighter Crimson S-Curve Border Ribbon (behind main crimson split)
        outer_curve = QPainterPath()
        outer_curve.moveTo(0, 0)
        outer_curve.lineTo(w * 0.405, 0)
        outer_curve.cubicTo(
            w * 0.470, h * 0.26,
            w * 0.455, h * 0.58,
            w * 0.320, h
        )
        outer_curve.lineTo(0, h)
        outer_curve.closeSubpath()

        ribbon_grad = QLinearGradient(w * 0.25, 0, w * 0.48, h)
        ribbon_grad.setColorAt(0.0, QColor("#8F0D1D"))
        ribbon_grad.setColorAt(0.5, QColor("#A61224"))
        ribbon_grad.setColorAt(1.0, QColor("#7E0B18"))
        p.setBrush(ribbon_grad)
        p.drawPath(outer_curve)

        # 4. Main Deep Crimson Left Hero Panel S-Curve
        inner_curve = QPainterPath()
        inner_curve.moveTo(0, 0)
        inner_curve.lineTo(w * 0.365, 0)
        inner_curve.cubicTo(
            w * 0.445, h * 0.27,
            w * 0.420, h * 0.60,
            w * 0.272, h
        )
        inner_curve.lineTo(0, h)
        inner_curve.closeSubpath()

        crimson_grad = QLinearGradient(0, 0, w * 0.42, h)
        crimson_grad.setColorAt(0.0, QColor("#53030B"))
        crimson_grad.setColorAt(0.42, QColor("#6F0915"))
        crimson_grad.setColorAt(1.0, QColor("#3D0208"))
        p.setBrush(crimson_grad)
        p.drawPath(inner_curve)

        # Clip inside main crimson panel for subtle atmospheric depth & bottom-left waves
        p.save()
        p.setClipPath(inner_curve)

        # Radial ambient highlight glow behind Welcome text
        glow = QRadialGradient(QPointF(w * 0.20, h * 0.42), h * 0.50)
        glow.setColorAt(0.0, QColor(175, 24, 42, 72))
        glow.setColorAt(0.65, QColor(115, 10, 22, 22))
        glow.setColorAt(1.0, QColor(65, 4, 10, 0))
        p.setBrush(glow)
        p.drawRect(0, 0, int(w * 0.5), int(h))

        # Subtle soft diagonal ambient depth sheen (organic retail warmth, no harsh grid lines)
        sheen = QPainterPath()
        sheen.moveTo(0, h * 0.14)
        sheen.cubicTo(w * 0.16, h * 0.26, w * 0.28, h * 0.18, w * 0.44, h * 0.34)
        sheen.lineTo(w * 0.44, h * 0.72)
        sheen.cubicTo(w * 0.25, h * 0.58, w * 0.12, h * 0.68, 0, h * 0.54)
        sheen.closeSubpath()
        p.setBrush(QColor(255, 255, 255, 9))
        p.drawPath(sheen)

        # Bottom-left sweeping crimson waves
        bl_wave1 = QPainterPath()
        bl_wave1.moveTo(0, h * 0.89)
        bl_wave1.cubicTo(w * 0.11, h * 0.84, w * 0.21, h * 0.96, w * 0.34, h * 0.91)
        bl_wave1.lineTo(w * 0.34, h)
        bl_wave1.lineTo(0, h)
        bl_wave1.closeSubpath()
        p.setBrush(QColor(175, 24, 40, 88))
        p.drawPath(bl_wave1)

        bl_wave2 = QPainterPath()
        bl_wave2.moveTo(0, h * 0.93)
        bl_wave2.cubicTo(w * 0.14, h * 0.89, w * 0.22, h * 0.98, w * 0.33, h * 0.95)
        bl_wave2.lineTo(w * 0.33, h)
        bl_wave2.lineTo(0, h)
        bl_wave2.closeSubpath()
        p.setBrush(QColor(122, 11, 24, 130))
        p.drawPath(bl_wave2)

        p.restore()

        # 5. Bottom-Right Corner Sweeping Crimson Waves
        br_wave_back = QPainterPath()
        br_wave_back.moveTo(w * 0.785, h)
        br_wave_back.cubicTo(w * 0.845, h * 0.96, w * 0.875, h * 0.82, w, h * 0.775)
        br_wave_back.lineTo(w, h)
        br_wave_back.closeSubpath()
        p.setBrush(QColor("#A31524"))
        p.drawPath(br_wave_back)

        br_wave_front = QPainterPath()
        br_wave_front.moveTo(w * 0.840, h)
        br_wave_front.cubicTo(w * 0.895, h * 0.96, w * 0.925, h * 0.855, w, h * 0.825)
        br_wave_front.lineTo(w, h)
        br_wave_front.closeSubpath()
        br_grad = QLinearGradient(w * 0.84, h, w, h * 0.82)
        br_grad.setColorAt(0.0, QColor("#630711"))
        br_grad.setColorAt(1.0, QColor("#820C19"))
        p.setBrush(br_grad)
        p.drawPath(br_wave_front)


# ==================== CHECK FOR UPDATES POPOUT WINDOW ====================

class UpdatePopupDialog(QDialog):
    """
    Modal popout window accessible from the login page's 3-line menu
    so administrators can check and apply updates even before signing in.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Neema Shop — Check for Updates")
        self.setModal(True)
        self.resize(700, 700)
        self.setMinimumSize(560, 520)
        if LOGO_PATH.exists():
            self.setWindowIcon(QIcon(str(LOGO_PATH)))

        self.setStyleSheet("""
            QDialog {
                background-color: #F8FAFC;
                font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
            }
            QFrame#popupHdr {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #53030B, stop:0.55 #7B0714, stop:1 #960D1D);
                border: none;
            }
            QFrame#popupFooter {
                background-color: #FFFFFF;
                border-top: 1px solid #E2E8F0;
            }
            QPushButton#secondaryBtn {
                background-color: #FFFFFF;
                color: #334155;
                font-weight: 600;
                font-size: 12.5px;
                border: 1.4px solid #CBD5E1;
                border-radius: 8px;
                padding: 8px 16px;
            }
            QPushButton#secondaryBtn:hover {
                background-color: #FFF5F6;
                border-color: #7B0714;
                color: #7B0714;
            }
            QPushButton#closePopupBtn {
                background-color: #7B0714;
                color: #FFFFFF;
                font-weight: 700;
                font-size: 12.5px;
                border: none;
                border-radius: 8px;
                padding: 8px 22px;
            }
            QPushButton#closePopupBtn:hover {
                background-color: #960D1D;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Branded crimson header bar
        hdr = QFrame()
        hdr.setObjectName("popupHdr")
        hdr.setFixedHeight(64)
        hl = QHBoxLayout(hdr)
        hl.setContentsMargins(20, 0, 20, 0)
        hl.setSpacing(12)

        icon_box = VectorIconWidget("refresh", QColor("#FFFFFF"), icon_size=22, stroke_width=2.0)
        icon_box.setFixedSize(26, 26)
        hl.addWidget(icon_box, 0, Qt.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setSpacing(1)
        text_col.setAlignment(Qt.AlignVCenter)
        title = QLabel("Software Update Center")
        title.setStyleSheet("font-size: 16px; font-weight: 800; color: #FFFFFF; background: transparent; border: none;")
        sub = QLabel("Check for application releases & release notes before signing in")
        sub.setStyleSheet("font-size: 11.5px; color: #FECDD3; background: transparent; border: none;")
        text_col.addWidget(title)
        text_col.addWidget(sub)
        hl.addLayout(text_col, 1)

        root.addWidget(hdr)

        # Embedded live UpdateCenter (reuses core update flow without duplicate title)
        self.update_widget = UpdateCenter(main=None)
        if hasattr(self.update_widget, "header_widget"):
            self.update_widget.header_widget.hide()
        if hasattr(self.update_widget, "content_layout"):
            self.update_widget.content_layout.setContentsMargins(16, 12, 16, 12)
            self.update_widget.content_layout.setSpacing(10)
        root.addWidget(self.update_widget, 1)

        # Bottom Close footer bar
        footer = QFrame()
        footer.setObjectName("popupFooter")
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(18, 10, 18, 10)
        ver = app_config.load_version_info().get("version", "1.0.0")
        ver_lbl = QLabel(f"Installed Build: v{ver}")
        ver_lbl.setStyleSheet("font-size: 11.5px; color: #64748B; font-weight: 600; background: transparent; border: none;")
        btn_close = QPushButton("Close")
        btn_close.setObjectName("closePopupBtn")
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.clicked.connect(self.accept)
        fl.addWidget(ver_lbl)
        fl.addStretch(1)
        fl.addWidget(btn_close)
        root.addWidget(footer)


# ==================== MAIN AUTH DIALOG ====================

class AuthDialog(QDialog):
    """
    Full-screen desktop authentication window matching the Neema Shop branded split design:
    - Left deep crimson S-curve panel with white brand logo, Welcome Back!, and 3 feature badges
    - Right soft-blush canvas with centered floating rounded card (Sign In / Create Account)
    """
    def __init__(self, db_path: Path, parent=None):
        super().__init__(parent)
        self.db_path = db_path
        self.authenticated_user = None
        self.color_logo, self.white_logo = load_brand_logos()

        self.setWindowTitle("Neema Shop — Security Login")
        self.setWindowFlags(Qt.Window | Qt.WindowMinMaxButtonsHint | Qt.WindowCloseButtonHint)
        self.setMinimumSize(940, 620)
        if LOGO_PATH.exists():
            self.setWindowIcon(QIcon(str(LOGO_PATH)))

        self.init_ui()
        self.showMaximized()

    def init_ui(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #FFF9FA;
                font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
            }
            QFrame#authCard {
                background-color: #FFFFFF;
                border: 1px solid #F3E4E6;
                border-radius: 24px;
            }
            QFrame#tabTrack {
                background-color: #FAEBED;
                border: none;
                border-radius: 10px;
            }
            QLabel#cardAppTitle {
                font-size: 21px;
                font-weight: 800;
                color: #1A1214;
                background: transparent;
            }
            QLabel#cardAppSub {
                font-size: 11.5px;
                font-weight: 500;
                color: #6B7280;
                background: transparent;
            }
            QLabel#formHeading {
                font-size: 15.5px;
                font-weight: 800;
                color: #141012;
                background: transparent;
            }
            QLabel#formSubheading {
                font-size: 11.5px;
                font-weight: 400;
                color: #6B7280;
                background: transparent;
            }
            QPushButton#primaryCrimsonBtn {
                background-color: #7B0714;
                color: #FFFFFF;
                font-size: 13.5px;
                font-weight: 700;
                border: none;
                border-radius: 10px;
                padding: 10px 18px;
            }
            QPushButton#primaryCrimsonBtn:hover {
                background-color: #960D1D;
            }
            QPushButton#primaryCrimsonBtn:pressed {
                background-color: #60050F;
            }
            QPushButton#outlineCrimsonBtn {
                background-color: #FFFFFF;
                color: #5C0A14;
                font-size: 13px;
                font-weight: 700;
                border: 1.3px solid #8A1E2B;
                border-radius: 10px;
                padding: 9px 16px;
            }
            QPushButton#outlineCrimsonBtn:hover {
                background-color: #FFF5F6;
                border-color: #7B0714;
            }
            QPushButton#outlineCrimsonBtn:pressed {
                background-color: #FCE8EB;
            }
            QPushButton#topHamburgerBtn {
                background-color: #FFFFFF;
                border: 1.3px solid #EED8DC;
                border-radius: 12px;
            }
            QPushButton#topHamburgerBtn:hover {
                background-color: #FFF5F6;
                border-color: #8A1E2B;
            }
            QPushButton#topHamburgerBtn:pressed {
                background-color: #FCE8EB;
            }
        """)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Scroll wrapper activates only on unusually short windows (<640px height)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        canvas = AuthBackgroundCanvas()
        canvas_layout = QHBoxLayout(canvas)
        canvas_layout.setContentsMargins(24, 24, 24, 24)
        canvas_layout.setSpacing(0)

        # ==================== LEFT HERO PANEL (~42%) ====================
        left_panel = QWidget()
        left_panel.setAttribute(Qt.WA_TranslucentBackground)
        left_outer = QVBoxLayout(left_panel)
        left_outer.setContentsMargins(24, 20, 48, 36)
        left_outer.addStretch(1)

        hero_block = QWidget()
        hero_block.setMaximumWidth(350)
        hero_block.setAttribute(Qt.WA_TranslucentBackground)
        hb_layout = QVBoxLayout(hero_block)
        hb_layout.setContentsMargins(0, 0, 0, 0)
        hb_layout.setSpacing(0)

        # 1. White NEEMA SHOP Logo centered above Welcome Back
        if not self.white_logo.isNull():
            hero_logo = QLabel()
            scaled_white = self.white_logo.scaled(136, 105, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            hero_logo.setPixmap(scaled_white)
            hero_logo.setAlignment(Qt.AlignCenter)
            hero_logo.setStyleSheet("QLabel { background: transparent; }")
            hb_layout.addWidget(hero_logo, 0, Qt.AlignHCenter)
            hb_layout.addSpacing(24)

        # 2. "Welcome Back!" rich heading
        welcome_lbl = QLabel(
            '<span style="color:#FFFFFF;">Welcome </span>'
            '<span style="color:#F0A8B2;">Back!</span>'
        )
        welcome_lbl.setStyleSheet("font-size: 33px; font-weight: 800; background: transparent;")
        welcome_lbl.setAlignment(Qt.AlignLeft)
        hb_layout.addWidget(welcome_lbl)
        hb_layout.addSpacing(10)

        # 3. Hero Subtitle
        sub_lbl = QLabel("Sign in to access your account and\ncontinue shopping with us.")
        sub_lbl.setStyleSheet("font-size: 13.5px; color: rgba(255, 240, 242, 0.90); line-height: 1.45; background: transparent;")
        sub_lbl.setWordWrap(True)
        hb_layout.addWidget(sub_lbl)
        hb_layout.addSpacing(28)

        # 4. Three Feature Rows
        hb_layout.addWidget(HeroFeatureRow("cart", "Shop Smart", "Get the best deals"))
        hb_layout.addSpacing(16)
        hb_layout.addWidget(HeroFeatureRow("shield_check", "Secure & Reliable", "Your data is safe with us"))
        hb_layout.addSpacing(16)
        hb_layout.addWidget(HeroFeatureRow("headset", "24/7 Support", "We're always here to help"))

        left_outer.addWidget(hero_block, 0, Qt.AlignHCenter)
        left_outer.addStretch(1)

        # ==================== RIGHT FLOATING CARD (~58%) ====================
        right_panel = QWidget()
        right_panel.setAttribute(Qt.WA_TranslucentBackground)
        right_outer = QVBoxLayout(right_panel)
        right_outer.setContentsMargins(12, 12, 12, 12)
        right_outer.addStretch(1)

        self.card = QFrame()
        self.card.setObjectName("authCard")
        self.card.setFixedWidth(432)

        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(46)
        shadow.setOffset(0, 12)
        shadow.setColor(QColor(100, 12, 24, 30))
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(32, 22, 32, 20)
        card_layout.setSpacing(12)

        # 1. Card Brand Header
        hdr_col = QVBoxLayout()
        hdr_col.setAlignment(Qt.AlignCenter)
        hdr_col.setSpacing(2)

        if not self.color_logo.isNull():
            card_logo = QLabel()
            scaled_col = self.color_logo.scaled(86, 66, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            card_logo.setPixmap(scaled_col)
            card_logo.setAlignment(Qt.AlignCenter)
            card_logo.setStyleSheet("background: transparent;")
            hdr_col.addWidget(card_logo)
            hdr_col.addSpacing(4)

        lbl_app = QLabel("Neema Shop")
        lbl_app.setObjectName("cardAppTitle")
        lbl_app.setAlignment(Qt.AlignCenter)
        hdr_col.addWidget(lbl_app)

        lbl_sub = QLabel("Retail & Inventory Management System")
        lbl_sub.setObjectName("cardAppSub")
        lbl_sub.setAlignment(Qt.AlignCenter)
        hdr_col.addWidget(lbl_sub)

        card_layout.addLayout(hdr_col)

        # Subtle full-width hairline divider below subtitle
        top_divider = QFrame()
        top_divider.setFixedHeight(1)
        top_divider.setStyleSheet("background-color: #EFE3E5; border: none;")
        card_layout.addWidget(top_divider)

        # 2. Segmented Tab Bar ("Sign In" | "+ Create Account")
        tab_track = QFrame()
        tab_track.setObjectName("tabTrack")
        tab_track.setFixedHeight(40)
        tt_layout = QHBoxLayout(tab_track)
        tt_layout.setContentsMargins(0, 0, 0, 0)
        tt_layout.setSpacing(0)

        self.btn_tab_signin = QPushButton("  Sign In")
        self.btn_tab_signin.setFixedHeight(40)
        self.btn_tab_signin.setCursor(Qt.PointingHandCursor)
        self.btn_tab_signin.clicked.connect(self.show_login_mode)

        self.btn_tab_signup = QPushButton("  Create Account")
        self.btn_tab_signup.setFixedHeight(40)
        self.btn_tab_signup.setCursor(Qt.PointingHandCursor)
        self.btn_tab_signup.clicked.connect(self.show_register_mode)

        tt_layout.addWidget(self.btn_tab_signin, 1)
        tt_layout.addWidget(self.btn_tab_signup, 1)
        card_layout.addWidget(tab_track)

        # 3. Stacked Forms (Create Account = index 0, Sign In = index 1)
        self.stack = QStackedWidget()
        self.stack.setStyleSheet("QStackedWidget { background: transparent; }")
        self.page_register = self.build_register_page()
        self.page_login = self.build_login_page()
        self.stack.addWidget(self.page_register)
        self.stack.addWidget(self.page_login)
        card_layout.addWidget(self.stack)

        # 4. Card Security Footer ("🔒 Secured by Neema Shop")
        footer_row = QHBoxLayout()
        footer_row.setContentsMargins(0, 2, 0, 0)
        footer_row.setSpacing(6)
        footer_row.setAlignment(Qt.AlignCenter)

        lock_icon = VectorIconWidget("lock_solid_crimson", QColor("#8F0D1D"), icon_size=13, stroke_width=1.5)
        lock_icon.setFixedSize(14, 14)
        lbl_sec = QLabel("Secured by Neema Shop")
        lbl_sec.setStyleSheet("font-size: 11px; font-weight: 500; color: #6B7280; background: transparent;")
        footer_row.addWidget(lock_icon)
        footer_row.addWidget(lbl_sec)
        card_layout.addLayout(footer_row)

        right_outer.addWidget(self.card, 0, Qt.AlignHCenter)
        right_outer.addStretch(1)

        canvas_layout.addWidget(left_panel, 41)
        canvas_layout.addWidget(right_panel, 59)

        # Top-right three-line menu button anchored on the full-screen canvas
        self.btn_top_menu = QPushButton()
        self.btn_top_menu.setObjectName("topHamburgerBtn")
        self.btn_top_menu.setFixedSize(42, 42)
        self.btn_top_menu.setCursor(Qt.PointingHandCursor)
        self.btn_top_menu.setToolTip("Menu & Check for Updates")
        self.btn_top_menu.setIcon(QIcon(make_icon_pixmap("hamburger", 20, QColor("#7B0714"), 2.1)))
        self.btn_top_menu.setIconSize(QSize(20, 20))

        menu_shadow = QGraphicsDropShadowEffect(self.btn_top_menu)
        menu_shadow.setBlurRadius(20)
        menu_shadow.setOffset(0, 4)
        menu_shadow.setColor(QColor(100, 12, 24, 24))
        self.btn_top_menu.setGraphicsEffect(menu_shadow)
        self.btn_top_menu.clicked.connect(self.open_top_menu)
        canvas.set_corner_widget(self.btn_top_menu)

        scroll.setWidget(canvas)
        root_layout.addWidget(scroll)

        # Determine initial tab
        is_returning = bio_auth.has_registered_users(self.db_path)
        if is_returning:
            self.show_login_mode()
        else:
            self.show_register_mode()

    def _build_top_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #FFFFFF;
                border: 1.3px solid #EED8DC;
                border-radius: 12px;
                padding: 6px;
                font-size: 13px;
                color: #1F2937;
            }
            QMenu::item {
                padding: 9px 18px 9px 14px;
                border-radius: 8px;
                font-weight: 600;
            }
            QMenu::item:selected {
                background-color: #FDF0F2;
                color: #7B0714;
            }
            QMenu::item:disabled {
                color: #6B7280;
                font-size: 11.5px;
                font-weight: 500;
            }
            QMenu::separator {
                height: 1px;
                background: #EFE3E5;
                margin: 5px 8px;
            }
        """)

        act_check_updates = QAction("Check for Updates", self)
        act_check_updates.setIcon(QIcon(make_icon_pixmap("refresh", 16, QColor("#7B0714"), 1.9)))
        act_check_updates.triggered.connect(self.open_check_updates_dialog)
        menu.addAction(act_check_updates)

        menu.addSeparator()

        ver = app_config.load_version_info().get("version", "1.0.0")
        act_ver = QAction(f"Neema Shop v{ver}", self)
        act_ver.setEnabled(False)
        menu.addAction(act_ver)
        return menu

    def open_top_menu(self):
        menu = self._build_top_menu()
        hint = menu.sizeHint()
        pos = self.btn_top_menu.mapToGlobal(
            QPoint(self.btn_top_menu.width() - hint.width(), self.btn_top_menu.height() + 6)
        )
        menu.exec(pos)

    def open_check_updates_dialog(self):
        dlg = UpdatePopupDialog(self)
        dlg.exec()

    def _update_segmented_tabs(self, active_tab: str):
        active_css = """
            QPushButton {
                background-color: #7B0714;
                color: #FFFFFF;
                font-size: 12.5px;
                font-weight: 700;
                border: none;
                border-radius: 10px;
                padding: 0px 10px;
            }
        """
        inactive_css = """
            QPushButton {
                background-color: transparent;
                color: #371F23;
                font-size: 12.5px;
                font-weight: 600;
                border: none;
                border-radius: 10px;
                padding: 0px 10px;
            }
            QPushButton:hover {
                color: #7B0714;
            }
        """
        if active_tab == "signin":
            self.btn_tab_signin.setStyleSheet(active_css)
            self.btn_tab_signin.setIcon(QIcon(make_icon_pixmap("user", 15, QColor("#FFFFFF"), 1.7)))
            self.btn_tab_signin.setIconSize(QSize(15, 15))

            self.btn_tab_signup.setStyleSheet(inactive_css)
            self.btn_tab_signup.setIcon(QIcon(make_icon_pixmap("plus", 15, QColor("#371F23"), 1.9)))
            self.btn_tab_signup.setIconSize(QSize(15, 15))
        else:
            self.btn_tab_signin.setStyleSheet(inactive_css)
            self.btn_tab_signin.setIcon(QIcon(make_icon_pixmap("user", 15, QColor("#371F23"), 1.7)))
            self.btn_tab_signin.setIconSize(QSize(15, 15))

            self.btn_tab_signup.setStyleSheet(active_css)
            self.btn_tab_signup.setIcon(QIcon(make_icon_pixmap("plus", 15, QColor("#FFFFFF"), 1.9)))
            self.btn_tab_signup.setIconSize(QSize(15, 15))

    def _sync_stack_height(self, active_idx: int):
        for i in range(self.stack.count()):
            w = self.stack.widget(i)
            pol = QSizePolicy.Preferred if i == active_idx else QSizePolicy.Ignored
            w.setSizePolicy(QSizePolicy.Expanding, pol)
        self.stack.setCurrentIndex(active_idx)
        self.stack.adjustSize()
        self.card.adjustSize()

    def _build_or_divider(self) -> QWidget:
        row = QWidget()
        row.setObjectName("orRow")
        row.setStyleSheet("QWidget#orRow { background: transparent; }")
        hl = QHBoxLayout(row)
        hl.setContentsMargins(0, 2, 0, 2)
        hl.setSpacing(10)

        left_line = QFrame()
        left_line.setFixedHeight(1)
        left_line.setStyleSheet("QFrame { background-color: #E5E7EB; border: none; }")

        or_lbl = QLabel("OR")
        or_lbl.setStyleSheet("QLabel { font-size: 10.5px; font-weight: 700; color: #9CA3AF; background: transparent; }")

        right_line = QFrame()
        right_line.setFixedHeight(1)
        right_line.setStyleSheet("QFrame { background-color: #E5E7EB; border: none; }")

        hl.addWidget(left_line, 1)
        hl.addWidget(or_lbl, 0)
        hl.addWidget(right_line, 1)
        return row

    # ==================== LOGIN VIEW ====================
    def build_login_page(self) -> QWidget:
        w = QWidget()
        w.setObjectName("loginFormPage")
        w.setStyleSheet("QWidget#loginFormPage { background: transparent; }")
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(11)

        head_box = QVBoxLayout()
        head_box.setSpacing(2)
        self.lbl_login_title = QLabel("Sign In to Your Account")
        self.lbl_login_title.setObjectName("formHeading")
        self.lbl_login_sub = QLabel("Enter your credentials to continue")
        self.lbl_login_sub.setObjectName("formSubheading")
        head_box.addWidget(self.lbl_login_title)
        head_box.addWidget(self.lbl_login_sub)
        layout.addLayout(head_box)

        self.login_user = IconInputField("user", "Username")
        self.login_user.returnPressed.connect(lambda: self.login_pass.setFocus())
        layout.addWidget(self.login_user)

        self.login_pass = IconInputField("lock", "Password", is_password=True)
        self.login_pass.returnPressed.connect(self.on_password_login)
        layout.addWidget(self.login_pass)

        self.btn_login = QPushButton("  Sign In")
        self.btn_login.setObjectName("primaryCrimsonBtn")
        self.btn_login.setFixedHeight(44)
        self.btn_login.setCursor(Qt.PointingHandCursor)
        self.btn_login.setIcon(QIcon(make_icon_pixmap("login_arrow", 16, QColor("#FFFFFF"), 1.9)))
        self.btn_login.setIconSize(QSize(16, 16))
        self.btn_login.clicked.connect(self.on_password_login)
        layout.addWidget(self.btn_login)

        layout.addWidget(self._build_or_divider())

        btn_switch = QPushButton("  Register New Account")
        btn_switch.setObjectName("outlineCrimsonBtn")
        btn_switch.setFixedHeight(42)
        btn_switch.setCursor(Qt.PointingHandCursor)
        btn_switch.setIcon(QIcon(make_icon_pixmap("plus", 15, QColor("#5C0A14"), 2.0)))
        btn_switch.setIconSize(QSize(15, 15))
        btn_switch.clicked.connect(self.show_register_mode)
        layout.addWidget(btn_switch)

        return w

    # ==================== REGISTRATION VIEW ====================
    def build_register_page(self) -> QWidget:
        w = QWidget()
        w.setObjectName("registerFormPage")
        w.setStyleSheet("QWidget#registerFormPage { background: transparent; }")
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 4, 0, 0)
        layout.setSpacing(10)

        head_box = QVBoxLayout()
        head_box.setSpacing(2)
        self.lbl_reg_title = QLabel("Create Your Account")
        self.lbl_reg_title.setObjectName("formHeading")
        self.lbl_reg_sub = QLabel("Set up a local profile to secure this computer")
        self.lbl_reg_sub.setObjectName("formSubheading")
        head_box.addWidget(self.lbl_reg_title)
        head_box.addWidget(self.lbl_reg_sub)
        layout.addLayout(head_box)

        self.reg_user = IconInputField("user", "Username (e.g. admin)")
        layout.addWidget(self.reg_user)

        self.reg_email = IconInputField("mail", "Email Address")
        layout.addWidget(self.reg_email)

        self.reg_pass = IconInputField("lock", "Password", is_password=True)
        layout.addWidget(self.reg_pass)

        self.reg_confirm = IconInputField("lock", "Confirm Password", is_password=True)
        self.reg_confirm.returnPressed.connect(self.on_register_click)
        layout.addWidget(self.reg_confirm)

        self.btn_register = QPushButton("  Create Account")
        self.btn_register.setObjectName("primaryCrimsonBtn")
        self.btn_register.setFixedHeight(44)
        self.btn_register.setCursor(Qt.PointingHandCursor)
        self.btn_register.setIcon(QIcon(make_icon_pixmap("plus", 15, QColor("#FFFFFF"), 2.0)))
        self.btn_register.setIconSize(QSize(15, 15))
        self.btn_register.clicked.connect(self.on_register_click)
        layout.addWidget(self.btn_register)

        layout.addWidget(self._build_or_divider())

        btn_back = QPushButton("  Back to Sign In")
        btn_back.setObjectName("outlineCrimsonBtn")
        btn_back.setFixedHeight(42)
        btn_back.setCursor(Qt.PointingHandCursor)
        btn_back.setIcon(QIcon(make_icon_pixmap("login_arrow", 15, QColor("#5C0A14"), 1.8)))
        btn_back.setIconSize(QSize(15, 15))
        btn_back.clicked.connect(self.show_login_mode)
        layout.addWidget(btn_back)

        return w

    def show_register_mode(self):
        self._update_segmented_tabs("signup")
        self._sync_stack_height(0)
        self.reg_user.setFocus()

    def show_login_mode(self):
        self._update_segmented_tabs("signin")
        self._sync_stack_height(1)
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
