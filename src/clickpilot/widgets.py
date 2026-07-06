"""Reusable Material-style widgets for ClickPilot."""
from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .theme import Tokens, glyph_icon


class Switch(QCheckBox):
    """Material 3 switch. Behaves exactly like a QCheckBox."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._offset = 1.0 if self.isChecked() else 0.0
        self._animation = QPropertyAnimation(self, b"offset", self)
        self._animation.setDuration(140)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.toggled.connect(self._animate)

    def sizeHint(self) -> QSize:
        return QSize(52, 32)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def hitButton(self, pos) -> bool:
        return self.contentsRect().contains(pos)

    def _get_offset(self) -> float:
        return self._offset

    def _set_offset(self, value: float):
        self._offset = value
        self.update()

    offset = Property(float, _get_offset, _set_offset)

    def _animate(self, checked: bool):
        self._animation.stop()
        self._animation.setStartValue(self._offset)
        self._animation.setEndValue(1.0 if checked else 0.0)
        self._animation.start()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        width, height = 52, 32
        x = (self.width() - width) / 2 if self.width() < width else 0
        y = (self.height() - height) / 2
        track = QRectF(x, y, width, height)

        if self.isEnabled():
            track_color = QColor(Tokens.PRIMARY) if self._offset > 0.5 else QColor(Tokens.SURFACE_HIGHEST)
            thumb_color = QColor(Tokens.ON_PRIMARY) if self._offset > 0.5 else QColor(Tokens.TEXT_MUTED)
        else:
            track_color = QColor(Tokens.SURFACE_HIGH)
            thumb_color = QColor(Tokens.OUTLINE)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(track, height / 2, height / 2)
        if self._offset <= 0.5 and self.isEnabled():
            pen_color = QColor(Tokens.OUTLINE)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(pen_color)
            painter.drawRoundedRect(track.adjusted(1, 1, -1, -1), height / 2 - 1, height / 2 - 1)

        radius = 8 + (4 * self._offset)
        cx = x + 16 + self._offset * (width - 32)
        cy = y + height / 2
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(thumb_color)
        painter.drawEllipse(QRectF(cx - radius, cy - radius, radius * 2, radius * 2))
        painter.end()


class Card(QFrame):
    def __init__(self, parent=None, tonal: bool = False, shadow: bool = True):
        super().__init__(parent)
        self.setProperty("card", "tonal" if tonal else "true")
        if shadow and not tonal:
            effect = QGraphicsDropShadowEffect(self)
            effect.setBlurRadius(24)
            effect.setOffset(0, 4)
            effect.setColor(QColor(0, 0, 0, 90))
            self.setGraphicsEffect(effect)


def make_chip(text: str, kind: str = "neutral") -> QLabel:
    chip = QLabel(text)
    chip.setProperty("role", f"chip-{kind}")
    chip.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return chip


def status_chip(status: str) -> QLabel:
    mapping = {
        "success": ("Success", "success"),
        "failed": ("Failed", "error"),
        "active": ("Active", "success"),
        "disabled": ("Off", "neutral"),
        "missed": ("Missed", "warning"),
        "unsupported_recurrence": ("Unsupported", "warning"),
    }
    label, kind = mapping.get(status, (status.title() or "-", "neutral"))
    return make_chip(label, kind)


def filled_button(text: str, glyph: str = "", parent=None) -> QPushButton:
    return _button(text, glyph, "filled", Tokens.ON_PRIMARY, parent)


def tonal_button(text: str, glyph: str = "", parent=None) -> QPushButton:
    return _button(text, glyph, None, Tokens.ON_SECONDARY_CONTAINER, parent)


def text_button(text: str, glyph: str = "", parent=None) -> QPushButton:
    return _button(text, glyph, "text", Tokens.PRIMARY, parent)


def outlined_button(text: str, glyph: str = "", parent=None) -> QPushButton:
    return _button(text, glyph, "outlined", Tokens.PRIMARY, parent)


def danger_button(text: str, glyph: str = "", parent=None) -> QPushButton:
    return _button(text, glyph, "danger", Tokens.ERROR, parent)


def _button(text: str, glyph: str, variant: str | None, icon_color: str, parent=None) -> QPushButton:
    button = QPushButton(text, parent)
    if variant:
        button.setProperty("variant", variant)
    if glyph:
        button.setIcon(glyph_icon(glyph, icon_color, 18))
    if not text:
        button.setProperty("iconOnly", "true")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


class PageHeader(QWidget):
    """Page title + subtitle with an optional row of action buttons."""

    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        text_column = QVBoxLayout()
        text_column.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setProperty("role", "display")
        text_column.addWidget(self.title_label)
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setProperty("role", "subtitle")
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setVisible(bool(subtitle))
        text_column.addWidget(self.subtitle_label)
        layout.addLayout(text_column, 1)
        self.actions_layout = QHBoxLayout()
        self.actions_layout.setSpacing(8)
        layout.addLayout(self.actions_layout)

    def add_action(self, button: QPushButton) -> QPushButton:
        self.actions_layout.addWidget(button)
        return button
