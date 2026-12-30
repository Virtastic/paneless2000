# whatsthis: the original Windows 2000 "What's This?" popup texts

helpbtn/ added the `?` button and the WinHelp-style popup. Before this folder, almost every control said "No Help topic
is associated with this item." Now the popups show the real Win2K text. The text is decoded from the WinHelp popup
topics on the Win2K CD. Each text is attached to the control that Win2K attaches it to, using the HELPINFO tables
(control ID → help context ID) that live inside the applets' own binaries. No text is written by hand. A control
with no real text still shows Win2K's own "No Help topic…" message.

## Coverage
These numbers come from the in-process audit (`tools/audit.py`, `data/audit/*.json`). It counts every interactive
control on every tab of the shipped windows under the Xvfb harness.

| Window | Controls | Real Win2K text | Win2K NO_HELP (no popup) | Missing |
|---|---|---|---|---|
| Display Properties (all 6 tabs) | 49 | 49 | 0 | 0 |
| Power Options (laptop layout, all tabs) | 26 | 24 | 1 | 1 (APM checkbox) |
| Date/Time | 13 | 12 | 1 (world map) | 0 |
| Accessibility Options | 25 | 25 | 0 | 0 |
| Regional Options | 59 | 59 | 0 | 0 |
| Mouse Properties (Buttons/Pointers/Motion/Hardware) | 23 | 22 | 0 | 1 (Customize list: Win2K maps it to 0, so it shows "No Help topic" there too) |
| Taskbar and Start Menu Properties | 14 | 13 | 0 | 1 (Start Menu Settings check list) |
| Folder Options (General/View/File Types/Offline Files) | 32 | 31 | 0 | 1 (View: Advanced settings tree) |
| Run | 4 | 4 | 0 | 0 |
| Drive Properties (General/Tools/Hardware/Sharing) | 13 | 11 | 0 | 2 (label field; "All disk drives" list) |
| File/Folder Properties | 7 | 6 | 0 | 1 (name field) |
| **Total** | **265** | **256 (96.6%)** | **2** | **7** |

- 30 of the 256 are the property-sheet frame buttons: 10 × Apply and 20 × OK/Cancel. See "OK/Cancel" under caveats.
  Without the frame buttons the count is 226 of 235.
- Across all 233 dialogs in the 14 binaries, `data/coverage-raw.json` lists 1302 of 2238 template controls with real
  text. Most of the rest are static labels, icons, and dialogs whose help is computed in code.

## What ships
- `rootfs/usr/share/paneless/whatsthis/` (292 KB) holds:
  - `<module>.json`, one per Win2K module: desk, plustab, deskperf, access, timedate, intl, main, powercfg,
    batmeter, shell32, explorer, sysdm, cscui, ntshrui, devmgr. Each file is keyed by dialog ID, then:
    - `c`: control ID → text. An empty string means Win2K NO_HELP. A list means the text has inline bitmaps.
    - `own`: caption → ID.
    - `assoc`: the caption of the label in front of a field → ID.
  - `propsheet.json`: OK/Cancel/Apply on property sheets.
  - `windows.json`: maps a PANELESS window title (plus tab) to the Win2K dialog(s), for windows that are not built from
    templates.
  - `img/*.bmp`: the WinHelp inline bitmaps (`{bmc bm0.bmp}`, the little `?` button in "Click ? at the top…").
- `rootfs/usr/lib/python3/dist-packages/paneless_whatsthis.py` provides `lookup(widget)`. It tries three things in order:
  1. **cpl2 template pages:** the exact Win2K control ID (`DlgPage.module/.dlg_id` plus `page.w`/`page.outer`).
  2. **Other windows:** `windows.json` picks the Win2K dialog by title, class and tab. The control is then matched by
     its caption, or for an entry, combo, list or slider by the label in front of it. Mnemonics, `&` and `...` are
     ignored. These windows are Taskbar, Folder Options, Edit File Type, Create New Extension, Run, Mouse, Drive
     Properties and File Properties.
  3. **Property-sheet frame:** OK/Cancel/Apply below a notebook.
- Patches (`patches/`, apply from the project root, both dry-run clean against the current tree):
  - `helpbtn-whatsthis.patch` changes `paneless_helpbtn.py`:
    - **Lookup order:** `set_help()`, then the real Win2K text, then the tooltip, then "No Help topic…". NO_HELP
      means no popup at all.
    - **Inline bitmaps:** drawn through Pango shape attributes, pixel-doubled at 2x.
    - **Popup metrics re-measured** against the real Win2K Mouse capture:
      - wrap width 245 (it was 300, which put "your screen." on the same line);
      - 15 px line pitch (WinHelp `\sl-235`);
      - text inset 18/5/9/7, which gives a 44 px box for 2 lines, the same as the capture;
      - the popup opens centred with its top just below the click, as both real captures show. Before, it opened
        above the click. It opens above only if there is no room below.
    - Everything is guarded by `try: import paneless_whatsthis`. Without this folder it behaves as before, apart from the
      metrics.
  - `cpl2-whatsthis.patch` adds one line to `w2kdlg.DlgPage`: `self.dlg_id = dlg_id`.

