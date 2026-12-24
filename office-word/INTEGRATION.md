# office-word/: LibreOffice Writer as Microsoft Word 2000 (INTEGRATION)

Status: ready to merge. I tested it on the current ISO (live session, QEMU on VNC :26) together with
office/rootfs, using a fresh LibreOffice profile, at 1x (1024x768) and 2x (2400x1600, GDK scale 2).

## Merge
- Apply `patches/0001-chroot-setup-office-word.patch`. It passes `patch --dry-run -p1` against the
  current chroot-setup.sh and has not been applied. It adds lines after the office-ppt copy:
  - It runs dpkg-divert on the 4 stock Writer UI XML files, so apt updates of
    libreoffice-uiconfig-writer keep the Word menus.
  - It then runs `cp -a office-word/rootfs/. /`. This must come after office/rootfs.

## Files (office-word/rootfs/)
| Path | What |
|---|---|
| /usr/lib/libreoffice/share/config/soffice.cfg/modules/swriter/menubar/menubar.xml | Word 2000 menu bar: File Edit View Insert Format Tools Table Window Help, with full menus in Word's order, separators, labels, mnemonics and ellipses |
| .../swriter/toolbar/standardbar.xml | Word 2000 Standard toolbar. The buttons Word 2000 hides on first run are present but hidden; the toolbar's drop-down arrow > Visible Buttons shows them, like Word's "Add or Remove Buttons" |
| .../swriter/toolbar/textobjectbar.xml | Word 2000 Formatting toolbar: Style, Font, Size \| B I U \| 4 alignments \| Numbering, Bullets, Decrease Indent, Increase Indent \| Outside Border, Highlight (hidden), Font Color |
| .../swriter/statusbar/statusbar.xml | Page box, object position box, EXT (selection mode), OVR (insert mode), language. All are fixed width and left aligned, as in Word |
| /usr/lib/libreoffice/share/registry/ment2k-word.xcd | Writer-only registry settings (see below) |
| /usr/lib/libreoffice/share/template/common/ment2k-word/Normal.ott | Equivalent of Word's Normal.dot. Built by LibreOffice itself with tools/make-normal-ott.py |

ment2k-word.xcd (`<dependency file="main"/><dependency file="writer"/>`) contains:
- **WriterWindowState:**
  - Standard is at DockPos 0,0 and Formatting at DockPos 1,0, so both share one row: Office 2000's default.
  - Word toolbar names: Standard, Formatting, Drawing (off), Tables and Borders, Picture, Reviewing,
    Control Toolbox, WordArt.
  - LibreOffice-only toolbars are removed from View > Toolbars.
  - The Bullets and Numbering, Table and Mail Merge context toolbars no longer pop up by themselves.
- **WriterCommands:** Word 2000 ScreenTips for every toolbar button (New Blank Document, E-mail, Insert
  Hyperlink, Show/Hide ¶, Microsoft Word Help, Outside Border, Font Color, and so on). The labels are
  copied from GenericCommands/WriterCommands with only a TooltipLabel added.
- **Views:** `swriter/10336` Visible=false. The Writer sidebar is fully hidden, so no tab bar remains
  at the right edge.
- **Writer settings:**
  - Both rulers on, in inches; 0.5" default tabs.
  - Text boundaries off.
  - Word completion (autocomplete) off.
  - AutoFormat-as-you-type set to Word 2000's: borders and automatic numbered/bulleted lists on.
  - Behaviours Word 2000 lacked are off: deleting spaces at line start/end and between words,
    combining paragraphs, the French non-breaking space, DOI links, angle-quote conversion and RTL
    transliteration.
- **Setup:** `Office/Factories/com.sun.star.text.TextDocument/ooSetupFactoryTemplateFile` =
  file:///usr/lib/libreoffice/share/template/common/ment2k-word/Normal.ott. This is a different
  property from the UI name and default filter that office/ sets on the same node.

Normal.ott: US Letter, 1" top/bottom and 1.25" left/right margins, Times New Roman 12 with no spacing.
It contains a paragraph style named **"Normal"** that the empty first paragraph uses, so the Style box
reads "Normal" as in Word. It also has Word 2000 Heading 1/2/3 (Arial 16 bold / 14 bold italic / 13
bold, 12 pt before and 3 pt after), 0.5" tabs, and an empty title and author. I checked this in the
template XML.

