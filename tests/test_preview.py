import os
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication, QMenu
except ImportError:
    QApplication = None

if QApplication is not None:
    from deskbound.gui.preview import PackPreview
    from deskbound.gui.controller import DesktopController
    from deskbound.gui.window import CompanionWindow
    from deskbound.packs import load_pack
    from deskbound.resources import example_pack_path
    from deskbound.settings import InstanceSettings, load_settings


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
        tolerance = 0.5 / displayed.devicePixelRatioF() + 0.001
        self.assertLessEqual(displayed.deviceIndependentSize().width(), window.image.contentsRect().width() + tolerance)
        self.assertLessEqual(displayed.deviceIndependentSize().height(), window.image.contentsRect().height() + tolerance)
        window.close()

    def test_preview_image_fits_after_controls_change_layout(self):
        preview = PackPreview(load_pack(example_pack_path()))
        preview.resize(520, 650)
        preview.wardrobe_controls["outfit"].setCurrentIndex(1)
        preview.wardrobe_controls["prop"].setCurrentIndex(1)
        preview.show()
        self.app.processEvents()
        pixmap = preview.image.pixmap()
        shown = pixmap.deviceIndependentSize()
        available = preview.image.contentsRect().size()
        tolerance = 0.5 / pixmap.devicePixelRatioF() + 0.001
        self.assertLessEqual(shown.width(), available.width() + tolerance)
        self.assertLessEqual(shown.height(), available.height() + tolerance)
        preview.close()

    def test_outfit_and_prop_preview_match_desktop_composition(self):
        pack = load_pack(example_pack_path())
        preview = PackPreview(pack)
        preview.wardrobe_controls["outfit"].setCurrentIndex(
            preview.wardrobe_controls["outfit"].findData("violet_sweater"))
        preview.wardrobe_controls["prop"].setCurrentIndex(
            preview.wardrobe_controls["prop"].findData("star_wand"))
        item = InstanceSettings(x=300, y=400, wardrobe_pack=pack.id,
                                wardrobe={"outfit": "violet_sweater", "prop": "star_wand"})
        desktop = CompanionWindow(pack, item, lambda: None, timer=False)
        desktop.show()
        desktop_image = desktop.grab().toImage()
        preview_image = preview.original_pixmap.toImage()
        ratio = desktop_image.devicePixelRatioF()
        for point in ((100, 185), (30, 84), (128, 120)):
            with self.subTest(point=point):
                physical = tuple(int((coordinate + 0.5) * ratio) for coordinate in point)
                self.assertEqual(preview_image.pixelColor(*point), desktop_image.pixelColor(*physical))
        self.assertEqual(preview_image.pixelColor(100, 185), QColor("#7950a4"))
        self.assertEqual(preview_image.pixelColor(30, 84), QColor("#ffdc6d"))
        desktop.close()
        preview.close()

    def test_scaled_mirror_uses_the_desktop_layer_rendering_order(self):
        pack = load_pack(example_pack_path())
        choices = {"outfit": "violet_sweater", "prop": "star_wand"}
        preview = PackPreview(pack, initial_choices=choices)
        preview.image.setFixedSize(128, 128)
        preview.show()
        self.app.processEvents()
        rendered = preview.image.pixmap().toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        item = InstanceSettings(x=300, y=400, scale=preview.image.contentsRect().width() / 256,
                                wardrobe_pack=pack.id, wardrobe=choices)
        desktop = CompanionWindow(pack, item, lambda: None, timer=False)
        desktop.show()
        expected = desktop.grab().toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        self.assertEqual(rendered.size(), expected.size())
        self.assertEqual(bytes(rendered.bits()), bytes(expected.bits()))
        desktop.close()
        preview.close()

    def test_high_dpi_mirror_matches_desktop_physical_pixels(self):
        script = r'''
import sys
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
from deskbound.gui.preview import PackPreview
from deskbound.gui.window import CompanionWindow
from deskbound.packs import load_pack
from deskbound.resources import example_pack_path
from deskbound.settings import InstanceSettings
app = QApplication([])
pack = load_pack(example_pack_path())
choices = {"outfit": "violet_sweater", "prop": "star_wand"}
preview = PackPreview(pack, initial_choices=choices)
fixed = int(sys.argv[2])
preview.image.setFixedSize(fixed, fixed)
preview.show()
app.processEvents()
pixmap = preview.image.pixmap()
ratio = float(sys.argv[1])
assert pixmap.devicePixelRatioF() == ratio, (pixmap.devicePixelRatioF(), ratio)
rendered = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
scale = preview.image.contentsRect().width() / 256
item = InstanceSettings(x=300, y=400, scale=scale, wardrobe_pack=pack.id, wardrobe=choices)
desktop = CompanionWindow(pack, item, lambda: None, timer=False)
desktop.show()
expected = desktop.grab().toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
assert rendered.size() == expected.size(), (rendered.size(), expected.size())
assert bytes(rendered.bits()) == bytes(expected.bits()), "mirror differs from desktop pixels"
'''
        for ratio in ("1.25", "1.5", "2"):
            for fixed in ("128", "129"):
                with self.subTest(ratio=ratio, fixed=fixed):
                    env = os.environ.copy()
                    env["QT_SCALE_FACTOR"] = ratio
                    env["QT_QPA_PLATFORM"] = "offscreen"
                    result = subprocess.run([sys.executable, "-c", script, ratio, fixed], env=env,
                                            capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stderr[-2000:])

    def test_pixel_ratio_change_rerenders_the_mirror(self):
        preview = PackPreview(load_pack(example_pack_path()))
        preview.show()
        self.app.processEvents()
        with patch.object(preview, "_render", wraps=preview._render) as render, \
                patch.object(preview.image, "devicePixelRatioF", return_value=1.5):
            self.app.sendEvent(preview.image, QEvent(QEvent.Type.DevicePixelRatioChange))
            self.assertEqual(render.call_args.args[-1], 1.5)
        preview.close()

    def test_window_pixel_ratio_change_rerenders_the_mirror(self):
        preview = PackPreview(load_pack(example_pack_path()))
        preview.show()
        self.app.processEvents()
        with patch.object(preview, "_render", wraps=preview._render) as render, \
                patch.object(preview.image, "devicePixelRatioF", return_value=1.5):
            self.app.sendEvent(preview, QEvent(QEvent.Type.DevicePixelRatioChange))
            self.assertEqual(render.call_args.args[-1], 1.5)
        preview.close()

    def test_coverage_reports_missing_animation_frames_and_activity_poses(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "pack"
            shutil.copytree(example_pack_path(), root)
            manifest = root / "manifest.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["wardrobe"]["outfit"]["options"]["violet_sweater"]["frames"] = {"stand": "sweater_violet"}
            data["behavior"]["activities"] = {"rest": {"label": "Rest", "sprite": "sleep", "duration": 5}}
            # This animation is never selected by behavior; it and its frames
            # must not be reported as missing wearable poses.
            data["animations"]["sweater_teal"] = [{"sprite": "sweater_violet", "duration": 1}]
            manifest.write_text(json.dumps(data), encoding="utf-8")
            preview = PackPreview(load_pack(root))
            control = preview.wardrobe_controls["outfit"]
            control.setCurrentIndex(control.findData("violet_sweater"))
            coverage = preview.coverage.toPlainText()
            self.assertIn("wink", coverage)
            self.assertIn("sleep", coverage)
            self.assertNotIn("sweater_teal", coverage)
            self.assertNotIn("sweater_violet", coverage)
            preview.selector.setCurrentText("sign")
            self.assertIn("sign", preview.coverage.toPlainText())
            self.assertEqual(preview.original_pixmap.toImage().pixelColor(120, 185),
                             QColor("#e8b852"))
            preview.close()

    def test_cropped_front_and_behind_layers_match_the_desktop(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "pack"
            shutil.copytree(example_pack_path(), root)
            manifest = root / "manifest.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["pixel_ratio"] = 2
            crop = QImage(10, 10, QImage.Format.Format_ARGB32)
            crop.fill(QColor("magenta"))
            self.assertTrue(crop.save(str(root / "sprites" / "crop.png")))
            data["sprites"]["front_crop"] = {"file": "sprites/crop.png", "origin": [108, 235]}
            data["sprites"]["back_crop"] = {"file": "sprites/crop.png", "origin": [18, 60]}
            data["wardrobe"] = {
                "front": {"label": "Front", "layer": "front", "options": {
                    "test": {"label": "Test", "frames": {"stand": "front_crop"}}}},
                "back": {"label": "Back", "layer": "behind", "options": {
                    "test": {"label": "Test", "frames": {"stand": "back_crop"}}}},
            }
            manifest.write_text(json.dumps(data), encoding="utf-8")
            pack = load_pack(root)
            preview = PackPreview(pack, initial_choices={"front": "test", "back": "test"})
            item = InstanceSettings(x=300, y=400, wardrobe_pack=pack.id,
                                    wardrobe={"front": "test", "back": "test"})
            desktop = CompanionWindow(pack, item, lambda: None, timer=False)
            desktop.show()
            desktop_image = desktop.grab().toImage()
            preview_image = preview.original_pixmap.toImage()
            self.assertEqual(preview_image.pixelColor(25, 10), QColor("magenta"))
            self.assertEqual(preview_image.pixelColor(115, 185), QColor("#e8b852"))
            ratio = desktop_image.devicePixelRatioF()
            self.assertEqual(desktop_image.pixelColor(int(12 * ratio), int(5 * ratio)), QColor("magenta"))
            self.assertEqual(desktop_image.pixelColor(int(57 * ratio), int(92 * ratio)), QColor("#e8b852"))
            desktop.close()
            preview.close()

    def test_no_wardrobe_packs_keep_the_image_preview(self):
        root = Path(__file__).resolve().parents[1] / "packs" / "bubbles-draft"
        preview = PackPreview(load_pack(root))
        self.assertEqual(preview.wardrobe_controls, {})
        self.assertIn("no wardrobe", preview.coverage.toPlainText().lower())
        preview.selector.setCurrentText("giggle")
        self.assertFalse(preview.original_pixmap.isNull())
        preview.close()

    def test_tray_preview_copies_choices_without_changing_companion(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            controller.set_wardrobe(0, "outfit", "violet_sweater")
            before = path.read_bytes()
            controller.menu = QMenu()
            controller._rebuild_menu()
            self.assertIn("Open pack in mirror…", [a.text() for a in controller.menu.actions()])
            companion = next(a.menu() for a in controller.menu.actions() if a.text().endswith(" #1"))
            next(a for a in companion.actions() if a.text() == "Preview this pack…").trigger()
            self.assertEqual(len(controller.previews), 1)
            preview = next(iter(controller.previews))
            self.assertEqual(preview.wardrobe_controls["outfit"].currentData(), "violet_sweater")
            control = preview.wardrobe_controls["outfit"]
            control.setCurrentIndex(control.findData("teal_sweater"))
            self.assertEqual(controller.settings[0].wardrobe, {"outfit": "violet_sweater"})
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(load_settings(path)[0].wardrobe, {"outfit": "violet_sweater"})
            controller.shutdown()

    def test_reopening_an_external_pack_reads_edited_art_without_changing_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            root = Path(folder) / "pack"
            shutil.copytree(example_pack_path(), root)
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            before = path.read_bytes()
            first = controller.preview_pack(root)
            self.assertNotEqual(first.original_pixmap.toImage().pixelColor(5, 5), QColor("magenta"))
            art_path = root / "sprites" / "stand.png"
            art = QImage(str(art_path))
            art.setPixelColor(5, 5, QColor("magenta"))
            self.assertTrue(art.save(str(art_path)))
            second = controller.preview_pack(root)
            self.assertEqual(second.original_pixmap.toImage().pixelColor(5, 5), QColor("magenta"))
            self.assertNotEqual(first.original_pixmap.toImage().pixelColor(5, 5), QColor("magenta"))
            self.assertEqual(path.read_bytes(), before)
            controller.shutdown()

    def test_corrupt_image_in_preview_is_reported_without_a_traceback(self):
        from deskbound.__main__ import main
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "pack"
            shutil.copytree(example_pack_path(), root)
            art_path = root / "sprites" / "stand.png"
            art_path.write_bytes(art_path.read_bytes()[:24])
            errors = io.StringIO()
            with contextlib.redirect_stderr(errors):
                result = main(["--preview", "--pack", str(root)])
            self.assertEqual(result, 1)
            self.assertIn("Cannot load pack", errors.getvalue())
            self.assertIn("cannot decode PNG", errors.getvalue())

    def test_preview_external_pack_does_not_change_desktop_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            controller = DesktopController(self.app, path, use_tray=False, show_windows=False)
            before = path.read_bytes()
            external = Path(__file__).resolve().parents[1] / "packs" / "bubbles-draft"
            controller.preview_pack(external)
            self.assertEqual(len(controller.previews), 1)
            self.assertEqual(controller.settings[0].pack, "example")
            self.assertEqual(path.read_bytes(), before)
            self.assertIn("Bubbles", next(iter(controller.previews)).windowTitle())
            controller.shutdown()
