# Everything that moves in Windows 2000, and in ours

Measured 22 December 2026 in a virtual machine (trial5, 1280x800, 1x; then trial6, 2400x1600, 2x) by picture series: one
picture every 7 to 20 ms, unchanged ones dropped. "Before" is the trial image, "now" is with `animations/` installed.
Times of ours are what the pictures show; a virtual machine without graphics hardware is slower than the Pixelbook.

Sources of the real values: files of the Windows 2000 CD (`HIVEDEF.INF`, `win32k.sys`, `user32.dll`, `comctl32.dll`,
`explorer.exe`, `browseui.dll`, `shell32.dll`, `shdocvw.dll`, `plustab.dll`, the `.ani` pointers), read or disassembled, no guess
unless the row says so. No film of a real machine was available, so the film strips show ours only.

Result: **fixed** = was missing or wrong, now as measured; **right** = was right; **differs** = known difference that stays;
**not measured** = looked at in the code only, or not at all.

## Windows

| Motion | Real Windows 2000 | Ours, measured | Result |
|---|---|---|---|
| Minimize, restore | title bar (18 px, icon and text, no buttons) flies between window and taskbar button, 250 ms, the window changes at the end (`win32k.sys` DrawAnimatedRects, `MinAnimate` 1) | before: nothing, the window was simply gone. Now: 24 to 26 steps in about 250 ms; the window is untouched until the title bar has arrived | fixed (`strip-minimize-ours.png`) |
| Maximize, restore from maximized | the same flight between the two title bars | 26 steps in about 250 ms | fixed (`strip-maximize-ours.png`, `strip-unmaximize-ours.png`) |
| After maximize | program paints at once | 90 to 220 ms with half-painted contents in the virtual machine; it was so before | differs, not from here |
| At 2x | | before 2008 the title bar flew to the middle of the screen; now to the button | fixed (`strip-minimize-2x-ours.png`) |
| Win+M | every window's title bar flies | filmed with one window, flies | fixed |
| Click during the flight | not lost | Start clicked 90 ms after Minimize: menu opens. The flight ends at the first key or button | right |
| Moving a window, contents shown | window follows, arrow pointer | follows every step; the pointer was the four-way arrow, now the arrow stays. Old edges stay visible for 10 to 40 ms until the desktop paints (no compositor) | fixed / differs (`strip-drag-window-ours.png`) |
| Moving a window, contents off | grey frame as wide as the sizing border, every other pixel inverted | before: thin lines with a 3x3 grid inside. Now: 4 px pattern frame, nothing inside (width: from knowledge of the look, no source file) | fixed (`strip-drag-outline-ours.png`) |
| Taskbar button asks for attention | 3 flashes, 530 ms each (`ForegroundFlashCount`, caret time), colour of the active title bar without gradient, white text; stays coloured until the window is activated | before: did not flash, bold text only. Now: 3 flashes, 520 to 540 ms each, then stays #0A246A | fixed (`strip-taskbar-flash-ours.png`) |
| Alt+Tab, window opening and closing | no motion | none | right |

## Menus, tooltips, lists

| Motion | Real | Ours, measured | Result |
|---|---|---|---|
| Menu opens (all programs, desktop, Start menu, submenus) | fade, 175 ms, 10 ms steps, starts at 40 of 255: about 148 ms visible | before: in one step. Now: 9 to 13 steps in about 140 ms | fixed (`strip-menu-fade-ours.png`, `strip-start-fade-ours.png`, `strip-startsub-fade-ours.png`, `strip-desk-fade-ours.png`) |
| Moving along the menu bar with a menu open | next menu at once, no fade | at once | right |
| With "Scroll effect" chosen | slides, 165 ms | slides, about 165 ms, also the Start menu | fixed (`strip-menu-scroll-ours.png`) |
| Chosen item | its rectangle stays and fades out over the window, 350 ms (visible about 295) | before: nothing. Now: about 300 ms, drawn by a helper of its own, the command starts at once | fixed (`strip-selection-fade-ours.png`) |
| Submenu opens | 400 ms after the pointer rests (`MenuShowDelay`) | 400 ms, then fade | right |
| Personalized menus, expanding | the arrow at the end opens the menu to full length | not filmed | not measured |
| Tooltip appears | after 500 ms, fade 135 ms (visible about 114) | 533 ms, fade about 115 ms | fixed (`strip-tip-fade-ours.png`) |
| Tooltip goes away | after 10 x double-click time = 5 s, at any click or key; comes back only after the pointer has left | before: stayed for ever and came back. Now: 5.0 s; gone at a click; small movements do not bring it back; leaving and returning does. All GTK programs and the taskbar | fixed |
| Combo box list opens | slides down, 165 ms (`user32.dll` AnimateWindow) | before: in one step. Now: 12 steps in about 171 ms | fixed (`strip-combo-slide-ours.png`) |
| List box smooth scrolling | the list glides when a line is scrolled | GTK jumps by lines | differs (open) |
| Hot tracking | toolbar buttons rise under the pointer, no fade | the same, no fade | right |
| Balloon tips | appear with the tooltip fade | drawn by `filedlg/` and the message service, not filmed | not measured |
| Switched off in Display Properties, Effects | all of the above and the flying title bars off | "Use transition effects" off: menu in one step, no flight; Fade or Scroll take effect at once in running programs | fixed |

A second, very quick click (within 120 ms) on an item of a menu that has just opened is ignored by GTK with and without
this module. Windows 2000 would take it. Not changed.

## Desktop and pointers

