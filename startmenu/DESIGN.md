# PANELESS classic Start menu: design

## Mechanism (chosen): resident GTK3 app with real GtkMenus
`/usr/local/bin/paneless-startmenu` is a small Python/GTK3 `Gtk.Application`
(`org.paneless.StartMenu`). It starts from autostart, builds the menu once, and stays
resident. It exports the actions `toggle`, `toggle-keyboard`, `show`, `run`, `rebuild`
and `quit`. The Start button is a panel **launcher** plugin. It runs
`paneless-startmenu-toggle`, a shell client that calls `org.gtk.Actions.Activate` over
D-Bus with `gdbus` (about 10 ms, no Python start-up). The menu is made of real
`GtkMenu`/`GtkMenuItem` widgets: cascading, keyboard navigation, mnemonics, hover
delay and grabs all behave natively. It is styled by an app-scoped CSS provider
(`/usr/share/paneless/startmenu/startmenu.css`, priority APPLICATION), so the global
PANELESS theme is not touched.

Rejected:
- **whiskermenu** (the current plugin-5): a single-pane search menu. It cannot cascade
  and has no side banner. It can never look like Win2K.
- **applicationsmenu plugin** / `xfdesktop --menu`: these do cascade, but you can't
  tell the top level from the submenus in CSS. They allow one icon size only (Win2K:
  32px on top, 16px in submenus), have no banner, no dynamic Documents, no
  Windows Update / Run / Shut Down entries, and no Win2K category layout.
- **jgmenu**: not GTK-themed, no bevel frames, no HiDPI scale.

## Measured Win2K metrics (real Win2K screenshots in `refs/`, sources in `refs/SOURCES.md`)
- Main menu 176x279. The 3px frame has outer `#d4d0c8`/`#404040` and inner
  white/`#808080` (4 inset box-shadows) and 1px face padding.
- Banner: 21px column at x=3. The top is solid black, then the authentic dithered
  black-to-blue bitmap.
- Top-level rows are 32px. The 32px icon sits at content+2, glyphs start at x=67,
  and the arrow is 4x7 at x=164.
- Separators: 10px above Programs, 7px above Shut Down. Lines `#808080` over white,
  inset 2px.
- Submenu rows are 20px. The icon sits at content+2, text at icon+16+9, and the
  arrow column is always reserved. The submenu frame overlaps the parent's frame,
  and its first item lines up with the parent item.
- Highlight `#0a246a` with white text. Tahoma 8 (11px), no antialiasing. Hover delay
  400 ms (MenuShowDelay).
- The menu's bottom edge is on the Start button's top edge. Pressed Start button:
  55x22 at x=2, flag at (5,3), "Start" bold from x=23.
- Run dialog client area 339x154: icon (10,19), text (53,21), "Open:" (10,62), combo
  (53,61) 276x21, buttons 75x23 at y=115, x=92/173/254. OK is disabled while empty.

Results from `tools/make_compares.py` (ours on the left, real Win2K on the right, in
`screenshots/compare-*.png`):
- Start menu at 1x: frame, banner and the 8 icons are pixel-identical. 614 of 49104 px
  differ, all inside the text (Pango/FreeType vs GDI glyph shapes; positions match).
- The 2x menu is the same layout with native 2x text.
- Pressed Start button: 6 px differ.
- Run dialog: 1914 of 52206 px differ, mostly glyph rendering.
- Programs > Accessories > Accessibility cascade: same layout, metrics and contents as
  the toastytech screenshot, except where no backend exists (see below).

## Assets (`tools/build_assets.py`, from `refs/`)
- `banner.png` and `banner@2.png`, `icons/*.png` and `@2` (Windows Update, Programs,
  Documents, Settings, Search, Help, Run, Shut Down, Run dialog), and
  `start-flag.png` and `@2`: authentic bitmaps cut from the native Win2K screenshots
  (guidebookgallery). @2 is nearest-neighbour doubling, so the pixels stay crisp at
  2x, exactly like Win2K's own bitmaps at 200%. Turn this off with
  `authentic_icons=false` to use the icon theme instead.
- `arrow*.png` and `@2`: the 4x7 submenu arrow, drawn pixel by pixel.
- Submenu icons come from the Win2K/Idk2k icon theme.

## Menu contents
Each Win2K role uses the first available backend, in this order: PANELESS's own replica
(a sibling workstream command, when it is installed), then a .desktop id, then a
command. A role with no backend is hidden, as Win2K hides missing components. The
candidate lists are `PREFER` and `W2K_APPS` in the script.

**Programs** (Win2K defaults first; third-party programs after them, as their
installers did):
- Accessories ▸, Startup ▸, Internet Explorer (the default web browser), Outlook
  Express (the default mail client).
- Third-party programs in the Programs root, under their own names. "Xfce", "Xubuntu"
  and "Ubuntu" are stripped from names.
- LibreOffice ▸ (libreoffice-*), Games ▸ (third-party games, e.g. the games/
  workstream), Development ▸ / Education ▸ / Science ▸ when present.
- Administrative Tools is hidden, as in Win2K Pro (it lives in Control Panel). Turn it
  on with `show_admin_tools=true`. It then lists the apps/ Administrative Tools folder
  plus System and PackageManager apps.

