# Architecture

The project is a standalone, local-first desktop toy. No component asks the
VESTIGIA Runtime, MCP server, Daemon-Bridge, an Archive, a model, or a network
service for permission to exist. It performs no screen surveillance or
desktop-activity monitoring.

## Candidate implementation

- `packs.py` loads bounded declarative character data and validates references.
- `importing.py` installs one character ZIP into a new local pack directory.
  It bounds the archive, central directory, entry count, and extracted data;
  rejects unsafe paths, links, collisions, encryption and unsupported files;
  and runs the existing pack validator. The GUI also decodes declared PNGs
  before using an imported pack. Failed imports leave the active scene alone.
- `behavior.py` resolves a persistent default pose, optional ambient activity,
  manually selected activity, and a higher-priority temporary reaction using an injectable monotonic clock
  and random generator. A reaction pauses the activity's remaining duration;
  release returns through a landing reaction before the activity resumes.
- `geometry.py` maps an invariant registration anchor to the top left of any
  pose, accounting for the asset's origin and instance scale.
- `scene.py` defines the couch and pond anchors, proximity geometry, and pond
  animation timing. `gui/couch.py` and `gui/pond.py` draw and drag independent
  translucent windows. The supplied scenery PNGs and separately generated frog
  are bundled; simple vector drawings remain available as a fallback. These
  built-in props are not an environment-pack loader.
- `settings.py` stores individual companion state via an atomic local JSON
  replacement. Corrupt settings fall back to a single default instance.
- `gui/window.py` is the candidate PySide6 renderer and pointer/window adapter.
  It uses translucent frameless windows and Qt's no-focus, topmost, and
  full-input-transparent flags. Alpha hit-testing on actual Windows remains a
  question for the spike, not an established result.
- `gui/controller.py` manages instances, persistence, per-character context
  menus and tray recovery. Newly added or restored copies of a loaded pack share
  its decoded images. Explicitly choosing a pack reloads it for that companion
  and uses a separate image set. Distinct packs also use separate memory, and
  large mixed-pack scenes need Windows stress testing.
  `gui/preview.py` is a normal-window pose and wardrobe preview. Both the
  desktop window and preview use `gui/composition.py` for registered layers.

The current fixed priority is drag > reaction > activity > default; the
click/hover/release reactions each replace the current reaction. Hover has a
10-second cooldown. Click bursts reset after three seconds. Ambient frequency
controls the idle interval, and zero disables new idle activities.
Manually selected activities remain available when ambient activity is off;
selecting one during a reaction queues it, and stopping one leaves the current
reaction in place. Activity state is intentionally not persisted. General
declarative priorities, conditions, schedules, event buses and automatic outfit changes
are future design work, not implied features of this prototype.

An optional pack animation maps a semantic pose to a bounded loop of existing
still sprites. The window keeps the semantic pose separate from the displayed
frame and resolves it using monotonic time on the existing timer. A pose change
starts that pose's sequence at its first frame; a repeated layout refresh of
the same pose does not restart it. Frames use their own origins, keeping the
world anchor fixed. Each companion can turn frame playback off in the tray
without disabling pointer reactions or separately configured idle activities.

Motion choices are stored as an optional root-level list in the v1 settings
file, so older readers can still parse the existing per-instance records. An
older app that later saves the file will discard that newer preference; other
saved instance settings remain readable.

Optional wardrobe declarations provide independent named slots with mutually
exclusive choices, such as an outfit and a prop. Each selected option maps
displayed frames to registered transparent PNG layers. Layers may sit behind
or in front of the base image and must fit within that frame's canvas. Multiple
slots can be selected together; declaration order determines the stacking order
within each layer group. No art is invented for an unmapped frame: its layer
is hidden until a mapped frame returns. Animation and activity priorities are
unchanged.

The pack mirror lets creators choose individual displayed images and combine
wardrobe options without changing a pack or saved companion. Its coverage report
checks selected options against behavior poses and their animation frames;
an unmapped frame is reported as missing, not treated as a pack error. A tray
preview of an existing companion starts with a copy of its choices and uses its
already loaded images. Opening an unpacked pack in the mirror reloads its files.

