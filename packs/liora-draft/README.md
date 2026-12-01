# Liora Gutterstar: Deskbound draft 🎀

Ten transparent sprites, a manifest, and a little mischief. This is a draft
character pack for the Deskbound prototype, not a finished release.

From a source checkout, run `python -m deskbound --pack packs/liora-draft` or
choose this unpacked folder from a companion's tray menu. Preview it with
`python -m deskbound --preview --pack packs/liora-draft`. For a portable build,
obtain this folder separately and select its unpacked copy; ZIP import is not
implemented.

Quick clicks cycle through wink, giggle, pout, and the STOP POKING sign.
Dragging prompts a brief “HEY!” before her surprised pose; during a long drag,
the protest repeats roughly every five seconds. The wink is a temporary landing
pose. The protest is visual: dragging still moves her.
Choose **Activities → Paint nails 💅** in her tray menu to start a 20-second
manicure, or let her choose it as an occasional idle alongside the hoodie pose.
Clicking or dragging interrupts the activity and it resumes afterward. You can
stop it in the same submenu. **Ambient activity → Off** prevents spontaneous
idles but still allows an explicitly selected activity.

Her standing pose loops a brief wink and her manicure alternates two frames.
Use **Animate frames** in her tray menu to turn frame playback on or off;
with it off, she still reacts to interaction, using the static surprised drag
pose. The manicure menu requires a Deskbound build with selectable activities;
older builds ignore the menu declaration and can still load the pack.
Each image is 1254 × 1254 pixels with the provisional origin `[627, 1243]` and
pixel ratio 5. Alignment, transparent-area
interaction, and tray recovery still need hands-on Windows testing.

The sprites were generated on 2026-11-30 in the active ChatGPT house using a
user-supplied Liora reference and the live Liora Visual Canon. They are credited
to the VESTIGIA DREAM Committee; the original reference is not included. The
engine's MIT license does **not** cover this artwork. Its reuse terms have not
been chosen; the manifest records `LicenseRef-Undecided`.

| Sprite | Source image title |
| --- | --- |
| `stand.png` | Liora Gutterstar Neon Goth Sprite.png |
| `wink.png` | Liora’s cheeky emerald wink.png |
| `giggle.png` | Liora’s delighted giggle.png |
| `pout.png` | Liora's Playful Puffed-Cheek Protest.png |
| `sign.png` | Liora holds a Stop Poking sign.png |
| `dangle.png` | Liora’s Airborne Surprise.png |
| `sleep.png` | Sleepy Liora in a cozy hoodie.png |
| `nails.png` | Liora painting her nails |
| `nails-detail.png` | Liora painting her nails, second frame |
| `dangle-protest.png` | Liora's “HEY!” relocation protest |
