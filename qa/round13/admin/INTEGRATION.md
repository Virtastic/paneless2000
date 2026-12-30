# Round 13, area admin

Copy `rootfs-changes/MODULE/rootfs/` over the same place in the project. Whole files, made from release 12. No order needed, but
take all three modules together. No changes to polkit, sudoers, helpers or start scripts.

| File | What changed |
|---|---|
| cpl2 `usr/lib/paneless/cpl2/w2kdlg.py` | **Shared by every dialog.** (1) A 1 px line made as an etched *frame* (static styles 7-9) is drawn as a line, not as a black bar. (2) Drop-down boxes: Tab stops once, not twice; the blue field goes when the keyboard leaves; after the list closes the keyboard is in the field |
| admintools `.../tpl.py` | **Shared by the consoles.** Enter from a check box or list presses the button with the black frame, whatever its number, and never a greyed one |
| admintools `.../w2klist.py` | Centred columns (`Cell(centre=True)`, column alignment .5) |
| admintools `.../regedit.py` | Find (106), search box (109) |
| admintools `.../snap_events.py` | Find |
| admintools `.../snap_services.py` | Service Control (219) |
| admintools `.../sigverif.py` | Advanced as a property sheet, Results (104); loads the consoles' style (`w2kui.init_css`), which it never did |
| toolsreal `.../snap_users.py` | Set Password (5109), New User (1113) |
| admintools `usr/share/paneless/cpl2/dlg/` | new: regedit 106, 109; filemgmt 219; localsec 1113, 5109; sigverif 104 |
| admintools `usr/share/paneless/cpl2/ico/` | new: regedit-102-32.png and @2 |

If another area also changes `w2kdlg.py`, merge by hand: the lines are at the etched rule, in `list_only` and at `COMBOBOX`.

## Behaviour that is new (all from the CD's programs)
- Registry: Find keeps the last text and boxes (Cancel does not); Find Next is grey without a text or without Keys/Values/Data; the search goes on
  behind the selected value, so further hits in the same key are found; it looks at every key (the limit of 20,000 is gone); Cancel stops it.
- Event Viewer: at the end of the log it asks whether to go on at the other end; "Search failed, end of log reached"; wrong event ID is refused;
  what was looked for stays for each log until the program closes; one Find window for each log.
- Service Control: bar and times as in filemgmt.dll; Restart shows stop, then start; given up after 125 s (was 30).
- Set Password / New User: boxes are cleared after a wrong confirmation or an error and stay open; New User is empty again after Create.
  The note about the keyring has no room in the original box: it now comes after the change, with "The password has been changed."
- Results: the window manager gives owned windows no Maximize button, so this one has no owner. It comes to the front when the main window is clicked.

## To test after merging
1. Tab, arrows, F4/Alt+Down and mouse in drop-down boxes of other dialogs (Display, Regional Options, Printers): only Event Viewer was tried.
2. Other dialogs of the consoles: Enter from a check box.
3. New User, Set Password, a service restart: each must ask for the administrator's password.
4. Registry search with a big Wine/user registry: how long, and does Cancel answer at once.

Tools used in the test machine are in `tools/`, pictures in `compare/`.

## Added for release 14 (2026-12-25)
User Properties (localsec.dll 115, 120, 116), group Properties (121), New Group (1114), Service Properties > Log On (filemgmt.dll 212) and Stop/Restart
Other Services (215) come from the CD's templates; Select Users is the window of the Sharing pages (`aclui.pick(items=...)`, objsel.dll 101).
- Tried in an installed machine, with the password each time: group with a member made (Cancel first: everything typed stays), member removed, a user's
  full name and group changed with ONE question (`"do": "several"`, `"members"` in `"group-add"` of `paneless-lusrmgr-helper`; six malformed requests
  refused), Print Spooler restarted and stopped together with the service that needs it.
- Found on the way: a page's method called `remove` is Gtk's own (again): the first version removed nothing and said nothing.
- Stop Other Services lists services only; their sockets and paths stop too but have no name for people.
- Still made by hand: the Dependencies page (no template in filemgmt.dll).
