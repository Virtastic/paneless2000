# cpl2: remaining Control Panel applets – integration

## What it ships
- `rootfs/usr/local/bin/paneless-cpl2 <applet> [tab]`: one launcher.
  Applets: `display`, `power`, `access`, `timedate`, `intl`, `users`, `appwiz`, `fonts`,
  `fontview FILE`, `printers`, `scanners`, `mouse`.
- `rootfs/usr/lib/paneless/cpl2/*.py`: applet modules. They reuse apps/'s `/usr/local/bin/paneless-cpl`
  (imported as module `cpl`), so apps/ must be installed first.
- `rootfs/usr/share/paneless/cpl2/`: original Win2K dialog templates (`dlg/`), strings, icons (`ico/`),
  bitmaps (`img/`, 1x and @2), time-zone map data, Appearance schemes, `components.json`. Pre-built,
  already in rootfs; rebuild only if you change tools/:
  `python3 -I tools/build_assets.py <resource-dump> rootfs && rm -f rootfs/usr/share/paneless/cpl2/dlg/desk/DIALOG_15{1,6}.txt`
  (plus `tools/build_timezones.py`, `tools/build_schemes.py`).
- `rootfs/usr/share/paneless/Control Panel/*.desktop` + `.paneless-folder.json`: REPLACE apps/'s files
  of the same name (access, appwiz, desk, fonts, intl, mouse, powercfg, printers, sticpl, timedate,
  users now run `paneless-cpl2 ...`). Copy cpl2 after apps.

## chroot-setup.sh
```sh
cp -a "$S/cpl2/rootfs/." /                       # after apps/ and screensavers/
chmod 755 /usr/local/bin/paneless-cpl2
python3 -m compileall -q /usr/lib/paneless/cpl2
```
Packages (apt): `python3-gi-cairo gir1.2-gtk-3.0 packagekit packagekit-tools accountsservice
cups-client system-config-printer simple-scan sane-utils seahorse xfce4-screensaver
xfce4-power-manager fontconfig policykit-1` (most are already in Xubuntu).

## Patch to apps/ (optional but recommended)
`patches/apps-paneless-cpl-forward.patch`: `paneless-cpl display` / `paneless-cpl mouse` exec
`paneless-cpl2` when it exists (desktop right-click > Properties etc. then reach the new sheets).
Apply with `patch -p1 < cpl2/patches/apps-paneless-cpl-forward.patch` from the project root.

## Backends
- Display > Screen Saver: list from `/usr/share/paneless/screensavers/*.desktop`
  (Name, X-Paneless-Id, X-Paneless-Preview `%w`, X-Paneless-Configure, X-Paneless-Fullscreen, X-Paneless-HasSettings);
  state via `paneless-screensaver-apply --query`; Apply runs
  `paneless-screensaver-apply --saver <id|none> --wait <min> --password on|off`. cpl2 never writes
  xfce4-screensaver `/lock/enabled`. Power... opens `paneless-cpl2 power`.
- Display other tabs: xfconf (xfce4-desktop, xsettings, xfwm/marco gsettings), xrandr; scheme name in
  `~/.config/paneless/appearance-scheme`.
- Power Options: xfce4-power-manager xfconf keys; schemes in `~/.config/paneless/power-schemes.json`;
  laptop/desktop layout from /sys/class/power_supply.
- Date/Time: `timedatectl` (polkit prompts; no passwords stored).
- Regional: `busctl ... SetFormatsLocale` + `~/.config/environment.d/90-paneless-formats.conf`;
  input locales in xfconf `keyboard-layout`.
- Users and Passwords: `pkexec` useradd/usermod/userdel/chpasswd (password piped on stdin, never stored);
  auto-logon writes `/etc/lightdm/lightdm.conf.d/60-paneless-autologin.conf` via pkexec.
- Add/Remove Programs: desktop entries -> dpkg owner; remove/install via `pkcon -y`; CD or Floppy
  -> .deb chooser -> `pkcon install-local`; Windows Update -> `paneless-windowsupdate`;
  Windows Components from `components.json`.
- Fonts: fc-list; Install New Font copies to `~/.local/share/fonts` + `fc-cache`.
- Printers: `lpstat`; Add Printer / Open / Properties -> system-config-printer; Set as Default -> `lpoptions -d`.
- Scanners and Cameras: `scanimage -L`; Add... -> Win2K installation wizard frame -> simple-scan.
- Mouse: apps/ MouseProperties with main.cpl's mouse picture (L/R variants) and the jack-in-the-box
  double-click test (AVI frames, 15 fps).

## Testing / dry-run switches
`PANELESS_CPL_DRYRUN=1` (log instead of act), `PANELESS_CPL_NOSPAWN=1`, mocks:
`PANELESS_POWER_LAPTOP`, `PANELESS_APPWIZ_MOCK`, `PANELESS_USERS_MOCK`, `PANELESS_PRINTERS_MOCK`,
`PANELESS_SCANNERS_MOCK`, `PANELESS_SAVER_QUERY_MOCK`, `PANELESS_SAVER_DIRS`, `PANELESS_WALLPAPER_DIRS`.
`tools/qa_cmp.sh` builds ours|real compares under Xvfb + marco + PANELESS theme.
