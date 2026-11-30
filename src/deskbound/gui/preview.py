"""Small conventional asset viewer for pack authors."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QComboBox, QLabel, QMainWindow, QSizePolicy, QVBoxLayout, QWidget


class PackPreview(QMainWindow):
    def __init__(self, pack):
        super().__init__()
        self.pack = pack
        self.setWindowTitle(f"Deskbound asset preview — {pack.name}")
        self.resize(420, 420)
        central = QWidget()
        layout = QVBoxLayout(central)
        self.selector = QComboBox()
        self.selector.addItems(list(pack.sprites))
        self.selector.setCurrentText(pack.fallback)
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.image.setMinimumSize(1, 1)
        self.original_pixmap = QPixmap()
        self.image.setStyleSheet("background: #d4d4d4; border: 1px solid #999;")
        self.info = QLabel()
        self.info.setWordWrap(True)
        layout.addWidget(self.selector)
        layout.addWidget(self.image, 1)
        layout.addWidget(self.info)
        self.setCentralWidget(central)
        self.selector.currentTextChanged.connect(self.show_sprite)
        self.show_sprite(pack.fallback)

    def show_sprite(self, name):
        sprite = self.pack.sprite(name)
        self.original_pixmap = QPixmap(str(sprite.path))
        self._fit_image()
        self.info.setText(f"{sprite.name}: {sprite.width} × {sprite.height}; origin {sprite.origin}; {sprite.path.name}")

    def _fit_image(self):
        if not self.original_pixmap.isNull():
            self.image.setPixmap(self.original_pixmap.scaled(
                self.image.contentsRect().size(), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_image()
