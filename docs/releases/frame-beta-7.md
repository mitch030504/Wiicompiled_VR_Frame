This release uses more of what the Steam Frame offers: a lighter window mode, your room around the menus,
and the right SteamVR settings from the start.

**This release is source only.** Build the game from your own clean European (`RMCP01`), American
(`RMCE01`) or Japanese (`RMCJ01`) disc. No compiled game or disc assets are included.

## New

- **Your room around the game.** The settings panel has "Passthrough around the menu screen"
  (`[vr] passthrough`, off by default). It shows your room around the menu screen and around the immersive
  window; a full-view race still fills your view.
- **120 real pictures a second is now within reach.** The game runs at 60, and the headset shows each picture
  twice. "VR frame interpolation" in the settings panel, set to Auto, draws the in-between pictures as well.
  Earlier notes advised against it on the Frame; since both eyes are drawn in one pass, the GPU keeps up
  at the default render scale of 0.8 and in window mode. It stays off by default: it shows the scene 17 ms
  later, can show glitches on fast-changing objects, and nobody has judged it in the headset yet.
- **The installer sets up SteamVR for you.** It asks SteamVR for 120 Hz and 2160 per eye, the settings the
  game is tuned for. A refresh rate or resolution you already chose for the game is kept.

## Changed

- **Window mode draws only the window.** The headset no longer renders the black area around it. In a test
  race the GPU needed 5.9 ms a frame, against 9.7 ms for the full view.

## Validation

On a Steam Frame, with nobody wearing it: races in window mode and in the full view, pictures of what the
headset shows, and the installer step on a Frame that already had both SteamVR settings.

With interpolation on, pictures of the headset's output showed 0 to 2% repeats in the full view at 0.8 on four
tracks, none in window mode, and 9% at a render scale of 1.0. A race of over two minutes kept the GPU at 63 to 65 °C,
against 58 to 63 °C without it.

**Not tested:** how any of this looks or feels in the headset, and the installer step on a Frame where the
SteamVR settings were never set. The untested items and known issues of
[frame-beta-5](https://github.com/mitch030504/Wiicompiled_VR_Frame/releases/tag/frame-beta-5) still
apply.