## Merge steps
```
patch -p1 < whatsthis/patches/helpbtn-whatsthis.patch
patch -p1 < whatsthis/patches/cpl2-whatsthis.patch
```
In `chroot-setup.sh`, after the helpbtn block:
```
log "whatsthis: original Win2K What's This? texts"
cp -a "$S/whatsthis/rootfs/." /
```
- No packages are needed. The module uses only GTK/GdkPixbuf/Pango, which are already present.
- Copy only `rootfs/`. `src/` is about 380 MB: the CD ISO and the extracted Microsoft binaries and .hlp files. It is
  only for rebuilding, so keep it out of the image and out of anything shared.

## How it was built (`tools/`)
- `extract.sh` does the whole rebuild:
  1. Downloads the CD from archive.org and checks its md5.
  2. Extracts 28 files with `7z`/`cabextract` and checks their sha256 against `src/cd-files.SHA256SUMS`.
  3. Builds helpdeco (GPL, github.com/pmachapman/helpdeco, compiled with gcc in a scratch dir, no sudo) and decodes
     every .hlp.
  4. Runs `build.py`.
- All Python runs with `-I`. Nothing from `src/` is ever executed: the PE files are only parsed as data.
- `pe.py` is a minimal PE reader. It reads RT_DIALOG templates, RT_STRING, and the candidate HELPINFO tables
  (DWORD pairs ending in 0,0, found in the data sections).
- `hlptext.py` reads helpdeco's .hpj `[MAP]` (number ↔ context name) and the .rtf topics, and turns them into plain
  text. It maps the Symbol font (™ ®), keeps the inline bitmaps, and keeps Win2K's own double spaces.
- `build.py`:
  - Resolves each table against every .hlp's `[MAP]` and attaches it to the dialog whose control IDs it covers best.
    Only the dialog's own best table is used.
  - Writes the runtime JSON, `data/full/*.json` (full audit trail: help ID, context name, .hlp, table offset) and
    `data/coverage-raw.json`.
- `audit.py`: in-process control audit, described under Coverage. `shots.py` and `compare.sh` make the screenshots.
  `run.sh` is helpbtn's Xvfb/bwrap harness plus this folder's patches and data.

## QA / evidence
Raw grabs are in `screenshots/ours/` (1x) and `screenshots/ours-2x/` (GDK_SCALE=2).

**`screenshots/compare-mouse-motion-speed.png`:** our Mouse > Motion > Speed popup next to Microsoft's real Win2K
capture of the same popup, with a 3x zoom of both.
- Same text, word for word.
- Same line break (after "moves on").
- Same 15 px line pitch and 44 px box.
- Remaining difference: the real capture is greyscale, so its #ffffe1 shows as white.

**`compare-*.png` for the other 13 scenarios:** ours next to the real Win2K popup:
- Display Background/Screen Saver/Apply;
- Power; Date/Time; Accessibility; Regional;
- Taskbar; Folder Options;
- Run;
- Drive Properties; File Properties;
- the Mouse group box with its inline `?` bitmap, at 1x and 2x.

For these there is no real capture of the same control, so text fidelity rests on the decode and the style rests on
the Mouse capture.

## Caveats / not done
- **OK/Cancel on property sheets:** comctl32's own HELPINFO table, which we extracted, has only Apply →
  IDH_COMM_APPLYNOW. OK/Cancel use windows.hlp IDH_OK/IDH_CANCEL, the standard Win2K texts. That pairing is
  inferred, not read from a table.
- **NO_HELP (-1)** is treated as "no popup", following WinHelp's convention. It affects 2 controls.
- **Not covered:** the Folder Options *Advanced settings* tree and the Taskbar *Start Menu Settings* list. Win2K reads
  per-item help IDs for these from the registry, not from a table.
- **Not covered:** the drive label and file name fields, and the drive Hardware list. Their PANELESS labels differ from
  Win2K's ("All disk drives:" vs "Devices:").
- **Paragraph spacing:** WinHelp puts 5 px (`\sb75`) between paragraphs of a multi-paragraph popup (e.g. Read-only).
  Ours runs them on.
- **Hardware tabs** use devmgr.dll dialog 1410 (devmgr.hlp).
- **Sharing tab** uses ntshrui.dll dialog 1000 (ntshrui.hlp).
- **Users and Passwords, Add/Remove Programs, Fonts and Printers** were not in scope. netplwiz, appwiz and printui
  help could be added the same way by putting them in `build.py` MODULES.
