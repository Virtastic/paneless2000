# filedlg: design

Goal: every "Open", "Save As", "Browse for Folder", "Print" and "Page Setup" a user meets on PANELESS is
the Windows 2000 common dialog (comdlg32 5.0 / shell32 SHBrowseForFolder), plus Win2K tooltips and tray
balloons.

## 1. One dialog implementation, three ways in

```
GTK3 app (GtkFileChooserDialog / GtkFileChooserNative / GtkPrintUnixDialog / GtkPageSetupUnixDialog)
   └─ libpaneless-filedlg.so (GTK3_MODULES) ──┐
GTK4 app (GDK_DEBUG=portals), Firefox snap,   │   spawns    /usr/local/lib/paneless/filedlg/paneless-filedlg
Flatpaks, Qt/LibreOffice using the portal     ├──────────►  (Python 3 + GTK3: opensave.py, browse.py,
   └─ xdg-desktop-portal ─► paneless-portal ────┘             printdlg.py), answer on stdout
scripts:  paneless-filedlg --mode open|save|folder|print|pagesetup ...
```

- **The dialogs** (`paneless_filedlg/`) are drawn, not themed. A Gtk.Fixed is laid out at the pixel coordinates
  measured on the real screenshots (see refs/SOURCES.md). The custom-drawn controls (CBS_DROPDOWNLIST combos, flat
  toolbar buttons, Places bar, group boxes, printer list, up/down control) reuse explorer's `w2kdraw`
  primitives. Folder views and the folder tree are explorer's own `ShellView` / `FolderTree` / `FolderModel` /
  `shellns`, imported from `/usr/lib/paneless-explorer`. Names, icons and the Look in hierarchy are therefore identical
  to Explorer: Desktop, My Documents, My Computer, Local Disk (C:), My Network Places, `C:\Documents and Settings\...`.
- **Why a separate helper process:**
  - A crash or exception in the Win2K dialog can never take the app down.
  - Every toolkit gets the same pixels.
  - The helper drops `GTK3_MODULES` from its own environment, so it never hooks itself.
  - The GTK3 module stays small C with no Python inside apps.

## 2. GTK3: a module, not `GTK_USE_PORTAL=1`

Considered:
- (a) Set `GTK_USE_PORTAL=1` globally and implement only a portal. Rejected:
  - It reroutes much more than file choosers (OpenURI, and in some versions app chooser and printing).
  - Hooking a portal into every unsandboxed GTK3 app changes link-opening behaviour session-wide.
  - Classic `GtkFileChooserDialog`, which most GTK3 apps use (Mousepad, Thunar's dialogs, GIMP, Inkscape,
    Geany...), never uses the portal at all. Only `GtkFileChooserNative` does.
- (b) A GTK3 module. Chosen. It catches both dialog classes and the print dialogs.

How the module works (`paneless-filedlg-module.c`, header-free like branding's and theme-fixes' modules):
- It overrides the `show` class handler of GtkFileChooserDialog, GtkPrintUnixDialog and GtkPageSetupUnixDialog.
  The GTK dialog is realized (GtkFileChooserNative needs a GdkWindow) but never mapped.
- It collects the dialog state: action, title, transient parent XID, multiple, overwrite confirmation, current
  folder and name, filters (`gtk_file_filter_to_gvariant`), current filter and accept label. For printing it takes
  the settings, has-selection and current page. For page setup it takes paper, orientation and margins.
- It runs the helper asynchronously, so the app's main loop keeps running and `gtk_dialog_run()` or response-signal
  code works unchanged.
- It applies the answer:
  - **Files:** the dialog's GtkFileChooser interface `get_files` / `get_current_folder` are wrapped to answer from
    per-dialog data, so `get_uri(s)`, `get_filename(s)`, `get_file(s)` and `get_current_folder` are exact and
    synchronous. This also works through GtkFileChooserNative's delegate. The selected filter is set with
    `gtk_file_chooser_set_filter`. The dialog's own template `response` handler (which asks the hidden
    GtkFileChooserWidget, whose selection is empty) is blocked while the accept response is emitted.
  - **Print:** the answer goes in through `gtk_print_unix_dialog_set_settings`. The module waits until GTK has
    selected the requested printer, then emits OK. GtkPrintOperation then applies copies, ranges, orientation,
    number-up etc. from the settings.
  - **Page setup:** a new GtkPageSetup (paper, orientation, margins in inches) is set and OK is emitted.
- Opt-out: `PANELESS_REAL_FILECHOOSER=1` per app or session. If the helper is missing, the stock dialog is used.

Verified in the harness with a Python GTK3 app (`tools/` + `$T/gtktest.py`): FileChooserDialog open, multi-open,
save, select-folder; FileChooserNative open; GtkPrintOperation to "Print to File" (a real PDF was written);
`gtk_print_run_page_setup_dialog` (A4/landscape/margins returned).

## 3. Portal backend (sandboxed apps, GTK4, Firefox)

