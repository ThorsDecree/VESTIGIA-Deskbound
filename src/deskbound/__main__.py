import argparse
import sys

from .packs import PackError, load_pack
from .resources import example_pack_path
from .settings import settings_path


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local desktop companions with no job to do.")
    parser.add_argument("--pack", help="Path to an unpacked character-pack folder")
    parser.add_argument("--preview", action="store_true", help="Open the asset preview instead of the desktop companion")
    args = parser.parse_args(argv)
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon
    except ImportError:
        print("Deskbound needs PySide6 Essentials. Install the project dependencies first.", file=sys.stderr)
        return 1
    app = QApplication.instance() or QApplication([sys.argv[0]])
    app.setApplicationName("VESTIGIA: Deskbound")
    app.setQuitOnLastWindowClosed(False)
    if args.preview:
        from .gui.preview import PackPreview
        try:
            pack = load_pack(args.pack or example_pack_path())
            preview = PackPreview(pack)
        except PackError as exc:
            print(f"Cannot load pack: {exc}", file=sys.stderr)
            return 1
        app.setQuitOnLastWindowClosed(True)
        preview.show()
        return app.exec()
    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(None, "Deskbound needs a system tray", "A system tray is required to recover hidden and click-through companions. Start your desktop tray and try again.")
        return 2
    from .gui.controller import DesktopController
    try:
        controller = DesktopController(app, settings_path(), pack_override=args.pack)
    except PackError as exc:
        QMessageBox.critical(None, "Deskbound pack error", str(exc))
        return 1
    app.aboutToQuit.connect(controller.save)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
