# Round 24, part `office-shared`

## Files (whole, under `rootfs/<part>/`)
New, only copy (`O` = `office/rootfs/usr/lib/paneless/office-options/`, `E` = `office/rootfs/usr/lib/libreoffice/share/extensions/paneless-office/`):
- `O`: sharedboxes.py, spellboxes.py, autoboxes.py, linkboxes.py, macroboxes.py, docboxes.py, objectboxes.py
- `E`pythonpath/: paneless_shared.py, paneless_spell.py, paneless_autocorrect.py, paneless_link.py, paneless_macros.py, paneless_docs.py, paneless_objects.py, paneless_readonly.py
- `office/rootfs/usr/lib/libreoffice/share/registry/paneless-shared.xcd`: LibreOffice's read-only bar off, nothing else
- `office/tools/icons/scheme.py` and four `images_office2000{white,green}{,_svg}.zip` with their links in `usr/lib/libreoffice/share/config/`
- `officedlg/.../save-failed.h`, `office/tests/shared.py`

Changed (patches in `patches/`, against the project of 28 Dec with `word`, `ppt-format` and `excel-cells`; merge three ways):
- `O`boxes.py: `sharedboxes` in `BOXES`, `BLACK = INK`, `letters()` (a letter chooses in a list)
- `O`window.py: colours of the scheme, reads every line that is there, `read_line()`, the program ends with its box
- `E`paneless_titles.py: `Shared?` commands, read-only files
- `O`wordboxes.py: the chosen colour in a color box is the scheme's; `NAVY` stays fixed on purpose, `wordformat.py` compares with it
- `E`pythonpath/paneless_status.py: `busy`
- `office/rootfs/usr/local/bin/paneless-office`: button pictures by scheme
- `officedlg/...`: paneless-officedlg.c, sheet-tabs.h. The delivered `.so` is built from them: build it again with `officedlg/tools/make-module.sh` after merging.
  By mistake I ran the project's own `make-module.sh` once: the project's `.so` was built again there from its unchanged sources (sha256 0a10741a..., in the repository copy 207693fd...).
  The delivered one replaces it; to go back without my part, take it from the repository copy.

`description.xml` is 1.7, as in the project.

## Order
After `word`, `ppt-format`, `excel-cells`. `MAP-ROWS.tsv` is for `recount.py`. Whoever adds pictures to `images_office2000.zip` or `images_office2000_svg.zip` must run `office/tools/icons/scheme.py` afterwards.

## Menus of other parts (not changed here)
These boxes exist and need their row:
- Word, Tools > Language > Set Language: `paneless.office:Shared?Language`, "~Set Language..."
- Word, Tools > Track Changes > Highlight Changes: `paneless.office:Shared?HighlightChanges`, "~Highlight Changes..."
- Word, Insert > AutoText > AutoText: `paneless.office:Shared?AutoText`, "AutoTe~xt..."
- PowerPoint, Tools > Language: `paneless.office:Shared?Language`, "~Language..."

All other boxes open from the present menus, keys and right clicks: `paneless_shared.py` takes over LibreOffice's commands (table at its top).

`docs/limits.md`, line "Colour schemes": the last sentence (black strokes in High Contrast Black) is no longer true. New: Word, Excel and PowerPoint follow after you start them again.

## Test after merging
In a throw-away machine, for each program a new Office:
`paneless-office winword --writer --norestore --accept='pipe,name=probe;urp'` (excel --calc, powerpoint --impress), then `python3 office/tests/shared.py STEP...`:
- all: `spelling zoom autocorrect hyperlink macros properties objects readonly`
- Word: `autotext language paste changes protect links`; Excel: `links tracking sheets`; PowerPoint: `language paste`

Without a step it runs them all (three to five minutes for each program). Also `office/tests/word.py` and `boxes.py`, because `window.py` and `boxes.py` changed.
By hand: Excel's sheet tabs at 2x; High Contrast Black; saving on a full disk (tmpfs filled with dd); the save question.

## On an updated machine
Nothing to convert, no new package. Office must be started anew. A box that is open during the update keeps its old files until it is closed.
The button ids of the save question are unchanged.
