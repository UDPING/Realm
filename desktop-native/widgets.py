"""Shared visual primitives. All measurements are device-independent pixels."""

from pathlib import Path
from functools import lru_cache
from PySide6.QtCore import QTimer, Qt, QRectF, QSize, QVariantAnimation, QEasingCurve
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
from PySide6.QtSvg import QSvgRenderer

ASSETS = Path(__file__).resolve().parent / "assets"
LEFT = Qt.AlignLeft | Qt.AlignVCenter
RIGHT = Qt.AlignRight | Qt.AlignVCenter
CENTER = Qt.AlignCenter
PATHS = {
    "download": "M12 2A10 10 0 1 0 12 22A10 10 0 1 0 12 2M12 7V17M8 13L12 17L16 13",
    "alert": "M12 2A10 10 0 1 0 12 22A10 10 0 1 0 12 2M12 7V13M12 17V17.2",
    "autoOn": "M8 5H16A7 7 0 0 1 16 19H8A7 7 0 0 1 8 5 M19 12A3 3 0 1 1 13 12A3 3 0 1 1 19 12M17 12H15",
    "autoOff": "M8 5H16A7 7 0 0 1 16 19H8A7 7 0 0 1 8 5 M11 12A3 3 0 1 1 5 12A3 3 0 1 1 11 12",
    "link": "M10 13Q13 16 16 13L20 9A4.25 4.25 0 0 0 14 3L11 6M14 11Q11 8 8 11L4 15A4.25 4.25 0 0 0 10 21L13 18",
    "add": "M12 4V20M4 12H20",
    "find": "M16 16L21 21M17 10A7 7 0 1 1 3 10A7 7 0 0 1 17 10",
    "settings": "M9 4L10 2H14L15 4L17 5L19 4L21 7L20 10L22 11V14L20 15L19 17L19.5 19L16 21L14 20L12 22L9 21L8 19L5 19L3 16L4 14L2 13V10L4 9L4 6L7 4Z M16 12A4 4 0 1 1 8 12A4 4 0 0 1 16 12",
    "left": "M15 5L8 12L15 19",
    "right": "M9 5L16 12L9 19",
    "down": "M5 9L12 16L19 9",
    "up": "M5 15L12 8L19 15",
    "tick": "M4 12L10 18L20 5",
    "cross": "M6 6L18 18M18 6L6 18",
    "arrow": "M3 12H21L14 5M21 12L14 19",
    "log": "M14 21H5V2H19V11M8 6H16M8 10H14M20 16A4 4 0 1 1 12 16A4 4 0 0 1 20 16M19 19L22 22",
    "open": "M6 3H18Q21 3 21 6V18Q21 21 18 21H6Q3 21 3 18V6Q3 3 6 3M8 16L16 8H10M16 8V14",
    "reset": "M22 12A10 10 0 1 1 2 12A10 10 0 0 1 22 12M7 12A5 5 0 1 0 12 7L14 5M12 7L14 9",
    "trash": "M4 6H20M9 6V3H15V6M6 6L7 21H17L18 6M10 10V17M14 10V17",
    "system": "M2 4H22V17H2ZM12 17V21M8 21H16",
    "light": "M17 12A5 5 0 1 1 7 12A5 5 0 0 1 17 12M12 1V4M12 20V23M1 12H4M20 12H23M4 4L6 6M18 18L20 20M4 20L6 18M18 6L20 4",
    "dark": "M11 2A10 10 0 1 0 22 14A9 9 0 0 1 11 2Z",
    "automatic": "M3 7L6 4L21 19L18 22ZM7 11L10 8M16 2V8M13 5H19M5 16V22M2 19H8",
    "comfortable": "M12 2V22M8 6L12 2L16 6M8 18L12 22L16 18M7 7H3V17H7M17 7H21V17H17",
    "compact": "M3 11H21V14H3ZM12 1V8L9 5M12 8L15 5M12 23V17L9 20M12 17L15 20",
    "Classic": "M3 6H4M8 6H21M3 12H4M8 12H21M3 18H4M8 18H21",
    "Mono": "M3 10A9 9 0 0 1 21 10M3 14A9 9 0 0 0 21 14M16 12A4 4 0 1 1 8 12A4 4 0 0 1 16 12",
    "pause": "M8 5V19M16 5V19",
    "play": "M6 4L19 12L6 20Z",
    "folder": "M2 6H9L11 8H22V20H2Z",
    "clock": "M22 12A10 10 0 1 1 2 12A10 10 0 0 1 22 12M12 6V12L16 14",
    "calendar": "M3 5H21V21H3ZM3 10H21M8 3V7M16 3V7",
    "density": "M2 7H22M2 12H22M2 17H22",
    "appearance": "M22 12A10 10 0 1 1 2 12A10 10 0 0 1 22 12M12 2V22",
}


