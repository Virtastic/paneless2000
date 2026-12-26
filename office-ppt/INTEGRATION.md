# office-ppt: LibreOffice Impress as Microsoft PowerPoint 2000

Tested on the current ISO (LibreOffice 26.2.5) in a QEMU VM at 1024x768 (1x) and 2400x1600 (2x), with a fresh
LibreOffice profile. office/'s shared layer was not in the ISO yet. A test-only seed stood in for it: small icons,
no welcome dialog, sidebar closed (see `tools/` and the shots).

References are in `refs/`: real PowerPoint 2000 on Win2K screenshots from the CSUN PowerPoint 2000 guide
(startup dialog, New Slide, Normal view, outline, slide sorter). Side-by-side comparisons are in `compare-*.png`.

## Files (`rootfs/`, copied over `/`)
| Path | What |
|---|---|
| `/usr/lib/libreoffice/share/config/soffice.cfg/modules/simpress/menubar/menubar.xml` | PowerPoint 2000 menus with explicit labels: File Edit View Insert Format Tools Slide Show Window Help |
| `.../simpress/toolbar/standardbar.xml` | Standard toolbar, in the reference order |
| `.../simpress/toolbar/pptformatting.xml` | **new** Formatting toolbar: Font, Size, B I U Shadow, Left/Center/Right, Numbering, Bullets, Increase/Decrease Font, Promote, Demote. sd does not manage it as context-sensitive, so it stays visible like PowerPoint's |
| `.../simpress/toolbar/toolbar.xml` | Drawing toolbar (docked at the bottom): Select, Free Rotate, AutoShapes, Line, Arrow, Rectangle, Oval, Text Box, WordArt, Clip Art, Fill, Line and Font Color, Line Style, Dash Style, Arrow Style, Shadow, 3-D |
| `.../simpress/toolbar/commontaskbar.xml` | Common Tasks: New Slide..., Slide Layout..., Apply Design Template... as text buttons, floating |
| `.../simpress/toolbar/pptviewbuttons.xml` | **new** view buttons, bottom-left: Normal, Outline, Slide Sorter, Slide Show (from current slide) |
| `.../simpress/statusbar/statusbar.xml` | "Slide 1 of 1" and "Default Design" only |
| `/usr/lib/libreoffice/share/registry/ment2k-ppt.xcd` | Impress-only defaults, listed below |
| `/usr/share/ment2k/office-ppt/templates/blank.otp`, `layout-N.otp` | "Default Design" templates: white background, 10x7.5 in, Times New Roman 44 title / 32 sub-title (anchored at the top) / 32-28-24-20 body / 24 text. Title Slide placeholders sit at PowerPoint's positions. There is one template per AutoLayout |
| `/usr/lib/libreoffice/program/resource/en_US/LC_MESSAGES/sd.mo` | Overrides the en-US placeholder prompts (source: `src/sd-en_US.po`): "Click to add title", "Click to add subtitle", "Click to add text", "Click to add notes", "Double click to add chart / org chart / clip art / table / object", and "Click to edit Master title style" etc. LibreOffice does load an en_US catalog. |
| `/usr/local/bin/ment2k-powerpoint-startup` | The PowerPoint 2000 startup flow (GTK3, Win2K `? X` caption, crisp at 2x), described below |

What `ment2k-ppt.xcd` sets:
- `Impress/Misc/NewDoc/AutoPilot=false`: never show LibreOffice's template selector.
- No presenter screen, rulers off.
- Hidden: the slide (thumbnail) pane in every view, and the task pane.
- Notes pane shown under the slide in Normal view, about 90 px high (`Views/Windows/27416`).
- Factory template = `blank.otp`, so File > New and Ctrl+N give a Default Design Title Slide.
- Toolbar layout in ImpressWindowState:
  - Top row: Standard + Formatting (one row).
  - Common Tasks floats.
  - Bottom: view buttons above Drawing.
  - Context bars Text Formatting and Line and Filling are hidden.

