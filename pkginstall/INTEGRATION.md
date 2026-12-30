# pkginstall/ - installing and removing Linux software the Windows 2000 way

Status: written and tested by hand in the current ISO (live session on VNC :24); see "Test evidence".
Nothing in other workstreams' folders was changed: two patches in `patches/` (dry-run clean against
the tree as of 2026-12-22 09:20, after the deskmenu/ and hidpi2/ merges), not applied.

## What it does

| Piece | File(s) | Behaviour |
|---|---|---|
| Setup Wizard | `/usr/local/bin/paneless-pkgsetup`, `/usr/lib/paneless/pkginstall/pkginfo.py`, art in `/usr/share/paneless/pkginstall/` | Double-clicking a `.deb`, `.AppImage`, `.flatpakref`, `.flatpak`, `.snap` or `.run` file (Explorer, desktop, IE downloads, Add/Remove's CD or Floppy) opens "<Name> Setup": Welcome, License Agreement (only if the package ships one; Debian DEP-5 copyright files are shown as plain licence text), Ready to Install the Program, Installing <Name> (progress bar + MSI status texts), Completing the <Name> Setup Wizard. Errors give "Setup Wizard ended prematurely" / MSI error 1925 texts; Cancel asks "Are you sure you want to cancel <Name> installation?". InstallShield 6 geometry (504x379 window, 164 px watermark, 57 px header band), crisp @2 art. Named `paneless-pkgsetup` because installer/ owns `paneless-setup`. |
| Back ends | `/usr/lib/paneless/pkginstall/helper` (root, run with pkexec) + polkit action `org.paneless.pkginstall.run` (auth_admin) | `.deb`: `apt-get install ./file.deb` (resolves dependencies; runs `apt-get update` and retries once on failure). `.AppImage`: copied to `/opt/<Name>/` (= `C:\Program Files\<Name>\`, winpaths/) + `/usr/local/share/applications/appimage-<id>.desktop` + record in `/var/lib/paneless/appimages/<id>.json`. `.snap`: `snap install --dangerous [--classic]`. Flatpak: per-user `flatpak install --user` (no password; installs the `flatpak` package + Flathub remote through the helper first if missing), exported launcher linked into `~/.local/share/applications`. `.run`/makeself: runs in a terminal window, optionally through pkexec ("Run the installation program as Administrator" box on the Ready page). |
| Uninstall window | `paneless-pkgsetup --uninstall KIND:ID [--product NAME]` | msiexec-style "Please wait while Windows configures <Name>" box with progress bar (deb/snap/appimage through the helper, flatpak per-user). Note: `--name` cannot be used, GTK eats it. |
| Start menu | (startmenu/'s `rebuild` action) | After an install or removal the wizard touches `~/.local/share/applications` and calls `gapplication action org.paneless.StartMenu rebuild` (now and after 1.5 s), so the new program is in Start > Programs (third-party apps go to the Programs root) the first time the menu opens. No re-login. |
| Administrator prompt | `/usr/local/bin/paneless-polkit-agent`, `/etc/xdg/autostart/paneless-polkit-agent.desktop`, `/usr/share/paneless/cpl2/dlg/shell32/DIALOG_1007.txt`, `/usr/share/paneless/cpl2/ico/shell32-194-32(@2).png` | Polkit authentication agent laid out from the original shell32 DIALOG 1007 "Run As Other User" (key icon 194, MACHINE\user, User name / Password / Domain, OK/Cancel, close-only caption). Wrong password: "Unable to log on because of the following reason: Logon failure: unknown user name or bad password." and the box again (3 tries). It serves the `org.freedesktop.PolicyKit1.AuthenticationAgent` D-Bus interface itself and uses `PolkitAgent.Session` for PAM (PolkitAgent.Listener subclassing crashes libpolkit-agent under PyGObject: the async callback loses its user_data). The box only opens when PAM asks for a password. If registration fails it execs mate-polkit (then gnome/xfce agents) so authentication never breaks. `--askpass` mode prints the password (sudo `SUDO_ASKPASS`, via `/usr/local/bin/paneless-askpass`); `--demo` shows the box. |
| Add/Remove Programs providers | `/usr/lib/paneless/arp.d/{deb,appimage,flatpak,snap}` | One JSON object per line (spec below). `deb`: packages that own a visible `.desktop` launcher and are not in the base image (`/usr/share/paneless/pkginstall/base-packages.txt`, written at build time) nor required/important/Essential/paneless*. `snap`: non-seeded snaps with a desktop file. `flatpak`: `flatpak list --app` (user + system). `appimage`: the helper's records. |
| Add/Remove Programs reader | `patches/cpl2-appwiz-arp-providers.patch` (cpl2/appwiz.py) | Runs every file in `arp.d` in parallel (30 s cap; a file without the x bit is run through its `#!` line), merges by `id`, keeps the old dpkg list only when there are no providers. Rows: icon (theme name or absolute path, 16 px pixel-doubled at 2x via hidpi2's paneless_crisp), Size, Used (rarely/occasionally/frequently), Last Used On, "Click here for support information." (Support Info: publisher, version, Installed On), `Change/Remove` or separate `Change` + `Remove` when a provider gives `change`. Remove asks appwiz string 12325 "Are you sure you want to remove %s from your computer?" (skipped when the provider sets `confirm: false`), then runs the provider's `uninstall` argv and refreshes the list when it exits. Add New Programs > CD or Floppy > Browse filters "Setup Programs" (deb/AppImage/flatpak/snap/run/exe/msi/bat/cmd/com) + All Files and shows/accepts Win2K paths (Explorer's shellns); Finish runs `paneless-pkgsetup` for Linux packages and `xdg-open` (wine/ handler) for Windows ones. Windows Update button: everyday's `paneless-windowsupdate`. |
| Automatic Updates | `/usr/local/bin/paneless-update-notifier`, `/etc/xdg/autostart/paneless-update-notifier.desktop` | Replaces Ubuntu's update-notifier. 3 min after logon and then hourly: apt (`/usr/lib/update-notifier/apt-check`, else `apt-get -s upgrade`) + `snap refresh --list`. Tray icon + balloon "New updates are ready to install / Click here to review updates and install them on your computer." -> `paneless-windowsupdate --updates`. `/var/run/reboot-required`: "Updating your computer is almost complete. You must restart your computer for the updates to take effect." -> Restart Now / Restart Later. Balloons go through filedlg's paneless-balloon. `--once`, `--demo-updates N`, `--demo-restart` for testing. |
| No Ubuntu software windows | shims `/usr/local/bin/{gdebi-gtk,snap-store,gnome-software,update-manager}`; MIME defaults; `patches/branding-hide-gdebi-snapstore-updatemanager.patch` | A package file given to gdebi/snap-store/gnome-software opens the Setup Wizard, otherwise Add/Remove Programs; `update-manager` opens Windows Update. snap:// and apt:// links open Windows Update. The branding patch makes gdebi, snap-store ("Add/Remove Programs") and update-manager ("Windows Update") NoDisplay without MIME claims, so they leave the Start menu, Open With and the default-app lists (the real Add/Remove Programs and Windows Update entries are cpl2's and everyday's). |
| MIME | `/usr/share/mime/packages/paneless-pkginstall.xml`, `/usr/share/applications/paneless-pkgsetup*.desktop`, `/usr/share/paneless/pkginstall/mimeapps.list` | New type `application/x-makeself` ("Setup Program", `*.run`). `.sh` files are only offered in Open With ("Setup Wizard"), never the default: double-clicking a script must not become "install". |

## chroot-setup.sh

Put this after the cpl2/, branding/, everyday/ and filedlg/ blocks (it needs cplbase/w2kdlg, the
Windows Update app and the balloon daemon), e.g. just before the "GTK3 theme: drop CSS" step:

```sh
log "pkginstall: Win2K Setup Wizard for .deb/AppImage/flatpak/snap, Run As prompt, Add/Remove providers, Automatic Updates"
apt-get "${APT[@]}" install -y -qq --no-install-recommends gir1.2-polkit-1.0 squashfs-tools libglib2.0-bin \
  >/dev/null || echo "  !! some pkginstall packages missing"
cp -a "$S/pkginstall/rootfs/." /
chmod 755 /usr/local/bin/paneless-pkgsetup /usr/local/bin/paneless-polkit-agent /usr/local/bin/paneless-update-notifier \
          /usr/local/bin/paneless-askpass /usr/local/bin/gdebi-gtk /usr/local/bin/snap-store \
          /usr/local/bin/gnome-software /usr/local/bin/update-manager \
          /usr/lib/paneless/pkginstall/helper /usr/lib/paneless/arp.d/*
chown root:root /usr/lib/paneless/pkginstall/helper /usr/share/polkit-1/actions/org.paneless.pkginstall.policy
install -d -m755 /var/lib/paneless/appimages
update-mime-database /usr/share/mime
cat /usr/share/paneless/pkginstall/mimeapps.list >> /etc/xdg/mimeapps.list
update-desktop-database -q /usr/share/applications /usr/local/share/applications || true
# Ubuntu's software-update popups and the MATE password box are replaced (binaries stay: fallback)
for f in update-notifier ubuntu-advantage-notification polkit-mate-authentication-agent-1; do
  dpkg-divert --local --rename --divert /etc/xdg/autostart/$f.desktop.paneless-off \
    --add /etc/xdg/autostart/$f.desktop >/dev/null
done
```

And as the very last step before "cleanup" (after every apt install of the build), so Add/Remove
Programs lists only what the user installed later:

```sh
dpkg-query -W -f '${Package}\n' | sort -u > /usr/share/paneless/pkginstall/base-packages.txt
```

Optional (sudo from our own tools shows the Run As box instead of a terminal prompt):
`echo 'Path askpass /usr/local/bin/paneless-askpass' >> /etc/sudo.conf`. Not needed by pkginstall
itself (it uses pkexec), so it is left to the main session.

## Patches (apply from the project root, in this order or any order: they touch different files)

```sh
patch -p1 < pkginstall/patches/cpl2-appwiz-arp-providers.patch                  # cpl2/.../appwiz.py
patch -p1 < pkginstall/patches/branding-hide-gdebi-snapstore-updatemanager.patch  # branding generator + 3 .desktop
```

Both `patch -p1 --dry-run` clean on 2026-12-22 09:20 (the cpl2 one was rebased onto hidpi2's merged crisp-icon change).

## arp.d provider interface (shared with wine/)

Executables (or `#!` scripts) in `/usr/lib/paneless/arp.d/` are run as the logged-on user with no arguments;
each prints one JSON object per line:

```json
{"id": "deb:pinballpro", "name": "Pinball Pro", "publisher": "PANELESS Test Software", "version": "1.2.0",
 "size_bytes": 65536, "icon": "pinballpro", "install_date": "2026-12-22",
 "uninstall": ["paneless-pkgsetup", "--uninstall", "deb:pinballpro", "--product", "Pinball Pro"],
 "change": null}
```

- Required: `id` (unique across providers, used to de-duplicate), `name`. `icon` is an icon-theme name or an
  absolute png/svg path. `install_date` is YYYY-MM-DD. `uninstall`/`change` are argv lists or null.
- Optional extras: `last_used` (YYYY-MM-DD, drives Used / Last Used On), `confirm` (bool, default true:
  Add/Remove asks "Are you sure you want to remove %s from your computer?" first; set false when the
  uninstaller asks itself, as Windows uninstallers do).
- 30 s limit per provider; lines that are not JSON objects are ignored. wine/'s `arp.d/wine` (644 in its
  rootfs) works as is through its `#!/usr/bin/python3 -I` line; tested with an empty prefix.

## Test evidence (VM on VNC :24, current ISO; live session, then the installed system; crops in `screenshots/`)

- Desktop double-click on the hand-built `test/pinballpro_1.2.0_all.deb` (Depends: zenity, .desktop, icon,
  MIT copyright) -> Welcome -> License (Next disabled until "I accept") -> Ready -> Run As box (polkit, real
  pkexec) -> progress -> Completing; `dpkg -l` shows it installed, Start > Programs lists "Pinball Pro"
  at the first opening (`ours-startmenu-new-program.png`).
- Same package through Add/Remove > Add New Programs > CD or Floppy > Next > Browse (Setup Programs
  filter) > Finish (`ours-arp-add-new.png`, `ours-arp-cd-browse.png`).
- `test/PixelPad-2.1-x86_64.AppImage` (hand-made, self-extracting) -> wizard shows "Destination Folder:
  C:\Program Files\PixelPad\" -> `/opt/PixelPad/` + launcher + record.
- Add/Remove lists both (deb + appimage providers), Support Info works, Remove -> 12325 confirm ->
  "Please wait while Windows configures Pinball Pro" (polkit box) -> list refreshes empty, package gone
  (`ours-arp-*.png`).
- Polkit agent: registration, wrong password -> Logon failure box -> box again -> right password ->
  authorized; password-less account -> no box at all; Cancel/Esc -> "Setup Wizard was interrupted"
  (`ours-runas-*.png`, `ours-wizard-interrupted.png`). The box takes keyboard focus over the wizard.
- Automatic Updates: `--demo-updates 3` balloon -> click -> Windows Update "Pick updates to install";
  reboot-required balloon (`ours-update-*.png`, `ours-windowsupdate-from-balloon.png`).
- Installed system (installed from the ISO with subiquity, logon as the test user from
  `qa/install/REPORT.txt`, the chroot steps above run by hand + the two patched files, then log off/on):
  autostart runs paneless-polkit-agent and paneless-update-notifier, no mate-polkit and no update-notifier
  process; desktop double-click on the .deb -> wizard (active) -> Run As PANELESS-PKG\test -> installed ->
  Start > Programs > Pinball Pro; Add/Remove lists only Pinball Pro (base-packages.txt filter); the real
  106 pending apt updates give the Automatic Updates tray icon and tooltip (`ours-installed-*.png`).
- Compares: `screenshots/compare-wizard-{welcome,license,ready,done}.png` (vs real InstallShield 6 on Win2K),
  `compare-arp-list.png` (vs TechNet Win2K Add/Remove), `compare-runas-template.png` (our box with the
  original DIALOG 1007 control rectangles overlaid; no real screenshot exists online, see refs/SOURCES.md).

## Not done / known gaps

- Flatpak and snap installs were not run end to end (no third-party downloads allowed, and building a
  test snap/flatpak bundle needs snapcraft/flatpak-builder); their code paths, providers and uninstall
  are written but untested. The flatpak provider and snap provider print nothing on the test system.
- No "new program installed" highlight in the Start menu (optional in the brief).
- Add/Remove Windows Components was already in cpl2 and is unchanged.
- The wizard's interior-page icon is appwiz's 32 px computer+CD; InstallShield's own 48 px rounded icon
  is deliberately not copied (it is InstallShield branding, as is the "InstallShield" etched label).
