"""A low, movable pond with a little looping frog sprite."""
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap

from ..scene import POND_HEIGHT, POND_WIDTH, pond_frame_at
from ..resources import scenery_art_path
from .artwork import load_scenery_pixmap
from .couch import CouchWindow


def _frog_sprite(pose):
    image = QPixmap(30, 23)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#31532f"), 1.2))
    painter.setBrush(QColor("#9dbd59"))
    painter.drawEllipse(QRectF(3, 9 if pose != 1 else 7, 24, 12 if pose != 1 else 14))
    painter.drawEllipse(QRectF(5, 5, 8, 8))
    painter.drawEllipse(QRectF(17, 5, 8, 8))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#1f3025"))
    painter.drawEllipse(QRectF(8, 7, 3, 3))
    painter.drawEllipse(QRectF(20, 7, 3, 3))
    if pose == 1:
        painter.setPen(QPen(QColor("#31532f"), 2))
        painter.drawLine(QPointF(5, 18), QPointF(1, 22))
        painter.drawLine(QPointF(25, 18), QPointF(29, 22))
    elif pose == 2:
        painter.setPen(QPen(QColor("#31532f"), 2))
        painter.drawLine(QPointF(5, 18), QPointF(1, 18))
        painter.drawLine(QPointF(25, 18), QPointF(29, 18))
    painter.end()
    return image


