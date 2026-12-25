# Round 13: the small windows that are still laid out by hand

Goal as ever: indistinguishable from Windows 2000, 1:1 wherever possible, with the real Xubuntu behind it. Read the project's `CLAUDE.md` (Rules), `qa/round12/BRIEF.md` and `qa/round12/sheets/INTEGRATION.md` + `REPORT.md` first.
The project tree is the truth and equals release 12.

Rules
- Edit only your own folder `qa/round13/<area>/`. Deliver changed and new files as `rootfs-changes/MODULE/rootfs/PATH` (whole files, copied from the project and edited) and one `INTEGRATION.md`; the main session merges.
- Rebuild each window on `cpl2`'s `w2kdlg.py` from the CD's own dialog template: `qa/round12/sheets/tools/mkdlg.py FILE ID`, `mkstr.py` for texts. CD files: `<scratch>/inv`, `nt`, `infs`, `tm`, `net`, `drw`
  (`<scratch>` = /tmp/ment2k-scratch; read only; search there for the DLL/EXE you need, also compressed `*.DL_`). Never copy a CD program file into your folder: only templates as text and icons.
- Keep every function, message, keyboard shortcut and safety question a window has today. What the CD's window offers and ours cannot really do is greyed, never faked. Nothing about who is asked for a password changes: no new polkit or
  sudoers rules, no passwords on command lines or in logs. Texts go through `ment2k_words.plain()` as before. GtkMessageDialog buttons are added last one first.
- Measure: size of ours and of the template (dialog units at Tahoma 8: x*6/4, y*13/8, plus frame 3 and title 19+), at 1x and at 2x. If a real Windows 2000 picture exists on the web you may look at it (pictures only, no programs); otherwise the
  template is the reference. Open every window, use every button, Tab through it, Esc and Enter, at 1x; open it once at 2x.
- No sudo on this computer, no program downloads, no agents of your own. Don't touch VNC :5, /var/tmp/ment2k-build, `<scratch>/view*`, `<scratch>/peek`. Stop only what you started. If an action is refused, leave it and report it; don't work round it.

Machine (installed release 12, root console, user `test` logged on after its password in `<scratch>/testpw`, which you never print or put in a file)
    export W=/var/tmp/ment2k-winapps; cp --reflink=always $W/vm/base12.raw $W/vm/r13-AREA.raw; cp $W/vm/base12-vars.fd $W/vm/r13-AREA-vars.fd
    MEM=3072 update/tests/vm/t.sh r13-AREA start DISPLAY; ... up|key|type|click|dclick|rclick|move|pic|r 'CMD' SEC|off     (from the project folder; pictures in $W/shots/r13-AREA)
    files into it: put them in $W/serve13/AREA, inside: curl http://10.0.2.2:8160/AREA/FILE  (the server is running; `asuser` there runs a command as the logged-on user; put it at /tmp/n/asuser)
    2x: `MODE=2x` before `start`, and `echo 2 > /etc/ment2k/scale` inside, then log on again
At the end: `off`, delete only your own `r13-AREA.raw` by its literal path. Save as you go.

Deliver: `INTEGRATION.md` (files, order, what to test), `TABLE.tsv` (window, template, size before / now / original, what still differs), `compare/` pictures, and as your last message a summary of 25 lines at most, faults and untested points first.

## Areas
- **shortcuts** (display 51): Create Shortcut wizard and its Browse (`explorer` newlink.py; appwiz.cpl 200, shell32 1079), Remove Shortcuts (`startmenu` smedit.py, `shell2` smtree.py; appwiz 400), Disk Cleanup: drive choice, progress, main window
  (`systools` cleanmgr.py; cleanmgr.exe 101, 102, 106, 116).
- **admin** (display 52): Registry Editor's Find and its progress box, Event Viewer Find, the Service Control box, Set Password and New User (`admintools`, `toolsreal`; regedit.exe, els.dll, filemgmt.dll, localsec.dll), Signature Verification.
- **network** (display 53): Connection Status (LAN and Wi-Fi) and its Properties windows (`network` status.py, `shellfolders` tcpip.py; netshell.dll, netcfgx.dll, tcpipcfg.dll), Environment Variables column widths (sysdm.cpl 105, 42),
  `netid.py` must say something when the password question was cancelled (what Windows says for access denied), the taskbar button menu of a Command Prompt lacks Edit, Defaults and Properties (`taskbar3`/`cmd`): add them if the menu can really drive
  the console; report instead if that needs a rebuilt panel package.