**Accessories** holds exactly Win2K's items:
- Accessibility ▸, Communications ▸, Entertainment ▸, Games ▸, System Tools ▸
- Address Book (Thunderbird), Calculator, Command Prompt, Imaging (Ristretto),
  Notepad, Paint, Synchronize (Gigolo), Windows Explorer, WordPad

**Accessories submenus** (Win2K item, then backend):

| Submenu | Win2K item | Backend |
|---|---|---|
| Accessibility | Accessibility Wizard | none, hidden |
| | Magnifier | kmag/magnus/xzoom if installed |
| | Narrator | orca if installed |
| | On-Screen Keyboard | onboard |
| | Utility Manager | Xfce accessibility settings |
| Communications | HyperTerminal | gtkterm/cutecom/putty if installed |
| | Network and Dial-up Connections | nm-connection-editor |
| Entertainment | CD Player | sound-juicer if installed |
| | Sound Recorder | paneless-sndrec32 |
| | Volume Control | pavucontrol |
| | Windows Media Player | paneless-mplayer2, else Parole |
| Games | FreeCell | paneless-freecell |
| | Minesweeper | paneless-winmine, else gnome-mines |
| | Pinball | none, hidden |
| | Solitaire | paneless-sol, else aisleriot |
| System Tools | Backup | deja-dup if installed |
| | Character Map | paneless-charmap, else gucharmap |
| | Disk Cleanup | bleachbit if installed |
| | Disk Defragmenter | none, hidden |
| | Scheduled Tasks | paneless-cpl schedtasks |
| | System Information | hardinfo if installed |

**Kept out of the Start menu:**
- Desktop-environment plumbing and tools with no Win2K Start menu entry: About Xfce,
  Application Finder, Bulk Rename, Clipboard Manager, Engrampa, Fonts (Control
  Panel), Screenshot, Vim, TeXInfo, XTerm, Task Manager (Ctrl+Alt+Del), Menu Editor,
  GDebi.
- Settings dialogs (they are in Control Panel).
- The other candidates of a role that is already filled. For example, MATE Calculator
  is hidden when the Calculator replica exists.

**Other submenus:**
- Documents: My Documents, a separator, then the 15 newest existing files from
  `recently-used.xbel`, listed A–Z with no extension.
- Settings: Control Panel (paneless-control-panel), Network and Dial-up Connections,
  Printers, Taskbar & Start Menu...
- Search: For Files or Folders... (catfish), On the Internet..., For People...
- Help (paneless-help, else yelp). Run... (built in). Shut Down... (`paneless-shutdown`).
  Log Off is optional (`show_logoff`, off as in Win2K).
- Mnemonic underlines show only when the menu is opened from the keyboard (Win key,
  Ctrl+Esc), as in Win2K.

The full menu tree for the Xubuntu 26.04 app set is in
`screenshots/menu-tree-xubuntu-26.04.txt`, plus a version without the PANELESS replicas.

## Run dialog
- A pixel layout (`Gtk.Fixed`) with Win2K bevels for the buttons and the sunken combo.
- The MRU list lives in `~/.config/paneless/run-mru`.
- It understands URLs, `www.`, `mailto:`, `\\server` (smb), paths and PATH programs,
  plus Win2K names: cmd, notepad, calc, mspaint, explorer, control, write, iexplore,
  msimn, charmap, taskmgr, regedit, msconfig, winver, sndvol32, *.msc, *.cpl...
- Failures show the Win2K "Cannot find the file ..." error.

## Known gaps
- Accessibility Wizard, Pinball and Disk Defragmenter have no Linux backend and are
  hidden. Magnifier, Narrator, HyperTerminal, CD Player, Backup, Disk Cleanup and
  System Information appear only when such a program is installed.
- Submenu icons (On-Screen Keyboard etc.) come from the Win2K icon theme and can differ
  from the exact Win2K bitmaps.
- No English screenshot of the Documents, Settings or Search submenus was found
  online. Their items were checked against Microsoft's documentation
  (refs/SOURCES.md).
- Personalized menus (the chevron that hides unused items) are not replicated. They
  are off in Win2K's classic configuration anyway.
- Text is rendered by Pango/FreeType with hinting and no antialiasing, so a few glyph
  pixels differ from GDI's Tahoma.
- The Start button look (`panel-start-button.css`) and `button_y` could not be
  checked against a real xfce4-panel; there was none on the build host. Check them in
  the VM.
- The Run dialog's title bar ("Run" with ? and X buttons) comes from marco, not from
  this component.
- Submenus taller than the screen scroll with GTK's arrows. Win2K splits them into
  columns.

### Shut Down dialog (sounds/…/shutdown-dialog.py): gaps vs Win2K (not edited)
- No top banner bitmap (the "Microsoft Windows 2000 Professional" logo strip with
  the Microsoft wordmark).
- No Help button. Win2K has OK / Cancel / Help.
- It uses `Gtk.Dialog` default spacing and borders instead of the Win2K pixel layout
  (icon, label and combo positions; buttons 75x23).
- The icon is a theme icon at DIALOG size, not the Win2K 32x32 shutdown bitmap.
- Label wrap widths are approximate. The title-bar buttons depend on the WM.