@lru_cache(maxsize=128)
def icon(name, color):
    pix = QPixmap(72, 72)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    if name == "codex":
        p.drawPixmap(0, 0, 72, 72, QPixmap(str(ASSETS / "codex.png")))
        p.setCompositionMode(QPainter.CompositionMode_SourceIn)
        p.fillRect(pix.rect(), QColor(color))
    else:
        sw = 3 if name == "pause" else 1.9
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[name]}" fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="{sw}"/></svg>'
        QSvgRenderer(svg.encode()).render(p)
    p.end()
    return QIcon(pix)


def download_icon(theme, percent=None):
    pix = QPixmap(72, 72)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    rect = QRectF(6, 6, 60, 60)
    if percent is None:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.arcs[1]))
        p.drawEllipse(rect)
    else:
        p.setPen(QPen(QColor(theme.ink), 5, Qt.SolidLine, Qt.RoundCap))
        p.setOpacity(0.16)
        p.drawEllipse(rect)
        p.setOpacity(1)
        p.drawArc(rect, 90 * 16, -round(3.6 * percent * 16))
    p.setPen(QPen(QColor(theme.bg if percent is None else theme.ink), 5, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(36, 21, 36, 50)
    p.drawLine(24, 38, 36, 50)
    p.drawLine(48, 38, 36, 50)
    p.end()
    return QIcon(pix)


def font(size=12, weight=400):
    f = QFont("Realm Interface " + str(weight))
    f.setPixelSize(size)
    f.setWeight(QFont.Normal)
    f.setHintingPreference(QFont.PreferNoHinting)
    if size >= 15:
        f.setLetterSpacing(QFont.AbsoluteSpacing, -0.35)
    return f


class Palette:
    def __init__(self, dark):
        self.dark = dark
        (
            self.bg,
            self.card,
            self.ink,
            self.sub,
            self.accent,
            self.low,
            self.line,
            self.hover,
            self.active,
            self.soft,
        ) = (
            (
                "#111111",
                "#303033",
                "#e3e3e5",
                "#a2a2a6",
                "#f4f4f4",
                "#ffa182",
                "#404043",
                "#303033",
                "#303033",
                "#29292c",
            )
            if dark
            else (
                "#fafafa",
                "#ffffff",
                "#202024",
                "#707073",
                "#222226",
                "#ba3b21",
                "#e5e5e7",
                "#eaeaec",
                "#dfdfe1",
                "#efeff1",
            )
        )
        self.arcs = ("#f5e2a8", "#b8b0ff") if dark else ("#805712", "#5e4d9b")


LIMIT_LABELS = ("5-hour", "Weekly")


def limits(row):
    # Keep the clock and calendar slots stable even if the API returns only one.
    windows = {x["label"]: x for x in row.get("limits", [])}
    shown = {i: windows[k] for i, k in enumerate(LIMIT_LABELS) if k in windows}
    return shown or {0: {}, 1: {}}  # No data yet. Don't infer a limit from the plan.


def animate(parent, duration, fn, *, ease_in=False):
    a = QVariantAnimation(parent)
    a.setDuration(duration)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve.InOutCubic if ease_in else QEasingCurve.OutCubic)
    a.valueChanged.connect(fn)
    a.start(QVariantAnimation.DeleteWhenStopped)
    return a


class Gauge(QPushButton):
    def __init__(self, parent, row, name, mono, size, palette, previous, callback):
        super().__init__(parent)
        self.theme = palette
        self.mono = mono
        self.letter = name[:1].upper()
        self.stale = row.get("stale")
        values = {i: v.get("remaining") for i, v in limits(row).items()}
        self.setAccessibleName(
            name
            + ", "
            + ", ".join(
                LIMIT_LABELS[i] + " " + (str(v) + "%" if v is not None else "unavailable")
                for i, v in values.items()
            )
        )
        self.amounts = {i: v or 0 for i, v in values.items()}
        self.setFixedSize(size + 6, size + 6)
        if callback:
            self.clicked.connect(lambda: callback())
        else:
            self.setAttribute(Qt.WA_TransparentForMouseEvents)
            self.setFocusPolicy(Qt.NoFocus)
        if previous and previous.keys() == self.amounts.keys() and previous != self.amounts:
            target = self.amounts

            def frame(t):
                self.amounts = {i: previous[i] + (v - previous[i]) * t for i, v in target.items()}
                self.update()

            self.motion = animate(self, 300, frame)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.theme
        s = self.width() - 6
        r = s * 0.39
        p.translate(self.width() / 2, self.height() / 2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(t.accent))
        p.setOpacity(0.08)
        p.drawEllipse(QRectF(-r, -r, r * 2, r * 2))
        if s > 52:
            for j in range(60):
                major = j % 5 == 0
                p.setOpacity(0.4 if major else 0.17)
                p.drawRoundedRect(
                    QRectF(-0.5, -r - (2 if major else 1), 1, 4 if major else 2),
                    0.5,
                    0.5,
                )
                p.rotate(6)
        p.setBrush(Qt.NoBrush)
        single = len(self.amounts) == 1
        for i, v in self.amounts.items():
            color = t.arcs[i] if self.mono or single else t.low if v <= 10 else t.accent
            direction = 1 if i else -1
            start = 90 if single else 180 + direction * 7.2
            sweep = -3.6 if single else direction * 1.656
            opacity = 0.66 if i and not self.mono and not single else 1
            for amount, c, alpha in [
                (100, t.accent, 0.10),
                (
                    v,
                    color,
                    (0.5 if self.stale else 1) * opacity,
                ),
            ]:
                if not amount:
                    continue
                p.setOpacity(alpha)
                p.setPen(QPen(QColor(c), s * 0.062, Qt.SolidLine, Qt.RoundCap))
                p.drawArc(
                    QRectF(-s / 2, -s / 2, s, s),
                    round(start * 16),
                    round(sweep * amount * 16),
                )
        p.resetTransform()
        p.setOpacity(1)
        p.setPen(QColor(t.accent))
        p.setFont(font(round(s * 0.36), 600))
        p.drawText(self.rect(), CENTER, self.letter)
        if self.hasFocus():
            p.setPen(QColor(t.sub))
            p.drawEllipse(self.rect().adjusted(1, 1, -1, -1))
        p.end()


class Button(QPushButton):
    def __init__(
        self,
        parent,
        cb,
        theme,
        text="",
        symbol="",
        tip="",
        primary=False,
        quiet=False,
        size=14,
        disabled=False,
        radius=10,
        ico=16,
    ):
        super().__init__(text, parent)
        color = theme.bg if primary else theme.sub if quiet else theme.ink
        if symbol:
            glyph = icon(symbol, color)
            if primary:
                # Qt's synthesized disabled icon can disappear on the dimmed fill.
                glyph = QIcon(glyph)
                glyph.addPixmap(icon(symbol, color).pixmap(72, 72), QIcon.Disabled)
            self.setIcon(glyph)
            self.setIconSize(QSize(ico, ico))
        if tip:
            self.setToolTip(tip)
        self.setAccessibleName(tip or text)
        self.setFont(font(size, 500))
        self.setEnabled(not disabled)
        if cb:
            self.clicked.connect(lambda: cb())
        self.setAutoDefault(False)
        self.theme = theme
        self.primary = primary
        self.radius = radius
        self.ratio = 0.0
        self.transition = QVariantAnimation(self)
        self.transition.setEasingCurve(QEasingCurve.OutCubic)
        self.transition.valueChanged.connect(self.progress)
        self.setStyleSheet(f"""QPushButton{{background:transparent;color:{color};border:1px solid transparent;border-radius:{radius}px}}
          QPushButton:focus{{border-color:{theme.sub}}}
          QPushButton:disabled{{color:{theme.sub}}}""")

    def progress(self, value):
        self.ratio = value
        self.update()

    def hover(self, value):
        self.transition.stop()
        if not getattr(self.window(), "motion", True):
            self.progress(value)
            return
        self.transition.setStartValue(float(self.ratio))
        self.transition.setEndValue(float(value))
        self.transition.setDuration(140)
        self.transition.start()

    def enterEvent(self, event):
        self.hover(1)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hover(0)
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.theme.accent))
        if self.primary:
            opacity = (
                0.4
                if not self.isEnabled()
                else 0.65
                if self.isDown()
                else 1 - 0.14 * self.ratio
            )
        else:
            opacity = (
                0
                if not self.isEnabled()
                else 0.12
                if self.isDown()
                else 0.09 * self.ratio
            )
        p.setOpacity(opacity)
        inset = 0.01 * self.height() if self.isDown() else 0
        p.drawRoundedRect(
            QRectF(self.rect()).adjusted(inset, inset, -inset, -inset),
            self.radius,
            self.radius,
        )
        p.end()
        super().paintEvent(event)


