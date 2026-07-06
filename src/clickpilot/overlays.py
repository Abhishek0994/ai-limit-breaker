"""Screen capture overlays and the floating Auto Record bar.

Behavior is intentionally identical to the proven original implementation:
one overlay per monitor, monitor metadata stored with every target, and the
main window minimized while capture is active. Only the visuals changed.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from .theme import Glyphs, Tokens
from .widgets import danger_button, filled_button, tonal_button


def virtual_screen_geometry() -> QRect:
    geometries = screen_geometries()
    geometry = geometries[0]
    for screen_geometry in geometries[1:]:
        geometry = geometry.united(screen_geometry)
    return geometry


def screen_geometries() -> list[QRect]:
    screens = QApplication.screens()
    if not screens:
        return [QRect(0, 0, 1024, 768)]
    return [screen.geometry() for screen in screens]


def automation_screen_geometries() -> list[dict]:
    return [
        {
            "x": geometry.x(),
            "y": geometry.y(),
            "width": geometry.width(),
            "height": geometry.height(),
        }
        for geometry in screen_geometries()
    ]


def target_with_monitor(target: dict, geometry: QRect, monitor_index: int) -> dict:
    target = dict(target)
    target["monitor_index"] = monitor_index
    target["monitor_x"] = geometry.x()
    target["monitor_y"] = geometry.y()
    target["monitor_width"] = geometry.width()
    target["monitor_height"] = geometry.height()
    target["local_x"] = int(target.get("x", 0)) - geometry.x()
    target["local_y"] = int(target.get("y", 0)) - geometry.y()
    if target.get("type") == "area":
        target["local_width"] = int(target.get("width", 0))
        target["local_height"] = int(target.get("height", 0))
    return target


class CaptureOverlay(QWidget):
    captured = Signal(dict)
    canceled = Signal()

    def __init__(self, geometry: QRect | None = None, monitor_index: int = 0):
        super().__init__()
        self.monitor_index = monitor_index
        self.start_pos: QPoint | None = None
        self.current_pos: QPoint | None = None
        self.cursor_pos: QPoint | None = None
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setGeometry(geometry or virtual_screen_geometry())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(16, 14, 20, 120))
        self._draw_instruction_pill(painter)
        self._draw_xy_guides(painter)
        if self.start_pos and self.current_pos:
            selection = QRect(self.start_pos, self.current_pos).normalized()
            painter.setPen(QColor(Tokens.PRIMARY))
            painter.setBrush(QColor(125, 227, 244, 40))
            painter.drawRect(selection)

    def _draw_instruction_pill(self, painter: QPainter):
        text = "Click a point, or drag a box.  Esc cancels."
        font = QFont("Segoe UI", 11)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(text) + 40
        pill = QRectF(24, 24, width, 40)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(29, 27, 32, 235))
        painter.drawRoundedRect(pill, 20, 20)
        painter.setPen(QColor(Tokens.TEXT))
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.set_cursor_position(event.position().toPoint())
            self.start_pos = self.cursor_pos
            self.current_pos = self.start_pos
            self.update()

    def mouseMoveEvent(self, event):
        self.set_cursor_position(event.position().toPoint())
        if self.start_pos:
            self.current_pos = self.cursor_pos
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or not self.start_pos:
            return
        end_pos = event.position().toPoint()
        rect = QRect(self.start_pos, end_pos).normalized()
        global_top_left = self.mapToGlobal(rect.topLeft())
        if rect.width() > 8 and rect.height() > 8:
            target = {
                "type": "area",
                "x": global_top_left.x(),
                "y": global_top_left.y(),
                "width": rect.width(),
                "height": rect.height(),
            }
        else:
            point = self.mapToGlobal(end_pos)
            target = {"type": "point", "x": point.x(), "y": point.y()}
        self.captured.emit(target_with_monitor(target, self.geometry(), self.monitor_index))
        self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.canceled.emit()
            self.close()

    def set_cursor_position(self, point: QPoint):
        self.cursor_pos = point
        self.update()

    def coordinate_label(self) -> str:
        if self.cursor_pos is None:
            return ""
        point = self.mapToGlobal(self.cursor_pos)
        return f"X: {point.x()}   Y: {point.y()}"

    def _draw_xy_guides(self, painter: QPainter):
        if self.cursor_pos is None:
            return
        painter.setPen(QColor(125, 227, 244, 190))
        painter.drawLine(self.cursor_pos.x(), 0, self.cursor_pos.x(), self.height())
        painter.drawLine(0, self.cursor_pos.y(), self.width(), self.cursor_pos.y())
        label = self.coordinate_label()
        font = QFont("Segoe UI", 10)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(label) + 24
        label_x = min(self.cursor_pos.x() + 16, max(12, self.width() - width - 12))
        label_y = max(76, self.cursor_pos.y() - 40)
        pill = QRectF(label_x, label_y, width, 28)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(29, 27, 32, 235))
        painter.drawRoundedRect(pill, 14, 14)
        painter.setPen(QColor(Tokens.ON_PRIMARY_CONTAINER))
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, label)


class MultiScreenCaptureOverlay(QObject):
    captured = Signal(dict)
    canceled = Signal()

    def __init__(self, geometries: list[QRect] | None = None):
        super().__init__()
        self._completed = False
        self.overlays = [
            CaptureOverlay(geometry, index)
            for index, geometry in enumerate(geometries or screen_geometries())
        ]
        for overlay in self.overlays:
            overlay.captured.connect(self._captured)
            overlay.canceled.connect(self._canceled)

    def show(self):
        for overlay in self.overlays:
            overlay.show()

    def activateWindow(self):
        if self.overlays:
            self.overlays[0].activateWindow()

    def close(self):
        for overlay in self.overlays:
            overlay.close()

    def _captured(self, target: dict):
        if self._completed:
            return
        self._completed = True
        self.close()
        self.captured.emit(target)

    def _canceled(self):
        if self._completed:
            return
        self._completed = True
        self.close()
        self.canceled.emit()


class AutoRecordOverlay(QWidget):
    def __init__(self, geometry: QRect | None = None):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setGeometry(geometry or virtual_screen_geometry())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(16, 14, 20, 80))
        text = "●  Auto record is on — use the floating bar to add each step."
        font = QFont("Segoe UI", 11)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(text) + 40
        pill = QRectF(24, 24, width, 40)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(29, 27, 32, 235))
        painter.drawRoundedRect(pill, 20, 20)
        painter.setPen(QColor(Tokens.ERROR))
        painter.drawText(pill, Qt.AlignmentFlag.AlignCenter, text)


class MultiScreenAutoRecordOverlay(QObject):
    def __init__(self, geometries: list[QRect] | None = None):
        super().__init__()
        self.overlays = [AutoRecordOverlay(geometry) for geometry in (geometries or screen_geometries())]

    def show(self):
        for overlay in self.overlays:
            overlay.show()

    def close(self):
        for overlay in self.overlays:
            overlay.close()


class AutoRecordBar(QWidget):
    click_requested = Signal()
    text_requested = Signal()
    wait_requested = Signal()
    hotkey_requested = Signal()
    focus_requested = Signal()
    finished = Signal()
    canceled = Signal()

    def __init__(self, window_titles: list[str] | None = None):
        super().__init__()
        self.setWindowTitle("Auto Record")
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        surface = QFrame(self)
        surface.setObjectName("autoRecordSurface")
        surface.setStyleSheet(
            f"QFrame#autoRecordSurface {{"
            f" background: {Tokens.SURFACE_CONTAINER};"
            f" border: 1px solid {Tokens.OUTLINE};"
            f" border-radius: 18px; }}"
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(surface)

        self.window_box = QComboBox()
        self.window_box.setEditable(True)
        self.window_box.addItems(window_titles or [])
        self.window_box.setMinimumWidth(280)

        layout = QVBoxLayout(surface)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        window_row = QHBoxLayout()
        window_label = QLabel("Window")
        window_label.setProperty("role", "subtitle")
        window_row.addWidget(window_label)
        window_row.addWidget(self.window_box, 1)
        layout.addLayout(window_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        for label, glyph, signal in [
            ("Click", Glyphs.CURSOR, self.click_requested),
            ("Text", Glyphs.TEXT, self.text_requested),
            ("Wait", Glyphs.CLOCK, self.wait_requested),
            ("Keys", Glyphs.KEYBOARD, self.hotkey_requested),
            ("Window front", Glyphs.WINDOW, self.focus_requested),
        ]:
            button = tonal_button(label, glyph)
            button.clicked.connect(signal.emit)
            action_row.addWidget(button)
        layout.addLayout(action_row)

        finish_row = QHBoxLayout()
        finish_row.addStretch(1)
        finish_button = filled_button("Finish", Glyphs.PLAY)
        cancel_button = danger_button("Cancel")
        finish_button.clicked.connect(self.finished.emit)
        cancel_button.clicked.connect(self.canceled.emit)
        finish_row.addWidget(finish_button)
        finish_row.addWidget(cancel_button)
        layout.addLayout(finish_row)

    def selected_window(self) -> str:
        return self.window_box.currentText().strip()
