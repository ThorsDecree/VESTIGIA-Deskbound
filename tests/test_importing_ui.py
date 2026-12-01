import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication, QMenu
except ImportError:
    QApplication = None

if QApplication is not None:
    from deskbound.gui.controller import DesktopController
    from deskbound.resources import example_pack_path
    from deskbound.settings import load_settings


def pack_zip(path, *, corrupt_image=False):
    root = example_pack_path()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for item in root.rglob("*"):
            if not item.is_file():
                continue
            name = "friend/" + item.relative_to(root).as_posix()
            if corrupt_image and item.name == "stand.png":
                archive.writestr(name, item.read_bytes()[:24] + b"broken PNG")
            else:
                archive.write(item, name)


@unittest.skipIf(QApplication is None, "PySide6 is not installed")
class ImportMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_tray_adds_an_imported_companion_and_saves_its_path(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "friend.zip"
            pack_zip(source)
            path = root / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            controller.menu = QMenu()
            controller._rebuild_menu()
            action = next(a for a in controller.menu.actions() if a.text() == "Add companion from ZIP…")
            with patch("deskbound.gui.controller.QFileDialog.getOpenFileName", return_value=(str(source), "")):
                action.trigger()
            self.assertEqual(len(controller.windows), 2)
            self.assertEqual(controller.windows[1].pack.id, "org.vestigia.example-pip")
            installed = Path(controller.settings[1].pack)
            # Windows can spell the same directory using its short 8.3 name.
            self.assertTrue(installed.parent.samefile(root / "packs"))
            self.assertTrue((installed / "manifest.json").is_file())
            self.assertEqual(load_settings(path)[1].pack, str(installed))
            controller.shutdown()

    def test_zip_replacement_tracks_its_character_when_another_is_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "friend.zip"
            pack_zip(source)
            controller = DesktopController(self.app, root / "settings.json", use_tray=False, show_windows=False)
            controller.add_instance()
            controller.add_instance()
            target = controller.settings[1]
            controller.menu = QMenu()
            controller._rebuild_menu()
            companion = next(a.menu() for a in controller.menu.actions() if a.text().endswith(" #2"))
            action = next(a for a in companion.actions() if a.text() == "Use character pack from ZIP…")

            def choose(*args):
                controller.remove_instance(0)
                return str(source), ""

            with patch("deskbound.gui.controller.QFileDialog.getOpenFileName", side_effect=choose):
                action.trigger()
            self.assertIs(controller.settings[0], target)
            self.assertTrue(Path(target.pack).is_dir())
            self.assertEqual(controller.settings[1].pack, "example")
            controller.shutdown()

    def test_bad_png_does_not_replace_or_install_a_pack(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "broken.zip"
            pack_zip(source, corrupt_image=True)
            path = root / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            original = controller.windows[0]
            before = path.read_bytes()
            with patch("deskbound.gui.controller.QFileDialog.getOpenFileName", return_value=(str(source), "")), \
                 patch("deskbound.gui.controller.QMessageBox.warning") as warning:
                controller.choose_zip_pack(0)
            warning.assert_called_once()
            self.assertIs(controller.windows[0], original)
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse((root / "packs").exists() and any((root / "packs").iterdir()))
            controller.shutdown()

    def test_removed_target_during_zip_dialog_leaves_no_installation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "friend.zip"
            pack_zip(source)
            controller = DesktopController(self.app, root / "settings.json", use_tray=False, show_windows=False)
            controller.add_instance()

            def choose(*args):
                controller.remove_instance(1)
                return str(source), ""

            with patch("deskbound.gui.controller.QFileDialog.getOpenFileName", side_effect=choose):
                controller.choose_zip_pack(1)
            self.assertEqual(len(controller.windows), 1)
            self.assertFalse((root / "packs").exists())
            controller.shutdown()

    def test_reimport_of_same_character_keeps_its_wardrobe_choice(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "friend.zip"
            pack_zip(source)
            path = root / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            controller.set_wardrobe(0, "outfit", "violet_sweater")
            with patch("deskbound.gui.controller.QFileDialog.getOpenFileName", return_value=(str(source), "")):
                controller.choose_zip_pack(0)
            self.assertEqual(controller.settings[0].wardrobe, {"outfit": "violet_sweater"})
            self.assertEqual(load_settings(path)[0].wardrobe, {"outfit": "violet_sweater"})
            controller.shutdown()

    def test_add_zip_checks_the_limit_again_after_the_dialog(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "friend.zip"
            pack_zip(source)
            controller = DesktopController(self.app, root / "settings.json", use_tray=False, show_windows=False)

            def choose(*args):
                controller.add_instance()
                return str(source), ""

            with patch("deskbound.gui.controller.MAX_INSTANCES", 2), \
                 patch("deskbound.gui.controller.QFileDialog.getOpenFileName", side_effect=choose):
                controller.choose_zip_for_new_companion()
            self.assertEqual(len(controller.windows), 2)
            self.assertFalse((root / "packs").exists())
            controller.shutdown()


if __name__ == "__main__":
    unittest.main()
