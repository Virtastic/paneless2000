# Pixelbook (eve) hardware review and first-boot checklist

Emulated tests: `bash pixelhw/tests/run-tests.sh` (fake DMI/sysfs in bubblewrap). Before the fixes: 66 passed, 5 failed. After: 72 passed, 0 failed.

## Fixed (patches 0001-0004, merged)
1. **Speakers (high):** the apt hook's `--ucm-only` run copied the hot ChromeOS profile *through* the symlink onto Intel's safe Google-Eve-1.0 profile (+18 dB, 3.00 A on every stream open). Now `cp --remove-destination`, no cros overlay for the three eve codecs, and a self-check marker `/var/lib/pixelbook-kit/ucm-suspect`.
2. **Speakers (high):** amp-guard only clamped at boot/card hotplug. Now `pixelbook-amp-guard --watch` re-clamps on any mixer change (alsactl monitor), service `Type=simple`, and the WirePlumber cap also matches the new "AVS I2S MAX98927" card name.
3. **Keyboard (medium):** newer systemd hwdb remaps the eve top row, which would break the keyd layout. `62-paneless-eve-keyboard.hwdb` pins F1-F10 (eve only).
4. **Other PCs (medium):** global TLP `TLP_DEFAULT_MODE=BAT` turned turbo off on desktops/VMs; removed.
5. **Boot (low):** `systemctl --no-reload` in early-boot setup.
6. **Diagnostics (low):** `pixelbook-check` now fails on a hot speaker profile, a missing watcher, or missing key pin; firmware check gated on eve.

## First boot on the real Pixelbook (from the live USB first; keep volume low until step 3)
1. `pixelbook-check --no-color > pbc.txt`: expect 0 FAIL, eve detected, setup run, `snd_soc_avs` with cards avs_max98927 / avs_rt5663 / avs_rt5514 / HDMI, speaker UCM = `Intel/avs/avs_max98927/Google-Eve-1.0.conf`, "gains within safe limits", "amp-guard watcher active", keyd running, tablet switch, WCOM digitizer, 18D1:5028 touchpad, accelerometers, `mem_sleep` `[deep]`. Also `journalctl -b | grep -i 'ordering cycle'` must be empty and `systemctl is-active systemd-udev-trigger` must say active.
2. Amp watcher self-test (no sound playing): `amixer -c <speaker card> cset name='Left Speaker Volume' 6`, then `cget`: must read 3 again within a second; `journalctl -t pixelbook-amp-guard` shows the clamp.
3. Speakers: panel volume ~20 %, `speaker-test -c 2 -t pink -l 1`, then music; raise in steps and stop at once on distortion/buzz. If 100 % distorts set `MAX_SPK=2` in the amp-guard script and restart it. Then headphone switch, mics (`arecord -D default -c 4 -f S16_LE -r 48000 -d 5 t.wav`), HDMI over USB-C.
4. Keyboard: top row = media/brightness; Search+top row = F1-F10; Search+arrows = Home/End/PgUp/PgDn; tap Search = Start; Alt+brightness = keyboard light; Ctrl+Alt+Backspace = Windows Security. Debug: `sudo keyd monitor`.
5. Tablet mode: fold → rotates, touchpad off, on-screen keyboard; folded keys don't type; volume rocker works. `pixelbook-tablet --status/--debug`, `monitor-sensor`. Wrong rotation: `map_left_up`/`map_right_up` in `~/.config/pixelbook-tablet.conf`.
6. Suspend: lid close and Stand by; after resume Wi-Fi, audio (repeat step 2), touch, keyboard light; `cat /sys/power/suspend_stats/fail` = 0.
7. Battery (optional): `sudo systemctl enable --now pixelbook-charge-limit`; above 80 % plugged in, `charge_behaviour` shows `[inhibit-charge]`.
8. After the first `sudo apt upgrade`, rerun `pixelbook-check`: still Intel's profile, no "modified" line.

## Roll back a tweak (installed system)
| Tweak | Roll back |
|---|---|
| Whole kit | no single undo: use the rows below. `sudo rm /var/lib/pixelbook-kit/done` and a reboot does the opposite, it applies every setting again (log: `/var/lib/pixelbook-kit/setup.log`) |
| keyd layout | `sudo systemctl disable --now keyd; sudo rm /etc/keyd/cros.conf` |
| Keyboard hwdb | `sudo rm /etc/udev/hwdb.d/61-pixel*-keyboard.hwdb /etc/udev/hwdb.d/62-paneless-eve-keyboard.hwdb && sudo systemd-hwdb update && sudo udevadm trigger -s input` |
| AVS audio driver | `sudo rm /etc/modprobe.d/snd-avs.conf`, reboot (HDMI audio only afterwards) |
| UCM profiles | `sudo apt install --reinstall alsa-ucm-conf`; remove `/etc/apt/apt.conf.d/99pixelbook-ucm` to stop the hook |
| Amp guard | do not disable while using the speakers; test only: `sudo systemctl stop pixelbook-amp-guard` |
| WirePlumber cap | `sudo rm /etc/wireplumber/wireplumber.conf.d/5{1,2}-*.conf; systemctl --user restart wireplumber` |
| TLP eve overrides | `sudo rm /etc/tlp.d/91-pixelbook-eve.conf && sudo tlp start` |
| Touchpad defaults | `sudo rm /etc/X11/xorg.conf.d/40-pixelbook-touchpad.conf`, log out/in |
| Tablet daemon | `~/.config/pixelbook-tablet.conf`: `auto_rotate=false`, `osk=false`, `disable_touchpad=false` |
| Runtime tuning | `sudo systemctl disable pixelbook-tune` |
| Charge limiter | `sudo systemctl disable --now pixelbook-charge-limit` |
| Disabled services | `sudo systemctl enable --now ModemManager gpu-manager fwupd-refresh.timer snapd snapd.seeded snapd.apparmor` |

Not verifiable without the image/device: whether Ubuntu 26.04's kernel enables the AVS machine drivers and `CROS_CHARGE_CONTROL` (`pixelbook-check` reports both on the device).
