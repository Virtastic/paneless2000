# Round 8, laptop: how to merge

Nothing outside `qa/round8/laptop/` was changed. `rootfs/` holds whole files, made from the project's versions of 2026-12-23 19:55; `patches/`
holds the same as patches from the project root (`patch -p1`), checked to give exactly these files. If a source has changed since, use the patch.

1. From the project root: `for p in qa/round8/laptop/patches/0*.patch; do patch -p1 < "$p"; done`. 01 to 07 can also be taken one by one,
   except that `ment2k-tray` (01) loads the modules of 04, 05 and 06, and 04 to 06 need it. A missing module only gives a line in the log.
2. Pictures are not in the patches: `mkdir -p tray/rootfs/usr/share/ment2k/tray && cp qa/round8/laptop/rootfs/usr/share/ment2k/tray/*.png tray/rootfs/usr/share/ment2k/tray/`
3. marco: 08 changes `animations/marco/build-marco.sh` to `+ment2k9` with `marco/1010_ment2k-keyboard-size-step.patch` (read from
   `qa/round8/laptop/marco/`; move it if you like and change `LT=`). Finished packages with checksums: `marco/debs/`. Replace those in
   `animations/marco/debs/`. The `+ment2k8` comments in `build.sh` and `chroot-setup.sh` are then out of date.
4. File modes: `ment2k-tray`, `ment2k-cpl`, `pixelbook-tablet` 755, everything else 644.

| Patch | Goes to |
|---|---|
| 01 battery, tray, alarms | everyday, tray, popups, cpl2 |
| 02 tablet, touchpad | pixelbook |
| 03 Mouse Properties | cpl2, apps |
| 04 language indicator | cpl2, tray |
| 05 StickyKeys, FilterKeys | cpl2, tray |
| 06 clock and time zone | tray |
| 07 system sounds | sounds (`/etc/alsa/conf.d/99-ment2k-sound-server.conf`) |

## Texts that are then wrong (not changed by me)

- `pixelbook/rootfs/usr/share/pixelbook-kit/ment2k/pixelbook-tablet.conf.example`: "libinput normally does this already" (no longer) and
  "Lid-angle fallback (only used if no tablet-mode switch is readable)": the angle now also overrules a wrong switch.
- `pixelbook/HARDWARE.md`, "Tablet mode switch" and "Touchpad in tablet mode": the same two points.

## Good to know

- `71-pixelbook-tablet-switch.rules` opens only "Tablet Mode Switch" to the user. If the Pixelbook reports the hinge through a `cros_ec`
  device, `pixelbook-tablet` cannot read it and goes by the angle alone. That works, so I did not widen the rule.
- The quirk file and `pixelbook-tablet` act only on the Pixelbook. The ALSA file is for every machine: only the default output for playing and
  recording changes, not the mixer; without a sound server the card is opened as before.
- New lines in `~/.config/ment2k/tray.conf`: `language`, `hotkey.sticky`, `hotkey.filter`, `status.sticky`, `status.filter`, `status.mouse`.

## To check on the Pixelbook

1. `ment2k-tray --power-report` (also if the icon is there).
2. `pixelbook-tablet --status`: open, folded, and as a tent. It says so when the switch is wrong.
3. A system sound while music plays, at low volume first.
