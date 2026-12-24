# Round 8, explorer: Explorer windows, desktop, files and folders, Open/Save windows, Recycle Bin

Tested in one VM from `final12.iso` at 1280x800, 1x, with the project's current Explorer, `dragicons/rootfs` and its xfdesktop package installed first.
Every "now" row was done with real pointer and key events, looked at in a screenshot, and checked on disk (folder contents, xfconf, mounts) where there is
something to ask. **Not done at 2x.** "Before" marked * was tried before the change; without * it was read in the code or seen in a half-way version.

Sources: **SH** = shell32.dll of the Windows 2000 CD (string, dialog and menu numbers); **AW** = appwiz.cpl; **REG** = shell32 REGINST;
**W3** = `explorer/refs/wh-win2000_03.png`; **K** = my knowledge of the system, no document found.

## 1. Missing or wrong, now fixed

| Feature | Source | Before | Now | How tested |
|---|---|---|---|---|
| **Dragging** | | | | |
| Drop into the Folders tree; drag a folder out of it | K | nothing happened * | works, target is marked, right button asks | files on disk |
| Closed tree folders open while hovering; list and tree scroll at the edge | K | no | yes | screenshots, drop into the opened folder |
| Alt+drag; Ctrl+Shift+drag of selected files | K | Alt moved the file *; Ctrl+Shift did nothing * | both make shortcuts | files on disk |
| Drop on a program or on a shortcut to one | K | no | opens the files with it; shortcut to a folder takes them in | program started |
| Drop on a USB stick nobody has opened yet | K | no | is made ready, then copied; Shift moves; Ctrl+Z | virtual USB stick, mount and files |
| Right-drag to another drive | K | "Move Here" always bold | "Copy Here" bold when the left button would copy | screenshot |
| Question after a drop stayed hidden behind the source window | K | yes | the window dropped on comes to the front | bin to folder with a name conflict |
| Mouse move after a double click that brought up a box (empty drive) started a drag | - | yes, next double click was lost | no | event trace, 3 of 3 |
| **Undo, clipboard, keys** | | | | |
| Undo wording and status text; several files = one step; four steps back | SH 4144-4152 | one wording for much of it | Undo Move/Copy/Rename/Delete, also on the desktop's menu | repeated Ctrl+Z, files on disk |
| Undo and cut/copied files after the last window closed | K | Explorer left and forgot | it stays while there is something to undo or paste | process and Ctrl+Z after 13 s |
| Cut icons pale in every window; Esc ends the cut | K | only in the window of the cut | all windows | screenshots |
| F2, Delete, Ctrl+C/X/V/Z, Alt+Enter and full menu in the Folders tree | SH | acted on the list or did nothing | act on the tree's folder | files on disk |
| Rename: changed extension, empty or forbidden name, read-only | SH 4123 and others | partly | Windows' messages | each once |
| Select All with hidden files | SH | nothing said | Windows' message | seen |
| **Details, tips, web view** | | | | |
| Sort arrow; double click on a divider; drag headings; right click, More..., Column Settings; Ctrl+Num+ | SH, W3 | widen and sort only | all work, stored per folder | still there after a restart |
| Extra columns (Attributes, Created, Accessed, Owner, Author, Title...) | SH 8976-8999 | none | real values | file and own sample .doc |
| Info tips, full text of names cut off | REG InfoTip | none | Type, Author, Title, Size; Folder Options switch works | hover, option on and off |
| Several items selected: count and sizes in the left pane | folder.htt | incomplete | as in folder.htt | screenshot |
| **Properties** | | | | |
| Several items | SH 1042 | boxes did nothing | total size, Multiple Types, grey ticks that apply | 3 files and a folder |
| Read-only and Hidden on folders, "Confirm Attribute Changes" | SH 1056 | not for folders | also subfolders and files; the folder itself stays usable | rights on disk, set and taken back |
| Item in the Recycle Bin | SH 1047 | ordinary page | Origin, Deleted, Created | seen |
| Shortcut key, Run (minimized, maximized), Change Icon, Comment | SH 1040, 1060 | greyed | work for program shortcuts; a key whose shortcut is gone is removed | Ctrl+Alt+J minimized, Ctrl+Alt+K maximized; key set and cleared in xfconf |
| **Send To, New, Create Shortcut** | | | | |
| Send To as a folder; put a shortcut there and it is in the menu; pictures | K | fixed list, no pictures | hidden folder `SendTo`, also from desktop and Open window | shortcut to a folder added, used, undone |
| USB sticks and diskette drives in Send To | K | no | yes, also when not opened yet and from the desktop | virtual USB stick |
| Pictures in the New menu | K | none | yes, desktop too | screenshots |
| Create Shortcut | AW 200, 202, 2003, 2012, 2027, 2060, 2072 | other wording, no files in Browse | the two pages, Browse with files, web address, not found, replace | each once |
| **Open and Save As** | | | | |
| Lists of "Look in", "Files of type", "File name" | - | **choosing did nothing, list stayed open** * (`Gtk.grab_add` does not exist here) | work with mouse and keys | current project code run beside it |
| Right click | SH 200, 215 | short menu | Explorer's menus incl. Send To, New, Properties | each branch opened |
| F2, F4, Delete, Shift+Delete, Ctrl+C/X/V/Z, Alt+Enter | K | missing | work; copy, close, paste in Explorer works | files on disk |
| Drag to and from Explorer, onto folders inside | K | no | both ways, with "Confirm File Replace" | files on disk |

## 2. Already right (tried, nothing changed)
Drag inside the list and to another window, Ctrl+drag, right-drag menu; Delete, Shift+Delete, Confirm File Replace; F3, F4, F5, F6, Backspace, Alt+Left/Right;
typing letters; F2 in the list; New > every entry; Paste Shortcut; Recycle Bin: Restore, Restore All, dragging out; "Insert disk"; access denied on C:\.

## 3. Open

- **Free icon positions and Auto Arrange inside Explorer windows**: icons always stand in rows. The main session listed this as not planned.
- **Customize This Folder**: still greyed. Not started.
- **Drive dragged from My Computer to the desktop**: nothing happens. This is on xfdesktop's side: it should accept the drop and call `LinkInto`.
- **Shortcuts to files and folders** are symbolic links and cannot store a key, icon, comment or window size; those fields stay greyed for them.
- **Shortcut key**: only Ctrl+Alt+key and similar combinations nothing else uses. The key of a shortcut moved to another folder than desktop or Start menu is lost.
- **Undo in an Open/Save window** knows only what was done in that window.
- **Esc in a submenu** closes the whole menu, and letters do not pick entries without an underlined letter. That is GTK in all programs;
  the taskbar area has a menu module that could be used here.
- **Desktop's Send To** takes up to about a second when a stick is plugged in and Explorer is not running, because Explorer is started to name it.
- **Not tested**: 2x; Browse in Change Icon with an .ico; icons inside .exe files; Ctrl+wheel showed no change (I found no source for what Windows 2000 does);
  Address bar completion; a real diskette drive; "Disk is not formatted" (that code only moved to another file).
- Info tips with the option off were checked in a short list only.
