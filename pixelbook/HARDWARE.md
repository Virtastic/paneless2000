# Google Pixelbook (2017, "eve") on PANELESS / Xubuntu 26.04: hardware status

Target: kernel 7.0.0-30-generic, XFCE 4.20 on X11, MrChromebox UEFI full ROM.
Nothing was tested on a real Pixelbook. The status below comes from the image's own kernel
config, modules and firmware (inspected in the 26.04.1 ISO squashfs), the upstream coreboot
`google/eve` sources, alsa-ucm-conf 1.2.15 in the image, the chrultrabook device database,
and the WeirdTreeThing audio and keyboard projects. **Run `pixelbook-check` on the device to
confirm each line.**

Legend: **OOB** = works out of the box with the stock image. **Config** = works with the
config this kit applies (on EVE only). **No** = does not work. Risk: L / M / H.

## Component table

| Component | Hardware / driver | Status | What we do / why | Risk |
|---|---|---|---|---|
| CPU | i5-7Y57 / i7-7Y75, intel_pstate HWP. Firmware PL1 7 W, PL2 15 W (coreboot) | Config | TLP: EPP `balance_power` on battery, `balance_performance` on AC. **Turbo stays on** on battery: without it the chip is stuck at 1.2 GHz. | L |
| Thermals | Fanless. DPTF in firmware (INT3400; CPU passive trip 80 °C, skin sensor 55 °C) | OOB | thermald `--adaptive` needs a GDDV table, which EVE's firmware does not have, so it falls back to its default engine (the INT3400 trip points stay in use). No custom thermal-conf.xml (untested values are riskier than the firmware's). | L |
| GPU | HD 615 (KBL GT2), i915, DMC firmware in linux-firmware | OOB | No i915 options. FBC, PSR and DC6 are already the kernel defaults on gen9. If the panel flickers: `i915.enable_psr=1`, then `0` (documented, not applied). | L |
| GuC/HuC | kbl_guc_70.1.1 / kbl_huc_4.0.0 present | OOB (off) | Not enabled. `enable_guc=2` (HuC) only helps hardware *encode* bit-rate control; decode does not need it. Optional. | L |
| Video decode | iHD (intel-media-va-driver-non-free) | OOB | H.264 / HEVC (incl. 10-bit) / VP9 decode. pixelbook-check runs `vainfo --display drm`. | L |
| Panel | 12.3" 2400x1600 eDP, intel_backlight | OOB | Brightness keys (top row F5/F6 via keyd) are handled by xfce4-power-manager. 2x scaling belongs to the fonts/HiDPI workstream. | L |
| Ambient light sensor | cros-ec-light (IIO) | Config (opt-in) | pixelbook-tablet `auto_brightness = true` uses iio-sensor-proxy + logind SetBrightness (no root). Off by default. | L |
| Touchscreen | Wacom WCOM50C1 digitizer on I2C0, i2c-hid + hid-multitouch/wacom | OOB | libinput. pixelbook-tablet keeps it mapped to the panel (`xinput map-to-output`) after rotation and with external monitors. | L |
| Pixelbook Pen | Same WCOM50C1 digitizer (AES) | OOB + Config | X's wacom driver (70-wacom.conf `MatchIsTablet`) gives pressure to GTK apps. The barrel button is mapped to right click (setting). The pen is mapped to the internal panel. | L |
| Touchpad | Google ACPI0C50 18D1:5028, i2c-hid | OOB + Config | libinput already has an EVE quirk (pressure/thumb). We add tap-to-click, two-finger right click, no natural scrolling, disable-while-typing (`40-pixelbook-touchpad.conf`, matches only this pad). | L |
| Keyboard | i8042 AT keyboard, top row sends F1-F10 | Config | keyd with the PANELESS layout: top row = media/brightness keys; Search = Super (tap opens Start); Search+top row = F1-F10; Search+arrows = Home/End/PgUp/PgDn; Search+Backspace = Del; Search+-/= = F11/F12; Ctrl+Alt+Backspace = Ctrl+Alt+Del. | L |
| Keyboard backlight | cros_kbd_led_backlight (GOOG0002) | OOB | `chromeos::kbd_backlight`. Alt+F5/F6 send KbdIllumDown/Up, which xfce4-power-manager/upower handle. pixelbook-tablet turns it off after 30 s without input and while folded (`keyboard_light_timeout`, 0 = never), as ChromeOS does. | L |
| Tablet mode switch | chromeos_tbmc (GOOG0006) "Tablet Mode Switch", SW_TABLET_MODE | Config | udev uaccess rule (EVE only) lets the pixelbook-tablet daemon read it. Checked against cros-ec-lid-angle: a wrong switch never switches the touchpad off on an open laptop; without a switch the angle alone decides. `pixelbook-tablet --status` shows both. | M |
| Keyboard in tablet mode | EC stops scanning the keyboard matrix in tablet mode (standard ChromeOS EC behaviour) | OOB (expected) | We keep libinput's `ModelTabletModeNoSuspend` on keyd's virtual keyboard: the side volume buttons arrive through the same i8042 keyboard and must keep working in tablet mode. **Verify on the device**: if folded keys still type, report it. | M |
| Touchpad in tablet mode | libinput would suspend internal touchpads on SW_TABLET_MODE; `90-pixelbook-tablet-mode.quirks` stops that on eve | Config | Only pixelbook-tablet disables it, with `xinput` (setting `disable_touchpad`). | L |
| Auto-rotation | cros-ec-accel (lid + base) through cros-ec sensorhub, iio-sensor-proxy | Config | iio-sensor-proxy is **added** to the image. Rotation happens in tablet mode only; the accelerometer is claimed only then. "Screen Rotation Lock" launcher. Axis mapping is configurable if the direction is wrong. | M |
| On-screen keyboard | Onboard (standard layer) | Config | Only appears when started from the menu (user, 2026-12-23). `osk = true` in `pixelbook-tablet.conf`: shown docked in tablet mode. | L |
| Speakers | 2x max98927 smart amps, Intel AVS (`dsp_driver=4`), topology `max98927-tplg.bin` | Config | modprobe `snd-avs.conf`. Upstream Intel **Google-Eve-1.0** UCM (+12 dB amp gain, -1 dB digital, 1.70 A, lowest boost voltage). `pixelbook-amp-guard` clamps those values at every boot. WirePlumber caps software gain at 100 %. See "Audio safety". | **M** |
| Headphone jack | rt5663 | Config | UCM `JackControl "Headphone Jack"` / `"Headset Mic"`: WirePlumber switches outputs automatically. | L |
| Internal mics | rt5514 (4-channel DMIC behind the rt5514 "DSP" codec) | Config | Upstream Eve UCM: 4-channel capture, ADC 55. The always-listening hotword DSP is not used (ChromeOS-only firmware). The level may be low; raise it in the mixer. | M |
| HDMI/DP audio over USB-C | i915 + HDA codec on the AVS bus (hdaudioB0D2 UCM, 3 HDMI PCMs) | OOB | Appears as HDMI 1/2/3 outputs when a DP-alt-mode monitor is connected. | L |
| USB-C (2 ports) | EC-managed PD + DP alt-mode mux | OOB | Charging, data and DisplayPort alt mode are handled by the EC. cros-ec-typec needs host commands the 2017 EC may lack; the EC handles it anyway. | L |
| Wi-Fi | Intel 7265, iwlmvm, iwlwifi-7265D-29 | OOB | TLP turns power save on (battery) / off (AC). **Needs MrChromebox 2603.0 or newer**: with older firmware and this kernel the card can be missing after a cold start (Intel 100 series PCH erratum 47, github.com/MrChromebox/firmware issue 786, fixed in coreboot 71effade5856). Stopgap: suspend and resume once, or `pcie_aspm=off` (costs battery). | M |
| Bluetooth | Intel 7265 BT (USB), ibt-hw-37.8 firmware | OOB | btusb autosuspend (kernel default) + TLP USB autosuspend. | L |
| Webcam | USB UVC 720p | OOB | USB autosuspend lets it sleep when idle. | L |
| NVMe SSD | NVMe, APST on by default | OOB | `none` scheduler (default, enforced). No `pcie_aspm=force`: the firmware setup menu has its own ASPM/L1SS switches. | L |
| Suspend | **S3 / deep** is what Google shipped (powerd `suspend_to_idle=0`, no S0ix in the EC). MrChromebox 2509 and newer have a setup option "Modern Standby (S0ix)" that is **on by default** on EVE; Linux then picks s2idle, although S3 is still offered | Config | TLP `MEM_SLEEP_ON_AC/BAT=deep` (91-pixelbook-eve.conf). The kernel refuses it if there is no S3. Turning the firmware option off does the same. pixelbook-check shows the mode. | M |
| Wake sources | EC: lid, power button, key press, trackpad (EC device event). Touchscreen is not wake-capable in ACPI | OOB | Nothing to disable: the EC firmware switches trackpad wake off while the lid is closed or the laptop is folded. | L |
| Lid switch | EC lid via ACPI | Config | xfce4-power-manager takes the lid over from logind and only **locks the screen** by default. pixelbook-power-defaults sets it to sleep, on battery and plugged in (EVE only). The 360° fold uses the separate tablet switch, not the lid switch (expected; verify). | M |
| Hibernate | S4 of the firmware (or a plain power off), own file /hiberfil.sys as large as the memory | **Off; never tried on this laptop** | Control Panel > Power Options > Hibernate turns it on; until then nothing changes. It asks for the password each time; the lid goes to standby. The picture is refused (normal start) after any other start, a changed memory map or another kernel. What may go wrong: see "Hibernation, before the first try". | L |
| Battery info | ACPI battery through the EC (BAT0) | OOB | Capacity, health (charge_full vs charge_full_design) and cycle count in pixelbook-check. | L |
| Charge limit | cros_charge-control (kernel module present) | Probably partial | Thresholds need EC_CMD_CHARGE_CONTROL v2+; the 2017 EVE EC is expected to offer v1 only (`charge_behaviour`). The opt-in `pixelbook-charge-limit` service pauses charging at 80 % and resumes at 75 % using `inhibit-charge`. If thresholds exist, use TLP. | M |
| TPM | Cr50 (GOOG0005, tpm_tis_i2c_cr50), TPM 2.0 | OOB | Usable (e.g. systemd-cryptenroll). Cr50 firmware cannot be updated from Linux (ChromeOS-only). | L |
| Firmware updates | MrChromebox UEFI | No (via fwupd) | Updates come from MrChromebox's firmware-util.sh, not LVFS. fwupd-refresh.timer is disabled on EVE; fwupd stays for USB peripherals. | L |
| Memory | 8/16 GB LPDDR3 | Config | zram `min(ram, 8 GiB)` zstd, swappiness 100, page-cluster 0, MGLRU `min_ttl_ms=1000` (ChromeOS anti-thrashing), lower watermark boost. No systemd-oomd: XFCE does not put apps in separate cgroups, so oomd would kill the whole session. | L |
| Services | ModemManager, gpu-manager, fwupd-refresh.timer, snapd (only if no snaps) | Config | Disabled on EVE only (no modem, single GPU, no LVFS firmware). snapd.socket stays enabled, so `snap install` still works. | L |

