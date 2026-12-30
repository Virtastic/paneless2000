# pixelbook/: integration notes

Everything here is gated on DMI `product_name` = EVE (case-insensitive). On a VM or any
other PC, all of it is inert. See HARDWARE.md for the component table and the reasons.

## 1. Apply the patches (from the project root)

```
for p in pixelbook/patches/*.patch; do patch -p1 < "$p"; done
```

All five dry-run cleanly against the current tree (2026-12-22).

| Patch | File | Change |
|---|---|---|
| 0001 | rootfs/usr/local/sbin/pixelbook-setup | Installs the PANELESS keyd layout, the WirePlumber speaker cap, TLP EVE overrides and the rotation-lock launcher. **Speaker safety:** points the generic UCM fallback for avs_max98927/rt5514/rt5663 at Intel's Google-Eve-1.0 profiles, because the cros overlay is +6 dB hotter with a 3 A current limit. Also re-applied by `--ucm-only` after alsa-ucm-conf upgrades. Disables ModemManager, gpu-manager and fwupd-refresh.timer, and snapd units if no snaps are present (socket kept). |
| 0002 | chroot-setup.sh | Adds packages `iio-sensor-proxy onboard`. Copies `$S/pixelbook-rootfs`, chmods the scripts, enables `pixelbook-amp-guard.service` and `pixelbook-tune.service` (both `ConditionFirmware=` EVE). |
| 0003 | build.sh | Stages `pixelbook/rootfs` as `$STAGE/pixelbook-rootfs`. |
| 0004 | rootfs/etc/systemd/zram-generator.conf | zram size `min(ram/2, 8192)` -> `min(ram, 8192)` (Fedora default), still zstd. Global, safe on any PC. |
| 0005 | rootfs/etc/sysctl.d/90-paneless.conf | `vm.watermark_boost_factor=0`, `vm.watermark_scale_factor=125`. Global, zram-friendly. Drop it if you want zero global changes. |

The existing generic `rootfs/etc/tlp.d/90-paneless-pixelbook.conf` is left untouched. EVE
gets `/etc/tlp.d/91-pixelbook-eve.conf`, which overrides it (turbo kept on battery with
`balance_power`, USB autosuspend on).

## 2. New files (pixelbook/rootfs, copied over / by patch 0002)

