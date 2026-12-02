"""A movable couch for shared desktop scenes."""
from PySide6.QtCore import QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from ..scene import COUCH_HEIGHT, COUCH_WIDTH
from ..resources import scenery_art_path
from .artwork import load_scenery_pixmap


class CouchWindow(QWidget):
    move_requested = Signal(int, int)
    move_finished = Signal()
    context_requested = Signal(QPoint)

    def __init__(self, settings, *, artwork="couch.png"):
        super().__init__()
        self.settings = settings
        self.scenery_art = load_scenery_pixmap(scenery_art_path(artwork))
        self._press_pos = self._press_origin = None
        self._dragging = False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                            Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.WindowStaysOnTopHint)
        self.update_geometry()

    def update_geometry(self):
        scale = self.settings.scale
        self.setFixedSize(round(COUCH_WIDTH * scale), round(COUCH_HEIGHT * scale))
        self.move(self.settings.x, self.settings.y)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.scale(self.settings.scale, self.settings.scale)
        if not self.scenery_art.isNull():
            height = COUCH_WIDTH * self.scenery_art.height() / self.scenery_art.width()
            target = QRectF(0, (COUCH_HEIGHT - height) / 2, COUCH_WIDTH, height)
            painter.drawPixmap(target, self.scenery_art, QRectF(self.scenery_art.rect()))
            painter.end()
            return
        painter.setPen(QPen(QColor("#d6a65f"), 3))
        painter.setBrush(QColor("#281a22"))
        painter.drawRoundedRect(QRectF(45, 165, 42, 43), 8, 8)
        painter.drawRoundedRect(QRectF(433, 165, 42, 43), 8, 8)
        painter.setBrush(QColor("#572b3c"))
        painter.drawRoundedRect(QRectF(55, 20, 410, 140), 38, 38)
        painter.setBrush(QColor("#70364a"))
        painter.drawRoundedRect(QRectF(68, 105, 384, 72), 24, 24)
        painter.setBrush(QColor("#4b2535"))
        painter.drawRoundedRect(QRectF(15, 92, 74, 90), 25, 25)
        painter.drawRoundedRect(QRectF(431, 92, 74, 90), 25, 25)
        painter.setPen(QPen(QColor("#ad6d71"), 2))
        painter.drawLine(260, 112, 260, 163)
        painter.end()

    def contextMenuEvent(self, event):
        event.accept()
        self.context_requested.emit(event.globalPos())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._press_origin = QPoint(self.settings.x, self.settings.y)
            self._dragging = False
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press_pos is None:
            return
        offset = event.globalPosition().toPoint() - self._press_pos
        if not self._dragging and offset.manhattanLength() >= QApplication.startDragDistance():
            self._dragging = True
        if self._dragging:
            point = self._press_origin + offset
            self.move_requested.emit(point.x(), point.y())
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._press_pos is not None:
            if self._dragging:
                self.move_finished.emit()
            self._press_pos = self._press_origin = None
            self._dragging = False
            event.accept()
        else:
            super().mouseReleaseEvent(event)
