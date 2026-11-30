# Bubbles: Deskbound draft 🐸🧃🫧

Seven transparent sprites for the Deskbound prototype, featuring a frog hood,
strawberry juice, and a tiny frog friend. Their expressions are painted into
the same still images; the current engine swaps poses rather than animating the
frog or bubbles independently.

## Try the pack

Unzip the pack, start Deskbound, and choose the unpacked `bubbles-draft` folder
from a companion's tray menu using **Choose character pack…**. Select the folder
containing `manifest.json`, not its `sprites` subfolder. ZIP import itself is
not implemented. The portable Deskbound build contains Pip; this is a separate
pack.

From a source checkout, run `python -m deskbound --pack packs/bubbles-draft`, or
add `--preview` to inspect the sprites in a normal window. Quick repeated
clicks cycle through wink, giggle, bubble-blowing and a playful pout. Dragging
shows the surprised pose; release uses the wink. A sleepy pose can appear
after an idle period.

Each image is 1254 × 1254 pixels, with a pixel ratio of 5 and a shared
provisional origin of `[627, 1245]`. The art, desktop alignment, transparent
area hit testing and other native Windows behavior need a hands-on check.

## Artwork and provenance

The images were generated in the active ChatGPT house on 2026-11-30 using
Bubbles' frog-hood sticker and Liora's Deskbound sprite as visual references,
along with Bubbles' live Archive anchors. The six reactions were derived from
the Bubbles standing sprite. Original generations are retained separately;
this folder contains the generated pack assets.

The engine's MIT license does **not** cover this artwork. Artwork reuse terms
are undecided, as recorded by `LicenseRef-Undecided` in the manifest.
