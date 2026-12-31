# office (release 25): "Normal", comments, tracked changes, compare and merge

Everything lies in the project's own folders already; `description.xml` of the extension `paneless-office` is 2.0.
Below, `pythonpath/` is `office/rootfs/usr/lib/libreoffice/share/extensions/paneless-office/pythonpath/`, `office-options/` is `office/rootfs/usr/lib/paneless/office-options/`.

## 1. "Normal1"
- Cause: `Normal.ott` had a user style "Normal" on top of LibreOffice's "Standard". The Word formats write "Standard" as "Normal", so ours was renamed "Normal1".
- Now "Standard" itself is Word's Normal and is shown as "Normal" (`officedlg/tools/make-strings.py`, `sw.mo`; `office-word/tools/make-normal-ott.py`, `Normal.ott`). Rebuild both together.
- `pythonpath/paneless_normal.py` repairs documents saved by older releases when they are opened (called from `paneless_titles.py`), without marking them as modified.
- Left: a document with a changed Normal AND text in the default style keeps the second name (joining them would change its look). AutoText of older releases can show "Normal (user)" until the document is opened again.

## 2. Comments
- Word: `paneless_comments.py` (yellow mark, tip, Insert, Edit, Delete, View > Comments), `paneless_commentpane.py` (pane at the bottom). Excel: `paneless_notes.py`; Shift+F2 in `office-excel/.../paneless-excel.xcd`.
- Never use `setString` on the shape of an Excel note: LibreOffice then saves the old text in .ods.
- Left: Word's pane lies below the status bar (LibreOffice draws the bar inside its own area); no Insert Sound Object; answers to comments are text only; LibreOffice's text toolbar appears while an Excel comment is edited.

## 3. Accept or Reject Changes (Excel), Compare, Merge
- `paneless_xlchanges.py` + `SelectChanges`, `ExcelChanges` in `office-options/objectboxes.py`. LibreOffice tells the changes to nobody but its window Manage Changes, so that window is opened, hidden, read, and its buttons pressed. If it is not as expected it is shown instead.
- A cell changed more than once: one of its values is chosen, as Microsoft's help describes. No picture of that list was found: its wording is ours. So is "No changes were found with the specified properties."
- `paneless_compare.py`: file windows with Office's titles (Word's from KB 191030; Excel's "Select Files to Merge Into Current Workbook" is from memory), LibreOffice's list is closed afterwards.
- LibreOffice's merge puts the other copy's insertions in WITHOUT a mark. `mark()` gives them their mark with the other person's name and date; if a place cannot be found for certain, a box says so. Undo cannot take a merge back and older steps would hit wrong places, so the Undo list is emptied after a merge: Reject takes the text out.
- **Never load a second document with `Hidden=True` before a command that opens Manage Changes**: closing it leaves LibreOffice without an active window and Word dies. `additions()` uses a document without any window.
- Word's question about merging up to the first untracked change is not there: LibreOffice cannot merge in part. It says "Could not merge documents." and changes nothing.
- If Excel is killed while one of these boxes is open, LibreOffice's Manage Changes appears once at the next start.

## 4. Inside an opened chart: not changed
Excel's menus and boxes are done since rounds 21 and 24. In Word they are Excel's too, where Word 2000 has Microsoft Graph's: LibreOffice has one menu file for charts in all programs, and no source for Graph's menus was found.

## Tests (new Office each, one program at a time)
`office/tests/normal.py`, `comments.py`, `notes.py`, `xlchanges.py` (Excel, about two minutes), `compare.py` (Word and Excel); after a merge also `python3 -I office/tests/names.py`.

## Found on the way, not from this part
With release 24's own files these fail in the same way in the test machine (1280x800): `preview.py` for Excel, five mouse steps (click on Next, Zoom, the margin line), and `customize.py word free`, "its cross puts it away". Not looked into.