## Menu mapping: Word 2000 items that are omitted (no LibreOffice equivalent)
- **File:** Send To > Routing Recipient, Exchange Folder, Online Meeting Participant.
  - The MRU list is the "Recent Documents" submenu, not inline "1 file.doc" entries.
- **Edit:** Paste as Hyperlink.
- **View:**
  - Normal and Outline views.
  - Header and Footer. Writer edits headers by clicking in the page header area.
  - Footnotes pane.
- **Insert:** the AutoText submenu has only "AutoText..." (no New..., no categories).
- **Format:**
  - Tabs.... The only Writer command for tabs opens the form tab-order dialog; tabs are on the Paragraph dialog.
  - Text Direction..., Background (page colour) submenu, Frames.
- **Tools:**
  - Online Collaboration and Letter Wizard. The wizard is disabled in this image, so I removed it.
  - Macro > Record New Macro and Macro > Security.
  - Language > Set Language is LibreOffice's language list submenu, not Word's dialog.
- **Table:**
  - Draw Table; Insert > Cells... and Delete > Cells....
  - AutoFit > AutoFit to Window.
  - "Show Gridlines" is a check item; Word toggles the text between Show and Hide Gridlines.
- **Window:** Arrange All, Split.
- **Help:** Show the Office Assistant, Office on the Web, WordPerfect Help..., Detect and Repair....

Approximate mappings, where the function is close:

| Word 2000 item | Writer command it runs |
|---|---|
| Save as Web Page | Export... (choose HTML) |
| AutoSummarize | Create AutoAbstract |
| Highlight Changes | Record Changes toggle |
| Protect Document | Protect Track Changes |
| Templates and Add-Ins | Extension Manager |
| Style... | Styles deck |
| AutoFormat... | AutoCorrect > Apply and Edit Changes |
| Theme... | LibreOffice document theme dialog |
| Microsoft PowerPoint (Send To) | Outline to Presentation |
| Mail Recipient | E-mail as attachment |
| Change Case | Submenu with Word's 5 options, not a dialog |

