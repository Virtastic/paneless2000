# clipart-help: Clip Art in Word, Excel and charts, no sidebar, Office's Help windows

Based on the project of Dec 28 with `ppt-show` merged. `patches/0001-shared-files.patch` holds the changes of shared files.
No package is added. LibreOffice's help (`libreoffice-help-common`, `libreoffice-help-en-us`, about 32 MB installed) is in the image already.

## New files (below `office/`)
- `rootfs/.../pythonpath/ment2k_clips.py`: Clip Art for Word, Excel and charts; keeps the sidebar shut; repairs a remembered tiny Document Map (from the next start on)
- `rootfs/usr/lib/ment2k/office-help/officehelp.py`: the Help window. It loads `/usr/local/bin/ment2k-help` (everyday) as a module and builds on its `HelpWindow`:
  a change of that class has to be tried here too
- `rootfs/usr/lib/ment2k/office-help/bin/xdg-open`: first in the PATH of Office only. LibreOffice gives its help page to `xdg-open`; pages named `NewHelp<n>.html`
  go to our window, everything else to `/usr/bin/xdg-open`
- `rootfs/usr/share/ment2k/office-help/`: 359 topics, written by `tools/make-help.py` from `tools/helptext/` (change the text there, then run it)
- `rootfs/.../modules/smath/menubar/menubar.xml`, written by `tools/make-mathmenu.py` from LibreOffice's own file
- `tests/clipart-help.py`

## Changed shared files (few lines each)
- `ment2k_titles.py`: two lines. `ment2k_clips.watch()` has to stay the LAST `watch()`: the last one registered is asked first
- `ment2k_pptinsert.py`, `showboxes.py` (class `PptClips`): which pages, and the name of the program in messages
- `ment2k-office`: one line, PATH
- `ment2k-ppt.xcd`: New Slide without arrow. `ment2k-word.xcd`: pictures in the line of text, Document Map as a pane, equation without sidebar

## Together with excel-boxes
It binds F5 in Excel to Go To. The Help topic "Shortcut keys" says so already, so it is true only once excel-boxes is merged. Its own `watch()` goes before `ment2k_clips.watch()`.

## Where the texts come from
Own topics, written for what this Office does. The names and arguments of Excel's functions: `functions.json`, descriptions from LibreOffice (MPL 2.0).
Help in windows that are still LibreOffice's shows LibreOffice's article, with a line at its end that names the source and the licence. Nothing of Microsoft's help is included.

## Tests
As the user, each program newly started with `--accept='pipe,name=probe;urp'`: `clipart-help.py` (about a minute each). Steps are listed in its first lines.

## Never do this
In a chart, never take a shape away inside an Undo action: the whole program stops. `soon()` in `ment2k_clips.py` does it a moment later, with the Undo list locked.
