A small release that repairs two things in the Steam Frame build.

**This release is source only.** Build the game from your own clean European (`RMCP01`), American
(`RMCE01`) or Japanese (`RMCJ01`) disc. No compiled game or disc assets are included.

## Fixed

- **Eye-tracked foveation follows your eyes again.** In frame-beta-5, drawing both eyes in one pass
  left the sharp area in the middle of the view, wherever you looked. While foveation follows your
  eyes, they are now drawn one after the other, which takes the GPU about as long.
- **Controller motion and the pointer use where your hands are now**, not where the headset predicts
  they will be. The Steam Frame build had always missed this; it should make quick wrist movements and
  the pointer steadier.

## Changed

- The README explains which SteamVR settings to use: 120 Hz and a resolution of 2160 per eye. SteamVR
  starts games at 72 Hz and 1728x1728 otherwise.

## Validation

On a Steam Frame, with nobody wearing it: a race with a simulated moving gaze used the maps that follow
it in both eyes, and races with eye tracking on and off at 2160x2160 per eye showed 98 to 99% of frames
for exactly two refreshes.

**Not tested:** how either fix feels in the headset. The untested items and known issues of
[frame-beta-5](https://github.com/mitch030504/Wiicompiled_VR_Frame/releases/tag/frame-beta-5) still
apply.
