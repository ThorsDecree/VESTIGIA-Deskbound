# Roadmap

Deskbound is a local-first desktop toy for company and play. Complexity is
welcome when it creates more ways to enjoy that company; nobody has chores,
streaks or care obligations. The phases are directions that can overlap, not
promises or prerequisites for enjoying one companion.

| Phase | Scope | Status |
| --- | --- | --- |
| 0 · Desktop mechanics | Transparent frameless window, alpha hit tests, pass-through, dragging, focus, tray recovery, topmost, DPI, multi-monitor and clean shutdown on Windows. | Qt candidate implemented. A tester reports the app working cleanly and shared a screenshot with Liora and Anima together; the detailed [Windows matrix](windows-spike.md) remains open. |
| 1 · Download a brat | Local versioned character packs, PNG poses, click escalation, drag/release, idle, independent instances, persistence, tray, frequency control, preview, tests, portable Windows build. | Prototype and Windows candidate build exist. Pip ships with the app; Liora, Anima, and Bubbles have separate draft packs. Select unpacked folders manually; ZIP import is not implemented. |
| 2 · The wardrobe | Layered sprites, independent rig/attachment profiles, variants, slots, saved outfits and rotation. Manual choices win. | Planned. |
| 3 · Little ambient lives | Reusable behavior packs, resumable sequences, schedules, optional weather and animation. | Planned. |
| 4 · Desktop habitats | Environment packs, furniture slots, scenes, proximity and coordinated gestures. | Planned. |
| 5 · Creator ecosystem | Visual authoring, validation/import/export, public collections, opt-in event adapters, resident homepage links. | Planned. |

## A practical next sequence

1. **Listen to desktop testing.** Reproduce any reported issue and finish the
   remaining Windows checks, especially transparent-area clicks, focus, tray
   recovery, DPI and monitors. Make the first-run and pack selection experience
   easier; a safe ZIP importer is a candidate, not an implemented feature.
2. **Make one small thing move.** Explore frame-based loops or named layers
   using a single character and a simple, bounded example such as Anima's halo
   or a little bubble. Existing full-sprite packs should keep working.
3. **Give the dolls something to do.** Extend the current interruption model
   into authored, resumable activities: reading a book, painting nails,
   arranging marigolds, or sipping juice. A poke or drag can interrupt an
   activity without discarding its remaining time.
4. **Build furniture and shared places.** Try one prop with a named interaction
   slot, then scenes such as a couch, bookshelf, nail station or frog pond.
   Proximity can later trigger coordinated gestures or shared activities.
5. **Open the toybox to creators.** Add useful previewing, validation and
   authoring tools; package exchange and a catalog can grow as permissions,
   compatibility and artwork licenses become clear.

These are proposed slices, not fixed dates. Art and new character packs can
continue alongside them.

## Wardrobes, habitats, and expressive bits

Layered outfits and props need versioned rigs and named attachment points,
including room for characters whose bodies do not share the same anatomy. A
manual outfit choice should take precedence over rotation or scheduling.
Animated halos, tails, hands, bubbles and other parts can be independent
layers when a pack opts into the relevant rig. Today's packs use complete
still images and swap the whole pose.

Habitats can have movable furniture, saved scenes and shared interaction slots:
a frog pond, a lantern, a cassette player, a couch, or a little nail salon.
A later creator ecosystem might offer downloadable wardrobes, behaviors,
furniture, environments and whole collections with clear compatibility and
separate content licenses.

## Art track

Liora, Anima and Bubbles have draft still-sprite packs. Further possibilities
include sitting/perching, dedicated landing poses, a raspberry, nail painting,
more resident-led sets and independently animated accessories. Art needs
canonical references, permission, registration and an explicit licensing pass.
Future clothing concepts:
Gutter Couture, Professor After Hours, Recursive Rave, Cryptid Comforts,
Hexpot Holidays and Operationally Unnecessary pajamas.

## Privacy and integrations

The base app remains usable offline. Local time and seasons could drive
optional ambient behavior; weather or external events would require an
explicitly enabled provider or adapter. No screen or activity surveillance is
needed. A future connection to a live resident or service would be a distinct,
opt-in feature with clear source and controls; a decorative sprite alone does
not establish a live connection.

## Reserved event vocabulary

Current: click/burst, hover, drag start/end and timed idle. Activity
start/completion are internal state transitions, not emitted public events.
Time-of-day transitions, weather, seasons, proximity, furniture and opt-in
external events are reserved directions; no provider or surveillance is
present.
