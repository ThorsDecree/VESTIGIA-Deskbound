"""Manage companion windows, their settings, and a recoverable tray menu."""
import sys
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import QFileDialog, QMenu, QMessageBox, QSystemTrayIcon

from ..packs import PackError, load_pack
from ..resources import example_pack_path
from ..settings import InstanceSettings, load_settings, save_settings
from .preview import PackPreview
from .window import CompanionWindow


class DesktopController:
    def __init__(self, app, path, *, pack_override=None, use_tray=True, show_windows=True):
        self.app, self.path = app, path
        self.show_windows = show_windows
        self.settings = load_settings(path)
        if pack_override is not None:
            self.settings[0].pack = str(Path(pack_override).expanduser().resolve())
        self.windows = []
        self.previews = set()
        self.warnings = []
        self.tray = None
        self.menu = None
        for item in self.settings:
            self._create_window(item)
            window = self.windows[-1]
            if not window.temporary_fallback and item.wardrobe_pack != window.pack.id:
                item.wardrobe_pack, item.wardrobe = None, {}
                window.update()
        if use_tray:
            icon_path = self.windows[0].pack.sprite(self.windows[0].pack.fallback).path
            self.tray = QSystemTrayIcon(QIcon(QPixmap(str(icon_path))), self.app)
            self.menu = QMenu()
            self.menu.aboutToShow.connect(self._rebuild_menu)
            self.tray.setContextMenu(self.menu)
            self.tray.setToolTip("VESTIGIA: Deskbound")
            self.tray.activated.connect(self._tray_activated)
            self.tray.show()
            if self.warnings:
                self.tray.showMessage("Deskbound pack unavailable", self.warnings[-1])
        self.save()

    def _default_anchor(self, offset=0):
        screen = self.app.primaryScreen()
        if screen is None:
            return (300 + offset, 300)
        bounds = screen.availableGeometry()
        return (bounds.right() - 100 - offset, bounds.bottom() - 40)

    def _recover_if_offscreen(self, item):
        if item.x is None or item.y is None or not any(
            screen.availableGeometry().contains(QPoint(item.x, item.y)) for screen in self.app.screens()
        ):
            item.x, item.y = self._default_anchor()

    def _create_window(self, item):
        self._recover_if_offscreen(item)
        try:
            pack = load_pack(example_pack_path() if item.pack == "example" else item.pack)
            window = CompanionWindow(pack, item, self.save)
        except PackError as exc:
            if item.pack == "example":
                raise
            warning = f"Cannot load {item.pack}: {exc}; showing the example pack for now."
            print(warning, file=sys.stderr)
            self.warnings.append(warning)
            if self.tray is not None:
                self.tray.showMessage("Deskbound pack unavailable", warning)
            pack = load_pack(example_pack_path())
            window = CompanionWindow(pack, item, self.save)
            window.temporary_fallback = True
        self.windows.append(window)
        if item.visible and self.show_windows:
            window.show()

    def save(self):
        try:
            save_settings(self.path, self.settings)
        except OSError as exc:
            print(f"Deskbound could not save settings: {exc}", file=sys.stderr)
            if self.tray is not None:
                self.tray.showMessage("Deskbound", "Could not save settings; check your settings folder.")

    def add_instance(self):
        if len(self.settings) >= 20:
            return
        x, y = self._default_anchor(offset=35 * (len(self.settings) % 6))
        item = InstanceSettings(x=x, y=y, pack=self.settings[0].pack)
        self.settings.append(item)
        try:
            self._create_window(item)
        except Exception:
            self.settings.pop()
            raise
        self.save()

    def remove_instance(self, index):
        if len(self.windows) <= 1:
            return
        window = self.windows.pop(index)
        self.settings.pop(index)
        window.timer.stop()
        window.hide()
        window.deleteLater()
        self.save()

    def toggle_visibility(self, index):
        window, item = self.windows[index], self.settings[index]
        item.visible = not item.visible
        if item.visible and self.show_windows:
            self._recover_if_offscreen(item)
            window.show_pose(window.engine.pose)
            window.show()
        else:
            window.hide()
        self.save()

    def set_scale(self, index, scale):
        if not .25 <= scale <= 3:
            return
        self.settings[index].scale = scale
        self.windows[index].show_pose(self.windows[index].engine.pose)
        self.save()

    def set_frequency(self, index, frequency):
        if not 0 <= frequency <= 4:
            return
        self.settings[index].frequency = frequency
        self.windows[index].engine.set_frequency(frequency)
        self.save()

    def set_motion(self, index, enabled):
        if type(enabled) is not bool:
            raise ValueError("motion must be a boolean")
        self.settings[index].motion = enabled
        self.windows[index].show_pose(self.windows[index].engine.pose)
        self.save()

    def start_activity(self, index, activity_id):
        window = self.windows[index]
        window.engine.start_activity(activity_id)
        window.show_pose(window.engine.pose)

    def stop_activity(self, index):
        window = self.windows[index]
        window.engine.stop_activity()
        window.show_pose(window.engine.pose)

    def set_wardrobe(self, index, slot_id, option_id):
        window, item = self.windows[index], self.settings[index]
        if window.temporary_fallback:
            raise ValueError("choose a character pack before changing its wardrobe")
        slot = window.pack.wardrobe.get(slot_id)
        if slot is None or (option_id is not None and option_id not in slot.options):
            raise ValueError("unknown wardrobe choice")
        if item.wardrobe_pack != window.pack.id:
            item.wardrobe_pack, item.wardrobe = window.pack.id, {}
        if option_id is None:
            item.wardrobe.pop(slot_id, None)
        else:
            item.wardrobe[slot_id] = option_id
        window.update()
        self.save()

    def set_pack(self, index, directory):
        """Validate and decode a replacement before touching the current window."""
        choice = "example" if directory == "example" else str(Path(directory).expanduser().resolve())
        pack = load_pack(example_pack_path() if choice == "example" else choice)
        item = self.settings[index]
        replacement = CompanionWindow(pack, item, self.save)
        previous = self.windows[index]
        item.pack = choice
        if item.wardrobe_pack != pack.id:
            item.wardrobe_pack, item.wardrobe = None, {}
        self.windows[index] = replacement
        if item.visible and self.show_windows:
            replacement.show()
        previous.timer.stop()
        previous.hide()
        previous.deleteLater()
        self.save()

    def choose_pack(self, index):
        directory = QFileDialog.getExistingDirectory(None, "Choose an unpacked character pack")
        if not directory:
            return
        try:
            self.set_pack(index, directory)
        except PackError as exc:
            QMessageBox.warning(None, "Cannot load character pack", str(exc))

    def _show_preview(self, pack, *, choices=None, images=None):
        preview = PackPreview(pack, initial_choices=choices, images=images)
        preview.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.previews.add(preview)
        preview.destroyed.connect(lambda *args, item=preview: self.previews.discard(item))
        preview.show()
        return preview

    def preview_instance(self, index):
        window, item = self.windows[index], self.settings[index]
        choices = (item.wardrobe.copy() if not window.temporary_fallback and
                   item.wardrobe_pack == window.pack.id else {})
        return self._show_preview(window.pack, choices=choices, images=window._images)

    def preview_pack(self, directory):
        return self._show_preview(load_pack(directory))

    def choose_preview_pack(self):
        directory = QFileDialog.getExistingDirectory(None, "Choose an unpacked character pack to preview")
        if not directory:
            return
        try:
            self.preview_pack(directory)
        except PackError as exc:
            QMessageBox.warning(None, "Cannot preview character pack", str(exc))

    def toggle_flag(self, index, flag):
        if flag not in ("topmost", "click_through"):
            raise ValueError("unknown window flag")
        if flag == "click_through" and self.tray is None:
            return
        item = self.settings[index]
        setattr(item, flag, not getattr(item, flag))
        self.windows[index].apply_flags()
        self.save()

    def reset_position(self, index):
        item = self.settings[index]
        item.x, item.y = self._default_anchor()
        self.windows[index].show_pose(self.windows[index].engine.pose)
        self.save()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            for index, item in enumerate(self.settings):
                if not item.visible:
                    self.toggle_visibility(index)

    @staticmethod
    def _action(menu, label, callback, *, checked=None):
        action = QAction(label, menu)
        if checked is not None:
            action.setCheckable(True)
            action.setChecked(checked)
        action.triggered.connect(callback)
        menu.addAction(action)
        return action

    def _rebuild_menu(self):
        self.menu.clear()
        self._action(self.menu, "Add companion", lambda: self.add_instance()).setEnabled(len(self.windows) < 20)
        self._action(self.menu, "Open pack in mirror…", lambda: self.choose_preview_pack())
        for i, (window, item) in enumerate(zip(self.windows, self.settings)):
            sub = self.menu.addMenu(f"{window.pack.name} #{i + 1}")
            self._action(sub, "Hide" if item.visible else "Show", lambda checked=False, n=i: self.toggle_visibility(n))
            self._action(sub, "Always on top", lambda checked=False, n=i: self.toggle_flag(n, "topmost"), checked=item.topmost)
            self._action(sub, "Click through", lambda checked=False, n=i: self.toggle_flag(n, "click_through"), checked=item.click_through)
            self._action(sub, "Animate frames", lambda checked=False, n=i: self.set_motion(n, checked), checked=item.motion)
            self._action(sub, "Reset position", lambda checked=False, n=i: self.reset_position(n))
            self._action(sub, "Choose character pack…", lambda checked=False, n=i: self.choose_pack(n))
            self._action(sub, "Use Pip (example)", lambda checked=False, n=i: self.set_pack(n, "example"))
            self._action(sub, "Preview this pack…", lambda checked=False, n=i: self.preview_instance(n))
            if window.pack.wardrobe and not window.temporary_fallback:
                wardrobe = sub.addMenu("Wardrobe")
                selected = item.wardrobe if item.wardrobe_pack == window.pack.id else {}
                for slot_id, slot in window.pack.wardrobe.items():
                    slot_menu = wardrobe.addMenu(slot.label.replace("&", "&&"))
                    selected_id = selected.get(slot_id)
                    self._action(slot_menu, "None", lambda checked=False, n=i, key=slot_id: self.set_wardrobe(n, key, None),
                                 checked=selected_id not in slot.options)
                    for option_id, option in slot.options.items():
                        self._action(slot_menu, option.label.replace("&", "&&"),
                                     lambda checked=False, n=i, key=slot_id, value=option_id: self.set_wardrobe(n, key, value),
                                     checked=selected_id == option_id)
            if window.pack.behavior.activities:
                activities = sub.addMenu("Activities")
                for activity_id, activity in window.pack.behavior.activities.items():
                    self._action(activities, activity.label.replace("&", "&&"),
                                 lambda checked=False, n=i, key=activity_id: self.start_activity(n, key))
                activities.addSeparator()
                self._action(activities, "Stop current activity", lambda checked=False, n=i: self.stop_activity(n)).setEnabled(window.engine.activity is not None)
            scales = sub.addMenu("Scale")
            for label, value in (("50%", .5), ("75%", .75), ("100%", 1.0), ("125%", 1.25), ("150%", 1.5), ("200%", 2.0)):
                self._action(scales, label, lambda checked=False, n=i, v=value: self.set_scale(n, v), checked=item.scale == value)
            frequency = sub.addMenu("Ambient activity")
            for label, value in (("Off", 0), ("Relaxed", .5), ("Normal", 1), ("Lively", 2)):
                self._action(frequency, label, lambda checked=False, n=i, v=value: self.set_frequency(n, v), checked=item.frequency == value)
            self._action(sub, "Remove companion", lambda checked=False, n=i: self.remove_instance(n)).setEnabled(len(self.windows) > 1)
        self.menu.addSeparator()
        self._action(self.menu, "Quit Deskbound", self.shutdown)

    def shutdown(self):
        self.save()
        for preview in tuple(self.previews):
            preview.close()
        self.previews.clear()
        for window in self.windows:
            window.timer.stop()
            window.hide()
        if self.tray is not None:
            self.tray.hide()
        self.app.quit()
