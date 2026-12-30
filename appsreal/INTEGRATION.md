# appsreal: merging

What each item does and how it was proven: `REALITY.md`. Pictures next to real screenshots: `compare-*.png` (sources: `refs/`, all copied from
other folders of this project).

## 1. Patches (from the project root, in this order)
```
for p in appsreal/patches/*.patch; do patch -p1 --dry-run < "$p" >/dev/null || echo "STALE $p"; done
for p in appsreal/patches/*.patch; do patch -p1 < "$p"; done
```
Each one applies alone, but these belong together:
- `02` to `05`, `10` need `00-message-default-button-and-settings-files` (new argument `default=` of `message()`, settings files with "%").
- `02` to `06` need the new files in `rootfs/` (step 2). Merge both together: without the files these programs fail.
- `13` only makes sense with the two new Help topics in `rootfs/`.

| Patch | Files |
|---|---|
| 00-dialog-group-boxes-take-no-clicks | cpl2 `w2kdlg.py` (all dialogs made from templates) |
| 00-message-default-button-and-settings-files | accessories `common.py` (also the 19 px menu bar; `about_dialog()` is not touched) |
| 01-fontdlg-without-effects | accessories2 `fontdlg.py` |
| 02-notepad | apps `paneless-notepad` |
| 03-wordpad-rtf, 04-wordpad | apps2 WordPad |
| 05-paint | accessories `mspaint.py` |
| 06-magnifier | systools `magnify.py` |
| 08-calculator, 09-games, 10-sound-recorder, 11-media-player, 12-character-map | accessories, accessories2; 11 also the file types in linuxapps (playlists, MIDI, and .txt = Notepad) |
| 13-help-contents | everyday |
| 14-command-prompt-if-and-for | cmd `cmdrc` |
| 15-explorer-dead-and-modern-items | explorer `explorer.py`, `props.py`, `views.py` |

A patch is stale because somebody else merged first: `tools/rebase.sh ORIG TREE` puts the change on top of the new version, `tools/mkpatches.py
ORIG TREE` writes the patches again and tests them (ORIG = files as they were, TREE = changed files).

## 2. New files
build.sh, with the other modules:
```
mkdir -p "$STAGE/appsreal" && cp -a "$HERE/appsreal/rootfs" "$STAGE/appsreal/"
```
chroot-setup.sh, after `shell3` and before `futureapps`, `perf`, `updatesafe`:
```
cp -a "$S/appsreal/rootfs/." /      # after apps/, apps2/, accessories2/, cpl2/, everyday/, explorer/
```
No new commands, no services, no root helper. Notepad now needs `/usr/lib/paneless-accessories` and `cpl2`.

The dialog templates in `rootfs/usr/share/paneless/cpl2/dlg/` are layout texts made from the CD's programs, like those of cpl2 and accessories2
(personal image only). `tools/build_templates.py` made them.

## 3. Packages to decide on (Ubuntu archive; not added by me)
| Packages | For | Size |
|---|---|---|
| `ffmpeg` | .mpg/.mpeg in Media Player | 5 packages, 3 MB download, 5 MB installed |
| `fluidsynth timgm6mb-soundfont` | .mid in Media Player | 5 packages, 7 MB download, 10 MB installed |

Without them these files show Windows' own "cannot open" and "decompressor" texts; nothing else depends on them. They would go on the apt line of
the accessories block.

## 4. Found in other areas, not changed
- **High Contrast does nothing you can see** (Magnifier and Accessibility Options, tested in the VM). The setting is really switched, but every
  program gets `GTK_THEME=PANELESS` from `/etc/X11/Xsession.d/90paneless-gtk-theme` and ignores it. Without that variable only menus and scroll bars
  turn dark, because our programs draw with fixed colours. It needs a Windows 2000 high contrast theme, a marco theme and a way to switch
  running programs. Until then both boxes should be greyed, or this stays a known fault: your decision. I left the box as it is.
- Map Network Drive and Disconnect Network Drive: `sweep/rootfs/usr/lib/paneless/cpl2/netdrive.py` does them. Explorer's Tools menu still has to
  call it (`_map_drive` in `explorer.py` starts Gigolo); patch 15 does not touch those lines.
- `cmd/`: `netstat`, `net`, `assoc`, `ftype` missing, `fc` prints nothing, `xcopy x name\` asks file or directory.
- `theme-fixes/`: the message box module turns the button order round. Programs that add Yes, No, Cancel in Windows' order come out as Cancel, No,
  Yes. Notepad was one; a search found no other GtkMessageDialog that does it.
- `shell2/search.py`: Tools > Map Network Drive still starts Gigolo.
- `startmenu`: the entry "sync" points to Gigolo.
- Explorer: Choose Columns, Customize This Folder and the toolbar's Customize are grey but work in real Windows; Format opens Disk Management
  instead of Windows' Format box.

## 5. Tests
`tools/run.sh start [scale]`, then the scripts `tools/test_*.py` inside it (they print passed and failed). `tools/audio-test.sh` gives them a null
speaker and a virtual microphone; nothing is ever played on the host.
