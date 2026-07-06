"""Material Design 3 dark theme for AI Limit Breaker.

Design tokens follow the Material You dark baseline palette. Everything
visual (colors, type scale, component styling) lives here so the rest of
the app only talks in roles: filled / tonal / text / danger buttons,
cards, chips, and the navigation rail.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication


class Tokens:
    # "AI Limit Breaker" palette: electric cyan on deep blue-slate,
    # matched to the bolt-through-broken-ring logo.
    PRIMARY = "#7DE3F4"
    ON_PRIMARY = "#00363F"
    PRIMARY_CONTAINER = "#004E5B"
    ON_PRIMARY_CONTAINER = "#B5EBF7"
    SECONDARY_CONTAINER = "#354A50"
    ON_SECONDARY_CONTAINER = "#D0E6EC"
    BG = "#0E1416"
    SURFACE = "#161D1F"
    SURFACE_CONTAINER = "#1A2225"
    SURFACE_HIGH = "#222C30"
    SURFACE_HIGHEST = "#2C383D"
    OUTLINE = "#3F4C51"
    OUTLINE_VARIANT = "#283438"
    TEXT = "#DEE3E5"
    TEXT_MUTED = "#B0BEC5"
    ERROR = "#F2B8B5"
    ON_ERROR = "#601410"
    ERROR_CONTAINER = "#5C1B18"
    SUCCESS = "#8CD9A8"
    SUCCESS_CONTAINER = "#14432A"
    WARNING = "#F5D488"
    WARNING_CONTAINER = "#4E3F12"


# Segoe Fluent Icons (Windows 11) / Segoe MDL2 Assets (Windows 10) glyphs.
class Glyphs:
    HOME = ""
    RECORD = ""
    EDIT = ""
    CALENDAR = ""
    HISTORY = ""
    SETTINGS = ""
    PLAY = ""
    STOP = ""
    ADD = ""
    DELETE = ""
    COPY = ""
    UP = ""
    DOWN = ""
    TARGET = ""
    KEYBOARD = ""
    TEXT = ""
    CLOCK = ""
    WINDOW = ""
    PREVIEW = ""
    REFRESH = ""
    CURSOR = ""
    BOLT = ""


def icon_font_family() -> str:
    families = set(QFontDatabase.families())
    for family in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if family in families:
            return family
    return "Segoe UI Symbol"


def glyph_icon(glyph: str, color: str = Tokens.TEXT, px: int = 20) -> QIcon:
    pixmap = QPixmap(px * 2, px * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont(icon_font_family())
    font.setPixelSize(int(px * 1.5))
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, glyph)
    painter.end()
    icon = QIcon(pixmap)
    return icon


def _chevron_pixmap(direction: str, color: str, px: int) -> QPixmap:
    """Crisp chevron arrow (˅ or ˄) used for dropdowns and spin buttons."""
    pixmap = QPixmap(px, px)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), max(1.6, px * 0.14))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    w = float(px)
    if direction == "up":
        points = [(0.22 * w, 0.62 * w), (0.50 * w, 0.36 * w), (0.78 * w, 0.62 * w)]
    else:
        points = [(0.22 * w, 0.38 * w), (0.50 * w, 0.64 * w), (0.78 * w, 0.38 * w)]
    painter.drawPolyline([QPointF(x, y) for x, y in points])
    painter.end()
    return pixmap


def _write_arrow_assets() -> dict[str, str]:
    """Render chevron PNGs to a cache dir so QSS can reference them.

    Qt stylesheets can only replace subcontrol arrows with images; border
    triangles render as blobs, so real chevron images are required.
    """
    directory = Path(tempfile.gettempdir()) / "ailimitbreaker-ui"
    directory.mkdir(parents=True, exist_ok=True)
    specs = {
        "combo_down": ("down", Tokens.TEXT_MUTED, 14),
        "combo_down_disabled": ("down", Tokens.OUTLINE, 14),
        "spin_up": ("up", Tokens.TEXT_MUTED, 12),
        "spin_up_disabled": ("up", Tokens.OUTLINE, 12),
        "spin_down": ("down", Tokens.TEXT_MUTED, 12),
        "spin_down_disabled": ("down", Tokens.OUTLINE, 12),
    }
    assets: dict[str, str] = {}
    for name, (direction, color, px) in specs.items():
        path = directory / f"{name}.png"
        _chevron_pixmap(direction, color, px).save(str(path), "PNG")
        assets[name] = path.as_posix()
    return assets


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(logo_pixmap(size))
    return icon


def logo_pixmap(size: int) -> QPixmap:
    """AI Limit Breaker mark: a lightning bolt breaking through a ring.

    The ring is the "limit"; the bolt punches out through the gap at the top.
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = float(size)

    # Background tile: deep blue-slate gradient, rounded square.
    radius = s * 0.24
    gradient = QLinearGradient(0, 0, s, s)
    gradient.setColorAt(0.0, QColor("#123A46"))
    gradient.setColorAt(1.0, QColor("#07161C"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(QRectF(0, 0, s, s), radius, radius)

    # The limit: a ring broken open at the top (gap between 60 and 120 deg).
    ring_rect = QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56)
    pen = QPen(QColor("#B5EBF7"), max(1.0, s * 0.075))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawArc(ring_rect, 120 * 16, 300 * 16)

    # The breaker: a cyan bolt bursting up through the gap.
    bolt = QPainterPath()
    bolt.moveTo(s * 0.615, s * 0.06)
    bolt.lineTo(s * 0.415, s * 0.52)
    bolt.lineTo(s * 0.525, s * 0.52)
    bolt.lineTo(s * 0.415, s * 0.90)
    bolt.lineTo(s * 0.655, s * 0.44)
    bolt.lineTo(s * 0.535, s * 0.44)
    bolt.closeSubpath()
    bolt_gradient = QLinearGradient(0, 0, 0, s)
    bolt_gradient.setColorAt(0.0, QColor("#A7F0FB"))
    bolt_gradient.setColorAt(1.0, QColor("#22B8D4"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(bolt_gradient)
    painter.drawPath(bolt)
    painter.end()
    return pixmap


# Backward-compatible alias (tools/make_icon.py and older call sites).
_logo_pixmap = logo_pixmap


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(Tokens.BG))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(Tokens.TEXT))
    palette.setColor(QPalette.ColorRole.Base, QColor(Tokens.SURFACE_HIGH))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(Tokens.SURFACE))
    palette.setColor(QPalette.ColorRole.Text, QColor(Tokens.TEXT))
    palette.setColor(QPalette.ColorRole.Button, QColor(Tokens.SURFACE_HIGH))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(Tokens.TEXT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(Tokens.PRIMARY))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(Tokens.ON_PRIMARY))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(Tokens.SURFACE_HIGHEST))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(Tokens.TEXT))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(Tokens.TEXT_MUTED))
    app.setPalette(palette)
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(build_stylesheet(_write_arrow_assets()))
    app.setWindowIcon(app_icon())


