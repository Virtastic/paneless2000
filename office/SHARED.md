# office/ — shared LibreOffice-as-Office-2000 layer (read this before you change office-word, office-excel or office-ppt)

Image facts: LibreOffice 26.2.5 (Ubuntu debs), installed at /usr/lib/libreoffice; packages
libreoffice-gtk3, -gnome, -style-colibre/elementary/yaru. Fonts: real Arial / Times New Roman /
Courier New from the owner's Win2K CD (office/ ships them; Liberation stays as fallback), Tahoma = PANELESS strikes.

## Decisions (owned by office/)
- **VCL plugin: gtk3** (+ GTK_THEME=PANELESS-Office = PANELESS + LibreOffice-only CSS, set by the launcher) (`SAL_USE_VCLPLUGIN=gtk3`, exported by the launcher wrapper and by
  /etc/profile.d/paneless-office.sh). Chrome is drawn by the PANELESS GTK3 theme (Tahoma 8,
  Win2K bevels); 2x via the session's GDK_SCALE=2 (paneless-hidpi). Do not switch to gen/kf5.
- **Icon theme: `office2000`** = /usr/lib/libreoffice/share/config/images_office2000.zip
  (Ubuntu keeps the real file in /usr/share/libreoffice/share/config/, symlinked like colibre).
  plus `office2000_svg` (same pixels as SVG rects: crisp at 2x). System default SymbolStyle =
  office2000_svg; the launcher switches a user to `office2000` at 1x. Image names: cmd/sc_<command>.png
  (see office/ICONS.md for the full .uno: map and which are authentic Win2K bitmaps vs redrawn).
  Unmapped commands fall back to colibre automatically. Toolbar icon size is forced to
  **small (16x16)** (`SymbolSet = 0`, `SidebarIconSize`/`NotebookbarIconSize` small).
  If your toolbars use a .uno: command that should have an Office 2000 picture and has none,
  list it in office-<app>/INTEGRATION.md ("icons wanted") — don't ship your own images zip.
- **Window titles:** set by office/'s UNO job (bundled extension
  /usr/lib/libreoffice/share/extensions/paneless-office, events OnNew/OnLoad/OnSaveAsDone/OnViewCreated):
  "Document1 - Microsoft Word", "Microsoft Excel - Book1", "Microsoft PowerPoint - [Presentation1]"
  (exact Office 2000 formats); saved files show the name without extension. Product name
  (ooName) = "Microsoft Office", module UI names = "Word" / "Excel" / "PowerPoint". Menu strings
  using %PRODUCTNAME therefore say "Microsoft Office" — in your menubar XML write explicit labels
  where Office 2000 has app names (e.g. "About Microsoft Word", "Microsoft Word Help").
- **Launchers:** Start menu > Programs > Microsoft Word / Microsoft Excel / Microsoft PowerPoint
  (/usr/share/applications/msoffice-{winword,excel,powerpnt}.desktop) run
  `/usr/local/bin/paneless-office {word|excel|powerpoint} [files]` (= soffice --writer/--calc/--impress
  with per-app Office 2000 splash). LibreOffice's own launchers are hidden.
- **No Start Center / tips / What's New / donate / get-involved infobars / update check /
  crash-report UI.** Sidebar closed by default, notebookbar off, UI mode = "Standard toolbar"
  (classic menus + toolbars).
- **Defaults:** save as Word 97-2000 .doc / Excel 97-2000 .xls / PowerPoint 97-2000 .ppt,
  no "Keep current format" dialog. Writer default font Times New Roman 12; Calc/spreadsheet
  default Arial 10 (VCL DefaultFonts en: LATIN_SPREADSHEET = Arial). MS Office keyboard
  shortcuts (Ctrl+F/H/G, F7, F12, Ctrl+K, Ctrl+] / [, Shift+F3, F4 repeat...) in the
  accelerator layer below.

## Round 2 rules (2026-12-22)
- **Menu shortcuts**: a menu shows the module's key for its command, else the global one; with two
  keys on one command it picks either. office/'s xcd keeps exactly one key per command shown in an
  Office 2000 menu and moves extra keys to `slot:NNNN` (5501 Open, 5502 Save As, 5505 Save, 5311
  Paste Special, 5961 Find & Replace) or to `.uno:X?PanelessKey:bool=true` (an ignored argument).
- **Replace... must use `slot:5961`** as its menu command (not .uno:SearchDialog) to show Ctrl+H;
  Find... keeps .uno:SearchDialog (Ctrl+F). Tested in Word.
