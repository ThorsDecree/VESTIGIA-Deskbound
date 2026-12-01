"""A read-only mirror for inspecting poses and trying wardrobe combinations."""
from PySide6.QtCore import QEvent, QRectF, Qt, Signal
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QComboBox, QFormLayout, QLabel, QMainWindow,
                               QPlainTextEdit, QScrollArea, QSizePolicy,
                               QVBoxLayout, QWidget)

from .composition import draw_composition, load_images


def behavior_frames(pack):
    """List authored behavior and animation frames, excluding unused layers."""
    spec = pack.behavior
    names = [spec.default, *spec.click, spec.drag, spec.drop]
    if spec.hover is not None:
        names.append(spec.hover)
    names.extend(sprite for sprite, _, _ in spec.idle)
    names.extend(activity.sprite for activity in spec.activities.values())
    for pose in tuple(dict.fromkeys(names)):
        names.extend(sprite for sprite, _ in pack.animations.get(pose, ()))
    return tuple(dict.fromkeys(names))


class PreviewImage(QLabel):
    resized = Signal()

    def event(self, event):
        result = super().event(event)
        if event.type() == QEvent.Type.DevicePixelRatioChange:
            self.resized.emit()
        return result

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resized.emit()


class PackPreview(QMainWindow):
    def __init__(self, pack, *, initial_choices=None, images=None):
        super().__init__()
        self.pack = pack
        self._images = load_images(pack) if images is None else images
        self._shown_name = pack.fallback
        self._choices = {}
        self.wardrobe_controls = {}
        self.setWindowTitle(f"Deskbound pack mirror — {pack.name}")
        self.resize(520, 650)
        central = QWidget()
        layout = QVBoxLayout(central)

        layout.addWidget(QLabel("Pose or sprite image"))
        self.selector = QComboBox()
        self.selector.addItems(list(pack.sprites))
        self.selector.setCurrentText(pack.fallback)
        layout.addWidget(self.selector)

        self.image = PreviewImage()
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.image.setMinimumSize(48, 48)
        self.original_pixmap = QPixmap()
        self.image.resized.connect(self._fit_image)
        self.image.setStyleSheet("background: #d4d4d4; border: 1px solid #999;")
        layout.addWidget(self.image, 1)

        self.info = QLabel()
        self.info.setTextFormat(Qt.TextFormat.PlainText)
        self.info.setWordWrap(True)
        layout.addWidget(self.info)

        if pack.wardrobe:
            note = QLabel("Wardrobe — preview only; companion and files stay unchanged")
            note.setWordWrap(True)
            layout.addWidget(note)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setMaximumHeight(130)
            controls = QWidget()
            form = QFormLayout(controls)
            for slot_id, slot in pack.wardrobe.items():
                label = QLabel(slot.label)
                label.setTextFormat(Qt.TextFormat.PlainText)
                combo = QComboBox()
                combo.addItem("None", None)
                for option_id, option in slot.options.items():
                    combo.addItem(option.label, option_id)
                selected = (initial_choices or {}).get(slot_id)
                if selected is not None:
                    index = combo.findData(selected)
                    if index >= 0:
                        combo.setCurrentIndex(index)
                self.wardrobe_controls[slot_id] = combo
                form.addRow(label, combo)
            scroll.setWidget(controls)
            layout.addWidget(scroll)

        layout.addWidget(QLabel("Artwork coverage"))
        self.coverage = QPlainTextEdit()
        self.coverage.setReadOnly(True)
        self.coverage.setMaximumHeight(100)
        self.coverage.setMinimumHeight(55)
        layout.addWidget(self.coverage)
        self.setCentralWidget(central)
        self.selector.currentTextChanged.connect(self.show_sprite)
        for combo in self.wardrobe_controls.values():
            combo.currentIndexChanged.connect(lambda _: self.show_sprite(self._shown_name))
        self.show_sprite(pack.fallback)

    def show_sprite(self, name):
        sprite = self.pack.sprite(name)
        self._shown_name = sprite.name
        choices = {key: combo.currentData() for key, combo in self.wardrobe_controls.items()
                   if combo.currentData() is not None}
        self._choices = choices
        self.original_pixmap = QPixmap.fromImage(self._render(sprite, choices, sprite.width, sprite.height))
        self._fit_image()
        self.info.setText(f"{sprite.name}: {sprite.width} × {sprite.height}; origin {sprite.origin}; {sprite.path.name}")
        self._show_coverage(sprite, choices)

    def _show_coverage(self, sprite, choices):
        if not self.pack.wardrobe:
            self.coverage.setPlainText("This pack has no wardrobe choices. You can still inspect every sprite.")
            return
        if not choices:
            self.coverage.setPlainText("No wardrobe choices selected. Choose an outfit or prop to check its artwork.")
            return
        lines = [f"Selected image: {sprite.name}"]
        frames = behavior_frames(self.pack)
        for slot_id, option_id in choices.items():
            slot = self.pack.wardrobe[slot_id]
            option = slot.options[option_id]
            state = "mapped" if sprite.name in option.frames else "not mapped; hidden"
            missing = [name for name in frames if name not in option.frames]
            lines.append(f"{slot.label} / {option.label}: {state} on this image.")
            lines.append("  Missing behavior/animation frames: " + (", ".join(missing) if missing else "none"))
        self.coverage.setPlainText("\n".join(lines))

    def _render(self, sprite, choices, width, height, ratio=1.0):
        # Match Qt's positive half-up rounding for physical pixel dimensions.
        composite = QImage(max(1, int(width * ratio + 0.5)), max(1, int(height * ratio + 0.5)),
                           QImage.Format.Format_ARGB32_Premultiplied)
        composite.setDevicePixelRatio(ratio)
        composite.fill(Qt.GlobalColor.transparent)
        painter = QPainter(composite)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        draw_composition(painter, self.pack, self._images, sprite, choices, QRectF(0, 0, width, height))
        painter.end()
        return composite

    def _fit_image(self):
        if not self.original_pixmap.isNull():
            size = self.original_pixmap.size().scaled(self.image.contentsRect().size(),
                                                      Qt.AspectRatioMode.KeepAspectRatio)
            if size.width() > 0 and size.height() > 0:
                sprite = self.pack.sprite(self._shown_name)
                self.image.setPixmap(QPixmap.fromImage(self._render(sprite, self._choices,
                                                                    size.width(), size.height(),
                                                                    self.image.devicePixelRatioF())))

    def event(self, event):
        result = super().event(event)
        if (event.type() == QEvent.Type.DevicePixelRatioChange and
                hasattr(self, "image") and hasattr(self, "original_pixmap")):
            self._fit_image()
        return result

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_image()
