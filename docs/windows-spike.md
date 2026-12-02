# Phase 0: Windows desktop validation

## Evidence so far — 2026-11-30

PySide6 is a **candidate**, not a final framework decision. On Linux, the Qt
offscreen plugin can render and receive synthetic click/drag events; that is
not a Windows desktop test. During subsequent testing, a user reported the
app working cleanly and shared a desktop screenshot showing the Liora and
Anima packs visible together. The precise build, OS details, display setup,
and individual interaction checks were not recorded. That is a useful first
desktop observation, not completion of the matrix below.

Local evidence from the initial implementation: Python 3.12 and PySide6
Essentials 6.9.3 on Linux ran the unit suite with Qt's offscreen platform,
including synthetic click and drag events. A Linux PyInstaller 6.22.3 onedir
probe ran `--help` and kept the bundled preview open for two seconds. These
observations do not establish Windows packaging or native desktop interaction.
The first GitHub Actions Windows candidate build on 2026-11-30 succeeded and
produced an artifact; its offscreen checks do not establish native desktop
interaction. Check the current workflow run for the latest build.

Qt documents a translucent top-level widget with `FramelessWindowHint` on
Windows; Qt also documents `WindowDoesNotAcceptFocus` and
`WindowTransparentForInput`. Microsoft documents per-pixel alpha hit testing
for layered windows. These establish plausibility, not that this Qt window on a
particular machine uses those mechanics correctly:

- [Qt translucent widgets](https://doc.qt.io/qt-6/qwidget.html#creating-translucent-windows)
- [Qt window flags](https://doc.qt.io/qtforpython-6/PySide6/QtCore/Qt.html)
- [Microsoft layered-window hit testing](https://learn.microsoft.com/en-us/windows/win32/winmsg/window-features#layered-windows)
- [Qt high-DPI behavior](https://doc.qt.io/qtforpython-6/overviews/qtdoc-highdpi.html)

## Hands-on matrix

Record OS build, Qt/Python version, display layouts/scales, result, and a short
observation. A failure blocks a claim that Phase 0 is complete; investigate a
small Win32 adapter only after capturing the failure.

For a repeatable underlying window, run `python tools/windows_spike_target.py`
in a second terminal after installing the project. It has a focusable text field
and a button with a visible click counter. Use it alongside the companion; it
does not automatically assess or record the result.

| Check | Procedure | Result |
| --- | --- | --- |
| Transparency | Place the doll over another visible window. Look for a clean silhouette and transparent edges. | **Not run** |
| Alpha hit testing | Click an opaque part, then click a transparent corner over a button in the underlying app. The former reacts; the latter activates the underlying button. | **Not run** |
| Drag/focus | Type in another app, drag the companion, then type again without clicking the app. It should retain keyboard focus. | **Not run** |
| Topmost | Toggle the tray option and compare stacking with a normal window. | **Not run** |
| Full click-through and recovery | Enable click-through; click opaque and transparent areas; use the tray to disable it again. | **Not run** |
| Hide/show and quit | Hide a companion, restore it with the tray, then quit; ensure no process remains. | **Not run** |
| Multiple instances | Add two, change one size/ambient setting, restart; confirm independent settings. | **Partial:** two companions visible together in a user-shared desktop screenshot; independent settings and restart not recorded. |
| Character menu | Right-click each of two companions and change a setting; confirm it affects only the selected one. Enable click-through and recover it from the tray. | **Not run** |
| ZIP import | Add a companion from a ZIP in the tray, then import a different ZIP for one existing companion. Check restart, rejection of an invalid ZIP, and that existing packs remain unchanged. | **Not run** |
| Scale all | Hide one companion, use the tray's Scale all selector, and restore it; confirm all selected sizes persist through restart and anchors stay put. | **Not run** |
| Couch | Add the couch; seat a nearby companion and perch another. Drag and scale the couch, restart, and drag one companion away. Check right-click controls, topmost on/off, focus, transparent areas, and partially offscreen recovery. | **Partial:** Jeff reports that the couch worked on his desktop and shared a screenshot with Alyssa on it. Individual matrix checks were not recorded. |
| Frog pond and stacking | Add a pond with the couch present; watch the frog jump, ripple, and return. Seat two companions, drag/scale the pond, pause motion and restart. Move overlapping companions to front/back, including an occupied spot; check topmost versus normal windows and focus. | **Not run** |
| Larger scene | Back up settings, add more than 20 companions, restart and verify all return. Measure memory and responsiveness with the intended mix of packs. | **Not run** |
| DPI | Repeat at 100%, 125%, 150%, 200% where available; check edges, pointer alignment and position after restart. | **Not run** |
| Multiple displays | Drag between different-scale monitors, restart, disconnect the saved monitor, and confirm recovery/reset. | **Not run** |
| Tray failure | Launch while no tray is available. App must not create an unrecoverable click-through window. | **Not run** |

The defining acceptance test: leave a little character on the desktop, poke it,
see a ridiculous expression, drag it elsewhere, and comfortably continue
working. A genuine Liora acceptance also requires her own supplied artwork.