Choices live in a root-level settings extension for each companion and its
character-pack ID; a different selected pack clears the previous choices.
When a pack is temporarily unavailable the original preference remains saved.
Older app versions ignore the extension but discard it if they save settings.
For scenes above 20 companions, the first 20 remain in the original v1 lists;
additional entries and their choices occupy a root-level `overflow` extension.
The current reader accepts up to 64 companions and 1,400,000 settings bytes.
Previous versions have 128,000- or 400,000-byte limits: a file larger than a
given version supports causes its default-settings fallback. When it fits, an
older version reads at most the first 20 and drops the overflow on saving.

Each larger-scene save atomically updates `settings.json.full-scene-backup`
before the primary file. If the existing primary and backup files differ before
a later larger-scene save, it first preserves the old backup as a uniquely named
`settings.json.recovery-*.json`. This also preserves the backup if the tolerant
reader repairs damaged optional fields. Close all
running versions and copy the desired backup over `settings.json` to recover.

The first couch is saved as an optional root-level extension. A single settings
read validates the companions and their seats from one snapshot; seat records
include the instance index and pack reference, and invalid associations are
ignored. A couch save also updates `settings.json.couch-scene-backup`, which
pre-couch builds do not overwrite. If the primary and couch snapshot differ
before a later couch save, the old couch snapshot is retained as a recovery
copy. Concurrent Deskbound processes do not coordinate their writes, so close
all running versions before restoring a backup or switching builds.

The couch has two cushion anchors and one back-perch anchor. Moving or scaling
it moves assigned companions without changing their individual scale. While
seated, a companion uses an optional pack pose or its fallback, ambient
activity is paused, and the window temporarily joins the couch's topmost band.
On standing it resumes its own saved frequency and topmost choice. Click and
hover reactions can briefly replace the seated image; dragging or starting a
manual activity detaches the companion. The couch is drawn behind whole
companion windows, with the perch behind the cushions by default. A user can
override the character order; split foreground occlusion and generic prop
packs are future work.

The shallow pond has two opt-in anchors, reusing character packs' `sit` pose.
A separate frog sprite loops through a jump, splash, ripples and return to its
lily pad; pond motion can be paused. The base illustration remains still, and
the animated frog and ripples are composited over it. The pond settings and saved back-to-front
character order are read in the same snapshot as the couch and companions.
Invalid seating or ordering extensions are ignored without discarding valid
companions. One companion cannot occupy both props at once. Normal and
always-on-top windows remain in their operating-system bands; seating promotes
its companion to the topmost band until they stand.

When a pond or customized order is present, the writer additionally updates
`settings.json.habitat-scene-backup`. Couch-era builds can overwrite their own
backup while dropping these new extensions, but do not write this snapshot.
If the primary and habitat backup diverge before a later habitat save, the old
snapshot is first preserved as a unique recovery copy.

## Coordinates

Each sprite defines an integer `(origin_x, origin_y)` in its own source pixel
coordinates. Each instance saves a desktop `(anchor_x, anchor_y)` in Qt logical
pixels. The window top-left is `(anchor_x - origin_x * scale,
anchor_y - origin_y * scale)`, rounded to logical pixels. Pose changes may
alter image bounds without moving the anchor. Qt handles system scale factors;
mixed-DPI behavior still needs Windows validation. Anchors outside all
available screen rectangles are restored to the primary available screen.
Here `scale` is the user's scale divided by the pack's optional `pixel_ratio`.

## Boundaries and future adapters

The behavioral engine has no Qt imports. Later named slots, pose-dependent
attachment points and rig profiles can be added as pack contracts without
assuming shared anatomy. A narrowly scoped Windows adapter may be introduced
if observed hit testing or focus behavior demands it. Reusable wardrobe packs,
external events, weather and general environment packs are absent. The single
companion remains useful without future modules.
