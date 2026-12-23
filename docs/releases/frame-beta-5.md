The fifth beta of WiiCompiled VR for the Steam Frame is about steadier frames. It also brings in
everything new from WiiCompiled OpenXR VR since October, room voice chat included, and fixes the
crash when the headset settings panel opens.

**This release is source only.** Build the game from your own clean European (`RMCP01`), American
(`RMCE01`) or Japanese (`RMCJ01`) disc. No compiled game or disc assets are included.

## Smoother on the Frame

- An eye image goes to SteamVR only once the GPU has finished drawing it. Before, it was handed over
  about 7 ms too early, which is a likely cause of the doubled images.
- The game runs on the Frame's three fast cores instead of the five it shares with head tracking,
  and keeps its clock in step with the display. In test races about 99% of frames were shown for
  exactly two refreshes, where October's runs had 80 to 89%.
- Both eyes are drawn in one pass, and the next frame starts while the GPU finishes the last one.
- Foveation stays where you looked during a blink instead of jumping to the middle and back.

## New

- Voice chat in Retro Rewind's online rooms, compatible with MKW-VoiceChat. It is off until you turn
  it on in the settings panel's Voice tab.
- American and Japanese discs, with races in immersive 3D.
- The right controller's X, Y and Menu buttons work.
- Everything in upstream up to 2026-12-23: the driver's own body in the cockpit, more camera
  settings, the race intro on the flat screen, shake to trick, Wii Remote rumble and more.

## Fixed

- Opening the headset settings panel could crash the game.
- The Quit and Update questions open in the headset panel, where they can be answered.
- Closing the game from SteamVR quits it properly.
- The installer checks the disc before the long build, no longer reports a failed update as
  installed, and waits for Retro Rewind to be closed before replacing its files.
- Uninstalling the Linux version removes only the files it installed.

## Updating from frame-beta-4

```bash
curl -fsSL https://raw.githubusercontent.com/mitch030504/Wiicompiled_VR_Frame/openxr-work/Launcher/steam-frame-install.sh \
    | bash -s -- --update
```

Add `--work-dir DIR` if the original install used a different work directory. This update rebuilds
nearly everything, Dawn included, so it takes about as long as a first install.

If you switch foveation off, restart the game: it then draws straight to memory, which held every
frame for exactly two refreshes at the panels' full 2160x2160 in our test races.

## Validation

On a Steam Frame, with nobody wearing it: a 30-minute race without a crash, twenty tracks loaded one
after another, the headset panel opened and closed for 100 seconds, and voice chat between two
copies on the same headset. The automated tests passed: 806 for the translator and installers on
.NET, 40 for the ARM64 runtime, 278 for the Android launcher and 14 for the Frame installer.

**Not tested:**

- How it looks in the headset. The measured causes of the doubled images are fixed, but nobody has
  confirmed by eye that they are gone.
- American and Japanese discs: the installer and tests handle them, no real disc was played.
- Voice chat with other players, and whether the Frame's microphone picks you up.
- Pressing the right X, Y and Menu buttons, and restarting a race from the pause menu.

## Known issues

- The first visit to a track can stand still for a few seconds while its shaders compile.
- VR frame interpolation is still not recommended on the Frame, and the Android Steam Frame flavour
  still shows no picture in Lepton. Use the native build.