- `paneless-portal` is a D-Bus-activated Python service named `org.freedesktop.impl.portal.desktop.paneless`.
- It implements `org.freedesktop.impl.portal.FileChooser` (OpenFile, SaveFile, SaveFiles, plus filters,
  current_filter, choices, current_folder/name/file, multiple, directory, accept_label) and
  `org.freedesktop.impl.portal.Print`:
  - PreparePrint returns settings, page-setup and a token.
  - Print sends the received fd to CUPS `lp -d <printer>` with copies/collate/orientation/number-up/ranges/
    InputSlot/MediaType/ColorModel. With Print to file, it writes the output-uri.
- Each request object implements `Request.Close`, which kills the helper.
- `/etc/xdg/xdg-desktop-portal/xfce-portals.conf` is Ubuntu's xfce file plus `FileChooser=paneless;gtk;` and
  `Print=paneless;gtk;`. gtk stays as the fallback.
- The service exits after 5 idle minutes.
- GTK4 apps are switched to the portal by `GDK_DEBUG=portals`, appended in the Xsession snippet. The Firefox snap
  uses the portal on its own; for a deb Firefox, set the pref `widget.use-xdg-desktop-portal.file-picker=1`.
- Verified with xdg-desktop-portal 1.21 under `dbus-run-session`:
  - OpenFile returned the uri and current_filter.
  - SaveFile returned the uri.
  - PreparePrint + Print with an fd wrote `out2.ps`.
  - A GTK4 `Gtk.FileDialog` with `GDK_DEBUG=portals` showed the Win2K Open dialog and got the uri back.

## 4. Fidelity notes

- **Open/Save As:**
  - Pixel-matched on the client area against guidebookgallery's win2000pro.png: AE diff about 0.9% at 6% fuzz,
    the rest is glyph rasterisation.
  - Places bar items are 83x52 with white labels on #808080. The selected item has a 1 px sunken edge.
  - List view by default; the View Menu offers Large Icons / Small Icons / List / Details / Thumbnails.
  - Toolbar bitmaps were cropped from the ref.
  - Win2K rules for messages and input:
    - "<file> already exists. Do you want to replace it?" (Yes/No), with the full Win path.
    - "File not found. Please verify the correct file name was given."
    - Typing `*.txt` filters the view; typing a folder navigates into it.
    - The extension is swapped when "Save as type" changes; Backspace goes up one level.
    - New Folder creates "New Folder (n)" and starts the rename.
  - MRU list for File name is stored in `~/.config/paneless/filedlg-mru.json`; History uses GtkRecentManager.
- **Browse for Folder:** an Explorer FolderTree with 16 px rows (SHBrowseForFolder's tree), Recycle Bin and
  Control Panel removed. OK is disabled on virtual folders (My Computer, My Network Places).
- **Print:**
  - General tab measured on the Resource Kit figure, within 1 px:
    - "Select Printer" list with Add Printer + CUPS printers (`lpstat`).
    - Status / Location / Comment.
    - Print to file (asks "Output File Name:" like Win2K).
    - Find Printer...
    - Page Range (All / Selection / Current Page / Pages + hint).
    - Number of copies with an up/down control.
    - Collate with the comdlg page-stack picture.
  - Layout tab: Orientation with the "A" page, Page Order, Pages Per Sheet, preview.
  - Paper/Quality tab: Paper Source and Media from `lpoptions -l`, Black & White / Color.
  - Like the real Win2K figure there is no Preferences button; Layout and Paper/Quality are tabs.
  - Print to file works even with no printer installed.
- **Page Setup:** WordPad/Notepad layout: preview with margins, Paper Size/Source, Orientation, Margins
  (inches), and Printer... (Win2K's small printer chooser).

## 5. Tooltips and balloons (from the fork)

- **Tooltips:** CSS only (`paneless-tooltips.css`, GTK3 + GTK4):
  - #FFFFE1 fill, a hard-coded #000000 1 px frame (theme-fixes changed `@border_dark` to #404040),
    square corners, no shadow.
  - GTK3's 6 px box margins are trimmed to the measured gaps: one line is 17 px, two lines are 30 px,
    like the ref.
  - The delay is GTK's fixed 500 ms, which equals Win2K's TTDT_INITIAL.
- **Balloons:** a replacement notification daemon (`paneless-balloon`), not an xfce4-notifyd theme.
  - notifyd draws a rectangular window and cannot draw a stem without a compositor.
  - The daemon draws the comctl32 balloon as an X shape mask (round rect + stem), filled with #FFFFE1
    and framed 1 px black.
  - One balloon at a time, with a queue.
  - Timeouts are 10–30 s, and the timer pauses on hover.
  - A click dismisses it and gives ActionInvoked "default".
  - No close X: TTS_CLOSE arrived with XP. It can be enabled with `PANELESS_BALLOON_CLOSE=1`.
  - The stem points 70 px left of the screen's right edge, at the bottom of the work area.
  - Fallback to xfce4-notifyd via `~/.config/paneless/balloon-off`.