## Audio safety (max98927)

* ChromeOS protects the speakers with Maxim **DSM** running in the DSP, with per-unit
  calibration in `dsmparam.bin`. Mainline Linux on AVS has no DSM. Protection therefore
  depends entirely on fixed, conservative amplifier settings.
* chrultrabook's KBL note flags **max98357a** (no limiter) as the dangerous amp, and
  WeirdTreeThing's script disables speakers only on max98357a. EVE uses **max98927**
  (current limit, boost-voltage control, VI sense), which those projects consider safe with
  the right UCM. Our `avs-max98357a.conf` rule therefore correctly does not trigger on EVE.
* **Finding:** the image's alsa-ucm-conf 1.2.15 already contains Intel's EVE profiles
  `conf.d/avs_max98927/Google-Eve-1.0.conf` (+ rt5514, rt5663). alsa-lib looks for
  `conf.d/<driver>/<card long name>.conf` **before** `<driver>.conf`, so on EVE (long name
  `Google-Eve-1.0`) Intel's profile wins over the cros overlay that pixelbook-setup copies.
  Comparison:

  | Control | Intel Google-Eve-1.0 (used) | cros overlay avs_max98927.conf (fallback) |
  |---|---|---|
  | Speaker Volume | 3 (+12 dB) | 5 (+18 dB) |
  | Digital Volume | 60 (-1 dB) | 56 (-2 dB) |
  | Current Limit | index 7 = 1.70 A | 3.00 A |
  | Boost Output Voltage | 0 = 6.5 V (lowest) | not set (chip/driver default) |
  | User volume | "DSP" hardware control | software volume, DSP fixed at -6 dB |

  Patch 0001 repoints the generic fallback to Intel's EVE profile, so the hotter overlay
  can never be used on EVE (for example if SMBIOS reports a different product version).
