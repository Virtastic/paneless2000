# Tools > Customize of Word, Excel and PowerPoint (round 21)

Office 2000's own Customize window (Toolbars, Commands, Options), with New Toolbar, Rename Toolbar, Reset Toolbar, the Modify Selection menu, the Button Editor and Word's
Customize Keyboard. Every control and its proof: `TABLE.tsv`. Pictures beside the originals: `compare-*.png` (references in `refs/`, for comparison only).

## 1. Merge

Everything in `rootfs/<package>/rootfs/` is the project's file of 2026-12-27 plus this work; copy it over `<package>/rootfs/`. On that day nothing else differed. Files:

| File | What |
|---|---|
| `office` extension `paneless-office`: `description.xml` | version **1.5** (or higher, if somebody raised it in the meantime) |
| `paneless_titles.py` | `paneless.office:Customize`, `paneless.office:AutoText?GROUP&NAME`, the interceptor for each new window |
| `pythonpath/paneless_customize.py` (new) | Office's side: toolbars, commands, pictures, keys, the marks and dragging on the toolbars |
| `pythonpath/paneless_options.py` | a click on Office while a window is open goes to `pressed()`; `INSERT` = 1285 (see 3) |
| `usr/lib/paneless/office-options/customize.py` (new, 755), `buttoneditor.py`, `descriptions.py` (new) | the windows |
| `usr/lib/paneless/office-options/window.py` | `Tabs.DROP` (names of the tabs 1 px lower in Customize) |
| `officedlg` `paneless-officedlg.c` + `.so` | `tip_keys()`: the shortcut stays in the tip when the option is on. Contains the changes of 2026-12-27 12:32 (`missing_file()`, the label hook in `on_hierarchy()`, text fields in `context_menu()`, `app_names[last_program()]` in `on_show()`); the `.so` is built from this file. If the source changes again: only `tip_keys()` and `&& !tip_keys ()` in `tip_text()` are ours |
| `animations` `paneless-effects-module.c` + `.so` | menus inside `soffice.bin` follow Office's own choice, new effect SLIDE |
| four `menubar.xml` (Word, Excel, PowerPoint, StartModule) | one line each: `.uno:ConfigureDialog` becomes `paneless.office:Customize` |

By hand, because these files make the menus again:
- `office-excel/src/gen_ui.py` line 177: `(".uno:ConfigureDialog", "~Customize...")` to `("paneless.office:Customize", "~Customize...")`.
- after that `office/tools/make-startmodule.py` (empty window). Any test that lists menu commands needs the new name.
- The `.so` files were built with `gcc -shared -fPIC -O2 -Wall` as in `so2.sh`, in `animations/tools/broot`.

`toolbar_rows()` in `paneless-officedlg.c` needs **no change**: it presses the original row, that row sends `.uno:ConfigureDialog`, and `Instead` in `paneless_customize.py`
(an `XDispatchProviderInterceptor`, one for each window) opens ours. The same catches every other way to the modern window. If our window cannot start, `original()` opens LibreOffice's.

After the merge: `tests/customize.py word|excel|powerpoint`, `tests/animation.py` (their first lines say how) and `office/tests/options.py`.

## 2. How it works
- As Tools > Options: a GTK 3 process of its own, JSON lines, Office waits. The window asks (`ask_*`), Office answers after it has done it; there is no OK and no Cancel, as in the original.
- Toolbars and menus: settings of the program's `UIConfigurationManager`, so they are the user's own files in the LibreOffice profile and an update does not touch them. Toolbars on and off: `LayoutManager`.
  Without a document: `com.sun.star.ui.WindowStateConfiguration`, never the configuration itself (LibreOffice keeps a copy in memory and overwrites it).
- `~/.config/paneless/office.ini`: `[menus] animation`, `[tips] shortcuts`, `[pictures]` (commands with a picture of the user's), `[repairs]`, `[keys]` (what a key did before its first change).
- Reset All in Customize Keyboard puts back `[keys]`: LibreOffice's `reset()` of the key table does nothing in 26.2 (`store()` and `reload()` after it neither). Keys somebody changed in LibreOffice's own window in an earlier release are not known there.
- Places of the buttons come from the accessibility tree of Office's window; the number of a child is its number in the settings.

## 3. Faults found on the way
- **Tools > Options > Edit > "Use the INS key for paste" in Word bound the Delete key** (1286) instead of Insert (1285), in every release since 18. Corrected in `paneless_options.py`. Every click on that box, on or off, left Delete with
  Paste or Overtype. `free_delete()` in `paneless_customize.py` takes that away again, once for every user, at the first document after the update (tried in the test machine, Delete deletes again).
- Menus of Word, Excel and PowerPoint faded in like Windows' own. Office 2000 comes with "(None)": that is now the default in the three programs. A visible change for every user.

- `Gtk.Image` in a menu item gets no room in our look (theme or a module, not looked for); the palette of Change Button Image draws its pictures itself.
- Seen, not touched: a click near the top of a page in Word shows LibreOffice's blue "Header (Default Page Style)" tag, a clear Linux element.

## 4. Tests
Release 20 image, `cust1`: `tests/customize.py` all steps for Word, Excel and PowerPoint at 1x; at 2x everything except the lists, Excel's and PowerPoint's Toolbars step and the restart.
After that `free_delete()`, the "?" texts and a correction of Modify Selection > Reset (a font or AutoText button lost its name) were added; then only these steps ran again, at 1x: Word ways, toolbars,
modify, keyboard, resets; Excel and PowerPoint commands, resets. `office/tests/options.py`: 52, 42 and 23 settings, 0 faults. `tests/animation.py`: right for (None), Slide and Unfold.
Not tried: a second open document window beside the one that is customized, a machine updated by the update package.

## 5. Left over
- "To add a command to a toolbar: select a category..." is not in the window: it is Office XP's and 2003's; none of the Office 2000 pictures has it. Excel 2000's Options page has no "Show shortcut keys in ScreenTips" either.
- A new toolbar is docked on a row of its own; the original lays it free beside the window.
- Commands go into a menu at its end only, not at a chosen place, and menus go onto the menu bar only, not onto toolbars.
- Shortcuts of two steps (Ctrl+K, 1) cannot be made: LibreOffice's key table has single keys only.
- A changed picture belongs to the command, not to the one button: it changes everywhere in that program.
- Change Button Image offers 24 pictures drawn for this, the original 42.
- Large icons: a command without a large picture stays small (Office 2000 simply doubled them).
- Save's tip and text are set by LibreOffice's own code for that button: no "(Ctrl+S)" in the tip, and a name given to Save is lost there.
- `office.ini` is read at each menu and tip; a program that is open takes the choice at once.
- Greyed: Menus show recently used commands first and its two companions, Attach..., Assign Hyperlink, Assign Macro....
