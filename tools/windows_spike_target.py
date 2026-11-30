"""An ordinary underlying app for the manual Windows interaction matrix."""
import sys

from PySide6.QtWidgets import QApplication, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget


app = QApplication(sys.argv)
window = QWidget()
window.setWindowTitle("Deskbound spike target")
window.resize(500, 300)
layout = QVBoxLayout(window)
layout.addWidget(QLabel("Keep this field focused while you drag the companion, then try typing."))
field = QLineEdit()
field.setPlaceholderText("Focus and type here")
layout.addWidget(field)
counter = QLabel("Underlying button clicks: 0")
button = QPushButton("Click-through target")
layout.addWidget(button)
layout.addWidget(counter)
clicks = [0]


def clicked():
    clicks[0] += 1
    counter.setText(f"Underlying button clicks: {clicks[0]}")


button.clicked.connect(clicked)
window.show()
field.setFocus()
raise SystemExit(app.exec())