- **Never use `private:factory/...` as a menu or toolbar command.** It loads the new document into
  the same window and drops unsaved changes without asking. New... = `paneless.office:NewDialog` (the toolbar
  New button: `.uno:AddDirect`).
- **Menu icons are on.** Items that Office 2000 shows without a picture (Close, Save As,
  Properties, Exit, toggles such as Ruler / Print Layout) need `menu:style="text"` in your
  menubar.xml, otherwise colibre's picture shows (and a checked toggle draws its tick over it).
- **Sidebar** is hidden in every module (Views/Windows 10336); do not turn it back on.
- Toolbar combo widths: set them in your toolbar XML (`toolbar:width`); the 13 px button is fixed.

## Round 3 rules (2026-12-22)
- **New menu pictures** (office2000 zips): exportto, repeat, basicshapes, paragraphdialog,
  bulletsandnumberingdialog, outlinebullet, macrodialog, runmacro, basicideappear,
  insertcolumnsbefore/after, insertrowsbefore/after, splitcell, autoformat, distributerows/columns,
  rehearsetimings, hideslide, sendmaildocasms. Remove `menu:style="text"` from these only where
  Office 2000 showed a picture (Excel's Insert > Rows/Columns and Format > AutoFormat had none).
- A menu picture needs the command's image flag (Properties bit 1). If one of ours does not show,
  ask office/ to set it in paneless-office.xcd (done for .uno:SendMailDocAsMS).
- Keys: Alt+F8 = Macros... (.uno:MacroDialog; PowerPoint .uno:RunMacro), Alt+F11 = Visual Basic
  Editor (.uno:BasicIDEAppear). Use those commands in Tools > Macro so the menu shows the keys.
- Checkable items draw nothing when unchecked (PANELESS-Office CSS); no need to text-style toggles
  just to hide an empty box (a checked toggle with a picture still draws its tick over it).
- LibreOffice's own Templates window (.uno:NewDoc, no longer in the menus) lists the templates in /usr/lib/libreoffice/share/template/common/:
  give each app one blank entry there (Word: paneless-word/Normal.ott, Excel: paneless-excel/Workbook.ots).

## Files owned by office/ — the per-app folders must NOT replace these
- /usr/lib/libreoffice/share/registry/paneless-office.xcd   (all shared/global registry defaults:
  Common/Misc, Setup/Product, Setup/Office/Factories (UI names, default filters), VCL fonts,
  Writer DefaultFont, Jobs/UpdateCheck, Events bindings, Accelerators)
- images_office2000.zip / images_office2000_svg.zip (/usr/share/libreoffice/share/config/, symlinked from /usr/lib/libreoffice/share/config/)
- /usr/share/themes/PANELESS-Office/, /usr/share/fonts/truetype/paneless-win2k/
- /usr/share/paneless/office/splash-*.png + /usr/local/lib/paneless/office-splash (per-app Office 2000 splash; LibreOffice's own splash is off: Logo=0)
- /etc/libreoffice/sofficerc (splash progress bar off, crash dump off)
- /usr/lib/libreoffice/share/extensions/paneless-office/ (title hook; bundled extension)
- /usr/local/bin/paneless-office, /usr/local/bin/soffice, /usr/local/bin/libreoffice, /etc/profile.d/paneless-office.sh
- /usr/lib/libreoffice/program/resource/en_US/LC_MESSAGES/sfx.mo (File > Exit label)
- /usr/share/applications/msoffice-*.desktop, /usr/local/share/applications/libreoffice-*.desktop
  (NoDisplay overrides), /usr/share/applications/mimeapps.list additions (via INTEGRATION.md)
- /usr/share/icons/hicolor/*/apps/msoffice-{winword,excel,powerpnt}.png

## What the per-app folders own
- soffice.cfg module XML (menubar/toolbar/statusbar/popupmenu) under
  /usr/lib/libreoffice/share/config/soffice.cfg/modules/{swriter,scalc,simpress}/ — use your own
  xcd for module-specific registry (e.g. share/registry/paneless-word.xcd, paneless-excel.xcd,
  paneless-ppt.xcd) with `<dependency file="main"/>`. Do not set Common/Misc/SymbolStyle, Setup/Product,
  Factories UI names/default filters, VCL DefaultFonts or Accelerators in your xcd — ask office/.
  Module defaults like page setup, grid, rulers, default templates, Impress layouts are yours.