def build_stylesheet(arrows: dict[str, str] | None = None) -> str:
    t = Tokens
    a = arrows or {}
    # Missing keys resolve to url(none): Qt draws nothing rather than erroring.
    combo_down = a.get("combo_down", "none")
    combo_down_disabled = a.get("combo_down_disabled", "none")
    spin_up = a.get("spin_up", "none")
    spin_up_disabled = a.get("spin_up_disabled", "none")
    spin_down = a.get("spin_down", "none")
    spin_down_disabled = a.get("spin_down_disabled", "none")
    return f"""
QMainWindow, QDialog {{
    background: {t.BG};
}}
QWidget {{
    color: {t.TEXT};
    font-size: 14px;
}}
QLabel {{
    background: transparent;
}}
QLabel[role="display"] {{
    font-size: 26px;
    font-weight: 700;
    color: {t.TEXT};
}}
QLabel[role="title"] {{
    font-size: 18px;
    font-weight: 600;
    color: {t.TEXT};
}}
QLabel[role="subtitle"] {{
    font-size: 13px;
    color: {t.TEXT_MUTED};
}}
QLabel[role="section"] {{
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 1px;
    color: {t.TEXT_MUTED};
    text-transform: uppercase;
}}
QLabel[role="chip-success"], QLabel[role="chip-error"], QLabel[role="chip-neutral"], QLabel[role="chip-warning"] {{
    border-radius: 10px;
    padding: 2px 10px;
    font-size: 12px;
    font-weight: 600;
}}
QLabel[role="chip-success"] {{ background: {t.SUCCESS_CONTAINER}; color: {t.SUCCESS}; }}
QLabel[role="chip-error"]   {{ background: {t.ERROR_CONTAINER}; color: {t.ERROR}; }}
QLabel[role="chip-warning"] {{ background: {t.WARNING_CONTAINER}; color: {t.WARNING}; }}
QLabel[role="chip-neutral"] {{ background: {t.SURFACE_HIGHEST}; color: {t.TEXT_MUTED}; }}

/* ---------- Buttons ---------- */
QPushButton {{
    background: {t.SECONDARY_CONTAINER};
    color: {t.ON_SECONDARY_CONTAINER};
    border: none;
    border-radius: 18px;
    padding: 8px 20px;
    font-weight: 600;
    min-height: 20px;
}}
QPushButton:hover {{ background: #40585F; }}
QPushButton:pressed {{ background: #4A656D; }}
QPushButton:disabled {{
    background: {t.SURFACE_HIGH};
    color: {t.OUTLINE};
}}
QPushButton[variant="filled"] {{
    background: {t.PRIMARY};
    color: {t.ON_PRIMARY};
}}
QPushButton[variant="filled"]:hover {{ background: #A2EDFA; }}
QPushButton[variant="filled"]:pressed {{ background: #5FD5EA; }}
QPushButton[variant="filled"]:disabled {{
    background: {t.SURFACE_HIGH};
    color: {t.OUTLINE};
}}
QPushButton[variant="text"] {{
    background: transparent;
    color: {t.PRIMARY};
}}
QPushButton[variant="text"]:hover {{ background: rgba(125, 227, 244, 0.10); }}
QPushButton[variant="text"]:pressed {{ background: rgba(125, 227, 244, 0.18); }}
QPushButton[variant="outlined"] {{
    background: transparent;
    color: {t.PRIMARY};
    border: 1px solid {t.OUTLINE};
}}
QPushButton[variant="outlined"]:hover {{ background: rgba(125, 227, 244, 0.10); }}
QPushButton[variant="danger"] {{
    background: {t.ERROR_CONTAINER};
    color: {t.ERROR};
}}
QPushButton[variant="danger"]:hover {{ background: #71241F; }}
QPushButton[iconOnly="true"] {{
    border-radius: 18px;
    padding: 8px;
    min-width: 20px;
}}

/* ---------- Navigation rail ---------- */
QFrame#navRail {{
    background: {t.SURFACE};
    border: none;
    border-right: 1px solid {t.OUTLINE_VARIANT};
}}
QPushButton[nav="true"] {{
    background: transparent;
    color: {t.TEXT_MUTED};
    border-radius: 20px;
    padding: 10px 16px;
    text-align: left;
    font-weight: 600;
}}
QPushButton[nav="true"]:hover {{ background: {t.SURFACE_HIGH}; }}
QPushButton[nav="true"]:checked {{
    background: {t.SECONDARY_CONTAINER};
    color: {t.ON_SECONDARY_CONTAINER};
}}

/* ---------- Cards ---------- */
QFrame[card="true"] {{
    background: {t.SURFACE_CONTAINER};
    border: 1px solid {t.OUTLINE_VARIANT};
    border-radius: 16px;
}}
QFrame[card="tonal"] {{
    background: {t.SURFACE_HIGH};
    border: none;
    border-radius: 16px;
}}

/* ---------- Inputs ---------- */
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox,
QDateEdit, QTimeEdit, QDateTimeEdit, QKeySequenceEdit {{
    background: {t.SURFACE_HIGH};
    color: {t.TEXT};
    border: 1px solid {t.OUTLINE};
    border-radius: 10px;
    padding: 7px 12px;
    selection-background-color: {t.PRIMARY};
    selection-color: {t.ON_PRIMARY};
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTimeEdit:focus,
QKeySequenceEdit:focus {{
    border: 1px solid {t.PRIMARY};
}}
QComboBox::drop-down, QDateEdit::drop-down, QTimeEdit::drop-down, QDateTimeEdit::drop-down {{
    subcontrol-origin: border;
    subcontrol-position: center right;
    border: none;
    width: 28px;
}}
QComboBox::down-arrow {{
    image: url({combo_down});
    width: 14px;
    height: 14px;
    margin-right: 10px;
}}
QComboBox::down-arrow:disabled {{
    image: url({combo_down_disabled});
}}
QComboBox QAbstractItemView {{
    background: {t.SURFACE_HIGHEST};
    color: {t.TEXT};
    border: 1px solid {t.OUTLINE};
    border-radius: 8px;
    selection-background-color: {t.SECONDARY_CONTAINER};
    selection-color: {t.ON_SECONDARY_CONTAINER};
    outline: none;
}}
QSpinBox::up-button, QDoubleSpinBox::up-button,
QDateEdit::up-button, QTimeEdit::up-button, QDateTimeEdit::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    background: transparent;
    border: none;
    border-top-right-radius: 10px;
    width: 24px;
    margin-right: 2px;
}}
QSpinBox::down-button, QDoubleSpinBox::down-button,
QDateEdit::down-button, QTimeEdit::down-button, QDateTimeEdit::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    background: transparent;
    border: none;
    border-bottom-right-radius: 10px;
    width: 24px;
    margin-right: 2px;
}}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QDateEdit::up-button:hover, QTimeEdit::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover,
QDateEdit::down-button:hover, QTimeEdit::down-button:hover {{
    background: {t.SURFACE_HIGHEST};
}}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow,
QDateEdit::up-arrow, QTimeEdit::up-arrow, QDateTimeEdit::up-arrow {{
    image: url({spin_up});
    width: 12px;
    height: 12px;
}}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow,
QDateEdit::down-arrow, QTimeEdit::down-arrow, QDateTimeEdit::down-arrow {{
    image: url({spin_down});
    width: 12px;
    height: 12px;
}}
QDateEdit::down-arrow {{
    /* Calendar-popup date fields use the dropdown chevron, not spinners. */
    image: url({combo_down});
    width: 14px;
    height: 14px;
    margin-right: 10px;
}}
QSpinBox::up-arrow:disabled, QSpinBox::up-arrow:off,
QDoubleSpinBox::up-arrow:disabled, QDoubleSpinBox::up-arrow:off,
QTimeEdit::up-arrow:disabled, QTimeEdit::up-arrow:off {{
    image: url({spin_up_disabled});
}}
QSpinBox::down-arrow:disabled, QSpinBox::down-arrow:off,
QDoubleSpinBox::down-arrow:disabled, QDoubleSpinBox::down-arrow:off,
QTimeEdit::down-arrow:disabled, QTimeEdit::down-arrow:off {{
    image: url({spin_down_disabled});
}}
QDateEdit::down-arrow:disabled {{
    image: url({combo_down_disabled});
}}

/* ---------- Tables ---------- */
QTableWidget {{
    background: {t.SURFACE_CONTAINER};
    alternate-background-color: {t.SURFACE_CONTAINER};
    border: 1px solid {t.OUTLINE_VARIANT};
    border-radius: 12px;
    gridline-color: transparent;
    selection-background-color: {t.SECONDARY_CONTAINER};
    selection-color: {t.ON_SECONDARY_CONTAINER};
}}
QTableWidget::item {{
    padding: 6px 10px;
    border: none;
    border-bottom: 1px solid {t.OUTLINE_VARIANT};
}}
QTableWidget::item:selected {{
    background: {t.SECONDARY_CONTAINER};
    color: {t.ON_SECONDARY_CONTAINER};
}}
QHeaderView::section {{
    background: {t.SURFACE_CONTAINER};
    color: {t.TEXT_MUTED};
    border: none;
    border-bottom: 1px solid {t.OUTLINE};
    padding: 9px 10px;
    font-weight: 700;
    font-size: 12px;
}}
QTableCornerButton::section {{
    background: {t.SURFACE_CONTAINER};
    border: none;
}}

/* ---------- Scroll bars ---------- */
QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {t.SURFACE_HIGHEST};
    border-radius: 4px;
    min-height: 32px;
}}
QScrollBar::handle:vertical:hover {{ background: {t.OUTLINE}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {t.SURFACE_HIGHEST};
    border-radius: 4px;
    min-width: 32px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}

/* ---------- Menus / tooltips / message boxes ---------- */
QMenu {{
    background: {t.SURFACE_HIGHEST};
    color: {t.TEXT};
    border: 1px solid {t.OUTLINE};
    border-radius: 10px;
    padding: 6px;
}}
QMenu::item {{
    padding: 8px 18px;
    border-radius: 6px;
}}
QMenu::item:selected {{
    background: {t.SECONDARY_CONTAINER};
    color: {t.ON_SECONDARY_CONTAINER};
}}
QToolTip {{
    background: {t.SURFACE_HIGHEST};
    color: {t.TEXT};
    border: 1px solid {t.OUTLINE};
    padding: 6px 10px;
}}
QMessageBox {{ background: {t.SURFACE_CONTAINER}; }}

QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 2px solid {t.TEXT_MUTED};
    background: transparent;
}}
QCheckBox::indicator:checked {{
    background: {t.PRIMARY};
    border-color: {t.PRIMARY};
}}
QStatusBar {{
    background: {t.SURFACE};
    color: {t.TEXT_MUTED};
    border-top: 1px solid {t.OUTLINE_VARIANT};
}}
"""