* Gains set in a UCM **BootSequence** are only applied when there is no saved ALSA state.
  `pixelbook-amp-guard` (udev on card add + a oneshot service after alsa-restore) lowers any
  value above the Intel limits. It never raises anything.
* WirePlumber `channelmix.max-volume = 1.0` on max98927 nodes: the volume slider can no longer
  add software gain beyond 100 % (pavucontrol and the panel plugin allow 150 %).
* The Pro Audio profile stays disabled (WeirdTreeThing `51-disable-pro-audio.conf`), so
  apps cannot bypass the UCM.

## Not done / deliberately left alone

* No kernel command-line changes: `quiet splash` only. `nowatchdog` (the NMI watchdog is
  already off via sysctl) and `pcie_aspm=force` give little benefit and carry real risk.
  `mem_sleep_default=deep` is unnecessary (TLP selects deep on EVE).
* No preload (it hurts on NVMe + zram). No systemd-oomd.
* No thermald XML. No RAPL changes (the firmware DPTF tables are authoritative).
* cups-browsed and avahi stay enabled (printing). apport/whoopsie are already purged.

## Hibernation, before the first try

Tested in a virtual machine only. On the Pixelbook, save everything, close every program, and try it once with nothing open.

| What may go wrong | What you would see | What to do |
|---|---|---|
| The firmware lays out the memory differently at every start (seen with edk2 firmware) | A normal start instead of the old session, `Hibernate inconsistent memory map` in the kernel's log | Nothing is damaged, but hibernation is of no use: turn it off |
| The USB controller does not wake (a simulated controller with MSI-X hung the kernel here) | "Resuming Windows..." or a black screen that stays | Hold the power button 10 seconds, start again: a normal start |
| Speakers or headphones silent (max98927, rt5663, DSP firmware) | No sound after waking | Restart. The amplifier guard checks the safe values again after every wake |
| Touchscreen or touchpad dead (WACOM, Atmel over I2C) | No reaction to a finger | Restart |
| Wi-Fi 7265 without its firmware | No networks in the list | Turn the card off and on in Network Connections, or restart |
| EC: tablet switch, lid, keyboard light, charge limit forget their state | Wrong rotation, dark keys, charging above 80 % | Fold and unfold once; `systemctl restart pixelbook-charge-limit` |

Order: 1. `pixelbook-check`, look for "Suspend uses S3". 2. Standby and wake, twice. 3. Turn Hibernate on, hibernate with nothing open,
start again. 4. Try sound, touch, Wi-Fi, lid and tablet. 5. Again with a saved document open. 6. Only then use it for the lid, the idle time
or the critical alarm. `pixelbook-check` shows the last results.
