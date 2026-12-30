# shortcuts: how to merge

Whole files, copied from the project on December 25 and edited. From the project root:

    cp -r --no-preserve=ownership qa/round13/shortcuts/rootfs-changes/. .

If one of the three changed files was edited in the project after December 25, 07:50, merge by hand instead.
No new package, sudoers line, polkit rule or service. The update takes the files by itself. Only `rootfs-changes/` belongs in the image.

| Module | File | What |
|---|---|---|
| cpl2 | `usr/lib/paneless/cpl2/w2ktree.py` (new) | the tree of comctl32: 16 px rows, 19 px per level, dotted lines, name-only selection, naming in place; for any window built with `w2kdlg` |
| cpl2 | `usr/share/paneless/cpl2/dlg/appwiz/`, `dlg/cleanmgr/`, `dlg/shell32/DIALOG_1079.txt`, `ico/cleanmgr-*` (new) | templates and texts of the CD, two icons |
| explorer | `usr/lib/paneless-explorer/newlink.py` | Create Shortcut (appwiz 200, 202) and its Browse window (shell32 1079) |
| shell2 | `usr/lib/paneless-shell2/smtree.py` | folder page of the wizard (appwiz 201) and Remove Shortcuts/Folders (appwiz 400) |
| systools | `usr/lib/paneless-systools/cleanmgr.py` | Disk Cleanup: drive choice (cleanmgr 116), progress (102, 106), main window with both pages (101, 110) |

Order: cpl2 first, the other three need `w2ktree.py` and the templates. `taskbar.py` stays as it is.

## Changed on purpose
- Disk Cleanup: what is scanned and deleted, the safety checks and the password question are the old code. OK is the default button now (Enter).
- Disk Cleanup > More Options: both "Clean up..." buttons asked for the password of "the Synaptic program list" (they looked for a program
  that never existed). They open Add/Remove Programs now: Windows Components Wizard, and the list of installed programs.
- New Folder on the wizard's folder page is named in the tree, not in a box of its own; Esc keeps "New Folder". The page also offers Desktop.
- Typing in the trees and in Disk Cleanup's list finds the row (keys module; needs `search_column`).

## Watch out
- `w2ktree.styles()` must run before the first window of a program that does not load `cpl.CSS` itself.
- `Tree.go()` scrolls only once the tree is on the screen; before that GTK does not know the row heights.
- Testing Disk Cleanup: start it from Start > Run. Started from a root shell it has no password window, and the package cache stays silently.

## Test after the build
1. Desktop > New > Shortcut: 468x345. Browse, choose a file, Next, Finish: the shortcut is there. Same from Explorer, File > New > Shortcut.
2. Taskbar and Start Menu Properties > Advanced > Add: Next shows the folder page with Programs chosen; New Folder, type a name, Finish.
3. Same page > Remove: that folder goes to the Recycle Bin after Yes; Programs and Startup keep Remove grey.
4. Start > Run > `cleanmgr`: 379x443. Tick Recycle Bin only, OK, Yes: only the Recycle Bin is empty afterwards.
5. Its More Options page: both buttons open Add/Remove Programs.
6. Once at 2x: every window exactly double.

`tools/`: `seed` (inside a test machine only, as root: test files named del-* and keep-*), `state` (what is left of them), `expect.py LIBDIR`
(what a version of cleanmgr.py finds, to compare old and new), `px.py` (a picture as letters).
