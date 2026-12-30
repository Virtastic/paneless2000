# explorer/ integration: Windows 2000 Windows Explorer (`paneless-explorer`)

A dedicated 1:1 Win2K Explorer written in Python + GTK3 + GIO. Thunar stays installed as the hidden fallback.
See `DESIGN.md` for the reasons and `screenshots/compare-*.png` for QA against real Win2K (`refs/SOURCES.md`).

## Files (`rootfs/`, mirrors `/`)
| Path | Purpose |
|---|---|
| `/usr/lib/paneless-explorer/*.py`, `res/` | The app: `explorer.py` (window, menus, D-Bus), `chrome.py` (reusable Win2K chrome), `views.py`, `model.py`, `shellns.py` (shell namespace), `fileops.py` (copy/move/delete + dialogs), `props.py` (Properties), `w2kdraw.py` (cairo primitives), `res/` (toolbar bitmaps, flag throbber, web-view banner) |
| `/usr/local/bin/paneless-explorer` | Launcher. The Start menu, cmd's `explorer` and `paneless-control-panel` already call this name |
| `/usr/local/bin/paneless-explore` | **Replaces branding's Thunar version.** Same place names, now opens paneless-explorer, and falls back to Thunar only when paneless-explorer is missing. This covers Win+E (everyday/) and every other `paneless-explore <place>` caller |
| `/usr/share/applications/paneless-explorer.desktop` | "Windows Explorer", `MimeType=inode/directory;x-scheme-handler/trash;...` |
| `/usr/local/share/applications/thunar.desktop` | **Replaces branding's override**: Thunar hidden (`NoDisplay=true`, no MimeType), so only one "Windows Explorer" is listed |
| `/usr/share/xfce4/helpers/paneless-explorer.desktop` | Xfce "Preferred Applications" FileManager helper |
| `/etc/xdg/xdg-xubuntu/xfce4/helpers.rc` | `FileManager=paneless-explorer`. The xdg-xubuntu dir comes first in `XDG_CONFIG_DIRS`, so this is the file that counts. It keeps the stock WebBrowser/MailReader/Terminal values |
| `/usr/share/dbus-1/services/org.freedesktop.FileManager1.service` | "Show in folder" from Firefox, GTK, Qt and Electron apps → paneless-explorer (`ShowFolders`, `ShowItems`, `ShowItemProperties`) |
| `/usr/share/dbus-1/services/org.xfce.FileManager.service` | Xfce callers (xfdesktop, exo, xfce4-panel) → paneless-explorer. It implements the full `org.xfce.FileManager` interface (DisplayFolder, DisplayFolderAndSelect, DisplayFileProperties, Launch, CopyTo/CopyInto/MoveInto/LinkInto, UnlinkFiles, Trash/EmptyTrash/DisplayTrash, RenameFile, CreateFile, ...) plus `org.xfce.Trash` with the TrashChanged signal |
| `/usr/share/dbus-1/services/org.paneless.Explorer.service` | GApplication id (single instance) |

All service files use `Exec=/usr/local/bin/paneless-explorer --gapplication-service`. Tested on a private session
bus: with no Explorer running, a `FileManager1.ShowItems` call starts it and opens the folder with the file selected.

