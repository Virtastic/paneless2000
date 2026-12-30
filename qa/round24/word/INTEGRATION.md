# Round 24, part `word`

## Files (whole, under `rootfs/<part>/`)
New, only copy: `office/rootfs/usr/lib/paneless/office-options/` wordformat.py, wordmore.py, wordlists.py, wordindex.py, wordmail.py;
`.../extensions/paneless-office/pythonpath/` paneless_wordformat.py, paneless_wordmore.py, paneless_wordlists.py, paneless_wordindex.py, paneless_wordmail.py; `office/tests/word.py`.

Changed, other parts change some of them too: merge, do not copy over.
- `office-options/boxes.py`: five `import word...` lines and their `vars(...)` in `BOXES`.
- `pythonpath/paneless_customize.py`: one block `COMMANDS += (...)` after the last one.
- `pythonpath/paneless_word.py`: `take()` looks into the new modules, class `Own` (Change Case, Caption, Background: commands without a box in LibreOffice), `Step`/`Locked`
  (nothing is locked while a step is undone; without it Undo crashed), Page Setup > Borders opens our box, and page borders count into the margins.
- `office-options/wordboxes.py`: one line, "automatic" in the preview of Font is BLACK.
- `office-word/.../menubar.xml`: Change Case... is one row, Background..., "~Recent Documents".
- `office-word/.../registry/paneless-word.xcd`: keys Alt+Ctrl+C R T . E - M F D. Of these M, E, D were not pressed.
- `description.xml`: 1.7, as in the project today.

`paneless_titles.py` is not delivered: nothing of mine is in it.

## Needs `office-shared`
1. **High Contrast Black**: its `BLACK = INK` in `boxes.py` and its `window.py`. Without them names of tabs, headings and previews of all boxes, round 21's too, are black on black.
   Seen with both laid over mine: readable (`compare-highcontrast-*.png`).
2. **Status bar, `paneless_status.py`: Word uses a whole core as long as cells of a table are chosen**, and boxes open after 3 to 15 s. Still so with the project's file of 28 Dec, 10:51
   (104 %; pointer in the text: 1 %). `refresh()` asks the pointer for its page, that reports a changed selection, that calls `soon()`, without end. Tried and good (idle, box after 0.5 s):
   - in class `Bar`: `busy = False`
   - in `soon()`: `if not self.pending and not self.dead and not self.busy:`
   - in `refresh()`: `self.busy = True` after `self.watch()`, `self.busy = False` after the try/except.
   See it: insert a table, choose four cells, run `top`.
3. `window.py`, `run()`: `told` reads with a buffered `readline()` from an io watch. If two answers arrive together the second waits for the next one. Read until nothing is left.
4. View buttons left of the horizontal scroll bar: need the C code of `officedlg/`.

## Test after merging
In a throw-away machine, new Word, no `~/.config/paneless/lists.json`:
`paneless-office winword --writer --norestore --accept='pipe,name=probe;urp'`, then `office/tests/word.py` (58 checks, about 3 minutes; steps can be named) and `office/tests/boxes.py`.
Then by hand: table with chosen cells, right click > Table Properties; High Contrast Black; Alt+F, U.

## On an updated machine
Nothing to convert, no new package. Word must be started anew. New user file, only after Customize in Bullets and Numbering: `~/.config/paneless/lists.json`.
A saved return address goes to Tools > Options > User Information.
