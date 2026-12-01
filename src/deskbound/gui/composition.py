"""Decode and paint the same registered layers in desktop and preview windows."""
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImageReader

from ..packs import PackError


def load_images(pack):
    images = {}
    QImageReader.setAllocationLimit(64)
    for name, sprite in pack.sprites.items():
        image = QImageReader(str(sprite.path), b"png").read()
        if image.isNull() or image.width() != sprite.width or image.height() != sprite.height:
            raise PackError(f"cannot decode PNG: {sprite.name}")
        images[name] = image
    return images


def draw_composition(painter, pack, images, sprite, choices, bounds):
    layers = {"behind": [], "front": []}
    for slot_id, slot in pack.wardrobe.items():
        option = slot.options.get(choices.get(slot_id))
        if option is not None:
            frame = option.frames.get(sprite.name)
            if frame is not None:
                layers[slot.layer].append(frame)

    def draw_layer(name):
        layer = pack.sprites[name]
        sx, sy = bounds.width() / sprite.width, bounds.height() / sprite.height
        target = QRectF(bounds.x() + (sprite.origin[0] - layer.origin[0]) * sx,
                        bounds.y() + (sprite.origin[1] - layer.origin[1]) * sy,
                        layer.width * sx, layer.height * sy)
        painter.drawImage(target, images[name])

    for name in layers["behind"]:
        draw_layer(name)
    painter.drawImage(bounds, images[sprite.name])
    for name in layers["front"]:
        draw_layer(name)
