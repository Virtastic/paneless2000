# Round 10, area "programs"

Tried in the live machine (final16 + these files), at 1280x800 (1x) and 2400x1600 (2x), with real pointer and key events. Not tried on an
installed machine and not on a Pixelbook. `MAP.tsv`: 35 rows: 24 works, 8 partial, 2 missing, 1 greyed.

## Built and tried
- **Accessibility Wizard** (`accwiz`, Start menu, .acw files): all pages from the CD's dialogs. Every setting goes to the same place as in Control
  Panel and was asked back from the system. Cancel > No puts everything back. New pointer schemes: Windows Standard and Black in three sizes.
- **Private Character Editor** (`eudcedit`): draws 64x64 dots and writes a real TrueType file, linked to all fonts or to one. Seen in Notepad and
  Character Map; `fc-match` gives Arial its own file and Tahoma the common one.
- **System Configuration Editor** (`sysedit`): the four files of the Windows programs, with .SYD copy, search, tile and print. SET and PATH in
  C:\AUTOEXEC.BAT now count for Windows programs; nothing in the file is run.
- **Internet Explorer Page Setup**: paper, margins, orientation, header and footer; found again in a printed PDF.
- **Web archives (.mht)**: open by double click with pictures and styles; scripts in them do not run.
- **Scraps**: text dragged or pasted to the desktop or into a folder becomes a scrap, with format; double click opens it in WordPad.
- **Address Book on its own, Find People** (Start > Search, search pane), **business cards** (.vcf, with Add to Address Book).
- **FreeCell -1 and -2** as freecell.exe deals them. **Imaging > Send** opens a message with the picture (not sent, no account).
- **Icons**: Heroes III (64x64 original, GOG forum) and Warcraft II (32x32 won back from an enlargement, LaunchBox). Civilization II: none found.
  Only pictures were loaded; sources in `games/icons/SOURCES.md` (patch 08).

## Faults of my own, found at 2x and fixed
- Accessibility Wizard: the minutes of the timeout stayed greyed and the BounceKeys seconds did not follow the slider (both proven after the fix);
  "Color Schemes" was listed as a change after Restore Default Settings (fixed in the code, **not** tried again).
- Outlook Express's start picture lay over the Address Book; without it a card did not open at all, because the program ended too early. Both fixed.
- Text dropped on the desktop made no scrap (GTK hands over only listed formats). Scraps lie where they are dropped.

## Faults of release 5 found on the way
- Fixed: WordPad shrank the selection when a drag began; Address Book menus showed some texts twice; Paste Shortcut was offered for text;
  .vcf and .mht had no icon and no Windows 2000 type name.
- Not fixed, needs a new xfdesktop package: after large icons with large fonts, names stay cut to one line until the desktop starts again.
- Not a fault for users, but known now: if a program asks the desktop window itself to close, Xfce's own log-off box comes. Alt+F4 is right.

## Partial or not done
- **Scraps**: text only, no pictures. A pasted scrap takes the next free place, not the place clicked. The file holds RTF: a scrap from a real
  Windows 2000 does not open here (the original message comes) and ours does not open there.
- **.mht**: the Address bar shows the unpacked copy in the user's cache folder, a Linux path.
- **Accessibility Wizard**: "Yes" is greyed for ShowSounds, extra keyboard help and "default for new users": nothing real behind them.
  SoundSentry's question speaks of captions; that is Microsoft's own mistake on the CD and stays.
- **Synchronize**: not changed. It has nothing to synchronize until network folders can be kept offline (a copy per folder, a job that compares
  both sides, a window for conflicts). That is a task of its own; the owner should decide.
- **DVD Player**: not changed, not tried: no drive, no disc. Protected discs need libdvdcss, which is not in Ubuntu's archive.
- **Office's Options**: not started. LibreOffice's tree instead of tabs.

## Not compared
No real screenshot of the Accessibility Wizard, Private Character Editor or System Configuration Editor was found. They follow the CD's dialog
templates, menus, texts and pictures; the look as a whole is not verified.

## Not tried
Installed machine, Pixelbook, Private Character Editor's hollow shapes, scraps dropped on the folder tree, Print Setup in sysedit,
Imaging > Send and the high contrast look at 2x, switching to a lower resolution on real hardware.

## Merging
`INTEGRATION.md`. The 8 patches apply on the tree and after the others' patches. Before merging: `mdi.py` from `consoles` is needed by sysedit, and
`libpaneless-deskmenu.so` must be built again after `shell`'s and my patch. On 2026-12-24, 07:45, patches of `look`, `shell`, `system` and `consoles`
clash with each other (`explorer.py`, `views.py`, `search.py`, `taskbar.py`, `w2kui.py`, `winnet`).
No new Ubuntu packages, no new rights, no password questions.
