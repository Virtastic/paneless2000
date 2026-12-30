# ppt-show: PowerPoint's Slide Show, Insert, View, Edit and File menus, and the running show

Based on the project of Dec 28 with `ppt-format` and `office-shared` merged. `qa/tools/merge-part.py qa/round24/ppt-show` runs without a conflict on it.
`patches/0001-shared-files.patch` holds the same changes of shared text files (`patch -p1` in the project folder).

## New files (all below `office/`)
- `rootfs/usr/lib/paneless/office-options/showboxes.py`: all windows (classes `Ppt...`)
- `.../paneless-office/pythonpath/`: `paneless_ppt.py` (Office side of the boxes, `take()`, `command()`, `state()`), `paneless_show.py` (running show, rehearsal),
  `paneless_pptprint.py` (print), `paneless_pptinsert.py` (Finder, Outline, Insert ClipArt, media, Record, Action Buttons, Write-Up, Preview, Arrange)
- `rootfs/usr/share/paneless/media/office/*.wav` (12), made by `tools/make-pptsounds.py`
- `tests/ppt-show.py`

## Changed shared files (few lines each)
- `boxes.py`: two lines before `run(...)`, apart from the `BOXES` line that other parts change
- `paneless_customize.py`: `SHOW_COMMANDS`, its hook in `Instead`, `no_sidebar()` in `watch()`; `paneless_titles.py`: `paneless.office:Show?...`
- `paneless_options.py`, `pages.py`: the three Slide show ticks of Options > View now do something (`~/.config/paneless/powerpoint.ini`, section `show`)
- `office-ppt` simpress `menubar.xml` (with ppt-format's lines and office-shared's Language), `popupmenu/page.xml`, `pagepane.xml`, `pagepanemaster.xml`; StartModule `menubar.xml` = the output of `office/tools/make-startmodule.py` (run it again if a menu changes)
- `sd.mo` in `office-ppt` AND `officedlg` (binary; officedlg's is installed last): one new text, context `STR_PRES_SOFTEND`,
  "Click to exit presentation..." -> "End of slide show, click to exit.". If another part changes sd.mo, add this one entry with msgunfmt/msgfmt.
  `officedlg/tools/make-strings.py` has to know it before it is run again, or it is lost.

## Names used from ppt-format (`pptformatboxes.py`)
`PptLayout` (`area`, `one`, `more`, `draw_name`, `look`), `LAYOUTS`, `startup()`, `push()`, `self.paint`, `self.grid` (`.at`, `.cells`), `self.box_`, `self.data['now']`.
Without that file New Slide inserts a Bulleted List without asking. Tested with the merged file.
Both `.uno:InsertPage` and `.uno:InsertSlide` are taken, so `make-xcd.py` stays as it is (Ctrl+M = `.uno:InsertPage`).

## After merging
1. In a machine, PowerPoint started with `--accept=pipe,name=probe;urp;`, an empty presentation, as the user: `ppt-show.py` with
   `more find cancel transition animation preset action`, `shows setup header page date table find`, `newslide insert clips print file`, `sorter show`
   (run together in one session without closing PowerPoint: 139 checks, 115 different ones, all "ok"; the last check of each run is that no window left a crash report in `/var/crash`).
2. Letters: the Format menu's are ppt-format's. No source of PowerPoint 2000 was found for them; a list for PowerPoint 2003 has the same E, R, K and F.

## Never do this
- **Never set `Presentation.CustomShow` to a name that does not exist, not even ""**, and never remove the chosen show: LibreOffice reads past its list at the
  next save and dies, the presentation is lost. `choose_show(doc, name)` in `paneless_ppt.py` does it safely.
- The sidebar came from `.uno:Gallery` (Clip Art in the menu and both toolbars, Movie from Gallery); LibreOffice then remembers it for every later window. All
  its commands are taken now (`SIDEBAR` in `paneless_ppt.py`). `.uno:Sidebar` passes only while one is open, because `setVisible(False)` goes that way.

## Known limits
- `.ppt` loses "play when clicked" of a sound or movie; the speed of a transition survives as slow/medium/fast.
- LibreOffice's own printing ignores handouts, notes and outline: these go to the printer as our own PDF through `lp`.
- The arrow beside the toolbar button New Slide is LibreOffice's; PowerPoint 2000 has none.

## Outside this part
- **Word, Excel and charts have `.uno:Gallery` too (Clip Art): there it still opens the sidebar**, for good. `PptClips` could serve them: pictures go in through `.uno:InsertGraphic`.
- F1 / Help of PowerPoint opens pages named "LibreOffice 26.2 Help" in Internet Explorer.
- `paneless-filedlg` writes a crash report (BrokenPipeError, line 132) when Office ends while its window is open.

## Pictures
`clipart.png` (1x, High Contrast Black, 2x), `windows-1x.png`, `windows-2x.png`, `windows-contrast.png` (High Contrast Black, with office-shared's `window.py`), `show-1x.png`: ours only. `compare-newslide.png`: beside
`office-ppt/refs/csun-new-slide.gif`. The other side-by-sides hold downloaded pictures and therefore stay in the scratch folder, `r24-ppt-show/compare/`.
