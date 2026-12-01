"""Regenerate Pip's CC0 wardrobe demonstration using the existing Qt dependency."""
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF

ROOT = Path(__file__).resolve().parents[1] / "src/deskbound/data/example/sprites"


def canvas():
    image = QImage(256, 256, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    return image, painter


def sweater(filename, fill, trim):
    image, painter = canvas()
    painter.setPen(QPen(QColor("#263641"), 3))
    painter.setBrush(QColor(fill))
    painter.drawPolygon(QPolygonF([QPointF(76, 159), QPointF(91, 154), QPointF(128, 161),
                                  QPointF(165, 154), QPointF(180, 159), QPointF(169, 204),
                                  QPointF(86, 204)]))
    painter.setPen(QPen(QColor(trim), 5))
    painter.drawLine(QPointF(88, 196), QPointF(167, 196))
    painter.setPen(QPen(QColor(trim), 3))
    painter.drawLine(QPointF(109, 162), QPointF(128, 173))
    painter.drawLine(QPointF(128, 173), QPointF(147, 162))
    painter.setBrush(QColor(trim))
    painter.drawEllipse(QRectF(123, 180, 10, 10))
    painter.end()
    if not image.save(str(ROOT / filename)):
        raise RuntimeError(f"Could not write {filename}")


def wand():
    image, painter = canvas()
    painter.setPen(QPen(QColor("#694526"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    painter.drawLine(QPointF(59, 164), QPointF(32, 93))
    path = QPainterPath()
    points = [(30, 68), (35, 81), (49, 81), (38, 89), (42, 103),
              (30, 95), (18, 103), (22, 89), (11, 81), (25, 81)]
    path.moveTo(*points[0])
    for x, y in points[1:]:
        path.lineTo(x, y)
    path.closeSubpath()
    painter.setPen(QPen(QColor("#8e5b25"), 2))
    painter.fillPath(path, QColor("#ffdc6d"))
    painter.drawPath(path)
    painter.end()
    if not image.save(str(ROOT / "wardrobe-star-wand.png")):
        raise RuntimeError("Could not write star wand")


if __name__ == "__main__":
    sweater("wardrobe-violet-sweater.png", "#7950a4", "#f4d686")
    sweater("wardrobe-teal-sweater.png", "#247d7a", "#f2b1a5")
    wand()
