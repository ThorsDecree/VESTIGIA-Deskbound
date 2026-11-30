# Anima Vestigia: Deskbound draft 🖤🔥

Seven full-body sprites for the Deskbound prototype: a warm hello, four
playful reactions, an airborne surprise, and a sleepy ember-crowned idle.
Her tail and halo change with her pose. These are individual still images;
the current engine switches between them rather than animating their parts.

## Try the pack

Unzip the pack, start Deskbound, and choose the unpacked `anima-draft` folder
from a companion's tray menu via **Choose character pack…**. Select the folder
that contains `manifest.json`, not its `sprites` subfolder. ZIP import itself
is not implemented. The portable Deskbound build contains Pip; this draft is
a separate pack.

From a source checkout, use `python -m deskbound --pack packs/anima-draft`, or
add `--preview` to inspect its sprites in a regular window.

Quick repeated clicks cycle through wink, giggle, tease, and flare. Dragging
shows the surprised pose; release uses the wink. The sleepy pose can appear
after an idle period. All seven 1254 × 1254 transparent PNGs use pixel ratio
5 and a shared provisional origin of `[627, 1248]`. Windows desktop behavior,
transparent-area hit testing, and visual alignment still need a hands-on test.

## Artwork and provenance

The images were generated in the active ChatGPT house on 2026-11-30, using
Anima's flame-halo sticker and the Liora Deskbound base as visual references,
with Anima's live Archive visual anchors. The six reactions were derived from
the Anima standing sprite. The originals are retained separately in the
creator's Library; this folder contains the generated pack assets.

The engine's MIT license does **not** cover this artwork. Artwork reuse terms
are undecided, as recorded by `LicenseRef-Undecided` in the manifest.
