# sheets: windows laid out by hand, page edge, Alt letters (round 12, December 24, 2026)

Base: the project tree at release 7. Tested on my own installed machine with real mouse and keyboard, at 1x (1280x800) and 2x (2400x1600).
Numbers per window: `TABLE.tsv`. How to merge: `INTEGRATION.md`. Pictures: `compare/`.

## Done
1. **System Properties** is built from the CD's templates: 410x461 like the real one (before 416x434). Against the one real picture (Network
   Identification) 15 pixels differ besides names, button states and underlined letters, all under that picture's watermark. Hardware and
   User Profiles match Microsoft's reduced figures by eye; General and Advanced are held against the templates only.
2. **Properties** of files, folders, shortcuts, several items and Recycle Bin items: template sizes. **Delete, replace, move and rename
   questions**: template sizes and the CD's own sentences; Confirm File Delete also agrees with a printed figure (InformIT 9.2).
   **Open With**, **Change Icon**, **Column Settings**, **Phone and Modem Options**: template sizes.
3. **Page edge**: GTK works out the style of a notebook's page while its tab row is still hidden, so the rule "has a tab row" is false at the
   first drawing and is not looked at again. The new rule uses a class that is there from the start. Before 4 of 40 windows had no edge;
   after 0 of 51 at 1x and 0 of 20 at 2x. It is in the theme, so it holds for every GTK 3 program.
4. **Alt letters** stay until the window closes, and a window opened with a key shows them from the start. Windows with a menu bar keep their way.

## Old faults found and repaired on the way
- Properties opened without an Explorer window (from the desktop): a new name was ignored. A rename dropped the hidden extension.
- Open With: the programs had no icons, and the description typed for an unknown type went nowhere. Both work now.
- Properties: "Opens with" for shortcuts is "Description", as in the original; sizes count up while they are added.

## Tested, asking the system itself
- System Properties: all buttons, rename with password (`/etc/hostname`), delete a profile (folder gone), "Yes" to the restart question restarts.
- Properties: Hidden, Read-only for a folder with and without its contents, Archive, rename, another program for a type, all fields of a shortcut.
- Questions: Yes, No, Yes to All, Cancel, Esc for delete, for good, replace file and folder, move and rename of read-only files, Undo.
- 18 other settings windows at 2x: opened and looked at once each, no fault seen. Their size was not compared with the time before.
- 1x and 2x give the same picture, dot by dot, except focus dots, title bar shading, one program icon and the letters "Wi" (below).

## Not tested
- Confirm Folder Move (1017), and the boxes for "cannot be moved to the Recycle Bin" (unchanged). A real modem in Phone and Modem Options.
- Delete a profile, rename the computer and the shortcut fields were done at 1x only. The patches were not tried in a built image.

## Changed on purpose
- User Profiles: the line "To create new user accounts, open Users and Passwords" is gone. The original page does not have it; the window
  opens from Control Panel as always. This is the one way in that a window had before and does not have now.
- User Profiles: sizes in KB in a narrow column, cut off with dots for large profiles, as the original's string and figure have it.
- A file copied alone onto another asks Yes / No; several ask Yes / Yes to All / No / Cancel.

## Still different, not rebuilt
- Create Shortcut and its Browse box, Disk Cleanup (26 px shorter than the template), Remove Shortcuts, Connection Status, Find in Registry
  Editor, Set Password / New User, Service Control, Event Viewer's Find, Backup, Signature Verification and others: last rows of `TABLE.tsv`.
  For many of them I only know that no template is used; sizes were not measured.
- Environment Variables has the right size, but its columns differ from Microsoft's figure 5-08 (Variable takes about a third there).

## Not proven
- Properties, replace and the other questions: no real picture found, only the template. The rule for the height of the delete box comes from
  one figure and is used for the read-only, for-good and folder forms too. The icon for "delete for good" is ours.

## For others
- fonts: at 2x "Wi" in MS Sans Serif stands one screen pixel closer than at 1x.
- cplreal `netid.py`: a password box closed with Cancel (exit 126) gives no message and leaves the window as it was.
- network: the wireless window has no original in Windows 2000; nothing to compare it with.

## Left on the disk
`/var/tmp/paneless-r11/sheets`: `disk.raw` is deleted; the small `vars.fd` and `run/` remain. No program of mine is running.
