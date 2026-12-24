# admintools/: Windows 2000 Administrative Tools (integration notes)

GTK3/PyGObject replicas of the Win2K MMC tools. Each shows and manages the real Linux system underneath:

| Command (also `.msc` / alias) | Desktop ID | What it does |
|---|---|---|
| `compmgmt` (`compmgmt.msc`) | `ment2k-compmgmt.desktop` | Computer Management: the full Win2K tree with all snap-ins below |
| `devmgmt` (`devmgmt.msc`) | `ment2k-devmgmt.desktop` | Device Manager from sysfs/udev/lspci; Properties (General/Driver/Resources); Disable/Enable through pkexec |
| `diskmgmt` (`diskmgmt.msc`) | `ment2k-diskmgmt.desktop` | Disk Management from `lsblk -J -b` (read-only): volume list + graphical disk view; drive Properties |
| `services` (`services.msc`) | `ment2k-services.desktop` | systemd services over D-Bus: Start/Stop/Pause(freeze)/Resume/Restart, Startup type, with polkit prompts |
| `eventvwr` (`eventvwr.msc`) | `ment2k-eventvwr.desktop` | journal as Application/Security/System logs; Event Properties, Filter, Find, Save As, Clear (pkexec) |
| `regedit` (`regedt32`) | `ment2k-regedit.desktop` | Registry Editor over GSettings/dconf + xfconf (writable) and system facts (read-only); REGEDIT4 import/export |
| `msinfo32` (`winmsd`) | `ment2k-msinfo32.desktop` | System Information (System Summary, Hardware Resources, Components, Software Environment) |

All wrappers run `/usr/bin/python3 /usr/local/lib/ment2k/admintools/main.py <tool>`.

## Files (rootfs/, copied over `/`)
- `/usr/local/lib/ment2k/admintools/*.py`: the code (`main.py` dispatcher, `mmc.py` console frame, `w2kui.py`/`w2kicons.py` look, `snap_*.py`, `regedit.py`, `devices.py`, `systemd.py`, `volumes.py`, `privileged.py`)
- `/usr/local/bin/{compmgmt,devmgmt,diskmgmt,services,eventvwr,regedit,msinfo32}` + symlinks `*.msc`, `regedt32`, `winmsd`
- `/usr/local/libexec/ment2k-admintools-helper` (root helper, run only through pkexec; mode 0755)
- `/usr/share/polkit-1/actions/org.ment2k.admintools.policy` (action `org.ment2k.admintools.helper`, `auth_admin_keep`)
- `/usr/local/share/applications/ment2k-*.desktop` (7 entries, `Categories=System;X-MENT2K-AdministrativeTools;`)
- `/usr/local/share/ment2k/admintools/icons/{16,32,16@2,32@2}/`: original Win2K SP4 icons extracted from the DLLs (mycomput, devmgr, setupapi, els, filemgmt, dmdskres, regedit, msinfo32 ...), with nearest-neighbour @2 copies
- `/usr/share/icons/Win2K/{16,22,24,32,48}x*{,@2}/apps/ment2k-admin-*.png`: launcher icons merged into the Win2K icon theme (no file collides with `icons/`)

## Packages (Ubuntu 26.04 archive)
```
python3-gi gir1.2-gtk-3.0 gir1.2-glib-2.0 python3-gi-cairo python3-cairo
pkexec polkitd                       # privileged actions (Device disable/enable, Clear log)
pciutils usbutils kmod udev util-linux systemd   # lspci, lsusb, modinfo, udevadm, lsblk, journalctl (normally present)
man-db                               # optional: `whatis` gives service descriptions
```
D-Bus goes through Gio (no `python3-dbus` needed). An XFCE polkit agent must run in the session (Xubuntu ships
`polkit-gnome`/`xfce-polkit` autostart); without one, systemctl and pkexec actions fail with "Access denied".