## Packages (Ubuntu 26.04, all in main)
```
python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-pango-1.0 gvfs gvfs-backends gvfs-fuse tumbler xdg-utils
```
(gvfs supplies `trash://`, `network://` and volume monitoring. tumbler makes the Thumbnails view thumbnails. All of
these are already in Xubuntu's standard layer, so the list is a safety net.) Thunar stays installed.

## chroot-setup.sh lines
Copy **after** branding/, apps/ and theme-fixes/, so our `paneless-explore` and `thunar.desktop` win (branding
uses `cp -an`, which never overwrites, so either order works for that file; `cp -a` here does overwrite):
```sh
log "Windows Explorer (explorer/)"
# Thunar owns files with the same names / bus names: divert them so package upgrades can't put them back
for f in org.xfce.FileManager org.xfce.Thunar.FileManager1; do
  dpkg-divert --local --rename --divert /usr/share/dbus-1/services/$f.service.thunar \
              --add /usr/share/dbus-1/services/$f.service
done
cp -a "$S/explorer/rootfs/." /
chmod 755 /usr/local/bin/paneless-explorer /usr/local/bin/paneless-explore
python3 -m compileall -q /usr/lib/paneless-explorer
# default handler for folders and the shell URI schemes
cat >> /etc/xdg/mimeapps.list <<'MIME'
[Default Applications]
inode/directory=paneless-explorer.desktop
x-scheme-handler/trash=paneless-explorer.desktop
x-scheme-handler/computer=paneless-explorer.desktop
x-scheme-handler/network=paneless-explorer.desktop
MIME
# desktop icons (theme-fixes/ skel launchers call thunar directly)
sed -i 's|^Exec=thunar computer:///$|Exec=paneless-explorer mycomputer|' "/etc/skel/Desktop/My Computer.desktop"
sed -i 's|^Exec=thunar network:///$|Exec=paneless-explorer network|'     "/etc/skel/Desktop/My Network Places.desktop"
sed -i 's|^Exec=thunar trash:///$|Exec=paneless-explorer recycle|'       "/etc/skel/Desktop/Recycle Bin.desktop"
sed -i "s|^Exec=sh -c 'thunar \"\$(xdg-user-dir DOCUMENTS)\"'\$|Exec=paneless-explorer mydocs|" "/etc/skel/Desktop/My Documents.desktop"
update-desktop-database -q /usr/share/applications /usr/local/share/applications || true
```
The `org.xfce.Thunar` service (Thunar's own name) stays as it is, so `thunar` and `Thunar --daemon` still work as
the fallback. Thunar's systemd user unit `thunar.service` (BusName=org.xfce.FileManager) is only started through
the diverted service files, so it no longer starts.

Bonus option: `paneless-explorer --folder-options` opens Tools > Folder Options. It hands off to shell2/'s
`paneless-folderoptions --current-view <mode>` when that is installed.

## Folder Options (shell2/)
- Explorer reads `/etc/paneless/folder-options.ini`, then `~/.config/paneless/folder-options.ini`, at startup.
- GApplication action **`reload-options`** (`org.gtk.Actions.Activate` on `org.paneless.Explorer`,
  `/org/paneless/Explorer`) re-reads the file and re-applies it to every open window.
- Keys Explorer honours:

  | Key | Effect |
  |---|---|
  | `web_view` | Web-view pane on or off |
  | `show_hidden` | Show hidden files |
  | `hide_extensions` | Default true, as in Win2K. Hides extensions of known types; renaming keeps the extension |
  | `full_path_address` | Full path in the Address bar |
  | `full_path_title` | Full path in the title bar |
  | `single_click` | Single-click opens items; labels are blue and underlined |
  | `underline_always` | Underline always, or only on hover |
  | `browse_new_window` | Open each folder in its own window (ignored while the Folders bar is shown) |
  | `remember_views` | Remember each folder's view |
  | `like_current_folder` | When set to a new mode, every folder's saved view is cleared and that mode becomes the default. The Recycle Bin stays in Details |

- "Reset All Folders" deletes `views.json`; Explorer re-reads it on reload, so all folders go back to their defaults.
- Explorer launches `paneless-folderoptions --current-view <mode>` with one of `icons`, `smallicons`, `list`,
  `details`, `thumbnails`. It omits the flag in the Recycle Bin.

## Per-user lines (paneless-session-setup, or once for existing users)
```sh
xdg-mime default paneless-explorer.desktop inode/directory x-scheme-handler/trash
mkdir -p ~/.config/xfce4 && sed -i '/^FileManager=/d' ~/.config/xfce4/helpers.rc 2>/dev/null; \
  echo 'FileManager=paneless-explorer' >> ~/.config/xfce4/helpers.rc
# desktop icons already copied from skel before this change:
for f in "My Computer:mycomputer" "My Network Places:network" "Recycle Bin:recycle" "My Documents:mydocs"; do
  n=${f%%:*}; p=${f#*:}; d="$(xdg-user-dir DESKTOP)/$n.desktop"
  [ -f "$d" ] && sed -i "s|^Exec=.*|Exec=paneless-explorer $p|" "$d"
done
```
Per-user state lives in `~/.config/paneless-explorer/` (`views.json` holds the view mode for each folder; settings).

## Entry points → paneless-explorer (all checked)
| Entry | How |
|---|---|
| Desktop My Computer / My Documents / My Network Places / Recycle Bin | skel `.desktop` `Exec=paneless-explorer <place>` (sed above) |
| Double-click a folder on the desktop (xfdesktop) | exo-open → helpers.rc `FileManager=paneless-explorer` / org.xfce.FileManager |
| Start > Programs > Accessories > Windows Explorer; Start > Documents/Settings | startmenu/ already calls `paneless-explorer` |
| Win+E | everyday/ binds `paneless-explore mycomputer` → our wrapper |
| Control Panel | apps/ `paneless-control-panel` already prefers `paneless-explorer "/usr/share/paneless/Control Panel"`. It renders the folder JSON (`.paneless-folder.json`) in the web-view pane |
| cmd `explorer`, `start .` | cmd/ cmdrc already maps `explorer` → `paneless-explorer` |
| "Show in folder" (Firefox downloads, file chooser, etc.) | `org.freedesktop.FileManager1` |
| `xdg-open <dir>` | mimeapps `inode/directory` |
| "Network and Dial-up Connections" links (My Computer and My Network Places web view, My Network Places Properties) | launch `paneless-ncpa` (network/). Without it, the Control Panel `ncpa` item is used |

## Command line
`paneless-explorer [place|path|URI|file] [/e,] [/select,<path>] [--select=FILE] [--properties=FILE] [--daemon]`
- places: `mycomputer mydocs mypictures recycle controlpanel network desktop c favorites`, and the Win2K CLSIDs
  (`::{20D04FE0-...}` and so on)
- `C:\...` paths are mapped onto the Linux paths (branding drive letters)
- a file argument opens its folder with the file selected
- `/e,` opens with the Folders bar (Explore)

## Reusable chrome for other folder windows (e.g. network/ paneless-ncpa)
```python
import sys; sys.path.insert(0, '/usr/lib/paneless-explorer')
from chrome import Throbber, TbButton, TbSeparator, Grip, Etched, AddressBar, StatusBar, WebViewPane
```
`Throbber()` is the animated Windows flag for the right end of the menu bar (`.start()` / `.stop()`). `TbButton` and
`TbSeparator` give the Standard Buttons with hot, pressed and disabled bitmaps (`res/tb/`). `AddressBar` is the
"Address" combo with the Go button. `StatusBar` gives the 3-pane or simple status bar. `WebViewPane` draws the
left web-view pane (banner, title, rule, info box, "See also" links, drive pie).

## Notes for other workstreams
- marco's caption is 17 px tall; real Win2K uses 18 px (theme-fixes/).
- Dialog title bars from the WM show minimize + close. Win2K property sheets show "?" + close (WM/theme scope).
