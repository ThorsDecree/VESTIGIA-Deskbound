# Character pack v1

A pack is an **unpacked local directory** containing `manifest.json` and PNG
assets. Packs are declarative data, never Python, scripts, plugins or arbitrary
code. See the complete working example at
`src/deskbound/data/example/manifest.json`. Unknown schema or rig versions are
rejected. V1 understands only `deskbound.character/v1`,
`deskbound.engine/v1`, and `full-sprite/v1`. Dependencies may be declared as
an empty array; a non-empty list is rejected until a dependency resolver is
implemented. A nonempty unknown compatibility requirement is rejected.

Required metadata: `schema`, reverse-domain-style lowercase `id`, `version`
(three numeric components), `name`, `author`, `license`, `rig`, `fallback`,
`sprites`, and `behavior`. `license` describes the pack, not the engine. Give
art and content authorship and license terms explicitly. Optional
`compatibility` currently accepts only the engine and rig identifiers above.
`dependencies` defaults to `[]`.

To distribute a single character as a ZIP, place `manifest.json` and its assets
at the ZIP root or inside one top-level pack folder. The tray can add a new
companion from the ZIP, and a companion's menu can import a ZIP for that
specific companion. The original ZIP is not modified; each import is installed
in a new folder under the local Deskbound settings directory.

The importer accepts ordinary stored or deflated ZIPs up to 64 MiB, with at
most 256 entries and 48 MiB of uncompressed data. ZIP64, encryption, links,
special files, path traversal, duplicate or case-colliding names, and Windows
reserved names are rejected. PNGs are limited to 8 MiB, the manifest to
128,000 bytes, and each other document to 1 MiB. Files inside the pack must be
PNG, JSON, Markdown, text, or a conventional extensionless license/readme or
checksum file. Common macOS metadata is ignored. Declared images are decoded
before activation; an invalid import does not replace a running companion.

Each entry under `sprites` has a contained relative `.png` `file` and an
`origin: [x, y]`. Origins locate one shared registration point inside the
character's world, so files may have different dimensions and origins. An
unknown requested sprite uses `fallback`; the fallback itself must exist. All
declared sprites and behavior references must be present at load time.

Optional `pixel_ratio` (1 through 16, default 1) specifies source image pixels
per logical desktop pixel at 100% scale. All sprites share this ratio; origins
remain in source pixels. A 1250-pixel canvas at ratio 5 displays at about 250
logical pixels, preserving sharp source art without filling the screen.

An optional `animations` object maps a semantic pose to a looping sequence of
declared sprite names and durations in seconds:

```json
"animations": {
  "stand": [
    {"sprite": "stand", "duration": 4.0},
    {"sprite": "wink", "duration": 0.3}
  ]
}
```

Each pose and frame must name a declared sprite. A pack may declare at most 32
animated poses and 32 frames per pose; each duration must be finite and between
0.2 and 60 seconds inclusive. Frames are still PNGs, not executable content.
The renderer uses each frame's own registration origin and samples timing on
the existing roughly 100 ms window tick. A frame reference selects a still
sprite directly, even if that sprite also has an animation; it is not recursive.

Animation changes the displayed image, not the underlying behavior pose. A
click or drag can interrupt it; a newly entered pose starts its own sequence at
the first frame. **Animate frames** in each companion's tray menu disables frame
playback while retaining still-pose reactions. Ambient idle activities have a
separate control. Older v1 clients ignore this optional field and display the
ordinary static sprites; existing packs without it continue to load as before.

## Optional couch poses

To let a companion use authored couch artwork, add a root-level `seating`
object to the character manifest. Each value names an existing sprite; either
entry may be omitted:

```json
"seating": {"sit": "couch_sit", "perch": "couch_perch"}
```

`sit` is used for either cushion and both pond seats (rock and frog); `perch`
is used for the back of the couch. Set
each sitting sprite's `origin` to the point that should meet its assigned
seat anchor, in source pixels. Animated pose frames may have their own origins;
wardrobe layers need matching frame mappings as usual. The built-in couch
currently places the whole character above the furniture; there is no separate
foreground arm or cushion layer. The pond also renders the entire companion
window above the scenery. The pack can use an existing sprite or loop
for a pose, but the app does not invent a seated image.

If a pack omits a pose, the corresponding menu choice says **standing art** and
uses the fallback sprite. While seated, ambient activity pauses and starting a
manual activity stands the companion. Click and hover reactions can briefly
display their normal reaction sprites before returning to the couch pose.
Older clients ignore this optional field, and packs with no `seating` field
continue to load unchanged.

`behavior` contains a nonempty ordered `click` list (each rapid click moves to
the next item, staying on the last), `drag`, `drop`, optional `hover`, and an
optional `idle` list of `{sprite, weight, duration}`. `idle_after` and
`reaction_seconds` are seconds. The current engine supports this narrow
vocabulary and fixed priorities; packs cannot specify executable conditions.

