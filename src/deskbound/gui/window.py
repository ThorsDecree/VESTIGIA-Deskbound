"""Qt candidate: a frameless per-pixel translucent desktop companion."""
import time

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QApplication, QWidget

from ..behavior import BehaviorEngine
from ..geometry import top_left_for_anchor
from .composition import draw_composition, load_images


class CompanionWindow(QWidget):
    context_requested = Signal(QPoint)
    drag_started = Signal()
    drag_finished = Signal()

    def __init__(self, pack, settings, on_changed, *, timer=True, clock=time.monotonic, images=None):
        super().__init__()
        self.pack, self.settings, self.on_changed = pack, settings, on_changed
        self.temporary_fallback = False
        self.engine = BehaviorEngine(pack.behavior, clock=clock, frequency=settings.frequency)
        self._images = load_images(pack) if images is None else images
        self._press_pos = self._press_anchor = None
        self._dragging = False
        self._flags_after_drag = False
        self._seat_pose = None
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
        if self.settings.topmost or self.seated:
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

    @property
    def seated(self):
        return self._seat_pose is not None

    def set_seated_pose(self, pose):
        was_topmost = self.settings.topmost or self.seated
        self._seat_pose = pose
        if pose is not None:
            self.engine.stop_activity()
            self.engine.override = self.engine.override_until = None
            self.engine.set_frequency(0)
        else:
            self.engine.set_frequency(self.settings.frequency)
        if was_topmost != (self.settings.topmost or self.seated):
            # Recreating a native window in the middle of a drag can lose its
            # mouse capture, so restore its regular band after the release.
            if self._dragging:
                self._flags_after_drag = True
            else:
                self._apply_flags()
        self.show_pose(self.engine.pose)

    def _display_pose(self, name):
        if self._seat_pose is not None and self.engine.override is None:
            return self._seat_pose
        return name

    def show_pose(self, name):
        pose = self.pack.sprite(self._display_pose(name)).name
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
        pose = self.pack.sprite(self._display_pose(self.engine.update())).name
        if pose != self._pose:
            self.show_pose(pose)
            return
        sprite = self.pack.frame(pose, self.engine.clock() - self._pose_since) if self.settings.motion else self.pack.sprite(pose)
        if sprite.name != self.current_sprite.name:
            self._show_sprite(sprite)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        choices = (self.settings.wardrobe if not self.temporary_fallback and
                   self.settings.wardrobe_pack == self.pack.id else {})
        draw_composition(painter, self.pack, self._images, self.current_sprite, choices, QRectF(self.rect()))

    def enterEvent(self, event):
        self.engine.handle("hover")
        self.show_pose(self.engine.pose)
        super().enterEvent(event)

    def contextMenuEvent(self, event):
        if self.settings.click_through:
            event.ignore()
            return
        event.accept()
        self.context_requested.emit(event.globalPos())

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
            self.drag_started.emit()
            self.engine.handle("drag_start")
        if self._dragging:
            anchor = self._press_anchor + offset
            self.settings.x, self.settings.y = anchor.x(), anchor.y()
            self.show_pose(self.engine.pose)
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._press_pos is not None:
            was_dragging = self._dragging
            self.engine.handle("drag_end" if self._dragging else "click")
            self._press_pos = self._press_anchor = None
            self._dragging = False
            if self._flags_after_drag:
                self._flags_after_drag = False
                self._apply_flags()
            self.show_pose(self.engine.pose)
            if was_dragging:
                self.drag_finished.emit()
            self.on_changed()
            event.accept()
        else:
            super().mouseReleaseEvent(event)
