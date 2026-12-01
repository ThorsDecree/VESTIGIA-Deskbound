"""Manage companion windows, their settings, and a recoverable tray menu."""
import sys
import weakref
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import QFileDialog, QMenu, QMessageBox, QSystemTrayIcon

from ..importing import import_pack_zip
from ..packs import PackError, load_pack
from ..resources import example_pack_path
from ..settings import MAX_INSTANCES, InstanceSettings, load_settings, save_settings
from .composition import load_images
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
        self._pack_generation = 0
        self.previews = set()
        self.warnings = []
        self.tray = None
        self.menu = None
        self.character_menu = QMenu()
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

    def _create_window(self, item, *, allow_fallback=True):
        self._recover_if_offscreen(item)
        try:
            # Reuse the most recently loaded copy of the same pack. The images
            # are only read during painting; choosing a pack explicitly reloads
            # it so a maker can see edits without restarting the application.
            peer = max((window for window in self.windows
                        if window.settings.pack == item.pack and not window.temporary_fallback),
                       key=lambda window: window._pack_generation, default=None)
            if peer is None:
                pack = load_pack(example_pack_path() if item.pack == "example" else item.pack)
                window = CompanionWindow(pack, item, self.save)
                self._mark_pack_loaded(window)
            else:
                window = CompanionWindow(peer.pack, item, self.save, images=peer._images)
                window._pack_generation = peer._pack_generation
        except PackError as exc:
            if item.pack == "example" or not allow_fallback:
                raise
            warning = f"Cannot load {item.pack}: {exc}; showing the example pack for now."
            print(warning, file=sys.stderr)
            self.warnings.append(warning)
            if self.tray is not None:
                self.tray.showMessage("Deskbound pack unavailable", warning)
            pack = load_pack(example_pack_path())
            window = CompanionWindow(pack, item, self.save)
            window.temporary_fallback = True
            window._pack_generation = 0
        self.windows.append(window)
        self._connect_context_menu(window)
        if item.visible and self.show_windows:
            window.show()

    def _mark_pack_loaded(self, window):
        self._pack_generation += 1
        window._pack_generation = self._pack_generation

    def save(self):
        try:
            save_settings(self.path, self.settings)
        except OSError as exc:
            print(f"Deskbound could not save settings: {exc}", file=sys.stderr)
            if self.tray is not None:
                self.tray.showMessage("Deskbound", "Could not save settings; check your settings folder.")

    def add_instance(self, *, pack_path=None):
        if len(self.settings) >= MAX_INSTANCES:
            return
        x, y = self._default_anchor(offset=35 * (len(self.settings) % 6))
        choice = self.settings[0].pack if pack_path is None else str(Path(pack_path).expanduser().resolve())
        item = InstanceSettings(x=x, y=y, pack=choice)
        self.settings.append(item)
        try:
            self._create_window(item, allow_fallback=pack_path is None)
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

    def set_scale_all(self, scale):
        if not .25 <= scale <= 3:
            return
        for window, item in zip(self.windows, self.settings):
            item.scale = scale
            window.show_pose(window.engine.pose)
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
        self._mark_pack_loaded(replacement)
        self._connect_context_menu(replacement)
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
        item = self.settings[index]
        directory = QFileDialog.getExistingDirectory(None, "Choose an unpacked character pack")
        if not directory:
            return
        index = self._instance_index(item)
        if index is None:
            return
        try:
            self.set_pack(index, directory)
        except PackError as exc:
            QMessageBox.warning(None, "Cannot load character pack", str(exc))

    def _import_zip(self, filename):
        # Decode all declared images before installing or changing a window.
        return import_pack_zip(filename, Path(self.path).parent / "packs", validate=load_images)

    def choose_zip_pack(self, index):
        item = self.settings[index]
        filename, _ = QFileDialog.getOpenFileName(None, "Choose a character pack ZIP", "", "ZIP archives (*.zip)")
        if not filename:
            return
        index = self._instance_index(item)
        if index is None:
            return
        try:
            installed = self._import_zip(filename)
            self.set_pack(index, installed)
        except PackError as exc:
            QMessageBox.warning(None, "Cannot import character pack", str(exc))

    def choose_zip_for_new_companion(self):
        if len(self.windows) >= MAX_INSTANCES:
            return
        filename, _ = QFileDialog.getOpenFileName(None, "Choose a character pack ZIP", "", "ZIP archives (*.zip)")
        if not filename or len(self.windows) >= MAX_INSTANCES:
            return
        try:
            installed = self._import_zip(filename)
            self.add_instance(pack_path=installed)
        except PackError as exc:
            QMessageBox.warning(None, "Cannot import character pack", str(exc))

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

    def _connect_context_menu(self, window):
        reference = weakref.ref(window)

        def open_menu(position):
            current = reference()
            if current is not None:
                self._open_context_menu(current, position)

        window.context_requested.connect(open_menu)

    def _open_context_menu(self, window, position):
        if window not in self.windows or window.settings.click_through:
            return
        self.character_menu.hide()
        self._clear_menu(self.character_menu)
        self._populate_companion_menu(self.character_menu, window)
        self.character_menu.popup(position)

    @staticmethod
    def _clear_menu(menu):
        # QMenu.clear removes submenu actions but does not destroy the menus.
        for action in menu.actions():
            submenu = action.menu()
            if submenu is not None:
                submenu.deleteLater()
        menu.clear()

    def _instance_index(self, item):
        return next((index for index, current in enumerate(self.settings) if current is item), None)

    def _populate_companion_menu(self, sub, window):
        item = window.settings
        reference = weakref.ref(item)
        pack_reference = weakref.ref(window.pack)

        def for_window(method, *args, require_pack=False):
            def callback(checked=False):
                current = reference()
                index = self._instance_index(current) if current is not None else None
                if index is None or (require_pack and self.windows[index].pack is not pack_reference()):
                    return
                method(index, *args)
            return callback

        self._action(sub, "Hide" if item.visible else "Show", for_window(self.toggle_visibility))
        self._action(sub, "Always on top", for_window(self.toggle_flag, "topmost"), checked=item.topmost)
        self._action(sub, "Click through", for_window(self.toggle_flag, "click_through"), checked=item.click_through)
        self._action(sub, "Animate frames", lambda checked=False: for_window(self.set_motion, checked)(), checked=item.motion)
        self._action(sub, "Reset position", for_window(self.reset_position))
        self._action(sub, "Choose character pack…", for_window(self.choose_pack))
        self._action(sub, "Use character pack from ZIP…", for_window(self.choose_zip_pack))
        self._action(sub, "Use Pip (example)", for_window(self.set_pack, "example"))
        self._action(sub, "Preview this pack…", for_window(self.preview_instance))
        if window.pack.wardrobe and not window.temporary_fallback:
            wardrobe = sub.addMenu("Wardrobe")
            selected = item.wardrobe if item.wardrobe_pack == window.pack.id else {}
            for slot_id, slot in window.pack.wardrobe.items():
                slot_menu = wardrobe.addMenu(slot.label.replace("&", "&&"))
                selected_id = selected.get(slot_id)
                self._action(slot_menu, "None", for_window(self.set_wardrobe, slot_id, None, require_pack=True),
                             checked=selected_id not in slot.options)
                for option_id, option in slot.options.items():
                    self._action(slot_menu, option.label.replace("&", "&&"),
                                 for_window(self.set_wardrobe, slot_id, option_id, require_pack=True), checked=selected_id == option_id)
        if window.pack.behavior.activities:
            activities = sub.addMenu("Activities")
            for activity_id, activity in window.pack.behavior.activities.items():
                self._action(activities, activity.label.replace("&", "&&"), for_window(self.start_activity, activity_id, require_pack=True))
            activities.addSeparator()
            self._action(activities, "Stop current activity", for_window(self.stop_activity, require_pack=True)).setEnabled(window.engine.activity is not None)
        scales = sub.addMenu("Scale")
        for label, value in (("50%", .5), ("75%", .75), ("100%", 1.0), ("125%", 1.25), ("150%", 1.5), ("200%", 2.0)):
            self._action(scales, label, for_window(self.set_scale, value), checked=item.scale == value)
        frequency = sub.addMenu("Ambient activity")
        for label, value in (("Off", 0), ("Relaxed", .5), ("Normal", 1), ("Lively", 2)):
            self._action(frequency, label, for_window(self.set_frequency, value), checked=item.frequency == value)
        self._action(sub, "Remove companion", for_window(self.remove_instance)).setEnabled(len(self.windows) > 1)

    def _rebuild_menu(self):
        self._clear_menu(self.menu)
        self._action(self.menu, "Add companion", lambda: self.add_instance()).setEnabled(len(self.windows) < MAX_INSTANCES)
        self._action(self.menu, "Add companion from ZIP…", lambda: self.choose_zip_for_new_companion()).setEnabled(len(self.windows) < MAX_INSTANCES)
        self._action(self.menu, "Open pack in mirror…", lambda: self.choose_preview_pack())
        all_scales = self.menu.addMenu("Scale all")
        for label, value in (("50%", .5), ("75%", .75), ("100%", 1.0), ("125%", 1.25), ("150%", 1.5), ("200%", 2.0)):
            self._action(all_scales, label, lambda checked=False, v=value: self.set_scale_all(v),
                         checked=all(item.scale == value for item in self.settings))
        for i, window in enumerate(self.windows):
            sub = self.menu.addMenu(f"{window.pack.name} #{i + 1}")
            self._populate_companion_menu(sub, window)
        self.menu.addSeparator()
        self._action(self.menu, "Quit Deskbound", self.shutdown)

    def shutdown(self):
        self.save()
        self.character_menu.hide()
        for preview in tuple(self.previews):
            preview.close()
        self.previews.clear()
        for window in self.windows:
            window.timer.stop()
            window.hide()
        if self.tray is not None:
            self.tray.hide()
        self.app.quit()
