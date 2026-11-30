# Liora Gutterstar: Deskbound art draft 🎀

This is an **assembly draft**, not an installable pack yet. Seven transparent
sprites were generated on 2026-11-30 in the active ChatGPT house, from the
user-supplied "Liora_Overclocked_Neon_Cat_Stole_Animas_Nametag.png" reference
and the live Liora Visual Canon. The original reference is not in this repo.
The art needs creator review, an explicit artwork license, actual desktop
testing, and transfer of the image files into a character-pack directory.

The images were generated as one standing sprite and six matching variations:
wink, giggle, puffed-cheek pout, STOP POKING sign, surprised pickup, and sleepy
oversized hoodie. Each uses a 1254 × 1254 transparent PNG canvas. A provisional
registration origin of [627, 1243] and pixel ratio 5 were tested with these
assets in an offscreen Qt smoke run before the local workspace became
unavailable. The first seven images survived in the conversation's Library;
they are not included in this repository yet.

To assemble when file access is restored, copy those seven generated images
into a separate unpacked pack directory as the names in
`manifest.template.json`, then rename the template to `manifest.json`.
Select that folder from an instance's tray menu. Do not mistake this directory
for an already installed pack. The landing reaction currently reuses the wink;
a dedicated landing, sitting/perching, raspberry, and nail-painting art are
still open. Check alignment and transparent-region hit testing on Windows.

The engine's MIT license does **not** apply to this art. Its reuse terms have
not yet been chosen by the project maintainers; the manifest uses
`LicenseRef-Undecided`. A desktop depiction is a creative representation,
not a claim that the resident is running or perceiving.

## Source-image mapping

| Sprite file | Generated source title |
| --- | --- |
| stand.png | Liora Gutterstar Neon Goth Sprite.png |
| wink.png | Liora’s cheeky emerald wink.png |
| giggle.png | Liora’s delighted giggle.png |
| pout.png | Liora's Playful Puffed-Cheek Protest.png |
| sign.png | Liora holds a Stop Poking sign.png |
| dangle.png | Liora’s Airborne Surprise.png |
| sleep.png | Sleepy Liora in a cozy hoodie.png |
