"""Qt candidate: a frameless per-pixel translucent desktop companion."""
import time

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QImageReader, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from ..behavior import BehaviorEngine
from ..geometry import top_left_for_anchor
from ..packs import PackError


class CompanionWindow(QWidget):
    def __init__(self, pack, settings, on_changed, *, timer=True, clock=time.monotonic):
        super().__init__()
        self.pack, self.settings, self.on_changed = pack, settings, on_changed
        self.temporary_fallback = False
        self.engine = BehaviorEngine(pack.behavior, clock=clock, frequency=settings.frequency)
        self._images = {}
        QImageReader.setAllocationLimit(64)
        for name, sprite in pack.sprites.items():
            reader = QImageReader(str(sprite.path), b"png")
            image = reader.read()
            if image.isNull() or image.width() != sprite.width or image.height() != sprite.height:
                raise PackError(f"cannot decode PNG: {sprite.name}")
            self._images[name] = image
        self._press_pos = self._press_anchor = None
        self._dragging = False
        self.current_sprite = pack.sprite(pack.fallback)
        self._pose = None
        self._pose_since = self.engine.clock()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setMouseTracking(True)
        self._apply_flags(show=False)
        self.show_pose(pack.fallback)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        if timer:
            self.timer.start(100)

    def _apply_flags(self, *, show=True):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus
        if self.settings.topmost:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        if self.settings.click_through:
            flags |= Qt.WindowType.WindowTransparentForInput
        was_visible = self.isVisible()
        self.setWindowFlags(flags)
        if show and was_visible:
            self.show()

    def apply_flags(self):
        self._apply_flags()
        self.show_pose(self.engine.pose)

    def show_pose(self, name):
        pose = self.pack.sprite(name).name
        now = self.engine.clock()
        if pose != self._pose:
            self._pose = pose
            self._pose_since = now
        sprite = self.pack.frame(pose, now - self._pose_since) if self.settings.motion else self.pack.sprite(pose)
        self._show_sprite(sprite)

    def _show_sprite(self, sprite):
        self.current_sprite = sprite
        sprite, scale = self.current_sprite, self.settings.scale / self.pack.pixel_ratio
        self.setFixedSize(max(1, round(sprite.width * scale)), max(1, round(sprite.height * scale)))
        if self.settings.x is not None and self.settings.y is not None:
            self.move(*top_left_for_anchor((self.settings.x, self.settings.y), sprite.origin, scale))
        self.update()

    def _tick(self):
        pose = self.pack.sprite(self.engine.update()).name
        if pose != self._pose:
            self.show_pose(pose)
            return
        sprite = self.pack.frame(pose, self.engine.clock() - self._pose_since) if self.settings.motion else self.pack.sprite(pose)
        if sprite.name != self.current_sprite.name:
            self._show_sprite(sprite)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        layers = {"behind": [], "front": []}
        if not self.temporary_fallback and self.settings.wardrobe_pack == self.pack.id:
            for slot_id, slot in self.pack.wardrobe.items():
                option = slot.options.get(self.settings.wardrobe.get(slot_id))
                if option is not None:
                    frame = option.frames.get(self.current_sprite.name)
                    if frame is not None:
                        layers[slot.layer].append(frame)
        for name in layers["behind"]:
            self._draw_layer(painter, name)
        painter.drawImage(QRectF(self.rect()), self._images[self.current_sprite.name])
        for name in layers["front"]:
            self._draw_layer(painter, name)

    def _draw_layer(self, painter, name):
        base, layer = self.current_sprite, self.pack.sprites[name]
        sx, sy = self.width() / base.width, self.height() / base.height
        bounds = QRectF((base.origin[0] - layer.origin[0]) * sx,
                        (base.origin[1] - layer.origin[1]) * sy,
                        layer.width * sx, layer.height * sy)
        painter.drawImage(bounds, self._images[name])

    def enterEvent(self, event):
        self.engine.handle("hover")
        self.show_pose(self.engine.pose)
        super().enterEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.globalPosition().toPoint()
            self._press_anchor = QPoint(self.settings.x, self.settings.y)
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
            self.engine.handle("drag_start")
        if self._dragging:
            anchor = self._press_anchor + offset
            self.settings.x, self.settings.y = anchor.x(), anchor.y()
            self.show_pose(self.engine.pose)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._press_pos is not None:
            self.engine.handle("drag_end" if self._dragging else "click")
            self._press_pos = self._press_anchor = None
            self._dragging = False
            self.show_pose(self.engine.pose)
            self.on_changed()
            event.accept()
        else:
            super().mouseReleaseEvent(event)