| Path | Gate | Purpose |
|---|---|---|
| /usr/local/bin/pixelbook-check | prints a warning off EVE | Read-only hardware report (audio card + UCM file in use + live amp gains, keyd, tablet switch, sensors, pen/touch, charge control, suspend mode, VA-API, TLP/thermald, zram, services). `sudo` adds PSR/FBC status. |
| /usr/local/bin/pixelbook-tablet | exits unless EVE | Per-user daemon (Python 3 + GObject, already in the image): tablet switch (evdev, no python3-evdev needed) with lid-angle fallback, auto-rotate via iio-sensor-proxy + xrandr (tablet mode only), touch/pen `map-to-output`, pen barrel = right click, Onboard show/hide, touchpad off in tablet mode, optional ALS auto-brightness. `--status`, `--toggle-lock`, `--debug`. |
| /etc/xdg/autostart/pixelbook-tablet.desktop | `sh -c 'grep -qix eve ... && exec'` | Starts the daemon in XFCE sessions. |
| /usr/local/sbin/pixelbook-amp-guard | DMI check inside | Lowers max98927 gains to Intel's EVE limits (Speaker Vol <= 3, Digital <= 60, Boost = 6.5 V, Current <= 1.70 A). Never raises anything. |
| /etc/udev/rules.d/92-pixelbook-amp-guard.rules | `ATTR{[dmi/id]product_name}` | Runs the guard when a sound card appears (after 90-alsa-restore). |
| /etc/systemd/system/pixelbook-amp-guard.service | `ConditionFirmware=smbios-field(product_name $= [Ee][Vv][Ee])` | Runs the guard again after alsa-restore/alsa-state. |
| /etc/udev/rules.d/71-pixelbook-tablet-switch.rules | DMI in rule | `uaccess` on the "Tablet Mode Switch" event node only. |
| /usr/local/sbin/pixelbook-tune + pixelbook-tune.service | ConditionFirmware | MGLRU `min_ttl_ms=1000`, NVMe scheduler `none`. |
| /usr/local/sbin/pixelbook-charge-limit + pixelbook-charge-limit.service | ConditionFirmware; **not enabled** (opt-in) | 80/75 % limiter through EC `charge_behaviour` (inhibit-charge/auto). Uses native thresholds if the EC has them. |
| /etc/X11/xorg.conf.d/40-pixelbook-touchpad.conf | `MatchProduct "18D1:5028"` (EVE pad only) | Tap-to-click, two-finger right click, natural scrolling off, disable-while-typing. |
| /usr/share/pixelbook-kit/paneless/* | installed by pixelbook-setup on EVE | `keyd-eve.conf`, `tlp-91-pixelbook-eve.conf`, `52-pixelbook-speaker-cap.conf`, `pixelbook-rotation-lock.desktop`, `pixelbook-tablet.conf.example`, `README-charge-limit`. |

`systemd-analyze condition` confirmed the `ConditionFirmware` expression: it fails on a
non-EVE machine and works with a matching pattern.

## 3. Coordination with other workstreams

* **everyday/** (Search key as Win key): keyd passes Search through as `leftmeta`. A tap
  emits a bare Super press/release, so a `Super_L` binding for the Start menu works. However,
  Search+Left/Right/Up/Down, Search+Backspace, Search+`-`/`=`/`.` and Search+F1..F10 are
  consumed by keyd (Home/End/PgUp/PgDn/Del/F11/F12/Insert/F-keys). Do not bind
  `Super+<arrow>` shortcuts; they cannot fire on the Pixelbook keyboard.
* **security/** (Ctrl+Alt+Del): on the Pixelbook, keyd turns Ctrl+Alt+Backspace into
  Ctrl+Alt+Delete. Make sure the Windows Security binding is on Ctrl+Alt+Delete.
* **fonts/** (2x HiDPI): pixelbook-tablet does not touch DPI or scaling. xrandr rotation
  keeps whatever scaling the session set.
* **everyday/** volume popup: the speaker sink tops out at 100 % on EVE (WirePlumber cap).
  The xfce4-pulseaudio-plugin "maximum volume" (default 150 %) should be set to 100 for
  Win2K fidelity anyway.
* **startmenu/**: the "Screen Rotation Lock" launcher goes to
  `/usr/local/share/applications/` (Categories `Settings;HardwareSettings;`) on EVE only.

## 4. What to check on the real Pixelbook (in order)

1. `pixelbook-check`: the audio section must show the UCM file
   `.../Intel/avs/avs_max98927/Google-Eve-1.0.conf` and "gains within safe limits". If the
   card long name is not `Google-Eve-1.0`, patch 0001's fallback symlink still selects the
   Intel profile.
2. Start speaker playback at **low volume first**. Check the headphone auto-switch, the
   internal mic (4-channel) and HDMI over USB-C.
3. Fold to tablet: the screen rotates, the touchpad turns off and Onboard appears. If the
   rotation goes the wrong way, set `map_left_up`/`map_right_up` in
   `~/.config/pixelbook-tablet.conf`. Check that the folded keyboard does not type (EC) and
   that the volume buttons still work.
4. With an external monitor, touch and pen must stay on the internal screen.
5. Suspend (lid and menu): `mem_sleep` should show `[deep]`. Check resume of Wi-Fi, audio and
   touch.
6. Charge control line: only `charge_behaviour` -> optionally
   `sudo systemctl enable --now pixelbook-charge-limit`.

## 5. Known risks / open items

* **Speakers (M):** without DSM, protection relies on Intel's fixed UCM gains plus the guard
  and the cap. These are the most conservative settings available upstream, but the speakers
  have not been listened to on hardware. If they distort at full volume, lower the limits in
  pixelbook-amp-guard (MAX_SPK=2).
* The accelerometer axis convention and the iio-sensor-proxy handling of cros-ec
  lid/base `location` are not verified on EVE. The mapping is configurable, and the daemon
  only claims the sensor in tablet mode.
* Tablet mode keyboard: we rely on the EC to stop keyboard scanning when folded. We keep
  libinput from suspending keyd's virtual keyboard so the volume rocker keeps working.
* Waking from tablet-mode suspend via the folded trackpad (EC device event) cannot be masked
  from Linux without ectool.
* Charge thresholds are probably not available (EC v1). The software limiter only works
  while Linux runs.
