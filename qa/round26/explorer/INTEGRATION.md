# Round 26, explorer: files, types, summary, search

No new packages. No polkit action or helper changed (EFS keeps its own). `patches/*.patch` are against the project of 29 December, 12:25.

## Files
- `explorer`: shellns, explorer, fileops, efsui, exts, fileprops, docprops, model; new: scf, summary, summarypage; `usr/lib/paneless/efs.py`;
  new: `usr/share/mime/packages/paneless-win2k-types.xml`, `usr/share/applications/paneless-type-*.desktop` (8),
  `usr/share/paneless/cpl2/dlg/docprop2/{DIALOG_201,strings}.txt`, `dlg/shell32/DIALOG_1043.txt` (layout and texts of the CD).
- `shell2`: search, searchengine, folderoptions; new: searchtext. `cpl2`: themes. `cmd`: wincmd (`copy_file` keeps the Summary).
- `admintools`: snap_events (`eventvwr FILE.evt`), systemd (BOOT_STEPS), services.tsv. `linuxapps`: xfce-mimeapps.list. `shell3`: help topic search.htm.
- `deskmenu/paneless-exts.h`, `taskbar3/paneless-exts.h`: same table as exts.py. **Build the three libraries that include them again**
  (libpaneless-deskmenu.so, libpaneless-taskbar.so, libpaneless-toolbar.so); I built none.

## Order, other parts
Any order. Shared files, three-way merge tried on 29 December: wincmd (boot, dosbox), explorer.py (access, policy), model.py and shellns.py (policy),
search.py (access), services.tsv (cmd, print), snap_events.py (policy) merge clean. Two need a hand:
- `snap_events.py` with **consoles**: imports: keep `Gdk, GLib, Gtk` and `gi.require_version('Gdk', '3.0')`; `is_audit()` should use consoles' `evtfile.Log(path)`
  in place of `evtfile.read(path)`, the rest (`show_saved`, `main(*args)`) from here.
- `services.tsv` with consoles and policy: keep the lines of both.
`rundll32` and `control ports|panel|system|infrared|netware` are already in the **cmd** part (wintools, programs.txt): nothing here.

## What to test
1. My Network Places, a computer: Cut, Delete, Rename grey on a share; Delete key does nothing; files inside a share delete as before.
2. Delete a folder of many files, Cancel: it stops, the window closes, the rest is there.
3. Encrypt a file of another owner: Ignore / Retry / Cancel box, file unchanged.
4. Properties > Summary of a .doc, .jpg, .txt: change, Apply, open again; copy the file. Version page of a .dll.
5. Search > Containing text for a word in a .docx, .doc, .pdf.
6. Folder Options > View > Hide protected operating system files: question of shell32, then `C:\` shows lost+found and the like.
7. Double-click .ht .nfo .theme .fon .evt .bkf, Show Desktop.scf. `.vbe .jse .hta` still open Notepad.

## How to turn it on
Nothing to turn on. Search slow files: Search Options > Advanced Options. An indexer for words was not added.

## An updated machine
- The type database and desktop database are renewed by the update engine; file types chosen by the user win (tested with .bkf, .nfo, .theme).
- One visible change for who has "Show hidden files" on: hidden files that also carry System, desktop.ini, .hidden and the mounts in `C:\` stay out until
  "Hide protected operating system files" is cleared. That box was already ticked, and grey, before.
- A search of C: leaves out mounted folders of other computers unless "Search slow files" is ticked (searching such a folder itself always works).
- Running Explorer windows take the new code at the next logon.
