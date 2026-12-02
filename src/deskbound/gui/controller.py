"""Manage companion windows, their settings, and a recoverable tray menu."""
import sys
import weakref
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QAction, QIcon, QPixmap
from PySide6.QtWidgets import QFileDialog, QMenu, QMessageBox, QSystemTrayIcon

from ..importing import import_pack_zip
from ..packs import PackError, load_pack
from ..resources import example_pack_path
from ..scene import (COUCH_HEIGHT, COUCH_SEATS, COUCH_WIDTH, POND_HEIGHT, POND_SEATS, POND_WIDTH,
                     couch_seats_in_bounds, near_couch, near_pond, pond_seat_anchor,
                     pond_seats_in_bounds, seat_anchor)
from ..settings import (MAX_INSTANCES, CouchSettings, InstanceSettings, PondSettings,
                        load_desktop_scene, save_settings)
from .composition import load_images
from .couch import CouchWindow
from .pond import PondWindow
from .preview import PackPreview
from .window import CompanionWindow


class DesktopController:
    def __init__(self, app, path, *, pack_override=None, use_tray=True, show_windows=True):
        self.app, self.path = app, path
        self.show_windows = show_windows
        (self.settings, self.couch_settings, self.pond_settings,
         self.z_order, self.has_custom_order) = load_desktop_scene(path)
        if pack_override is not None:
            self.settings[0].pack = str(Path(pack_override).expanduser().resolve())
        self.couch_window = None
        self.pond_window = None
        self.windows = []
        self._pack_generation = 0
        self.previews = set()
        self.warnings = []
        self.tray = None
        self.menu = None
        self.character_menu = QMenu()
        self.couch_menu = QMenu()
        self.pond_menu = QMenu()
        for item in self.settings:
            self._create_window(item)
            window = self.windows[-1]
            if not window.temporary_fallback and item.wardrobe_pack != window.pack.id:
                item.wardrobe_pack, item.wardrobe = None, {}
                window.update()
        if self.couch_settings is not None:
            couch_bounds = QRect(self.couch_settings.x, self.couch_settings.y,
                                 round(COUCH_WIDTH * self.couch_settings.scale),
                                 round(COUCH_HEIGHT * self.couch_settings.scale))
            if not any(screen.availableGeometry().intersects(couch_bounds)
                       for screen in self.app.screens()):
                self.couch_settings.x, self.couch_settings.y = self._default_couch_position()
            self._create_couch_window()
            for seat, index in self.couch_settings.seats.items():
                self._place_seated(index, seat)
        if self.pond_settings is not None:
            pond_bounds = QRect(self.pond_settings.x, self.pond_settings.y,
                                round(POND_WIDTH * self.pond_settings.scale),
                                round(POND_HEIGHT * self.pond_settings.scale))
            if not any(screen.availableGeometry().intersects(pond_bounds) for screen in self.app.screens()):
                self.pond_settings.x, self.pond_settings.y = self._default_pond_position()
            self._create_pond_window()
            for seat, index in self.pond_settings.seats.items():
                self._place_pond_seated(index, seat)
        self._raise_companions(include_normal=True)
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
            save_settings(self.path, self.settings, couch=self.couch_settings,
                          pond=self.pond_settings, z_order=self.z_order,
                          has_custom_order=self.has_custom_order)
        except (OSError, ValueError) as exc:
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
        self.z_order.append(len(self.settings) - 1)
        self._raise_companions()
        self.save()

    def remove_instance(self, index):
        if len(self.windows) <= 1:
            return
        if self.couch_settings is not None:
            self.couch_settings.seats = {seat: (occupant - 1 if occupant > index else occupant)
                                         for seat, occupant in self.couch_settings.seats.items()
                                         if occupant != index}
        if self.pond_settings is not None:
            self.pond_settings.seats = {seat: (occupant - 1 if occupant > index else occupant)
                                        for seat, occupant in self.pond_settings.seats.items()
                                        if occupant != index}
        self.z_order = [i - 1 if i > index else i for i in self.z_order if i != index]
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
            seat = self._seat_for_index(index)
            pond_seat = self._pond_seat_for_index(index)
            if seat is not None:
                item.x, item.y = seat_anchor(self.couch_settings, seat)
            elif pond_seat is not None:
                item.x, item.y = pond_seat_anchor(self.pond_settings, pond_seat)
            else:
                self._recover_if_offscreen(item)
            window.show_pose(window.engine.pose)
            window.show()
            self._raise_companions(include_normal=True)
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
        if not self.windows[index].seated:
            self.windows[index].engine.set_frequency(frequency)
        self.save()

    def set_motion(self, index, enabled):
        if type(enabled) is not bool:
            raise ValueError("motion must be a boolean")
        self.settings[index].motion = enabled
        self.windows[index].show_pose(self.windows[index].engine.pose)
        self.save()

    def start_activity(self, index, activity_id):
        was_seated = self._has_seat(index)
        if was_seated:
            self.leave_seat(index, save=False)
        window = self.windows[index]
        window.engine.start_activity(activity_id)
        window.show_pose(window.engine.pose)
        if was_seated:
            self.save()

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
        seat = self._seat_for_index(index)
        if seat is not None:
            self._place_seated(index, seat)
        pond_seat = self._pond_seat_for_index(index)
        if pond_seat is not None:
            self._place_pond_seated(index, pond_seat)
        if item.visible and self.show_windows:
            replacement.show()
        previous.timer.stop()
        previous.hide()
        previous.deleteLater()
        self._raise_companions(include_normal=True)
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
        self._raise_companions(include_normal=True)
        self.save()

    def reset_position(self, index):
        self.leave_seat(index, save=False)
        item = self.settings[index]
        item.x, item.y = self._default_anchor()
        self.windows[index].show_pose(self.windows[index].engine.pose)
        self.save()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            for index, item in enumerate(self.settings):
                if not item.visible:
                    self.toggle_visibility(index)

    def _default_couch_position(self):
        screen = self.app.primaryScreen()
        if screen is None:
            return (100, 100)
        bounds = screen.availableGeometry()
        return (max(bounds.left(), bounds.right() - COUCH_WIDTH - 40),
                max(bounds.top(), bounds.bottom() - COUCH_HEIGHT - 40))

    def _create_couch_window(self):
        self.couch_window = CouchWindow(self.couch_settings)
        self.couch_window.move_requested.connect(lambda x, y: self.move_couch(x, y, save=False))
        self.couch_window.move_finished.connect(self.save)
        self.couch_window.context_requested.connect(self._open_couch_menu)
        if self.show_windows:
            self.couch_window.show()

    def _character_raise_order(self):
        if self.has_custom_order:
            return list(self.z_order)
        seated = []
        if self.couch_settings is not None:
            seated.extend(self.couch_settings.seats[seat] for seat in ("perch", "left", "right")
                          if seat in self.couch_settings.seats)
        if self.pond_settings is not None:
            seated.extend(self.pond_settings.seats[seat] for seat in ("rock", "frog")
                          if seat in self.pond_settings.seats)
        return [index for index in self.z_order if index not in seated] + seated

    def _raise_companions(self, *, include_normal=False):
        if self.show_windows:
            for index in self._character_raise_order():
                window, item = self.windows[index], self.settings[index]
                if item.visible and (include_normal or item.topmost or window.seated):
                    window.raise_()

    def _raise_seated(self):
        self._raise_companions()

    def _reorder_in_band(self, index, *, front):
        if not 0 <= index < len(self.windows):
            return
        if not self.has_custom_order:
            self.z_order = self._character_raise_order()
            self.has_custom_order = True
        topmost = self.settings[index].topmost or self.windows[index].seated
        slots = [slot for slot, i in enumerate(self.z_order)
                 if (self.settings[i].topmost or self.windows[i].seated) == topmost]
        band = [self.z_order[slot] for slot in slots if self.z_order[slot] != index]
        if front:
            band.append(index)
        else:
            band.insert(0, index)
        for slot, occupant in zip(slots, band):
            self.z_order[slot] = occupant
        self._raise_companions(include_normal=True)
        self.save()

    def bring_to_front(self, index):
        self._reorder_in_band(index, front=True)

    def send_to_back(self, index):
        self._reorder_in_band(index, front=False)

    def add_couch(self):
        if self.couch_settings is not None:
            return
        x, y = self._default_couch_position()
        self.couch_settings = CouchSettings(x, y)
        self._create_couch_window()
        if self.show_windows and self.pond_window is not None:
            self.pond_window.raise_()
        self._raise_companions()
        self.save()

    def _seat_for_index(self, index):
        if self.couch_settings is None:
            return None
        return next((seat for seat, occupant in self.couch_settings.seats.items() if occupant == index), None)

    def _pond_seat_for_index(self, index):
        if self.pond_settings is None:
            return None
        return next((seat for seat, occupant in self.pond_settings.seats.items() if occupant == index), None)

    def _has_seat(self, index):
        return self._seat_for_index(index) is not None or self._pond_seat_for_index(index) is not None

    def _place_seated(self, index, seat):
        window, item = self.windows[index], self.settings[index]
        item.x, item.y = seat_anchor(self.couch_settings, seat)
        pose = window.pack.seating.get(COUCH_SEATS[seat].kind, window.pack.fallback)
        window.set_seated_pose(pose)

    def seat_character(self, index, seat):
        if (self.couch_settings is None or seat not in COUCH_SEATS or not 0 <= index < len(self.windows) or
                seat in self.couch_settings.seats or self._has_seat(index)):
            return False
        item = self.settings[index]
        if not near_couch(self.couch_settings, item.x, item.y):
            return False
        self.couch_settings.seats[seat] = index
        self._place_seated(index, seat)
        self._raise_seated()
        self.save()
        return True

    def leave_couch(self, index, *, save=True):
        seat = self._seat_for_index(index)
        if seat is None:
            return
        del self.couch_settings.seats[seat]
        self.windows[index].set_seated_pose(None)
        if not self.windows[index]._dragging:
            self._raise_companions(include_normal=True)
        if save:
            self.save()

    def leave_seat(self, index, *, save=True):
        if not self._has_seat(index):
            return
        self.leave_couch(index, save=False)
        self.leave_pond(index, save=False)
        if save:
            self.save()

    def move_couch(self, x, y, *, save=True):
        if (self.couch_settings is None or any(type(v) is not int or abs(v) > 1_000_000 for v in (x, y))):
            return
        if not couch_seats_in_bounds(CouchSettings(x, y, self.couch_settings.scale)):
            return
        self.couch_settings.x, self.couch_settings.y = x, y
        self.couch_window.update_geometry()
        for seat, index in self.couch_settings.seats.items():
            item, window = self.settings[index], self.windows[index]
            item.x, item.y = seat_anchor(self.couch_settings, seat)
            window.show_pose(window.engine.pose)
        if save:
            self.save()

    def set_couch_scale(self, scale):
        if self.couch_settings is None or type(scale) not in (int, float) or not .5 <= scale <= 2:
            return
        if not couch_seats_in_bounds(CouchSettings(self.couch_settings.x, self.couch_settings.y, scale)):
            return
        self.couch_settings.scale = scale
        self.move_couch(self.couch_settings.x, self.couch_settings.y)

    def remove_couch(self):
        if self.couch_settings is None:
            return
        for index in tuple(self.couch_settings.seats.values()):
            self.windows[index].set_seated_pose(None)
        self.couch_settings = None
        self.couch_window.hide()
        self.couch_window.deleteLater()
        self.couch_window = None
        self.couch_menu.hide()
        self._raise_companions(include_normal=True)
        self.save()

    def _default_pond_position(self):
        screen = self.app.primaryScreen()
        if screen is None:
            return (100, 100)
        bounds = screen.availableGeometry()
        return (max(bounds.left(), bounds.center().x() - POND_WIDTH // 2),
                max(bounds.top(), bounds.bottom() - POND_HEIGHT - 10))

    def _create_pond_window(self):
        self.pond_window = PondWindow(self.pond_settings)
        self.pond_window.move_requested.connect(lambda x, y: self.move_pond(x, y, save=False))
        self.pond_window.move_finished.connect(self.save)
        self.pond_window.context_requested.connect(self._open_pond_menu)
        if self.show_windows:
            self.pond_window.show()

    def add_pond(self):
        if self.pond_settings is not None:
            return
        x, y = self._default_pond_position()
        self.pond_settings = PondSettings(x, y)
        self._create_pond_window()
        self._raise_companions()
        self.save()

    def _place_pond_seated(self, index, seat):
        window, item = self.windows[index], self.settings[index]
        item.x, item.y = pond_seat_anchor(self.pond_settings, seat)
        pose = window.pack.seating.get(POND_SEATS[seat].kind, window.pack.fallback)
        window.set_seated_pose(pose)

    def seat_pond_character(self, index, seat):
        if (self.pond_settings is None or seat not in POND_SEATS or not 0 <= index < len(self.windows) or
                seat in self.pond_settings.seats or self._has_seat(index)):
            return False
        item = self.settings[index]
        if not near_pond(self.pond_settings, item.x, item.y):
            return False
        self.pond_settings.seats[seat] = index
        self._place_pond_seated(index, seat)
        self._raise_companions()
        self.save()
        return True

    def leave_pond(self, index, *, save=True):
        seat = self._pond_seat_for_index(index)
        if seat is None:
            return
        del self.pond_settings.seats[seat]
        self.windows[index].set_seated_pose(None)
        if not self.windows[index]._dragging:
            self._raise_companions(include_normal=True)
        if save:
            self.save()

    def move_pond(self, x, y, *, save=True):
        if (self.pond_settings is None or any(type(v) is not int or abs(v) > 1_000_000 for v in (x, y))):
            return
        if not pond_seats_in_bounds(PondSettings(x, y, self.pond_settings.scale)):
            return
        self.pond_settings.x, self.pond_settings.y = x, y
        self.pond_window.update_geometry()
        for seat, index in self.pond_settings.seats.items():
            item, window = self.settings[index], self.windows[index]
            item.x, item.y = pond_seat_anchor(self.pond_settings, seat)
            window.show_pose(window.engine.pose)
        if save:
            self.save()

    def set_pond_scale(self, scale):
        if self.pond_settings is None or type(scale) not in (int, float) or not .5 <= scale <= 2:
            return
        if not pond_seats_in_bounds(PondSettings(self.pond_settings.x, self.pond_settings.y, scale)):
            return
        self.pond_settings.scale = scale
        self.move_pond(self.pond_settings.x, self.pond_settings.y)

    def set_pond_motion(self, enabled):
        if self.pond_settings is None or type(enabled) is not bool:
            return
        self.pond_window.set_animation(enabled)
        self.save()

    def remove_pond(self):
        if self.pond_settings is None:
            return
        for index in tuple(self.pond_settings.seats.values()):
            self.windows[index].set_seated_pose(None)
        self.pond_settings = None
        self.pond_window.timer.stop()
        self.pond_window.hide()
        self.pond_window.deleteLater()
        self.pond_window = None
        self.pond_menu.hide()
        self._raise_companions(include_normal=True)
        self.save()

    def _populate_pond_menu(self, menu):
        self._action(menu, "Animate pond", lambda checked=False: self.set_pond_motion(checked),
                     checked=self.pond_settings.motion)
        scales = menu.addMenu("Scale pond")
        for label, value in (("50%", .5), ("75%", .75), ("100%", 1.0), ("125%", 1.25),
                             ("150%", 1.5), ("200%", 2.0)):
            self._action(scales, label, lambda checked=False, v=value: self.set_pond_scale(v),
                         checked=self.pond_settings.scale == value)
        self._action(menu, "Remove pond", lambda: self.remove_pond())

    def _open_pond_menu(self, position):
        if self.pond_settings is None:
            return
        self.pond_menu.hide()
        self._clear_menu(self.pond_menu)
        self._populate_pond_menu(self.pond_menu)
        self.pond_menu.popup(position)

    def _populate_couch_menu(self, menu):
        scales = menu.addMenu("Scale couch")
        for label, value in (("50%", .5), ("75%", .75), ("100%", 1.0), ("125%", 1.25),
                             ("150%", 1.5), ("200%", 2.0)):
            self._action(scales, label, lambda checked=False, v=value: self.set_couch_scale(v),
                         checked=self.couch_settings.scale == value)
        self._action(menu, "Remove couch", lambda: self.remove_couch())

    def _open_couch_menu(self, position):
        if self.couch_settings is None:
            return
        self.couch_menu.hide()
        self._clear_menu(self.couch_menu)
        self._populate_couch_menu(self.couch_menu)
        self.couch_menu.popup(position)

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

        def detach():
            current = reference()
            index = self._instance_index(current.settings) if current is not None else None
            if index is not None:
                self.leave_seat(index, save=False)

        window.drag_started.connect(detach)

        def finish_drag():
            current = reference()
            if current in self.windows:
                self._raise_companions(include_normal=True)

        window.drag_finished.connect(finish_drag)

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
        self._action(sub, "Bring to front (same layer)", for_window(self.bring_to_front))
        self._action(sub, "Send to back (same layer)", for_window(self.send_to_back))
        self._action(sub, "Animate frames", lambda checked=False: for_window(self.set_motion, checked)(), checked=item.motion)
        self._action(sub, "Reset position", for_window(self.reset_position))
        self._action(sub, "Choose character pack…", for_window(self.choose_pack))
        self._action(sub, "Use character pack from ZIP…", for_window(self.choose_zip_pack))
        self._action(sub, "Use Pip (example)", for_window(self.set_pack, "example"))
        self._action(sub, "Preview this pack…", for_window(self.preview_instance))
        index = self._instance_index(item)
        if index is not None:
            if self._has_seat(index):
                self._action(sub, "Stand up", for_window(self.leave_seat))
            elif self.couch_settings is not None:
                seats = sub.addMenu("Sit or perch")
                nearby = near_couch(self.couch_settings, item.x, item.y)
                if not nearby:
                    self._action(seats, "Move closer to the couch", lambda: None).setEnabled(False)
                for seat_id, spot in COUCH_SEATS.items():
                    suffix = " (occupied)" if seat_id in self.couch_settings.seats else (
                        " (standing art)" if spot.kind not in window.pack.seating else "")
                    self._action(seats, spot.label + suffix, for_window(self.seat_character, seat_id)).setEnabled(
                        nearby and seat_id not in self.couch_settings.seats)
            if not self._has_seat(index) and self.pond_settings is not None:
                seats = sub.addMenu("Sit by the pond")
                nearby = near_pond(self.pond_settings, item.x, item.y)
                if not nearby:
                    self._action(seats, "Move closer to the pond", lambda: None).setEnabled(False)
                for seat_id, spot in POND_SEATS.items():
                    suffix = " (occupied)" if seat_id in self.pond_settings.seats else (
                        " (standing art)" if spot.kind not in window.pack.seating else "")
                    self._action(seats, spot.label + suffix, for_window(self.seat_pond_character, seat_id)).setEnabled(
                        nearby and seat_id not in self.pond_settings.seats)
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
        if self.couch_settings is None:
            self._action(self.menu, "Add couch", lambda: self.add_couch())
        else:
            self._populate_couch_menu(self.menu.addMenu("Couch"))
        if self.pond_settings is None:
            self._action(self.menu, "Add frog pond", lambda: self.add_pond())
        else:
            self._populate_pond_menu(self.menu.addMenu("Frog pond"))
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
        self.couch_menu.hide()
        self.pond_menu.hide()
        if self.couch_window is not None:
            self.couch_window.hide()
        if self.pond_window is not None:
            self.pond_window.timer.stop()
            self.pond_window.hide()
        for preview in tuple(self.previews):
            preview.close()
        self.previews.clear()
        for window in self.windows:
            window.timer.stop()
            window.hide()
        if self.tray is not None:
            self.tray.hide()
        self.app.quit()
