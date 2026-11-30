"""Small conventional asset viewer for pack authors."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QComboBox, QLabel, QMainWindow, QVBoxLayout, QWidget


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
        pixmap = QPixmap(str(sprite.path))
        self.image.setPixmap(pixmap)
        self.info.setText(f"{sprite.name}: {sprite.width} × {sprite.height}; origin {sprite.origin}; {sprite.path.name}")
