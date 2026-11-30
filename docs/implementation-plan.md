# Initial implementation plan

The user's DREAM brief is the project specification. Work in a new, isolated
repository, with PySide6 as a **candidate** until the Windows interaction
matrix is exercised. A Qt-only approach is smaller than a native Win32 shell;
if alpha hit-testing, focus, DPI or recovery fail on Windows, confine any
native fix to a window adapter. Full wardrobe, downloadable pack importing,
network features and external events stay future work.

1. Specify a bounded JSON character pack, behavior rules, and position
   registration. Build tests against hostile paths and malformed metadata.
2. Implement an injectable, deterministic behavior controller with escalating
   click reactions and paused/resumed ambient activity, plus JSON settings and
   anchor geometry.
3. Build a transparent Qt window, dragging, recovery via tray, multiple
   independent instances, and an asset preview. Ship generic placeholder PNGs.
4. Run independent unit and GUI smoke checks available here. Record the Windows
   manual matrix as **not yet run** until someone actually exercises it on a
   Windows desktop. Set up a reproducible Windows package build, but do not call
   an unbuilt archive a release.
5. Deliver the source on GitHub if the account permits repository creation;
   otherwise preserve an exact source handoff and explain the missing step.

Rulings: persist a single registration anchor in logical coordinates; keep
click-through inaccessible without a working tray; refuse unsafe assets;
default to private repository visibility pending an explicit public choice.
