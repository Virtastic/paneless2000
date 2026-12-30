# Round 8, taskbar: Start menu, taskbar, toolbars, notification area

Tested in VMs from `final12.iso`: 1280x800 at 1x (panel +paneless4) and 2400x1600 at 2x (log on through the normal logon box; first +paneless4,
then the main session's +paneless5 with its panelmenus module and style sheet of 2026-12-23 19:00-19:27). Every row was done with real pointer and key events,
looked at in a screenshot, and checked by asking the system (window states, xfconf, files on disk) where there is something to ask.
"2x" = also done at 2x; the rest only at 1x.

Sources: **EX** = menus and strings in explorer.exe of the Windows 2000 CD (menu 209, strings 518, 705, 711); **BL** = browselc.dll (menus 256-258, 268, 269,
strings 12288-12291, 12387, 13056); **SH** = shell32.dll (menu 200, string 30352); **RK** = Resource Kit chapter 8 (cc938772, cc938776, cc938782);
**SM** = Sams, Windows 2000 Professional in 10 Minutes; **K** = my knowledge of the system, no document found.

## 1. Missing or wrong, now fixed

| Feature | Source | Before | Now | How tested |
|---|---|---|---|---|
| Panel (and any GTK3 program with menus) could freeze for good when a menu item was chosen | - | the fading selection opened a second X connection in a thread while GDK held the server | connection is opened in the main thread (`04-menu-deadlock.patch`) | backtrace of the frozen panel; 25 menus in a row at 2x, panel alive |
| Right click on an item in the Start menu | SH, K | started the program | Open, Send To, Cut, Copy, Create Shortcut, Delete, Rename, Sort by Name, Properties; also with the Menu key and Shift+F10; Esc goes back one step | each run; Delete with Yes and No, Rename, Send To > Desktop, Cut + Paste, Properties; files checked. Send To > Mail Recipient only seen |
| Drag inside the Start menu | RK, SM | nothing | insertion line, new order kept; into a folder; to the desktop, the Recycle Bin; Ctrl = copy; right drag asks; Esc cancels | files and stored order checked; 2x: reorder |
| File on the Start button | RK, SM | nothing | drop = shortcut at the top of the menu; hold = menu opens and takes it at the insertion line | 2x |
| Letters, underlines, Left, Esc by levels | K | letters did nothing, no underlines, Esc closed everything | work; underlines only when opened by keyboard | screenshots |
| Favorites, Documents | K | Favorites showed another program's bookmarks; .url extensions visible; no right-click menu | the real `Favorites` folder, extensions follow Folder Options, right-click menu | delete, rename; files checked |
| Re-sort (Taskbar Properties) | K | rebuilt the menu, kept the order | folders first, then A-Z, forgets the dragged order | 2x; stored order empty afterwards |
| "Always on top" off | K | did nothing (setting name of an older panel) | windows cover the taskbar; a click on it or the Start menu brings it up | `_NET_WM_STATE_BELOW`, work area 800 and 745 |
| Auto hide with Ctrl+Esc or the Windows key | K | menu opened outside the screen | taskbar comes up and stays while the menu is open | 2x |
| Taskbar to another edge | RK | not possible | drag an empty part; Start menu, volume box and work area follow | all four edges; 2x: left and back |
| Taskbar higher | RK | not possible | drag its edge, whole rows | 1-3 rows; 2x |
| Toolbars > Address, Links, Desktop, New Toolbar | BL, RK | greyed | real toolbars with chevron menu; Address opens paths, says "Cannot find ..." for others | typed `C:\WINNT` and nonsense; live folder contents |
| Folder dropped on the taskbar | RK | nothing | becomes a toolbar | 2x with +paneless5 |
| File dropped on a toolbar; toolbar item dragged out; its right-click menu | K | - | moved into the folder; copied out; menu | files checked; Delete, Rename, Properties of that menu only seen, not run |
| Menu of a toolbar's handle | BL | Quick Launch's handle showed the neighbour's menu | View, Show Text, Refresh, Open, Show Title, Close with Windows' question | 2x; order of the taskbar after Close and back checked |
| Ctrl+click on several buttons | EX 209 | Ctrl+click opened the taskbar's menu | buttons stay pressed; Cascade, Tile, Restore, Minimize, Close act only on them | window sizes and states; 2x: menu |
| File held over a taskbar button | EX 711 | nothing | window comes up after half a second, also from minimized, and takes the file; letting go on the button shows Windows' message | 2x: 6 of 6 back and forth, file moved into the folder |
| Taskbar buttons could be dragged into another order | K | yes | no, as in Windows 2000 | drag |
| Tooltip on a button whose text fits | K | shown | only when the text is cut off | hover |
| Notification area frame with more rows | K | one row high | full height | 2 rows, 2x |

## 2. Already right (tried, nothing changed)
Start by click and Ctrl+Esc, submenus on hover; window menu on a button; click on the active button minimizes, again restores (2x); Cascade/Tile/Minimize All and Undo; menus,
tooltips and double click of clock, volume, network; small icons, Show clock; Display Administrative Tools, Favorites, Logoff, Expand My Documents and
Control Panel seen in the menu; Expand Network and Printers only checked as stored; Taskbar Properties > Advanced and Clear (2x).

## 3. Still open, most useful first
1. **Esc during a drag** after a window came up over its taskbar button does not cancel: the raised window has the keyboard. Let go over the start place instead.
2. **Out of a toolbar or the Start menu to the desktop copies** where Windows moves (toolbar) - xfdesktop decides; the copy is the harmless side.
3. **Quick Launch's own handle menu**: Show Text, Refresh, Open, Show Title are grey. It consists of single panel buttons, not of a folder view.
4. **Always on top off**: clicking the window that is already active does not cover the taskbar again; activating another one does.
5. **Taskbar Properties > Add...** is one page (Windows: a wizard with pages and a folder choice); **Remove...** shows a flat list, not the folder tree.
6. **New Toolbar** takes folders, no Internet address. **Links** is empty because `Favorites\Links` is.
7. Not tried: "Use Personalized Menus" off, "Scroll the Programs menu", menu with more entries than the screen is high, dropping on the chevron, toolbars floating on the desktop
   (Windows can drag one off the taskbar; we cannot), two toolbars exchanged by dragging, touch and pen.
8. No side-by-side with real screenshots for the new parts: texts, order and grey items come from the CD's resources, spacing from the existing theme.
