import os
import json
import shutil
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None

if QApplication is not None:
    from deskbound.gui.window import CompanionWindow
    from deskbound.packs import load_pack
    from deskbound.resources import example_pack_path
    from deskbound.settings import InstanceSettings


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.pack = load_pack(example_pack_path())

    def test_changing_pose_keeps_anchor_and_updates_image(self):
        instance = InstanceSettings(x=300, y=400)
        window = CompanionWindow(self.pack, instance, lambda: None, timer=False)
        old = window.current_sprite
        window.show_pose("sign")
        self.assertNotEqual(window.current_sprite.name, old.name)
        self.assertEqual((instance.x, instance.y), (300, 400))
        self.assertEqual(window.x() + window.current_sprite.origin[0], 300)
        self.assertEqual(window.y() + window.current_sprite.origin[1], 400)
        window.close()

    def test_click_triggers_reaction(self):
        instance = InstanceSettings(x=300, y=400)
        window = CompanionWindow(self.pack, instance, lambda: None, timer=False)
        window.show()
        QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
        self.assertEqual(window.engine.pose, "wink")
        window.close()

    def test_drag_moves_anchor_and_release_reacts(self):
        instance = InstanceSettings(x=300, y=400)
        window = CompanionWindow(self.pack, instance, lambda: None, timer=False)
        window.show()
        QTest.mousePress(window, Qt.MouseButton.LeftButton, pos=QPoint(128, 120))
        QTest.mouseMove(window, QPoint(158, 140), delay=1)
        self.assertEqual(window.engine.pose, "dangle")
        self.assertEqual((instance.x, instance.y), (330, 420))
        QTest.mouseRelease(window, Qt.MouseButton.LeftButton, pos=QPoint(158, 140))
        self.assertEqual(window.engine.pose, "land")
        window.close()


    def test_high_resolution_art_uses_declared_display_ratio(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "pack"
            shutil.copytree(example_pack_path(), root)
            path = root / "manifest.json"
            manifest = json.loads(path.read_text(encoding="utf-8"))
            manifest["pixel_ratio"] = 2
            path.write_text(json.dumps(manifest), encoding="utf-8")
            pack = load_pack(root)
            instance = InstanceSettings(x=300, y=400)
            window = CompanionWindow(pack, instance, lambda: None, timer=False)
            self.assertEqual((window.width(), window.height()), (128, 128))
            self.assertEqual((window.x(), window.y()), (236, 280))
            window.close()

if __name__ == "__main__":
    unittest.main()
