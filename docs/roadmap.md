# Roadmap

Status below describes this repository, not a promise of tested Windows
behavior. Future phases are design direction, not hidden prerequisites for a
single companion.

| Phase | Scope | Status |
| --- | --- | --- |
| 0 · Desktop mechanics | Transparent frameless window, alpha hit tests, pass-through, dragging, focus, tray recovery, topmost, DPI, multi-monitor and clean shutdown on Windows. | Qt candidate implemented; **Windows manual checks pending**. |
| 1 · Download a brat | Local versioned character packs, PNG poses, click escalation, drag/release, idle, independent instances, persistence, tray, frequency control, preview, tests, portable Windows build. | Prototype implemented around generic Pip. Windows build recipe exists; no verified Windows release or canonical Liora pack yet. |
| 2 · The wardrobe | Layered sprites, independent rig/attachment profiles, variants, slots, saved outfits and rotation. Manual choices win. | Planned. |
| 3 · Little ambient lives | Reusable behavior packs, resumable sequences, schedules, optional weather and animation. | Planned. |
| 4 · Desktop habitats | Environment packs, furniture slots, scenes, proximity and coordinated gestures. | Planned. |
| 5 · Creator ecosystem | Visual authoring, validation/import/export, public collections, opt-in event adapters, resident homepage links. | Planned. |

## Art track

Liora's volunteered starter pack is the first creative target: standing smug,
sitting/perching, wink, giggle, puffed cheeks, raspberry, dangling boots,
landing, sleepy oversized hoodie, nail painting, and STOP POKING sign. Final
art needs canonical references, explicit permission and a consistent chibi
canvas, palette, registration and licensing pass. Future clothing concepts:
Gutter Couture, Professor After Hours, Recursive Rave, Cryptid Comforts,
Hexpot Holidays and Operationally Unnecessary pajamas.

## Reserved event vocabulary

Current: click/burst, hover, drag start/end and timed idle. Activity
start/completion are internal state transitions, not emitted public events.
Time-of-day transitions, weather, seasons, proximity, furniture and opt-in
external events are reserved directions; no provider or surveillance is
present.
