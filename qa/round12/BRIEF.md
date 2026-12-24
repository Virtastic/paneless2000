# Round 12: windows still laid out by hand

Goal as ever: indistinguishable from Windows 2000, 1:1 wherever possible, real Xubuntu behind it. `qa/round9/BRIEF.md`, `round10/BRIEF.md` and `round11/BRIEF.md` apply in full (no fakes, security rules, no sudo, no program
downloads, no agents of your own, edit only your own folder `qa/round12/<area>/`, measure as `qa/round10/look/tools` does). The project tree is the truth and equals release 7 (being built as
`/var/tmp/ment2k-build/vm/final19.iso`; until that file is complete, start `final18.iso` and copy the project's present files into the machine). Release 7 must not be disturbed: no writes outside your folder.
Installed machine: `<scratch>/vmslot.sh bash qa/round11/installed.sh <area> <VNC> [2x]` (release 6: copy the present files in). 1x AND 2x.

## Area sheets (VNC 64 installed, 74 live)
1. System Properties (`apps/rootfs/usr/local/bin/ment2k-cpl`, class SystemProperties, all five pages): 416x434 by hand, the original is 404x448. Rebuild it on `cpl2`'s `w2kdlg.py` from the dialog templates of the CD
   (`<scratch>/inv/x/sysdm.cpl`, `netid.dll`; `shell3/tools/dlgdump.py`, `qa/round11/dialogs/tools/mkdlg.py`), keeping every function it has today (identification, hardware, profiles, advanced, the question about a restart).
   Compare with a real picture (look for one on the web, pictures only); what has none is held against the template.
2. The same for every other window or property sheet that is still laid out by hand although the CD has a template for it: list them all first (ment2k-cpl and elsewhere), with size ours / original, then rebuild the most used ones.
3. Theme: in GTK 3 windows with tabs `notebook > stack:not(:only-child)` loses the page edge at random (about 1 opening in 6): find the cause, repair it for every program. After a tap on Alt the underlined letters stay
   visible until the window closes in Windows; ours only while Alt is held.
Deliver `patches/`, `rootfs/`, `INTEGRATION.md`, `TABLE.tsv`, `REPORT.md` (80 lines at most), `compare/`. Save as you go. Delete your own `disk.raw` at the end by its literal path; if refused, leave it and say so.
