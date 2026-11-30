# Build a portable Windows candidate

On Windows with Python installed, from the repository root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e . pyinstaller
$env:QT_QPA_PLATFORM = "offscreen"
python -m unittest discover -s tests -v
Remove-Item Env:QT_QPA_PLATFORM
python -m PyInstaller --noconfirm --clean --windowed --name Deskbound --paths src --add-data "src/deskbound/data;deskbound/data" run.py
```

The resulting `dist/Deskbound/` is an onedir candidate: copy the entire folder,
not only the executable. Run `Deskbound.exe` with a working tray. Zip that
folder if desired. This recipe downloads dependencies when setting up the build;
the built app has no network requirement. The workflow supplies a reproducible
starting point, not a signed release, installer, or proof of native behavior.

The engine's MIT license does not relicense Qt, PySide6, Shiboken, Python,
PyInstaller or independently licensed art. Review and include the applicable
third-party license notices and distribution obligations before publishing a
binary. The generated example pack's license is in its own folder.
