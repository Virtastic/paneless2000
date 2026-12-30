# fresheyes: faults of the first week, repaired

`patches/fresheyes.patch` (`patch -p1`, clean on today's project) holds every change to files that exist; new files are only in `rootfs/`.

## Changed files
| File | What |
|---|---|
| `rootfs/` and `oesweep/rootfs/` `usr/share/paneless/ie5/{boxes.sys.mjs,ie5.sys.mjs,dl.js,skin/scrollbars.css}` (both copies the same), `logon-browser/firefox/rootfs/usr/lib/firefox/paneless.cfg` | old web pages; drive letters in Internet Explorer |
| `oesweep/tools/{make-boxes.py,boxes.sys.mjs.in}` | source of `boxes.sys.mjs` |
| `rootfs/` and `oedialogs/rootfs/` `usr/share/paneless/oe/dialogs/host.xhtml` | icon of a dialog that stands alone |
| `office/.../paneless-office/{paneless_titles.py,pythonpath/paneless_status.py,description.xml (1.7)}` | Office ends after PowerPoint; status bar loop |
| `office/rootfs/usr/local/bin/{soffice,paneless-office}` | My Documents as the first folder |
| `office/tools/make-xcd.py`, `.../registry/paneless-office.xcd` | Ctrl+M |
| `explorer/.../{explorer.py,views.py}` | stick gone, keyboard position, long names, File > New |
| `popups/.../traywatch.py` | calls `stickready.py` |
| `apps2/.../wordpad.py`, `admintools/.../services.tsv` (one line) | format buttons; name of the new service |

## New files
- `popups/rootfs/usr/local/lib/paneless/popups/{stickready.py,stickout}` (`stickout` must be executable), `popups/rootfs/usr/lib/systemd/user/paneless-sticks.service` with its link in `etc/systemd/user/default.target.wants/`.
- `branding/rootfs/usr/local/lib/paneless/branding/fat-time` (executable), `usr/lib/systemd/system/paneless-fat-time.{service,path}` with links in `multi-user.target.wants/`, `usr/lib/udev/rules.d/99-paneless-fat-time.rules`.

## Merging with the other parts of round 24 (tried with `git merge-file`, state of 10:47)
Clean: `consoles`, `shell`, `word`, `excel-*`, `ppt-*`, `office-shared`, and `controls` except for two files:
1. `boxes.sys.mjs(.in)`: take the file of `controls`, and in `look()` make the last line
   `this.set(scheme().replaceAll("@NOT@", ":not(" + [...own].join(", ") + ")") + (doc.compatMode == "BackCompat" ? "\n:root " + BOXES + " { height: 13px; }" : ""));`
   then run my `make-boxes.py`: it writes both copies.
2. `office/rootfs/usr/local/bin/soffice`: keep both added lines.
`make-xcd.py` writes `paneless-office.xcd` again if other parts change it too.

## Rights
Nothing asks for a password and nothing got more rights. Sticks are mounted and released with the user's own udisks rights, without a password box; disks
inside the computer are left alone, nothing on a stick is started. `paneless-fat-time` runs as root and only tells the kernel the time zone
(`settimeofday` with a zone and no time): the clock is not touched.

## On an updated machine
The two services and the udev rule work after the next restart, Explorer, Internet Explorer and the tray after the next logon, Office when it is started
again. No settings of the user are changed, except that Office's remembered "last folder" is dropped at its start.

## Test after merging
1. Internet Explorer: a page without `<!DOCTYPE>` with a check box, radio button, list and number field: all on one line, Windows 2000 arrows.
2. Word: type, Undo turns blue; Ctrl+S shows My Documents. PowerPoint: Ctrl+M; close it, `pgrep soffice.bin` finds nothing.
3. Plug in a stick, wait 5 s, Notepad > Open > `E:\`. File times are right. Log off with the stick in, log on as somebody else: `E:` opens.
4. Explorer, List view: a name of 80 letters ends in "..."; delete a file, press Down: the selection stays near.
