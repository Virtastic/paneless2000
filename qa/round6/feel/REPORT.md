# Round 6, scan "feel": does it feel and run like Windows 2000 (final2.iso, VM, 2400x1600 at 2x)

"Seen" = in this image. All times come from a VM on a busy PC, not from the Pixelbook.

| Rank | How to reach it | What happens | Windows 2000 | Screenshot | File | Patch |
|---|---|---|---|---|---|---|
| A1 | Explorer, any folder with more files than fit; wheel, End, Page Down, type-ahead | Scroll bar and selection move, the icons do not: files below the first screen are never shown, and a click hits another file than the one drawn | Contents scroll | shots/A1-explorer-does-not-scroll.png | explorer/.../views.py | 01. Tested for the icon view (End, Page Up, arrow, page click, rubber band, click on a scrolled file). NOT tested: the Folders tree (same code, same added line) and Details view with many files. The two lines were already in the project at 15:51 |
| B1 | IE home page; any page with bold Tahoma or MS Sans Serif, at 2x | Bold letters are thin, only wider spaced (10-16 px). Verdana, Arial, Times, Courier are right | Bold is bold (real Tahoma Bold) | shots/B1-ie-bold-not-bold.png, shots/B1-font-test.png | Wine's tahomabd.ttf; outlines in PANELESS-Tahoma*-Bold.ttf | none. Fontconfig `embolden` tried: no help below 12 px and it spoils the 11 px strike. Way out: bold outlines in our own font files, or the CD's Tahoma installed like Verdana (main decides) |
| B2 | My Computer, Control Panel: links in the left pane | The underline runs through the bottom row of the letters | One empty row, then the line (branding/refs/gbg_system_managers_filemanager_win2000pro.png) | shots/B2-links-real-before-after.png (real, before, after) | explorer/.../chrome.py | withdrawn: the same formula is in the project since 16:08 (qa/round6/shell/patches/04-link-underline.patch). I tested that formula in the VM: "My Documents" has the same pixels as the real one. The second changed place (`_draw_markup`) was not looked at |
| C1 | Notepad (empty), Add/Remove Programs | A scroll bar with nothing to scroll shows a full-length box | Empty track, grey arrows (accessories/refs/wh-win2000_hyp.png) | shots/C1-empty-scrollbars-before-after.png | theme-fixes/.../paneless-fixes.css | 04, tested in Notepad and Add/Remove Programs; it acts on every GTK3 program |
| C2 | Alt+F4 on the desktop | Shut Down box after about 1.45 s (median of 8) | - | - | sounds/.../paneless-shutdown | 02, tested: about 1.2 s (median of 9). Runs scatter 1.1-1.7 s, so a small gain. Its GTK-missing fallback now only checks that the files exist |
| C3 | Calculator title bar | No greyed Maximize button | Greyed Maximize (accessories/refs/gbg-calculator.png) | - | marco | none (fidelity4 lists it) |
| C4 | Notepad, bottom right corner | No sizing grip | Grip (appsreal/refs/gbg-notepad.png) | - | Notepad | none |
| C5 | Quick Launch | Icon gaps 23 and 19 px, last icon tight to the separator | Even (branding/refs/wiki-win2k-desktop.png) | - | panel | none |
| C6 | cmd, Alt+Space | Plain window menu, no Edit / Defaults / Properties | Those entries (from memory) | - | marco grabs the key; already in cmd/INTEGRATION.md | none |
| C7 | Start menu, Programs open, Esc | Everything closes | One level closes (from memory) | - | paneless-startmenu | none |
| C8 | IE address bar | Address grey except the host | All black (from memory) | - | probably pref `browser.urlbar.formatting.enabled` | none, not tried |
| C9 | Explorer, Search button | Separate "Search Results" window | Search bar in the same window (from memory) | - | explorer | none |

Seen once, not explained: in one test run Word stayed an empty "Microsoft Office" frame for over 20 s, and in the same run one Word and one IE start
showed no window within 20 s (shots/seen-once-empty-word.png). Afterwards 6 Word and 4 IE starts in a row were all fine. Could be the load on the PC or my test keys.

## Speed (Enter in Run until the window is there and still; VM)
- Volume Control 1.0 s, Calculator 1.6, Task Manager 1.7, Notepad 1.9, Paint 2.0, Minesweeper 2.3, Control Panel 2.3, My Computer 2.4, Registry Editor 2.4,
  WordPad 2.9, Solitaire 3.0, cmd 3.1 (one run each; includes the end of the hourglass; something moves on the screen after about 0.5 s).
- Until the finished title shows: PowerPoint start box 1.4 s, Word 2.6-3.7, IE 3.0-3.5, Excel 3.4-3.5, Outlook Express about 7 (one run). Media Player: no valid time.
- Win key to Start menu 0.24-0.42 s.

## Load and stability
- Memory 1486 MB used 3 minutes after the start (live session), 1578 MB at 10 minutes.
- Idle, 40 s measured about 40 minutes after the start, no windows open: 98.5 % idle, none of our programs above 4 wake-ups/s (xfdesktop 3.95/s at 0.10 % CPU, nettray 1.3/s). No new processes.
- My Computer opened and closed 20 times: the resident Explorer process ends at 73 MB, Xorg, panel, desktop and marco did not grow.
- After closing Office, OE and IE none of their processes were left. Six picture loaders (glycin, about 7 MB each) stay with the desktop's own programs; three of them came after I replaced a theme file.
- Logs: 341 times marco "Tried to ping a window with CurrentTime" (cause not looked for; may come from my window tool); "NET_CLOSE_WINDOW without a timestamp" and the video time-outs come from the test set-up.

## Looked right at 2x
Desktop, taskbar, tray, tooltips, Start menu, title bars, 10 Control Panel applets, admin tools, Paint, games, WordPad, Media Player, CD Player, Shut Down box, IE and OE frames, Word,
Excel, PowerPoint start box; windows opened focused, none larger than the screen, nothing blurry.
Behaviour: F2, type-ahead, Delete, Shift+Del, Ctrl+Z also after a move, dragging (move; Ctrl = copy with "+"; Ctrl+Shift = shortcut with arrow; right button = menu), rubber band,
moving, resizing, double-click on title and title icon, Alt+Tab, Win+D/M/Shift+M, focus after closing and minimizing, copy from Notepad to WordPad, dropping a file on a changed Notepad (asks to save first).

## Not covered
Folders tree and long Details lists after patch 01; Wine's notepad (I called `paneless-wine` wrongly); logon and lock screen, screen savers, sounds, combo boxes, Open/Save; paste into cmd, Word, IE;
IE opened 20 times; idle load after a clean 10 minutes; several copies of a program; anything on the real Pixelbook.
