# installer3: Win2K Setup background, caption, page pictures and slides around the stock installer

The installer itself (Canonical's `ubuntu-desktop-bootstrap` snap, rev 589) is untouched: no patched binary, no repacked
snap, no partitioning or storage change. Everything here is a separate program behind it or a file it already reads.

| On screen | Before | After |
|---|---|---|
| Behind the installer | desktop, icons, taskbar | Setup background with the coloured frame lines, from the welcome page until the installer is gone |
| Title bar | none (only Ubuntu's white header bar) | navy "Windows 2000 Professional Setup" caption with greyed-out X; the white header bar stays below it |
| Pictures on keyboard, network, disk, account, ... pages | Canonical's line drawings | Win2K Setup wizard picture (already used on the language page) |
| While copying files | "Getting Started" look | four pages in the look of "Installing Components" |

Compare images: `screenshots/compare-{copying,pages,header,corner}.png`; 2x: `screenshots/harness-*-2400x1600.png`.
"After" is the harness: a stand-in window showing the real installer's screenshots, with the new picture and slide pasted
in where the installer's source puts them. The real installer has not been run with these changes.

## Merge
From the project root:

    cp -a installer3/rootfs/. installer/rootfs/
    patch -p1 < installer3/patches/01-setup-backdrop.patch
    patch -p1 < installer3/patches/02-whitelabel-slides.patch

- The `cp` overwrites `slides/{1..4}/slide.png`. `build.sh` needs no change (it already stages `installer/rootfs`).
- 01 = background + caption: `paneless-setup`, `chroot-setup.sh`. 02 = `whitelabel.yaml`, slide HTML, `render_provision.py`.
  They are independent; with only 02 there is no background. Both are based on the tree after the
  `systemd.wants=paneless-installer-strings.service` change. Nothing here is a service.
- Regenerate slides: `python3 installer/tools/render_provision.py . installer/rootfs/usr/share/paneless/desktop-provision`
  (Tahoma needed). The old previews in `installer/screenshots/slides/` are then stale.

Switches (environment of `paneless-setup`): `PANELESS_SETUP_NO_BACKDROP=1` = as before; `PANELESS_SETUP_NO_CAPTION=1` = background only.

## How it works
- `paneless-setup` starts `setup-backdrop-run <its own PID>` detached and never waits for it. That PID becomes the installer's
  at the final `exec`.
- `setup-backdrop.py` shows one fullscreen window per monitor in marco's bottom layer: above the desktop, below every normal
  window and dialog. The window refuses focus. The taskbar is put in the same layer, under it (window state only, no
  panel setting is changed).
- Caption: a window-manager hint (`_MOTIF_WM_HINTS`) on the installer's window. `GTK_THEME=PANELESS:setup` (`gtk-setup.css`)
  drops GTK's own border so there is no double frame. The caption is covered by a small window that swallows clicks. Reason:
  marco's right-click menu on the caption has a Close that works even while files are being copied (seen with the stand-in).
- `setup-backdrop-run` is the supervisor: it ends the background with the installer and restores the taskbar.

## Failure handling (all in the harness, with the stand-in)
| Case | Result |
|---|---|
| Installer killed (SIGKILL), quits, or is cancelled on the welcome page | background gone, taskbar back within 1.5 s |
| Installer dies at start-up | same |
| Launcher killed but its window still there | background goes, installer window stays usable |
| Second (password) dialog | on top, has the focus, gets the keys |
| Background killed / crashes / syntax error / missing file / supervisor missing | installer appears, keeps focus and keys; no caption, taskbar visible, window usually without a border |
| Background frozen (SIGSTOP) | stays behind; installer and a new dialog work; removed when the installer ends |
| Supervisor killed | background still leaves with the installer |
| Background and supervisor both killed at once | installer works; caption stays with live menu; taskbar stays in the bottom layer (visible on the desktop, windows cover it) until the panel restarts |
| Installer slow to show (8 s) | background stays, no desktop flash; gives up 180 s after Next (timeout not run) |
| Show desktop | background steps aside, comes back |
| Taskbar or marco restarted | background and caption come back |
| marco killed and not restarted | installer keeps focus, no caption; taskbar stays in the bottom layer |
| Setup started twice | one background |
| Fullscreen installer window (small screens) | no caption, background behind |
| `gtk-setup.css` missing | double border, otherwise the same |

At 2x (2400x1600, scale 2): normal flow, dialog, SIGKILL of the installer, SIGKILL of the background, and clicks on the
caption. All others at 1280x800 only. Cost: about 0.3% CPU, 65 MB while the installer runs.

A fault found on the way: when the welcome page closes, marco sometimes raises the taskbar over the background. The program
now checks the order twice a second and corrects it.

## Not tested
- The real installer: that marco accepts the caption hint on it, that the snap finds `PANELESS:setup`, and how the pictures and
  slides look when Flutter draws them. Its `--dry-run` mode was not used.
- Several monitors, touch, the 180 s timeout, the Pixelbook itself.

## VM checklist (real installer)
1. Start Setup from the desktop. Background covers everything, taskbar hidden. Next: no desktop flash, installer opens on top.
2. One caption, one border, greyed X. Double border = the snap did not find `gtk-setup.css`: cosmetic.
3. Type in the keyboard test box and the account page. Keyboard focus must be in the installer without clicking first.
4. Every page: wizard picture left, nothing cut off, Next/Back visible. Look at disk, passphrase, confirm.
5. While copying: click and right-click the caption. Nothing may happen. All four slides: nothing cut at the bottom.
6. Open the log view (terminal icon at the bottom right) and close it again.
7. Finish with "Continue testing": background gone, taskbar and icons back. Then a full run with "Restart now".
8. Run Setup again and quit with the round X; again with `pkill -KILL -f ubuntu_bootstrap` from Ctrl+Alt+F3. Desktop back both times.
9. `pkill -KILL -f setup-backdrop.py` during the copy: the install must finish.
10. Once at 2400x1600 with 2x scaling.

If 1, 3, 5 or 9 fails, leave out patch 01; 02 stands on its own.

## What cannot be changed from outside
Read from the snap's files and the source at commit 0f280bdd9653. The whitelabel file offers: window title, accent and button
colours, one picture per page, hiding a few pages, slides. It has no key for:
- the white header bar with its round X, page layout, dots, rounded buttons, lists and fields, white page background
- the progress bar and its text, slide timing and slide buttons (the last slide stays until the end)
- the font. Ubuntu is compiled in as asset files. Covering those with Tahoma by a bind mount, as `installer-strings` does for
  one icon, would be possible, but Tahoma lacks scripts that the language list needs, so it was not done.
- wording compiled into the program

Alt+Space > Close also exists in marco for this window; that is unchanged by this work.

## Tools
`tools/run.sh` (harness), `tools/tests.sh` (failure matrix), `tools/standin.py` (stand-in window), `tools/render.sh` (slides).
The harness needs the unpacked ISO layer in the scratchpad, which has been deleted. References: `refs/SOURCES.md`.
