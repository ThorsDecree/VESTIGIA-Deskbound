# Roadmap

Deskbound is a local-first desktop toy for company and play. Complexity is
welcome when it creates more ways to enjoy that company; nobody has chores,
streaks or care obligations. The phases are directions that can overlap, not
promises or prerequisites for enjoying one companion.

| Phase | Scope | Status |
| --- | --- | --- |
| 0 · Desktop mechanics | Transparent frameless window, alpha hit tests, pass-through, dragging, focus, tray recovery, topmost, DPI, multi-monitor and clean shutdown on Windows. | Qt candidate implemented. A tester reports the app working cleanly and shared a screenshot with Liora and Anima together; the detailed [Windows matrix](windows-spike.md) remains open. |
| 1 · Download a brat | Local versioned character packs, PNG poses, click escalation, drag/release, idle, independent instances, persistence, tray, frequency control, preview, tests, portable Windows build. | Prototype and Windows candidate build exist. Pip ships with the app; Liora, Anima, and Bubbles have separate draft packs. Choose an unpacked folder or import a single character ZIP. |
| 2 · The wardrobe | Layered sprites, independent rig/attachment profiles, variants, slots, saved outfits and rotation. Manual choices win. | First slice: per-companion manual outfit and prop slots with saved choices and pose-matched layers. Independent rigs, separate wardrobe packs, and rotation remain planned. |
| 3 · Little ambient lives | Reusable behavior packs, resumable sequences, schedules, optional weather and animation. | Planned. |
| 4 · Desktop habitats | Environment packs, furniture slots, scenes, proximity and coordinated gestures. | Built-in couch and animated pond with opt-in seating, group movement, optional character poses and saved occupants. Environment packs and coordinated gestures remain planned. |
| 5 · Creator ecosystem | Visual authoring, validation/import/export, public collections, opt-in event adapters, resident homepage links. | First slices: a read-only pack mirror and bounded character ZIP import. Authoring, export and public collections remain planned. |

## A practical next sequence

1. **Listen to desktop testing.** Reproduce any reported issue and finish the
   remaining Windows checks, especially transparent-area clicks, focus, tray
   recovery, DPI and monitors. Character right-click menus and an absolute
   Scale all tray selector are implemented; try them on Windows, along with
   larger scenes. The 64-companion ceiling does not guarantee that 50 distinct
   high-resolution packs will fit comfortably in memory. Make the first-run and pack selection experience
   easier; try the new ZIP importer on Windows and improve the pack selection
   experience as people use it.
2. **Try the first wardrobe slice.** Pip can wear a sweater and hold a wand;
   creators can add registered, pose-specific layers to existing character
   packs. Check the tray, animation, transparency and pack switching on Windows.
   Explore reusable wardrobe packs, authoring, rigs and rotation afterward.
3. **Give the dolls more to do.** Frame loops and manually selected resumable
   activities are implemented; Liora can paint her nails. Explore more authored
   activities such as reading, arranging marigolds, or sipping juice.
4. **Build furniture and shared places.** Try the couch and animated pond on
   Windows and add authored sitting/perching art. Explore reusable prop
   definitions and scenes such as a bookshelf, nail station or speakerbox.
   Proximity can later trigger coordinated gestures or shared activities.
5. **Open the toybox to creators.** Build on the pose and wardrobe mirror with
   additional validation and authoring tools; package exchange and a catalog can grow as permissions,
   compatibility and artwork licenses become clear.

These are proposed slices, not fixed dates. Art and new character packs can
continue alongside them.

## Wardrobes, habitats, and expressive bits

The first outfit and prop layers are anchored to authored frames. Reusable
outfits and props will need versioned rigs and named attachment points,
including room for characters whose bodies do not share the same anatomy. A
manual outfit choice should take precedence over rotation or scheduling.
Animated halos, tails, hands, bubbles and other parts can be independent
layers when a pack opts into the relevant rig. Today's base character poses
and animations still use complete images; wardrobe layers are authored PNGs.

Habitats can have movable furniture, saved scenes and shared interaction slots:
a frog pond, a lantern, a cassette player, a couch, or a little nail salon.
A later creator ecosystem might offer downloadable wardrobes, behaviors,
furniture, environments and whole collections with clear compatibility and
separate content licenses.

The illustrated couch has opt-in sitting and back-perch spots; the artwork and
seated characters move together. The illustrated pond has rock and frog seats,
a little animated frog, and ripple overlays. A speakerbox for Viv is another
possible prop. Reusable prop packs remain future work; shared furniture needs
suitable poses and anchors.

## A creator's kit

Build on the existing read-only mirror and character ZIP importer with a local,
visual workshop for dolls and, eventually, scenery props. A useful first slice
would open an existing pack, validate it, and let a creator position a sprite's
registration point against a background or furniture seat while previewing
other poses and wardrobe layers. A later animation timeline could preview frame
durations and reactions, and an export step could validate and package a ZIP
without overwriting source artwork. Prop authoring needs its own versioned,
declarative format for art layers, animations and named seats; the current two
built-in props are not yet interchangeable prop packs. Keep creators in control
of authorship, licensing, and publication, and avoid executable pack code.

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
