# ppt-format: the boxes of PowerPoint's Format menu, and Symbol

## Files (`python3 -I qa/tools/merge-part.py qa/round24/ppt-format --write`)
New: `office-options/pptformatboxes.py` (windows), `pythonpath/paneless_pptformat.py` (Office's side), `office/tests/ppt-format.py`.
Changed, only registering lines:
- `office-options/boxes.py`: loads `pptformatboxes`; `BLACK` is now the colour scheme's text colour (`color('WindowText', 255)`), black in Windows
  Standard. Before, every painted text in Word's and Excel's boxes was black on black in High Contrast Black too.
- `paneless_customize.py`: seven more commands (Symbol and Table Properties are there from Word) in `COMMANDS`; `queryDispatch` asks `paneless_pptformat.take` as well.
- `paneless_titles.py`: `paneless.office:PptFormat?NAME`. `description.xml`: 1.7.

## For ppt-show (merged after this part)
`PptNewSlide` subclasses `PptLayout`. These names keep their meaning: `LAYOUTS`; `PptLayout.area`, `.one`, `.more`, `.draw_name`, `.look`;
`self.grid` (`.at`, `.cells`); `self.box_`; `self.paint`; `self.data['now']`; `startup()`, `push()`. None was changed. New Slide is not built here.

Format menu in `office-ppt/.../simpress/menubar/menubar.xml`, in this order (all `menu:style="text"` where today's line has it):
| Line | Command |
|---|---|
| ~Font... / ~Bullets and Numbering... / ~Alignment / Line ~Spacing... | unchanged |
| Chang~e Case... | `paneless.office:PptFormat?Case`, in place of the submenu |
| ~Replace Fonts... | `paneless.office:PptFormat?ReplaceFont` |
| separator, Slide ~Layout... | `paneless.office:PptFormat?Layout`, in place of the submenu |
| Slide ~Color Scheme... | unchanged |
| Bac~kground... | `paneless.office:PptFormat?Background` (today `.uno:SlideSetup`, which is Page Setup's) |
| Apply Design ~Template... | unchanged |
| separator, Colors and Li~nes... | `.uno:FormatArea`, unchanged |
| Aut~oShape... | `paneless.office:PptFormat?Object`, in place of Placeholder: names itself after what is selected |
The letters are not checked against an original file; keep today's where they differ.

Right-click menus (`popupmenu/`): in `page.xml`, `pagepane.xml`, `pagepanemaster.xml` Slide Layout and Background as above. `draw`, `line`, `curve`,
`connector`, `group`, `multiselect`, `graphic`, `media`, `oleobject`, `table`, `drawtext`, `outline` need no change: their commands are taken over.

## For office-shared (`office-options/window.py`)
Headings and tab names are painted with a fixed `(0, 0, 0)` (lines 104, 170, 175): invisible in High Contrast Black. Use `color('ButtonText', 255)`
from `paneless_scheme`. My tabs paint their names again themselves; the headings Fill, Line, Arrows and so on stay invisible until then.
For `word`: `NAVY` in `wordboxes.py` should be `color('Hilight', 255)` for the same reason.

## Test after merging
`office/tests/ppt-format.py [STEP ...]` as the user in a throw-away machine with a new PowerPoint. All steps take several minutes: run them in groups
(`cancel cancel2 names`, `font word spacing`, `bullets case replace layout symbol`, `back colors shape`, `picture table inside`, `fills rest`, `design saved`).
Then `office/tests/boxes.py` for Word and Excel, because `boxes.py`, `paneless_customize.py` and `paneless_titles.py` are shared.

## Rules that came out of it
- A label's letter must reach the list inside a scrolling frame, not the frame: `tie_letters()`. A plain text box ignores `WritingMode`: `TextWritingMode`.
- Never ask a table's cell for its paragraphs (`createEnumeration()`): LibreOffice ends. `each()` walks them with a cursor (`Part`).
- Copying all properties of a shape from another presentation ends LibreOffice; `LOOKS` lists those that are safe.
- Text that is being typed is not in the shape yet: `Words.leave()` closes it, `enter()` opens it again at the same place.
- Keys posted on Office's own thread wait until `reschedule()`.

## Installed machines
Files only, no package and no setting; the extension's version 1.7 makes installed profiles take the new one.