class PondWindow(CouchWindow):
    def __init__(self, settings, *, clock=time.monotonic):
        self.clock = clock
        self.started_at = clock()
        self.paused_elapsed = 0.0
        super().__init__(settings, artwork="pond.png")
        self.frog_art = load_scenery_pixmap(scenery_art_path("little-frog.png"))
        self.frog_sprites = tuple(_frog_sprite(i) for i in range(3))
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self.update)
        self.set_animation(settings.motion)

    def update_geometry(self):
        scale = self.settings.scale
        self.setFixedSize(round(POND_WIDTH * scale), round(POND_HEIGHT * scale))
        self.move(self.settings.x, self.settings.y)
        self.update()

    def set_animation(self, enabled):
        if enabled:
            if not self.timer.isActive():
                self.started_at = self.clock() - self.paused_elapsed
            self.settings.motion = True
            self.timer.start()
        else:
            if self.timer.isActive():
                self.paused_elapsed = self.clock() - self.started_at
            self.settings.motion = False
            self.timer.stop()
        self.update()

    def paintEvent(self, event):
        elapsed = self.clock() - self.started_at if self.settings.motion else self.paused_elapsed
        frame = pond_frame_at(elapsed)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.scale(self.settings.scale, self.settings.scale)

        if not self.scenery_art.isNull():
            # Preserve the original file; skip transparent padding at render
            # time so the wide pond still fits the existing 760x150 viewport.
            painter.drawPixmap(QRectF(0, 0, POND_WIDTH, POND_HEIGHT), self.scenery_art,
                               QRectF(0, 171, 2172, 488))
            if frame.ripple_radius:
                color = QColor("#d7f8e8")
                color.setAlphaF(frame.ripple_alpha * .8)
                painter.setPen(QPen(color, 1.7))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                radius = frame.ripple_radius
                painter.drawEllipse(QRectF(460 - radius, 115 - radius * .22, radius * 2, radius * .44))
                if radius > 15:
                    painter.drawEllipse(QRectF(460 - radius * .58, 115 - radius * .13,
                                              radius * 1.16, radius * .26))
            if frame.frog_visible:
                x, y = frame.frog_x - 20, frame.frog_y + 18
                if self.frog_art.isNull():
                    painter.drawPixmap(QPointF(x - 15, y - 21), self.frog_sprites[frame.frog_frame])
                else:
                    painter.save()
                    painter.translate(x, y)
                    if frame.frog_frame == 1:
                        painter.rotate(-12)
                    elif frame.frog_frame == 2:
                        painter.rotate(5)
                    painter.drawPixmap(QRectF(-19, -29, 38, 29), self.frog_art,
                                       QRectF(476, 279, 609, 467))
                    painter.restore()
            painter.end()
            return

        # The shallow shape stays clear of the tall character windows above it.
        shore = QPainterPath()
        shore.moveTo(12, 108)
        shore.cubicTo(25, 67, 145, 56, 258, 66)
        shore.cubicTo(378, 48, 582, 57, 710, 77)
        shore.cubicTo(758, 85, 758, 128, 710, 135)
        shore.cubicTo(544, 155, 201, 150, 48, 137)
        shore.cubicTo(19, 135, 5, 123, 12, 108)
        painter.setPen(QPen(QColor("#657654"), 2))
        painter.setBrush(QColor("#526746"))
        painter.drawPath(shore)
        water = QLinearGradient(0, 75, 0, 140)
        water.setColorAt(0, QColor("#5ca294"))
        water.setColorAt(1, QColor("#255d60"))
        painter.setPen(QPen(QColor("#9ad3aa"), 1.5))
        painter.setBrush(water)
        painter.drawEllipse(QRectF(32, 75, 695, 64))

        # A rock and a friendly big frog are the two stable seat surfaces.
        rock = QPainterPath()
        rock.moveTo(78, 112)
        rock.cubicTo(79, 85, 105, 72, 141, 78)
        rock.cubicTo(177, 72, 192, 91, 198, 111)
        rock.closeSubpath()
        painter.setPen(QPen(QColor("#59665f"), 2))
        painter.setBrush(QColor("#a4aaa0"))
        painter.drawPath(rock)
        painter.setPen(QPen(QColor("#d1d6c8"), 1.5))
        painter.drawArc(QRectF(95, 80, 76, 26), 25 * 16, 105 * 16)

        painter.setPen(QPen(QColor("#395b36"), 2))
        painter.setBrush(QColor("#76a553"))
        painter.drawEllipse(QRectF(580, 69, 90, 43))
        painter.drawEllipse(QRectF(584, 55, 28, 27))
        painter.drawEllipse(QRectF(638, 55, 28, 27))
        painter.setBrush(QColor("#e1edc1"))
        painter.drawEllipse(QRectF(592, 61, 11, 11))
        painter.drawEllipse(QRectF(647, 61, 11, 11))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#243d2b"))
        painter.drawEllipse(QRectF(596, 64, 4, 5))
        painter.drawEllipse(QRectF(651, 64, 4, 5))
        painter.setPen(QPen(QColor("#395b36"), 1.5))
        painter.drawArc(QRectF(607, 74, 36, 20), 200 * 16, 140 * 16)

        # Lily pad, then the animated foreground frog and its ripples.
        painter.setPen(QPen(QColor("#426e40"), 1.5))
        painter.setBrush(QColor("#93b967"))
        painter.drawEllipse(QRectF(363, 72, 74, 22))
        if frame.ripple_radius:
            color = QColor("#d2f4dd")
            color.setAlphaF(frame.ripple_alpha)
            painter.setPen(QPen(color, 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            radius = frame.ripple_radius
            painter.drawEllipse(QRectF(480 - radius, 99 - radius * .22, radius * 2, radius * .44))
            if radius > 15:
                painter.drawEllipse(QRectF(480 - radius * .58, 99 - radius * .13,
                                          radius * 1.16, radius * .26))
        if frame.frog_visible:
            painter.drawPixmap(QPointF(frame.frog_x - 15, frame.frog_y - 21),
                               self.frog_sprites[frame.frog_frame])

        # Small cattails sway independently of the swimming frog.
        sway = math.sin(elapsed * 1.4) * 3
        for x, height in ((42, 42), (57, 31), (708, 38)):
            painter.setPen(QPen(QColor("#6f8d52"), 2.5))
            painter.drawLine(QPointF(x, 100), QPointF(x + sway, 100 - height))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#84583e"))
            painter.drawRoundedRect(QRectF(x + sway - 3, 89 - height, 7, 15), 3, 3)
        painter.end()