Standard toolbar buttons that are omitted: Tables and Borders (no command toggles a toolbar), Insert
Microsoft Excel Worksheet (Writer can't insert a Calc OLE object from a toolbar URL). Columns maps to
the Columns dialog, not Word's drop-down grid. Zoom is a button that opens the Zoom dialog, not a
"100%" combo box.

## Could not match (LibreOffice limits)
- **Personalized ("short") menus with the » chevron:** no equivalent. Menus are always full, which is
  Word 2000 with "Menus show recently used commands first" off.
- **Drop-down arrows that Word doesn't have:**
  - New, Open, Save and Paste show split-button arrows.
  - Underline, Numbering and Bullets show style arrows.
  - These arrows come from the global controller registrations.
- **Font Size box:** shows "12 pt", not "12".
- **Status bar:**
  - The page box reads "Page 1 of 1", not "Page 1  Sec 1  1/1".
  - There is no At/Ln/Col, REC or TRK, and no spelling-status book icon.
  - EXT is an icon, not the text EXT.
  - These need source changes to sw.
- **View buttons** (Normal/Web/Print/Outline) at the bottom left of the horizontal scroll bar: not
  available. Writer's horizontal scroll bar only shows when needed.
- **Dynamic labels:**
  - File > Exit reads "Exit Microsoft Office". This comes from the hard-coded label "E~xit %PRODUCTNAME".
  - Undo/Repeat read "Undo"/"Repeat", not "Can't Undo".
- **Shortcuts in ScreenTips:** tooltips append the shortcut, e.g. "New Blank Document (Ctrl+N)". Office
  2000 hides it by default.

## For office/ (shared items I did not touch)
1. **Times New Roman is shown as missing.** The Font box shows it in italics with a yellow warning
   triangle because no family with that real name is installed; only the fontconfig metric alias
   exists. This is visible in every app.
2. **App background colour.** Word, PowerPoint and Excel 2000 use the Windows "Application Background"
   colour, #808080 dark grey, around the page. LibreOffice shows the light 3D-face grey (#d4d0c8).
   - This is a global ColorScheme/AppBackground setting.
   - Word 2000 also draws a heavier black page shadow at the right and bottom.
3. **Accelerator display in menus** (office/'s accelerator layer):

   | Item | Shows | Word 2000 shows |
   |---|---|---|
   | Save | Shift+F12 | Ctrl+S |
   | Save As | F12 | nothing |
   | New... | Shift+Ctrl+N | Ctrl+N |
   | Replace | Ctrl+F | Ctrl+H |
   | Go To | F5 | Ctrl+G |
   | Page Setup | Shift+Alt+P | nothing |
   | Print Preview | Shift+Ctrl+O | nothing |
   | View > Ruler | Shift+Ctrl+R | nothing |
   | Full Screen | Shift+Ctrl+J | nothing |
   | Style | F11 | nothing |

   The menu shows the first key bound to a command. If Ctrl+S, Ctrl+H and Ctrl+G are bound to Save,
   the Find & Replace dialog and Go To, Writer shows Word's keys.
4. **Menu icons.** Word 2000 menus show icons beside New/Open/Save/Print/Print Preview/Document Map and
   others (see refs/word2000-file-menu-full-babani.png and word2000-view-menu-babani.png). This is
   Common/View/Menu/ShowIconsInMenues.
5. **Toolbar combo boxes are too wide** (the Style, Font and Size combos have a large button part). At
   1024 px the Formatting toolbar overflows into the chevron after Center, whereas Word fits up to Font
   Color. This is the GTK combo styling inside LibreOffice toolbars.
6. **Icons wanted / wrong in office2000:**
   - .uno:SendMail should be Word's E-mail button (envelope over a page); it shows an unrelated picture.
   - .uno:AddDirect looks blue-tinted rather than Word's white page.
   - .uno:Zoom: Word has no icon (it is a combo), so a plain magnifier is fine.
7. View > Toolbars still lists LibreOffice's "Reset" and "Lock Toolbars". "Lock Toolbars" is on,
   so there are no grab handles, while Word 2000 toolbars have the double-bar handle.

## QA (CLAUDE.md rule): refs/ + compare-*.png
- **refs/:**
  - wikipedia-office2000-win2000.png: real Word 2000 default window, one-row personalized toolbars,
    status bar.
  - word2000-two-rows-full-toolbars-msedu.png: Microsoft "Word 2000 in Education", full buttons on
    two rows.
  - Babani "Microsoft Word 2000 Explained" scans: full File menu, View menu, Table menu and
    submenus, View > Toolbars list, Customize Options, status bar diagram, menu descriptions.
  - CSUN Word 2000 guide: window, personalized File menu, Page Setup (1"/1.25" margins, Letter),
    Font dialog (TNR 12).
- **compare-window-1x.png, compare-window-2x.png:** whole window.
- **compare-toolbars.png:** the real one-row and two-row layouts against ours at 1x (200%) and native 2x.
- **compare-statusbar.png**
- **compare-menu-{File,View,View-Toolbars,Table}.png:** real screenshots against ours.
- **compare-menu-{Edit,Insert,Format,Tools,Window,Help}.png:** ours against Babani's text description
  of each menu. I found no screenshots of these menus.
- **shots/:** raw VM captures (w1x-*, w2x-*), including w2x-menus-File-Table.png.

## Tools (office-word/tools/)
- launch.sh: QA VM, 2 vCPU / 3 GB, VNC :26, files under /var/tmp/ment2k-office-word.
- q, g, s: QMP, guest exec and screendump helpers.
- agent.sh: guest side of g, over 9p.
- install-in-guest.sh and relaunch.sh: install the rootfs, reset the LibreOffice profile and start
  `ment2k-office word`, at GDK scale 1 or 2.
- make-normal-ott.py: run with `soffice --headless "--accept=pipe,name=mk;urp;"` to rebuild Normal.ott.
- compare.sh: rebuilds every compare-*.png from refs/ and shots/.
