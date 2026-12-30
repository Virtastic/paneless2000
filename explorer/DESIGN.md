# explorer/ design: why a dedicated Explorer, not a restyled Thunar

## Options considered
**(a) Restyle and patch Thunar** (GTK CSS, xfconf, custom actions, a source patch).
QA round 1 hit the limits of this. Each of these is hard-coded in Thunar or GTK and cannot be changed by
configuration:
- My Computer opened `/`.
- The title read "xubuntu – Thunar".
- Thunar's own toolbar layout, and its Go/Bookmarks menus.
- Bold tree labels with an empty expander, and full-row selection.
- A single-field status bar.
- The yellow Restore/Empty info bar.
- Selected labels disappearing when the window is unfocused.

Thunar also has no web-view pane, no Win2K "Standard Buttons" (text-right labels, Back/Views dropdowns, Move
To/Copy To), no Address bar with Go, no throbber, no dotted-line tree with +/- boxes, and no Win2K dialogs. Getting
all of that means a long-lived fork of a C codebase.

**(b) A dedicated Explorer in Python + GTK3 + GIO (chosen).**
- Every pixel of chrome is drawn with cairo against measurements taken from real Win2K screenshots.
- Files go through GIO, so gvfs `trash://`, `network://`, mounts and thumbnails come for free.
- Python + PyGObject are already in the image, and other PANELESS workstreams (accessories, admintools, apps)
  use the same stack, so maintenance stays consistent.
- Thunar stays installed, hidden, as the fallback: `paneless-explore` falls back to it when paneless-explorer is
  missing, and its own `org.xfce.Thunar` bus name stays active.

**(c) Wine explorer.exe.** Rejected: it is not the Win2K shell, it integrates poorly with the Linux desktop and
D-Bus, and it would put Wine in the default boot path, which is bad for Pixelbook battery and start-up time.

## Structure (`/usr/lib/paneless-explorer`)
- `w2kdraw.py`: the Win2K system colours (3DFACE d4d0c8, highlight 0a246a, info ffffe1, ...) and the comctl32
  edge styles (raised/sunken thin, field, button, etched, dotted focus).
- `chrome.py`: **reusable** widgets. A rebar with grips and etched edges; the Standard Buttons (bitmaps for hot,
  cold and disabled states, text-right labels, dropdown arrows); the flag throbber; the Address combo with Go;
  a 3-pane or simple status bar; the web-view pane (banner, Verdana title, 6699cc rule, info box, "See also"
  links, a 3-D drive pie with legend).
- `views.py`: the item view, drawn by hand, in Large Icons / Small Icons / List / Details / Thumbnails.
  - Win2K label wrapping (2 lines plus an ellipsis), a dotted focus rectangle, and a grey selection when the
    window is unfocused (the label never vanishes).
  - Rubber band selection, type-ahead, and a header with sort arrows.
  - The Folders tree (`FolderTree`): dotted lines, +/- boxes, and the Desktop > My Documents / My Computer /
    My Network Places / Recycle Bin hierarchy.
- `shellns.py`: the shell namespace.
  - Desktop, My Computer (drives by letter, then Control Panel), My Documents, My Network Places, Recycle
    Bin, Control Panel.
  - Win2K display names and paths (`C:\Documents and Settings\User\My Documents`).
  - The CLSID and alias parser.
- `model.py`: asynchronous GIO enumeration (`enumerate_children_async`, batches) and a file monitor for live
  updates.
- `fileops.py`: copy, move, link, delete and trash, running on a worker thread with a cancellable. It provides:
  - the "Copying..." / "Moving..." / "Deleting..." progress dialog: flying-paper animation, chunked comctl32
    progress bar, "N Seconds Remaining"; shown only after 400 ms, as in Win2K
  - "Confirm File Delete" / "Confirm Multiple File Delete" (Recycle Bin vs. Shift+Del permanent wording)
  - "Confirm File Replace"
  - Undo for move, copy, rename and trash
- `props.py`: the Properties dialog. General tab for files, folders, drives (the pie), multiple selections,
  Recycle Bin and My Computer.
- `explorer.py`: the window and the application.
  - Menus (File, Edit, View, Favorites, Tools, Help, each with Win2K items and status-bar help text).
  - Keyboard shortcuts (Backspace, Alt+Left/Right, F2, F3, F4, F5, F6, F11, Del, Shift+Del, Ctrl+A/C/X/V/Z,
    Alt+Enter, Ctrl+W, Tab).
  - Drag and drop (move within a volume, copy across volumes; Ctrl and Shift change the action), and the
    clipboard (shared with GTK apps via `x-special/gnome-copied-files`).
  - Back/Forward history with dropdowns.
  - Per-folder view memory.
  - The D-Bus services `org.freedesktop.FileManager1`, `org.xfce.FileManager` and `org.xfce.Trash`.

## Fidelity rules followed
- Everything was measured from real screenshots (`refs/`), never from memory. Examples: web-view pane width is
  0.333 of the client (0.353 for system folders), capped at 202 px; the rule sits 3 px under the title; info
  box text is inset 3,1; Details column widths are 120/96/120/108; status panes are 76/153 px; the Folders bar
  is 29 % of the window.
- The window title is the folder's display name only. The caption icon is the folder's icon.
- HiDPI: drawing is in logical pixels with `scale_factor` surfaces, so at 2x on the Pixelbook everything is crisp.
  Real Win2K at 200 % DPI left bitmaps unscaled (`refs/wp-win2000-scaling-200.png`); we render them sharp
  instead, as the project rules require.

## Known gaps
- Caption height (marco 17 px vs 18 px) and the "?" button on dialog captions belong to the WM/theme scope.
- No real capture was found online of the Confirm File Delete, Copying... and file Properties dialogs (see
  `refs/SOURCES.md`). Their compares use real Win2K dialogs of the same class.
- Fonts: Verdana Bold for the web-view title maps to DejaVu Sans Bold unless the fonts/ workstream ships Verdana.
- Search (toolbar, F3, Ctrl+E) launches shell2/'s `paneless-search` (catfish as fallback) instead of an in-window
  Search bar. History shows the history as a dropdown menu, not as a docked History bar. Favorites is a menu.
  The Folders bar is the only docked Explorer bar.
- F11 toggles plain full screen, not Win2K's auto-hiding toolbar ("theater") mode.
