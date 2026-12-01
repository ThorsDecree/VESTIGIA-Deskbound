# Test strategy

Run `python -m unittest discover -s tests -v` with the package installed. The
unit tests exercise burst escalation, activity interruption and resumption,
drag state, disabling idle, pack version/reference/path/size rejection, anchor
math, corrupt settings, and independent instance settings. Qt offscreen tests
render a real PNG, send click and drag events to a widget, and exercise
multi-instance persistence. The clock and random source are injectable.

These tests are not evidence that a native Windows compositor passes a click
through a transparent pixel, that no other app loses focus, that the system
tray is reachable, or that mixed-DPI positions work. Use
[the Windows matrix](windows-spike.md) with another application open beneath
the companion, record real results, and repeat on the supported Windows builds
before calling Phase 0 complete. Test multiple monitor configurations if
available. A build workflow passing alone is not a desktop-interaction pass.

ZIP import tests cover root and wrapped packs, traversal and Windows path
hazards, duplicate paths, links, multiple manifests, bounded extraction,
malformed images, failure cleanup and scene persistence. Pack dependency
resolution is not implemented; test it independently if introduced later.
