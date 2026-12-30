# Round 11, frames
Measured on an installed release 6 with `tools/measure.py` against real pictures (guidebookgallery.org). Numbers: `TABLE.tsv`, sheets: `compare/` (before, now, real).

## A freeze in release 6 (found by the endurance test, fixed in patch 00)
Choosing Minimize in a window's own menu (Alt+Space, or a click on its icon) can stop the whole desktop: only the pointer moves, nothing answers any more.
- Cause: `libpaneless-effects.so` fades the chosen menu item in a thread with its own connection. cairo asks the X server about a new connection while it
  holds a lock; marco grabs the X server for the flying title bar and then needs that lock. Each waits for the other. Stack of both threads read in the frozen machine.
- Rare by itself: once in about 580 random actions at 2x, not at all in 804 at 1x. With `tools/slowx.c`, which makes the moment longer, the shipped module
  froze within 10 s in both runs (same two stacks), the new one minimized 51 of 51 times. The fade looks as before.
- Now the thread uses XRender only and never cairo. None of our other C modules starts a thread. Not caused by the new marco: release 6 has the same code.

## Closed
| Window | before | now | rest |
|---|---|---|---|
| Internet Explorer, about:blank | 16148 | 0 | - |
| Calculator | 1610 | 0 | - |
| Sound Recorder | 312 | 0 | - |
| Recycle Bin | 42 | 0 | - |
| Control Panel | 20252 | 0 per icon | one icon more (Automatic Updates of Service Pack 3) moves the others on |
| Help, Start Here | 46091 | 1 | corner of the red bar |
| My Computer | 4184 | contents | real machine has a floppy drive |
| Command Prompt | 393 | 371 | only text (title, year, prompt) |
| Search Results | 18939 | 1831 | grain of the scroll bar's groove and 1 px of its box, caret, 1 px of a letter |
| Names of desktop icons | 96 | 0 | - |
| WordPad | 990 | 706 | typed text, greyed Undo, ruler ends, 48 px line end above the format bar |

## What was wrong
- **Explorer's coloured toolbar pictures were tinted by hand.** All of them are now the CD's (browseui.dll 267/268, 278/279, 290/291), greyed ones built by
  comctl32's rule: 0 px different on eleven buttons. A pressed button's grain keeps 1 px off its frame; each band's frame laps 1 px over the lines around it.
- **Web view heading:** Pango spaces letters by the outline widths, Windows by the pixel letters' own. The picture above it was guessed behind the icon: put together from
  four real pictures now, no pixel contradicts.
- **Names under icons:** every line is centred in the name's own box, the odd half pixel dropped; a cut second line ends at the width of the longest line of the
  whole name ("Dial-up Co..." but "Modem ...", with the space). The dotted frame is a chequered pattern from its first corner.
- **Search:** pane 251 px, buttons 75 px, columns 120/120/60/60/120/180, one-part status bar until something is found, icon of shell32's group 134, Up leads to the Desktop.
- **Help:** start page from the CD's own help file, texts and pictures; toolbar from hhctrlui.dll; keyboard letters; a hole left by a closed menu is fixed.
- **Greyed Maximize and system menu:** see marco below.

## marco 1.26.2-4.1build1+paneless11 (1001 to 1011 unchanged, 1012 and 1013 new)
- 1012: a window that may be minimized but not maximized gets a greyed Maximize that answers nothing. 1013: a program may add entries to its own system menu
  (properties `_PANELESS_OWN_SYSTEM_MENU`, `_PANELESS_SYSTEM_MENU`); only the Command Prompt uses it: Edit, Defaults, Properties by Alt+Space.
- Endurance with random use (many windows, dialogs, "?", Alt+Tab, moving, resizing, shading, full screen, always on top, killed programs, titles from another machine):
  1x 22 min, 804 actions; 2x 20 min, 699 actions with 101 choices in the window menu (with patch 00). Same process, no crash, memory 47 to 53 MB.
  An earlier 2x run froze after 18 min: the fault above. Scripts and logs: `work/stress/`.
- Tried one by one at 1x and 2x: greyed Maximize (click, double click on the title, dragging), minimize and restore, "?" button, Alt+Tab (1 and 3 times, backwards, Esc, 120 fast rounds),
  always on top, no "(on ...)" behind the title of a sandboxed program, Alt+Space of the Command Prompt.
- **Recommended, together with patch 00 only.** Not tried: a real Flatpak, a second screen, the Pixelbook itself.

## xfdesktop4 4.20.1-1ubuntu2+paneless2 (3001 unchanged, 3002 new)
- 3002 touches only the drawing of names with two or more lines.
- Tried: dragging an icon (1x and 2x, stays where it is dropped); at 2x also Line Up Icons, F2 rename (box lies on the name), selected two-line name, right-click menus; no restart.

## At 2x (2400x1600; the test machine's screen reports 100 DPI, so `/etc/paneless/scale` = 2)
Every window was compared with its 1x picture doubled (`tools/twice.py`), pictures in `screenshots/2x-*`.
- 0 px: Calculator, Sound Recorder, Command Prompt, My Computer, Control Panel, Recycle Bin, Search Results (the web view heading was 488 to 730 px off, now drawn doubled).
- Help 72 px and WordPad 96 px (one stroke of the letter W in the 2x font lies one screen pixel off, plus the caret), Internet Explorer 532 px (caret; Back was enabled in the 1x picture).
- Volume Control 24 px.

## For others
- dialogs/tools: Pango's rounding (centred text, 1 px to the right on odd widths) also applies to every centred label of two lines in other GTK programs.
- dialogs: Explorer's `win_ellipsize` keeps the space before the dots now, as Windows does; boxes with their own copy of that function still drop it.
- Internet Explorer: Alt alone does not put the keyboard on the menu bar (Alt+letter does).
- Command Prompt: the menu of its taskbar button comes from the panel and lacks Edit, Defaults and Properties (animations/xfce4-panel).
- Command Prompt: its own menu shows the keyboard letters also when opened by mouse (GTK's habit).

## Not done
- WordPad's 48 px line end (one picture does not tell whether it is a rule); Search's scroll box (GTK rounds down where Windows rounds).
