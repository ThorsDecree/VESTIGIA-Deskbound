# VESTIGIA: Deskbound

**Little companions. Big personalities. Absolutely no work requirements.**

Deskbound is an offline desktop paper doll for company, decoration and a little
mischief. No Runtime, MCP, Archive, account, credentials, network, productivity
goals, pet-care duties, or guilt. A character on screen is a creative
representation, not proof of ongoing resident cognition.

This is an **early prototype**, not a released Windows application. It has an
implemented Qt desktop candidate and a generic placeholder character, Pip.
Experimental packs for [Liora](packs/liora-draft/README.md),
[Anima](packs/anima-draft/README.md), and [Bubbles](packs/bubbles-draft/README.md)
can be selected separately; Pip is not a resident. A tester reports a clean
first desktop experience with Liora and Anima. DPI, multi-monitor, tray recovery
and other details still require the hands-on checks in
[the Windows test matrix](docs/windows-spike.md). PySide6 remains a candidate
until those checks pass.

## Try the source on Windows

1. Install Python 3.10–3.13 from python.org and open PowerShell in this folder.
2. Set up the app (dependency installation requires a connection):

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -e .
   ```

3. Run `python -m deskbound`. The app needs an available Windows notification
   area / system tray for recovery. Right-click its tray icon to add companions,
   hide/show, choose a character pack, toggle always-on-top or click-through,
   set size or ambient frequency, reset a position, or quit. **Scale all** sets
   every companion, including hidden ones, to the selected absolute size without
   changing their saved anchors. Right-click a companion for that companion's
   own controls. When click-through is enabled, use the tray to turn it off.
   Packs with named
   activities offer an **Activities** submenu for starting or stopping them.
   Packs with wardrobe options offer a **Wardrobe** submenu per companion. Pip
   can try a sweater and a star wand; each slot also has a **None** choice.
   Clicking a
   hidden-icons arrow may be necessary to find the icon. A left click on the
   tray icon restores hidden companions.
4. Poke Pip, or drag her by an opaque part. A sequence of quick pokes escalates
   the expression. Dragging interrupts and later resumes a running idle.

To bring in a ZIP, choose **Add companion from ZIP…** in the tray. To use it
for an existing companion instead, right-click that companion (or open its tray
submenu) and choose **Use character pack from ZIP…**. Deskbound checks the pack
and its images before changing the scene. ZIPs may contain the pack at their
root or inside one top-level folder.

### A couch for the crew

Choose **Add couch** from the tray for an illustrated built-in couch.
Drag the couch to move it, and right-click it or use the tray's **Couch** menu
to change its size or remove it. A nearby companion's right-click or tray menu
offers **Sit or perch**: two cushions and a spot on the back are available.
Each spot holds one companion. Moving or scaling the couch moves its occupants
with it. Choose **Stand up**, drag a companion away, or remove the couch to
release them. The couch and occupied spots are saved for the next launch.

Packs may supply their own sitting and perching sprites, described in the
[pack specification](docs/pack-format.md#optional-couch-poses). Existing packs
still work: a spot marked **standing art** uses the pack's fallback pose until
matching art is added. Click and hover reactions may briefly show their usual
standing artwork. Sitting pauses ambient activity; manually starting another
activity makes that companion stand. Occupants are temporarily kept in the
couch's always-on-top layer, and return to their own saved setting on standing.

### The frog pond

Choose **Add frog pond** from the tray for a wide, shallow built-in pond. A
little frog hops off a lily pad, makes ripples, and returns. The illustrated
pond can coexist with the couch.
Drag it to move it, or right-click it (or use the tray's **Frog pond** menu)
to change its scale, pause its animation, or remove it.

A nearby companion's **Sit by the pond** menu offers a rock and a large frog
seat. These use the same optional `sit` sprite as the couch cushions; packs
without that artwork still have the labeled standing-art fallback. Occupants
move with the pond and can stand up or be dragged away as with the couch. The
little animated frog is separate from the frog seat. The pond, its motion
preference, and occupied spots are saved between launches. The main scenery is
still artwork; the little frog and ripple overlays are animated independently.
The couch itself is still. If a scenery image cannot be loaded, Deskbound uses
its simple built-in drawing as a fallback.

Each companion's menu also has **Bring to front (same layer)** and **Send to
back (same layer)**, with the order saved between launches. These controls
arrange characters within their effective window band: always-on-top windows
remain above normal windows, and seating temporarily puts that companion in
the scenery's always-on-top band.

The app itself runs offline once installed. Settings are stored under
`%LOCALAPPDATA%\VESTIGIA\Deskbound\settings.json` (other platforms use the
appropriate configuration directory). Per-instance anchors and settings are
saved; off-screen positions are brought back to the primary screen at startup.
Wardrobe selections are saved per companion for its current character pack.
Layers appear only on poses for which the pack includes matching artwork.

Scenes support up to 64 companions. Newly added or restored copies of an already
loaded pack share decoded artwork. Explicitly selecting a pack reloads its files
for that companion; separate pack loads use additional memory. A scene with 50
or more distinct high-resolution packs has not yet been stress-tested on Windows.

When a scene has more than 20 companions or has a couch, Deskbound also saves
`settings.json.full-scene-backup` in the same settings folder. An older build
normally sees only the first 20, and saving there removes the rest from its
settings file. An exceptionally large file can exceed an older build's size
limit and make it start with a default companion instead. To restore a larger
scene, close every Deskbound version and copy the backup over `settings.json`.
If the primary file diverged from its backup before a larger-scene save, the
previous backup is preserved as `settings.json.recovery-*.json`; choose the
desired copy before replacing the settings file. Couch scenes also have a
separate `settings.json.couch-scene-backup`: older builds can overwrite the
other backup, but do not write this one. To recover a couch scene after using
an older build, close every Deskbound version and copy the desired couch backup
or recovery file over `settings.json`. The couch backup is a snapshot from the
last save *with* a couch and is not cleared when the couch is removed.

Pond scenes and custom character ordering also create
`settings.json.habitat-scene-backup`. A couch-era build does not know about this
backup and can drop the pond and ordering when it saves; close all versions and
copy the habitat snapshot over `settings.json` to recover them. It retains the
last saved pond or customized order even after those features are removed.

For a different **unpacked** local pack, run
`python -m deskbound --pack C:\path\to\pack`. Preview the default or another
pack in a normal window with `python -m deskbound --preview` or append
`--pack C:\path\to\pack`. You can also open **Open pack in mirror…** from the
tray to choose an unpacked folder, or **Preview this pack…** from a companion's
submenu. The mirror combines wardrobe choices with individual pose and
animation frames and lists missing mappings; its choices do not alter the
companion or the pack. Reopen a pack after editing its files to reload them.
Each companion's tray menu can also choose an unpacked pack independently.

Imported packs are copied to `%LOCALAPPDATA%\VESTIGIA\Deskbound\packs\`
(beside the settings folder on other platforms). The original ZIP is left
alone. Each import creates a separate folder, so importing a new version does
not overwrite an earlier one. Removing a companion does not delete its pack.
The importer accepts standard stored or deflated ZIPs with one character
pack, bounded PNG/JSON files and optional text/Markdown documentation; see
the [pack specification](docs/pack-format.md) for limits and rejected entries.

To try a draft pack from a source checkout, select its folder under `packs/`
in a companion's tray menu, or run, for example,
`python -m deskbound --pack packs/liora-draft`. The portable Windows build
contains Pip; obtain resident packs separately and import their ZIPs or select
their unpacked folders.

## Windows build

The manual [Windows workflow](.github/workflows/windows.yml) runs the tests and
builds a PyInstaller folder plus a ZIP artifact. It is a build recipe, not
evidence that a build or Windows interaction test has passed. See
[BUILDING.md](docs/building.md) for local steps and third-party notices.

## For builders

- [Architecture and behavior boundaries](docs/architecture.md)
- [Character-pack specification](docs/pack-format.md)
- [Roadmap](docs/roadmap.md) · [Test strategy](docs/test-strategy.md)
- [Windows spike and results](docs/windows-spike.md)

Run `python -m unittest discover -s tests -v` after installation. Qt tests run
with the offscreen platform and are not proof of native Windows behavior.

The engine is MIT licensed; the example art has its own CC0 dedication. Every
future artwork and content pack needs an explicit license and attribution.

Presence > performance. Good maps. Open doors. Maximum whimsy. Minimum
mandatory infrastructure. 🏮🌼🎀🐸📚🖤🌀