## chroot-setup.sh lines
```sh
chmod 0755 /usr/local/libexec/ment2k-admintools-helper /usr/local/bin/{compmgmt,devmgmt,diskmgmt,services,eventvwr,regedit,msinfo32}
chown root:root /usr/local/libexec/ment2k-admintools-helper /usr/share/polkit-1/actions/org.ment2k.admintools.policy
gtk-update-icon-cache -f /usr/share/icons/Win2K || true
update-desktop-database /usr/local/share/applications || true
```
`/usr/local/bin` comes before `/usr/bin` in PATH, so our `regedit` wins over wine's `regedit` if wine is ever installed
(the games installer may add wine: wine's own regedit is still `wine regedit`).

## Event Viewer and the journal
The full system journal is readable only by members of `adm` or `systemd-journal`. The first Ubuntu user is in `adm`,
so this works out of the box. Other users see only their own messages, which means an almost empty System and
Security log. Mapping:
- System = kernel + system units
- Security = auth/authpriv (SYSLOG_FACILITY 4/10), sudo, su, sshd, polkit, login, lightdm, passwd ..., shown as Success Audit / Failure Audit
- Application = the user's own processes
- Priority 0-3 = Error, 4 = Warning, 5-7 = Information
- Source = SYSLOG_IDENTIFIER
- Event = a stable number from MESSAGE_ID, or a hash of source + message with the digits removed

## Start menu (`startmenu/`): please change
- `WIN_COMMANDS` in `ment2k-startmenu`: the Run dialog should launch ours:
  `"regedit": ["regedit"], "regedt32": ["regedit"], "compmgmt.msc": ["compmgmt"], "diskmgmt.msc": ["diskmgmt"]`, and add
  `"devmgmt.msc": ["devmgmt"], "services.msc": ["services"], "eventvwr.msc": ["eventvwr"], "eventvwr": ["eventvwr"], "msinfo32": ["msinfo32"], "winmsd": ["msinfo32"]`.
  (They are all on PATH too, so a plain PATH lookup also works.)
- Our `.desktop` files use `Categories=System;`, so the existing rule puts them in "Administrative Tools" when
  `show_admin_tools` is on, and hides them otherwise (Win2K Pro default). Win2K puts System Information in
  Programs > Accessories > System Tools: link `ment2k-msinfo32.desktop` there. Registry Editor has no Start menu
  shortcut in Win2K (Run > `regedit` only); add `NoDisplay=true` to `ment2k-regedit.desktop` if the menu builder
  should skip it.

## Control Panel (`apps/`): please change
- `ment2k-cpl devmgr|eventvwr|services|compmgmt` already execs our `devmgmt`/`eventvwr`/`services`/`compmgmt` when present. Good.
- `/usr/share/ment2k/Administrative Tools/*.desktop`: set the icons to ours:
  `compmgmt.desktop` → `Icon=ment2k-admin-compmgmt`, `eventvwr.desktop` → `Icon=ment2k-admin-eventvwr`,
  `services.desktop` → `Icon=ment2k-admin-services`. Exec can stay `ment2k-cpl <tool>` or become `compmgmt` / `eventvwr` / `services` directly.
- System Properties > Hardware > "Device Manager..." should run `devmgmt`.

## Drive letters (for `branding/`)
Presentation only, computed in `volumes.py`: the file system mounted at `/` is **C:**. Other mounted file systems
get D:, E:, ... in disk order (internal disks first, then removable), skipping `/boot*`. CD/DVD drives come last.
`volumes.drive_letters()` returns `{mountpoint: letter}` if Explorer/branding wants the same mapping.

## Testing done (no destructive actions were run)
Every tool was rendered under Xvfb against this host's real data. The side-by-sides are in `screenshots/compare-*.png`,
the references in `refs/web/` (sources: `refs/SOURCES.md`). Never run during tests: Start/Stop of services,
startup-type changes, device disable/enable, journal clear, and registry writes (the Edit dialogs were opened
and closed without OK).
