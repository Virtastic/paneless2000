# Round 27, part apps

Files are in their own folders already (`linuxapps/`, `oedialogs/` with its copy in `rootfs/`). Nothing to patch.

- `linuxapps/`: both modules (`paneless-gtk3app.c`, `paneless-gtk4app.c`) and their prebuilt `.so` (built in the release 23 test machine), style sheets, texts (`tools/build_l10n.py`), pictures (`tools/mk-app-icons.py`), Document Scanner's windows (`tools/mk-scan-ui.py`), toolbar of the viewer, `launch`, new link `usr/local/bin/xfburn`, schema override `97_paneless-viewer`.
- `oedialogs/.../modules/62-wabstart.sys.mjs`: `.ics` and `.vcf` on the command line. `dialogs/port.mjs` `calendar()`: the wizard. The calendar store waits for the main window, so `addItems()` resolves `MailGlue.resolveAfterStartUp` when there is none: check this after a new Thunderbird. Items that exist already are never changed.
- An error bar of Atril becomes a message box in `viewer()`/`tell()`; the bar itself is closed by its own response, so the program's state stays right.
- Everything drawn by our module is off with `PANELESS_REAL_APPS=1`.

Not tested: a real scanner or recorder, authorize and driver windows of Document Scanner, an .ics with a mail account set up, an .ics from a message, a file with thousands of appointments, an .epub.

Afterwards, main session (tested on an installed release 23 with everything of round 27): `branding/` the About module gives the box a window
(`gtk_widget_realize`), or `gtk_show_about_dialog()` ends the program (seen with the old module: segmentation fault); names in `winver`, `xfburn.desktop`
and `engrampa.desktop`; `combos/` `paneless-combos.css`: a pressed list button of a GTK 4 program was 23 instead of 21 px high (`padding: 0` was missing).
