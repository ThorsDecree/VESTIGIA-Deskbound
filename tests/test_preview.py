import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

if QApplication is not None:
    from deskbound.gui.preview import PackPreview
    from deskbound.packs import load_pack
    from deskbound.resources import example_pack_path


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_large_art_fits_the_preview_area(self):
        window = PackPreview(load_pack(example_pack_path()))
        window.resize(220, 220)
        window.show()
        self.app.processEvents()
        window.show_sprite("sign")
        self.app.processEvents()
        displayed = window.image.pixmap()
        self.assertFalse(displayed.isNull())
        self.assertLessEqual(displayed.width(), window.image.width())
        self.assertLessEqual(displayed.height(), window.image.height())
        window.close()
