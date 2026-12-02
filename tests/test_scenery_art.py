import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

if QApplication is not None:
    from deskbound import resources
    from deskbound.gui.couch import CouchWindow
    from deskbound.gui.pond import PondWindow
    from deskbound.settings import CouchSettings, PondSettings


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class SceneryArtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_scenery_art_is_available_with_transparent_backgrounds(self):
        artwork = getattr(resources, "scenery_art_path", None)
        self.assertTrue(callable(artwork))
        for name in ("couch.png", "pond.png", "little-frog.png"):
            with self.subTest(name=name):
                image = QImage(str(artwork(name)))
                self.assertFalse(image.isNull())
                self.assertTrue(image.hasAlphaChannel())
                self.assertEqual(image.pixelColor(0, 0).alpha(), 0)

    def test_couch_and_pond_render_detailed_art(self):
        windows = (CouchWindow(CouchSettings(20, 20)), PondWindow(PondSettings(20, 20)))
        try:
            for window in windows:
                window.show()
                self.app.processEvents()
                image = window.grab().toImage()
                colors = {image.pixelColor(x, y).rgba() for x in range(10, image.width(), 7)
                          for y in range(10, image.height(), 7) if image.pixelColor(x, y).alpha() > 100}
                self.assertGreater(len(colors), 100)
        finally:
            windows[1].timer.stop()
            for window in windows:
                window.hide()

    def test_missing_scenery_art_keeps_the_scene_visible(self):
        with TemporaryDirectory() as folder:
            missing = Path(folder) / "missing.png"
            with patch("deskbound.gui.couch.scenery_art_path", return_value=missing), \
                 patch("deskbound.gui.pond.scenery_art_path", return_value=missing):
                windows = (CouchWindow(CouchSettings(20, 20)), PondWindow(PondSettings(20, 20)))
            try:
                for window in windows:
                    window.show()
                    self.app.processEvents()
                    image = window.grab().toImage()
                    self.assertFalse(image.isNull())
                    self.assertTrue(any(image.pixelColor(x, y).alpha() > 100
                                        for x in range(10, image.width(), 25)
                                        for y in range(10, image.height(), 25)))
            finally:
                windows[1].timer.stop()
                for window in windows:
                    window.hide()

    def test_clear_sky_above_pond_has_no_nearly_invisible_artifacts(self):
        pond = PondWindow(PondSettings(20, 20), clock=lambda: 0.0)
        try:
            pond.show()
            self.app.processEvents()
            image = pond.grab().toImage()
            ratio = image.devicePixelRatio()
            self.assertTrue(all(image.pixelColor(round(x * ratio), round(y * ratio)).alpha() == 0
                                for x in range(200, 300) for y in range(0, 35)))
        finally:
            pond.timer.stop()
            pond.hide()
