"""Load scenery with imperceptible alpha noise removed in memory."""
from PySide6.QtGui import QImage, QPixmap

_ALPHA_CUTOFF = bytes(0 if value <= 15 else value for value in range(256))


def load_scenery_pixmap(path):
    image = QImage(str(path))
    if image.isNull():
        return QPixmap()
    if image.hasAlphaChannel():
        image = image.convertToFormat(QImage.Format.Format_RGBA8888)
        pixels = image.bits()
        # Tiny isolated alpha values can intercept desktop clicks while being
        # effectively invisible. Keep the original PNG unchanged on disk.
        pixels[3::4] = pixels[3::4].tobytes().translate(_ALPHA_CUTOFF)
    return QPixmap.fromImage(image)
