# Round 9, controlpanel

Tested on 2026-12-23/24 in one live VM (trial15.iso, 1280x800) with real pointer and key events; then the X server, settings service or
file system was asked. At double size only in the project's sandbox (the image's files on a virtual screen, no full desktop): Appearance, schemes,
Mouse. Every function: `MAP.tsv` (164 rows). Pictures: `shots/`. "Before" is trial15.iso.

## Fixed, most useful first
| What the user meets | Before | Now |
|---|---|---|
| **Second monitor or projector** (Display > Settings) | only the first screen could be set; no page for a second one | Windows' own page (desk.cpl 156): numbered screens to click and drag, Extend, Primary, Identify, the 15 second question; kept for the next log on |
| **Colour schemes** (Appearance) | 3 of 36, sizes only; every colour, font and size greyed | all 36, with every item's colour, size and font, Save As, Delete; programs, window frames and desktop change at once |
| **High Contrast** | greyed | on and off from Accessibility Options or left Alt+left Shift+Print Screen. Switching back restores everything: a snapshot of all settings is equal before and after |
| **Shortcuts** for MouseKeys, ToggleKeys, High Contrast | missing | Windows' own question boxes, "Settings...", switches on the page |
| **ToggleKeys**, idle switch-off | greyed | tones for the Lock keys; features go off after N idle minutes (1 minute: off after 77 s) |
| **Battery alarms** | guessed: 10 % and 5 % with sound | the CD's own (HIVEDEF.INF): 10 % message, 3 % message and standby, no sound |
| **Power scheme times** | partly guessed | the CD's own (HIVEDEF.INF); two schemes had wrong times on battery (Home/Office Desk, Minimal Power Management) |
| **Letters in an open list** | did nothing; the list opened at the top | choose the next item with that letter; the chosen line is in sight |
| **Colour button** | went straight to the full Color box | Windows' list of 20 colours, then "Other..." |
| **Click in the Appearance picture** | nothing | chooses that item |
| **"To turn off Caps Lock: Press SHIFT key"** | greyed | works both ways |
| **Own mouse pointers** (Browse, Use Default, Save As, Delete) | greyed | .cur and .ani files; a broken file gets Windows' message. Sandbox only |

## Known limits of the schemes
- The Start button's picture, the banner in Explorer's web view and pages that paint themselves stay as they are.
- Outlook Express, Word, Excel were not opened in another scheme.
- A program that is running keeps some of its own drawn colours (Paint's tools) until it is started again.
- The log on box always keeps the standard colours, as in Windows.

## Open, ranked by what a normal user meets
1. **Sound over HDMI, headset or built-in:** no way to choose the sound card's profile. Place: Sounds and Multimedia > Hardware > Properties.
2. **Mirror the picture and turn the screen:** no control. Windows 2000 left both to the maker's driver page (Settings > Advanced).
3. **Regional Options, single formats** (Numbers, Currency, Time, Date) are only shown. An own locale through LOCPATH would take all other
   languages away from the programs. Way out: our own programs read the user's formats (clock, Explorer, Notepad, cmd). Not built.
4. **Snap to default and the pointer shadow** are greyed.
5. **Accessibility Wizard, Desktop Themes:** missing. All settings they need exist now.
6. **Advanced display pages:** Troubleshooting and Color Management are missing (`colord` runs, nobody can choose a profile).
7. **Internet time** cannot be switched on again after a time was set by hand.
8. **Chinese, Japanese, Korean typing:** no input method in the image. fcitx5 plus one language would be needed; size not looked up.
9. **Logon screen and new users** ("Apply all settings to..."): greyed. The log on box runs as another user; it needs a small checked helper with the
   administrator's password, which this round was not allowed to add.
10. Desktop pattern, game controller calibration: greyed, both possible.
11. Greyed for good reason: ShowSounds, SerialKeys, extra keyboard help, Active Desktop, hardware profiles, domain, certificates, dialing rules, UPS.
    Fax has no item: nothing could stand behind it.

## Not tested
- A real second monitor. The page was driven on a virtual graphics card with two screens and its own X server, not in the full desktop.
- Logging on with two monitors, and unplugging one. The stored profile was read, not used.
- The critical battery alarm really going to standby. Nothing ran on a Pixelbook.
- The buttons inside Internet Options, Folder Options > File Types, Scheduled Tasks and the hardware wizard: pages seen, not walked through.
- StickyKeys' "Make sounds" and the sound when a feature is turned on.
- The new pointer on the screen right after Apply, and own pointers after a log off. The changes made last were only seen in the sandbox: message box
  and colour buttons in the Appearance page, own pointers.
- Only the Appearance page was laid next to a real Windows 2000 screenshot (`refs/compare-appearance.png`: same size, two small differences: Delete is
  grey for Windows Standard on purpose, B and I are thinner). The other new windows come from the CD's templates.

## For the owner to decide
- **Standby on battery.** The Power Options page shows Windows' times, but a new user's laptop does not go to standby by itself until that page is
  applied once. Setting Portable/Laptop (standby after 5 minutes on battery) from the first log on would be like Windows 2000.
- **Hibernate** on an installed machine needs disk space as large as the memory.
- **Ctrl+Alt+Del before logging on:** possible in our own log on box. Windows 2000 Professional asks for it only when set so.
- **Fax, UPS, Asian typing:** each needs packages. Leave out?

## For others
- **consoles:** Administrative Tools shows Computer Management, Event Viewer, Performance and Services only. Component Services, Data Sources (ODBC),
  Local Security Policy and Telnet Server Administration are missing.
- **consoles:** Device Manager > Update Driver opens Windows Update, which lists driver updates. Choosing a maker's own driver (Additional drivers) and
  the software sources have no window of ours; both Xubuntu windows are hidden.
- **programs:** new windows should take colours from `paneless_scheme.color('Window')` and the like, not fixed ones. `imaging.py`, `clipbrd.py`,
  `freecell.py`, `winmine.py` were not looked at in High Contrast.
- **shellnet:** `w2kdraw.py` is changed by both of us; it merges without a conflict.