Packs may additionally declare a small set of manually selectable activities:

```json
"activities": {
  "paint_nails": {"label": "Paint nails 💅", "sprite": "nails", "duration": 20}
}
```

Place this object inside `behavior`. Each activity has an ID made of lowercase
ASCII letters, digits, underscores or hyphens (up to 64 characters), a
printable label (up to 64 characters), an existing sprite, and a positive
duration of at most 3600 seconds. Up to 32 activities are allowed. The tray
offers these per companion and can stop an activity. A selection replaces the
current activity; if a reaction is active, it waits for that reaction to end.
Clicks and dragging pause its remaining time and it resumes after the reaction.
The engine recognizes a click on release and a drag after movement crosses the
drag threshold; an activity that finishes before then remains finished.
The activity is temporary and is not restored on restart. Ambient frequency off
does not disable an explicitly chosen activity. Older clients ignore this
optional field; packs without it work unchanged.

## Optional wardrobe slots

A character pack may declare up to 16 independent wardrobe slots, each with up
to 16 choices. A slot can describe an outfit, prop, or anything else; there are
no required body parts. The person at the desktop chooses at most one option
per slot or **None**. The choice belongs to that companion and its current pack.

Declare each transparent layer as a normal entry in `sprites`, using the same
`pixel_ratio` as the rest of the pack. Map displayed frame names to those layer
sprite names in `wardrobe`:

```json
"wardrobe": {
  "outfit": {
    "label": "Outfit", "layer": "front",
    "options": {
      "cardigan": {"label": "Cardigan", "frames": {
        "stand": "cardigan_stand", "wink": "cardigan_wink"
      }}
    }
  },
  "prop": {
    "label": "Prop", "layer": "behind",
    "options": {
      "lantern": {"label": "Lantern", "frames": {"stand": "lantern_stand"}}
    }
  }
}
```

Every slot has `label`, `layer` (`front` or `behind`), and `options`. Every
option has `label` and a nonempty `frames` map. Slot and option IDs use lowercase
ASCII letters, digits, `_`, or `-` (up to 64 characters); labels are printable
and at most 64 characters. Each frame key and layer value must name an existing
sprite. These are *displayed image* names, including animation frames, so a
blink needs its own map entry even if it can reuse the same layer image.

The layer and its base share a registration point. Cropped PNG layers are
encouraged: if a base's origin is `[128, 240]` and a crop's top-left should be
at `[110, 180]` on that base, give the crop origin `[18, 60]`. Its entire
rectangle must fit inside that base canvas; use a padded base if art needs to
extend farther. The same layer may be reused for frames where it fits. Slots
are painted in declaration order within the behind or front group. When there
is no entry for the current frame, that layer is hidden; the selection remains
and reappears on a mapped frame. Nothing moves independently of its authored
frames. See Pip's bundled manifest for an outfit and prop together.

Use the tray's **Open pack in mirror…** to preview an unpacked pack without
adding a companion, or choose **Preview this pack…** in an existing companion's
submenu. The mirror lets you select each displayed sprite and combine options;
it reports behavior poses and their animation frames not mapped by the selected options.
Missing mappings are allowed and the layer is hidden for those frames. Preview
choices are temporary and do not edit the pack or the desktop companion. A
running companion's mirror uses its loaded images; reopen an unpacked pack in
the mirror after changing files on disk.

Wardrobe selections are saved per companion and pack ID. Selecting a different
character pack clears that companion's earlier wardrobe choice; a temporarily
unavailable pack does not. While the app shows fallback Pip for an unavailable
pack, the wardrobe menu is hidden to protect the saved choices; explicitly
select Pip to use Pip's wardrobe. Older clients ignore the optional declaration and
display the base art, but may reject a pack that exceeds their older pixel
limit. An older client that saves settings also drops the newer wardrobe choices.
Older clients have smaller settings-file limits (128,000 or 400,000 bytes); a
very large scene with wardrobe data can exceed them and cause a fallback to
defaults. Larger scenes also exceed their 20-companion limit. See the README's
recovery instructions before opening a larger scene in an older app.

The loader caps JSON at 128 KB, individual encoded PNGs at 8 MiB and 2048 ×
2048 pixels, the pack at 64 sprites, 32 MiB encoded and 20 million declared
pixels. It checks signatures and dimensions before Qt decodes images, verifies
that files resolve within the pack, rejects symlinked assets, duplicate JSON
keys and invalid references, and limits the image decoder's allocation. This
does not make arbitrary third-party content risk-free. ZIP importing is bounded
as described above; the app has no downloader.

Future separate wardrobe, behavior and environment pack schemas need their own
versioning, dependency resolution, compatibility rules, author/license fields,
and non-anatomy-specific named slots. Those separate pack types are not
implemented by v1; the wardrobe described above is part of a character pack.