| Motion | Real | Ours, measured | Result |
|---|---|---|---|
| Program starts | arrow with hourglass (`appstart.ani`, 10 frames), until the first window or 5 s | before: X11 wristwatch, or nothing for 16 programs. Now: the real frames with their real times; gone at the first window or after 5.1 s | fixed (`strip-starting-pointer-ours.png`) |
| Hourglass | `hourglas.ani`, 15 frames, turns | was a still picture; now the 15 real frames with their times, filmed at 2x in a test window | fixed (`strip-hourglass-2x-ours.png`) |
| Drag image of an icon | see-through icon follows the pointer | not filmed | not measured |
| Rubber band on the desktop | dotted rectangle follows | follows every step, no remains | right |
| Taskbar at rest | does not move | before: redrew itself in every frame for ever, invisible, about 10 % of a processor at 2x (unmodified trial6). Cause: `-gtk-scaled()` in the theme's taskbar rule. With patch 09: 0, picture identical to the pixel | fixed, **patch 09, not merged yet** |
| Focus rectangle | dotted, does not move | does not move | right |
| Text caret | 530 ms on, 530 ms off, for ever | 707 on, 354 off, stops (visible) after 10 s without a key. GTK has 2/3 and 1/3 built in; the stop saves battery | differs |
| Pointer shadow | on | not drawn (see `fonts/`) | differs |

## Programs

| Motion | Real | Ours, measured | Result |
|---|---|---|---|
| Flag in Explorer and Search | `browseui.dll` picture 306, 41 frames, 30 ms each, back to the first at the end | before: an invented waving flag. Now: the real frames, about 30 ms | fixed (`strip-explorer-throbber-ours.png`) |
| Flag in Windows Update | the same | before: invented, 80 ms. Now: the same file format and code as Explorer | fixed (`strip-winupdate-flag-ours.png`) |
| Flag in Internet Explorer and Outlook Express | the same, 30 ms | their picture files say 60 ms per frame, a guess of `iefonts/tools/make-ie5-art.py` | differs (open: 30 ms; the new artwork replaces them anyway) |
| Copy, move | `shell32.dll` clips 161 (26 frames), 160 (34 frames), 100 ms | before: three invented papers on an arc, 60 ms. Now: the real clips, about 100 ms | fixed (`strip-papers-copy-ours.png`) |
| Delete to the Recycle Bin | clip 162, 23 frames, 100 ms | now the real clip | fixed (`strip-papers-recycle-ours.png`) |
| Delete for good | clip 164, 24 frames, 100 ms | now the real clip | fixed |
| Empty Recycle Bin | clip 163: crumpled papers fly out of the bin and vanish, 24 frames, 100 ms | now the real clip | fixed (`strip-papers-empty-ours.png`) |
| Search for files | magnifying glass left of the title turns while searching (clip 151, 8 frames, 100 ms) | before: still. Now: moves, first frame at the end | fixed (`strip-search-glass-ours.png`) |
| Search for computers | clip 152, 8 frames, 100 ms | clip is included, our program has no search that takes time | not used |
| "Applying attributes", download, "Missing Shortcut" flashlight | clips 165, 256, 150 | clips are included (`w2kclip.py`), no window of ours uses them yet | open |
| Progress bars | blocks, 2/3 as wide as high, 2 px gap; none that run to and fro | blocks right. Wireless and Bluetooth had blocks running to and fro (Windows XP); now they fill up and start again | fixed (changed, not filmed: no radio in the virtual machine) |
| Network icon beside the clock | screens light up with traffic | lit during 2 s of traffic, dark again after it; steady instead of flickering, because every 500 ms step saw traffic | right |
| Mouse Properties, test area | jack-in-the-box opens and closes, 16 frames each | about 65 ms per frame, both ways | right (`strip-mouse-test-ours.png`) |
| Services start and stop bar | fills up | in the code: fills in 10 s | not measured |
| Disk Defragmenter, Disk Cleanup, Check Disk, Format, Backup | block bars that follow the work | in the code: follow the work; "Analyzing" of Defragmenter creeps to 95 % | not measured |
| Solitaire after a win | cards jump down, each leaves a trail | filmed at 2x: all cards jump and leave trails, a new picture every 20 to 100 ms in the virtual machine | right (speed on real hardware open) |
| Minesweeper face | changes while the button is held | changes at once when a button goes down and back when it comes up | right (the other faces: code only) |
| Outlook Express send/receive, Media Player, printers, Add/Remove Programs, wizards, Display Properties previews | | | not measured |
| Pinball | | | left out as told |

## Start and stop

| Motion | Real | Ours, measured | Result |
|---|---|---|---|
| Boot picture, squares and blue line | | rebuilt in `plymouth/` before; only read: 20 refreshes a second, 16 frames of the line | not measured |
| Logon, "Applying your personal settings", shutdown | still boxes, no motion | not filmed | not measured |
| Screen savers | | Mystify, Starfield, Pipes, Marquee filmed in a window at 2x: 13 to 20 new pictures a second, which is as fast as the camera was; Logon jumps. Built for 30 a second (Marquee 50) | move without a stop; exact speed not measured, the other savers not filmed |

## Cost when nothing moves

The effect module has no timer while no menu, tooltip or list is open; clips and flag stop when their window cannot be seen;
the taskbar's timer ends after the third flash. No compositor. Measured at 2x with nothing going on: desktop and window manager 0
in 10 s with the module loaded; the taskbar the same with and without the module (its own fault: see "Taskbar at rest").