class Spinner(QWidget):
    def __init__(self, parent, x, y, size=14):
        super().__init__(parent)
        self.setGeometry(x, y, size, size)
        self.step = 0
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAccessibleName("Loading")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        if getattr(parent.window(), "motion", True):
            self.timer.start(80)

    def advance(self):
        self.step = (self.step + 1) % 12
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self.width()
        p.translate(s / 2, s / 2)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self.parentWidget().t.ink))
        p.rotate(30 * self.step)
        for i in range(12):
            p.setOpacity(0.18 + 0.068 * i)
            p.drawRoundedRect(QRectF(-0.8, -s * 0.47, 1.6, s * 0.25), 0.8, 0.8)
            p.rotate(30)
        p.end()


class Canvas(QWidget):
    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.t = theme

    def box(self, x, y, w, h, bg, r=0, border="transparent"):
        panel = QWidget(self)
        panel.setStyleSheet(
            f"background:{bg};border:1px solid {border};border-radius:{r}px"
        )
        panel.setAttribute(Qt.WA_TransparentForMouseEvents)
        panel.setGeometry(x, y, w, h)
        return panel

    def label(self, x, y, w, h, text, size=12, weight=400, align=LEFT, color=None):
        item = QLabel(self)
        item.setFont(font(size, weight))
        item.setTextFormat(Qt.PlainText)
        item.setStyleSheet("background:transparent;color:" + (color or self.t.ink))
        item.setGeometry(x, y, w, h)
        item.setAlignment(align)
        item.setText(item.fontMetrics().elidedText(text, Qt.ElideMiddle, w))
        if item.text() != text:
            item.setToolTip(text)
        return item

    def button(self, x, y, w, h, cb, *args, **kwargs):
        item = Button(self, cb, self.t, *args, **kwargs)
        item.setGeometry(x, y, w, h)
        return item