### Startup flow (`ment2k-powerpoint-startup`)
**Since release 18 Office itself starts this program over its empty window: `office/INTEGRATION.md`, last section. What follows about launching is history.**

1. **"PowerPoint" dialog.** It offers:
   - Create a new presentation using: AutoContent Wizard / Design Template / Blank presentation.
   - Open an existing presentation. The list has More Files... plus the LibreOffice recent .ppt/.pptx/.pps/.odp files, shown as `C:\...\name.ppt` through explorer's `shellns.win_path`.
   - "Don't show this dialog box again". It is stored in `~/.config/ment2k/powerpoint.ini`.
2. **Blank presentation** shows the **"New Slide" AutoLayout picker**. It has PowerPoint's 12 first layouts, drawn with cairo, plus a name preview, OK/Cancel and "Don't show...". It then runs `-n layout-N.otp`.
3. **The other choices:**
   - AutoContent Wizard / Design Template run `.uno:NewDoc`, LibreOffice's Templates dialog (the closest thing to PowerPoint's New Presentation dialog).
   - More Files... runs `.uno:Open`.
   - An MRU entry opens that file.
4. **How Impress is started.** The script calls `/usr/local/bin/ment2k-office powerpoint ARGS` with `MENT2K_PPT_STARTUP=done`, or `soffice --impress ARGS` if office/'s wrapper is missing. ARGS is `-n FILE`, a file, or `.uno:NewDoc` / `.uno:Open`.

## Merge steps
1. Apply `patches/0001-build-stage-office-ppt.patch` (build.sh: stage `office-ppt/rootfs`) and
   `patches/0002-chroot-setup-office-ppt.patch` (chroot-setup.sh: `cp -a "$S/office-ppt/rootfs/." /` right after the office-excel line of the office block).
   Both dry-run clean (`patch --dry-run -p1`) against the current tree (build.sh already has office + office-excel staged); they are NOT applied.
2. **office/'s launcher:** `patches/0003-office-launcher-powerpoint-startup.patch` (dry-run clean, NOT applied).
   - It touches office/'s file, so office/ or the main session applies it.
   - `ment2k-office powerpoint` with no files execs the startup dialog, unless `MENT2K_PPT_STARTUP` is set.
   - The launcher already passes `-n FILE`, `.uno:NewDoc` and `.uno:Open` through to soffice (checked).
   - The Office splash therefore appears after the dialog. PowerPoint 2000 shows its splash first, then the dialog
     over an empty window.
3. **Package-owned files.** The 5 replaced soffice.cfg XML files belong to libreoffice-impress / libreoffice-common.
   updatesafe/'s `ment2k-reapply --build --stage` manifest must include `office-ppt/rootfs`, or an apt upgrade of
   LibreOffice silently restores the stock menus. The new files (`pptformatting.xml`, `pptviewbuttons.xml`, xcd, mo,
   templates, script) are not owned by any package.

## Requests for office/ (shared, not changed here)
- **Python script provider missing:** the ISO has no `pythonscript.py` (`libreoffice-script-provider-python` is not
  installed). Without it, office/'s `ment2k_office.py` title hook cannot run.
- **Times New Roman / Arial:** they exist only as fontconfig aliases of Liberation. LibreOffice's font box therefore
  shows "Times New Roman" in italics with a yellow missing-font warning (see the shots). This hits Word as well.
- **"Exit LibreOffice":** LibreOffice ignores `menu:label` for `.uno:Quit` (also tried `slot:5300`), so the item will
  read "Exit <product name>". PowerPoint says just "Exit".
- **Accelerators** (Impress module):
  - New... is `.uno:NewDoc` (never `private:factory/simpress`: it drops unsaved changes) and shows no Ctrl+N; a plain `.uno:AddDirect` turns into a "New ▸"
    submenu.
  - Wanted: Ctrl+D = Duplicate (`.uno:CopyObjects`), F5 = View Show, Shift+F1 = What's This?.
