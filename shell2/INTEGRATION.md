# shell2/: Search Assistant, Taskbar and Start Menu Properties, Folder Options, Open With

Copy `shell2/rootfs/` over `/` in the chroot, then apply the four patches. No new packages are needed:
python3-gi, GTK 3, xfconf-query, shared-mime-info and plocate are already in the image. The
other workstreams are needed at run time: `paneless-cpl` (apps/) and `/usr/lib/paneless-explorer` (explorer/).
If explorer/ is missing, the Search window falls back to plain GTK chrome.

```sh
cp -a shell2/rootfs/. "$CHROOT"/
for p in shell2/patches/*.diff; do patch -p1 -d "$ROOT_OF_REPO" -i "$p"; done   # before copying the sibling rootfs/
```
The patches were checked with `patch --dry-run` against the current tree. Rebuild them with
`python3 shell2/tools/mkpatches.py <repo>` if the sibling files change.

## Commands
| Command | What | Opened from |
|---|---|---|
| `paneless-search [FOLDER] [--named PAT] [--containing TEXT] [--now]` | "Search Results" window with the Search pane | Start > Search > For Files or Folders..., Win+F, Explorer Search button / F3 (explorer already calls `paneless-search <path>`) |
| `paneless-taskbar-props [--tab general\|advanced]` | Taskbar and Start Menu Properties | Start > Settings > Taskbar & Start Menu... |
| `paneless-folderoptions [--tab general\|view\|filetypes\|offline] [--current-view MODE]` | Folder Options | Control Panel > Folder Options, Explorer Tools > Folder Options... |
| `paneless-openwith FILE...` / `paneless-openwith --type MIME` | Win2K Open With (the `--type` form prints the chosen desktop id) | Explorer > Open With..., File Types > Change... |
| `/usr/local/bin/xfdesktop-settings` (wrapper) | no args: `paneless-cpl display`; any args go to `/usr/bin/xfdesktop-settings` | desktop right-click > Properties (xfdesktop's "Desktop Settings", which branding/ already renames "Display Properties") |
| `/usr/lib/paneless-shell2/session-setup` (XDG autostart) | adds the Thunar custom action "Properties" (pattern `My Computer.desktop`) to run `paneless-cpl system` | My Computer desktop icon right-click > Properties |

The code is in `/usr/lib/paneless-shell2/` (w2kui, search, searchengine, taskbar, folderoptions, openwith). Bitmaps
are in `/usr/share/paneless/shell2/`: authentic shell32.dll icons at 32 and 16 px, plus @2 copies made with nearest-neighbour
scaling (built by `tools/make_resources.sh`).

## Patches (`shell2/patches/`)
- `startmenu.diff`
  - PREFER `search` → `paneless-search` and `taskbar` → `paneless-taskbar-props`.
  - The `rebuild` action now re-reads startmenu.conf.
  - New keys: `small_icons` (CSS class `paneless-small`, no banner, 16 px rows), `show_favorites` (Favorites
    folder built from GTK bookmarks), `expand_control_panel` / `expand_my_documents` (cascading folder
    menus), `expand_printers` / `expand_network` (a submenu that holds only the open item), and `personalized_menus` /
    `scroll_programs` (stored only).
  - Documents the keys in /etc/paneless/startmenu.conf.
- `everyday.diff`: `<Super>f` → `paneless-search` (it was catfish).
- `apps.diff`: Control Panel `folders.desktop`, `.paneless-folder.json` and `gen_control_panel.py` now use exec `paneless-folderoptions` (it was thunar-settings).
- `explorer.diff`: `_folder_options()` and `open_with_file()` hand off to `paneless-folderoptions` / `paneless-openwith` when installed.

## Settings written
**~/.config/paneless/folder-options.ini** (system defaults can go in /etc/paneless/folder-options.ini). Keys for explorer/:
```
[general] active_desktop=false web_view=true browse_new_window=false single_click=false underline_always=true
[view]    show_compressed_color=false full_path_address=false full_path_title=false show_hidden=false
          hide_extensions=true hide_protected=true separate_process=false remember_views=true
          show_mydocs_desktop=true show_infotips=true like_current_folder=<view mode or empty>
```
- Mirrored to xfconf:
  - thunar: `/misc-single-click`, `/last-show-hidden`, `/misc-window-title-style`, `/misc-directory-specific-settings`
  - xfce4-desktop: `/desktop-icons/single-click`, `show-hidden-files`, `show-tooltips`
- "Show My Documents on the Desktop" works through `~/Desktop/.hidden`.
- "Reset All Folders" deletes `~/.config/paneless-explorer/views.json`.
- After a change, the dialog calls D-Bus `org.gtk.Actions.Activate('reload-options')` on `org.paneless.Explorer`.
  **explorer/ still needs to add that action and read the ini** (hide_extensions, show_hidden,
  full_path_*, browse_new_window and web_view are the useful keys). The dialog's "Like Current Folder" button is only enabled
  when explorer passes `--current-view MODE`.
- File Types: new extensions go to `~/.local/share/mime/packages/paneless-filetypes.xml` (then `update-mime-database`).
  Defaults are set with GIO (mimeapps.list).

**~/.config/paneless/startmenu.conf `[menu]`** (only our keys are changed): `small_icons personalized_menus show_admin_tools
show_favorites show_logoff expand_control_panel expand_my_documents expand_network expand_printers scroll_programs`.
After saving, the dialog activates `rebuild` on `org.paneless.StartMenu`.

**xfce4-panel** (`/panels/panel-1`):
- Auto hide → `autohide-behavior` 2/0.
- Always on top off → `disable-struts=true` (maximized windows may cover the taskbar).
- Show clock → removes or re-inserts the clock plugin id in `plugin-ids`. The id and position are kept in `~/.config/paneless/taskbar.ini`.

Advanced tab buttons:
- Add... writes `~/.local/share/applications/paneless-shortcut-*.desktop`.
- Remove... deletes our own shortcuts, or hides system entries with a per-user NoDisplay copy.
- Advanced... opens `~/.local/share/applications` in Explorer.
- Clear purges GTK recent files and `~/.config/paneless/run-mru`.

## Search engine (light on the CPU)
- The worker thread runs at nice +10 with the idle I/O class (per-thread ioprio_set).
- It walks with `os.scandir` and does not follow symlinks. Pseudo file systems (/proc, /sys, tmpfs, squashfs, gvfs fuse) are skipped.
- Win2K name rules: `;` or `,` separates several names, and a name without wildcards matches anywhere in the filename.
- Whole-disk name searches ask plocate first, verify each hit with lstat, then walk the home folder live so today's files are found too.
- "Containing text" reads at most 64 MiB per file (`PANELESS_SEARCH_CONTENT_CAP`) and matches UTF-8 and UTF-16LE, ignoring case unless Case sensitive is ticked.
- Results reach the UI in batches every 150 ms. Stop Search / Esc cancels within about one file.
- Search Options: Date (modified/created/accessed; last N months/days/between), Type, Size, Advanced
  (subfolders, case sensitive). It honours Folder Options `show_hidden`.

## Explorer coordination
explorer/ has no embeddable pane API, so the Search Assistant runs as its own window. It reuses explorer's
`chrome.py`, `w2kdraw.py` and `shellns.py` (rebar, toolbar buttons, Address bar, status bar, Win2K path/type/size formats), so it looks identical.

## QA (Xvfb + marco + PANELESS theme from the build tree; `tools/xrun.sh`)
| Compare | Ref |
|---|---|
| screenshots/compare-search-empty.png | guidebookgallery Search Results |
| screenshots/compare-search-results.png | Sams 09fig06 |
| screenshots/compare-search-options.png | MS cc938905 (Search Options expanded) |
| screenshots/compare-folderoptions-general.png | Sams 08fig04 |
| screenshots/compare-folderoptions-view.png | learnwebcoding native 386x468 |
| screenshots/compare-taskbar-general.png | Sams 20fig08 |

No reference screenshot was found for these, so they have ours-only shots: `ours-taskbar-advanced.png`, `ours-folderoptions-filetypes-offline.png`,
`ours-openwith.png`, `ours-startmenu-smallicons.png` (patched Start menu), and the 2x checks `ours-*-2x.png`.

## Known gaps
- marco has no "?" (context help) caption button on the property sheets.
- Folder Options is 388x472 against the real 386x468. The check boxes in the Advanced settings list use the theme's flat indicator, not Win2K's 3-D 13 px box.
- Search pane: the "customize" (book) button next to New is missing, and the Indexing Service link only shows a message.
  Results have no Relevance values (the column is always empty, as in Win2K without the Indexing Service).
- Search > "Files or Folders" in the pane is greyed (same as Win2K). Computers opens network:///. People opens Thunderbird's address book.
- Taskbar:
  - Use Personalized Menus and "Scroll the Programs menu" are stored but not applied (GTK menus always scroll).
  - Expand Printers/Network show a one-item submenu, not the printer or connection list.
  - In small-icon mode, the main Start menu uses theme 16 px icons, not 16 px versions of the bundled Win2K bitmaps.
- xfce4-panel's own right-click "Panel > Panel Preferences..." cannot be redirected without patching the panel binary.
  Start > Settings > Taskbar & Start Menu... is the Win2K route.
- Desktop Properties depends on xfdesktop running `xfdesktop-settings` from PATH (true for 4.20). If a later
  xfdesktop uses an absolute path, the stock settings dialog opens instead.
- Offline Files tab is greyed (no CSC equivalent).