- **Application background:** PowerPoint 2000 shows dark gray (#808080) around the slide. LibreOffice uses the
  global AppBackground colour (ColorScheme), so this is office/'s call.
- **Icons wanted (office2000 theme):**
  - Slides and views: `.uno:InsertSlide`, `AssignLayout`, `PresentationLayout`, `NormalMultiPaneGUI`, `OutlineMode`, `DiaMode`, `PresentationCurrentSlide`, `OutputQualityGrayscale`.
  - Formatting: `OutlineLeft` / `OutlineRight` (Promote/Demote), `Grow` / `Shrink`.
  - Drawing: `ToggleObjectRotateMode` (Free Rotate), `BasicShapes` (AutoShapes), `FontworkGalleryFloater` (WordArt), `Gallery` (Clip Art), `LineWidth`, `XLineStyle`, `LineEndStyle`, `FillShadow`, `ExtrusionToggle` (3-D).
- Window title "Presentation1 - Microsoft PowerPoint" and the taskbar icon `msoffice-powerpnt` (used by the startup
  dialogs): office/'s.

## Could not be matched (Impress limits)
- **Outline pane in Normal view:** Impress cannot show outline + slide + notes together. The thumbnail pane is
  hidden as asked, so Normal view is slide + notes. The Outline view button gives a full-width outline without
  PowerPoint's slide miniature.
- **View buttons:**
  - There is no separate "Slide" view, so there are 4 buttons, not 5.
  - They sit on their own row above Drawing, not beside the outline pane's scroll bar.
- **Drawing toolbar:** has no "Draw ▾" menu button.
- **Common Tasks:** is a floating toolbar, not a "Common Tasks ▾" drop-down on the Formatting row. LibreOffice also
  draws small drop-down arrows on New Slide / Slide Layout.
- **Standard toolbar:** has no Tables and Borders, Expand All or Show Formatting, and no zoom combo box. The zoom box
  needs a controller that Impress toolbars don't offer.
- **Status bar:**
  - No spelling-status book icon (no Impress controller).
  - Field widths in the XML are ignored, so the fields are text-width, without sunken 3D boxes.
- **Notes pane:** keeps LibreOffice's "Notes" header with its own X.
- **Placeholders:**
  - The empty border is light-gray dashed, not black dotted.
  - Content placeholders show LibreOffice's 4-icon insert overlay.
  - The slide has no black drop shadow.
- **Menus:**
  - Omitted, with no LibreOffice equivalent: File Pack and Go; Edit Paste as Hyperlink, Go to Property; View Title Master, Slide Miniature; Insert Slides from Outline; Format Replace Fonts; Tools Look Up Reference, Online Collaboration, Meeting Minder, Record New Macro; Slide Show Record Narration, Online Broadcast, Action Buttons, Preset Animation, Animation Preview; Window Arrange All, Cascade; Help Show the Office Assistant, Office on the Web, Detect and Repair.
  - The recent files are a "Recent Files ▸" submenu, not inline.
  - Custom Animation and Slide Transition open sidebar decks, not dialogs.
- **AutoContent Wizard** (removed from LibreOffice) and **Design Template** open LibreOffice's Templates dialog.
- **Startup icons:** the 4 startup-dialog icons are cairo redraws, close in colour and shape but not pixel copies.
  The only reference is a downscaled GIF, which would be blurry at 2x.
- **Saving as .ppt:** saving to .ppt renames the master "Default", so the status bar shows "Default" for files
  reopened from .ppt.
- `compare-normal-view-2x.png` was shot before the sub-title top-anchoring fix (1x shows the fix).

## Test tools (`tools/`, not shipped)
- `launch.sh`, `g`, `q`, `qmp.py`, `s`: the VM (VNC :28, `/var/tmp/ment2k-office-ppt`) and a 9p command agent.
- `make-templates.py`: regenerates `templates/*.otp`. Run it with LibreOffice + python3-uno, for example in the guest.
- `mkcompare.py`: rebuilds `compare-*.png` from `refs/` and `shots/`.
