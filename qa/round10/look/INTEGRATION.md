# look: how to merge

Drawing only: no functions, no new packages, no sudoers, polkit or group change. Everything from the project root.

## 1. Which patches
| When | Take |
|---|---|
| on the current tree (release 5), before the other areas | `patches/*.patch` |
| after consoles, programs, shell and system | `patches-after-others/*.patch` |

The second way is the recommended one: the others change functions in the same files. In both cases in number order:
`for p in qa/round10/look/patches-after-others/*.patch; do patch -p1 < "$p"; done`.
`patches-after-others/` was made against the others' patches of 2026-12-24 in the order consoles, programs, shell, system. If one of them changed since, run
`bash qa/round10/look/work/conflicts.sh patches-after-others`: it works on a copy and names every hunk that does not fit.

Clashes that are not mine (the four areas among themselves): `shell/01` with explorer.py and `system/04` with cmd's winnet, one hunk each.

| Patch | Modules | What |
|---|---|---|
| 01-dialog-face | cpl2, appsnew | Control Panel sheets: Microsoft Sans Serif, measured places, check boxes, first focus, clock face, pointer list, Hardware lists |
| 02-theme-widgets | theme-fixes, combos | buttons, tabs, scroll buttons, sunken frame, radio buttons |
| 03-captions | fidelity4 | title 1 px left and up beside an icon. `fix-caption-gradient.py` must run on a fresh theme (as in every build), not twice |
| 04-explorer-search-folderoptions | explorer, shell2 | lists, two-line titles, bold title of the Search pane, Folder Options |
| 05-accessories | accessories, apps, apps2 | Calculator, Paint, Sound Recorder, Media Player, Notepad, WordPad |
| 06-file-font-colour-dialogs | accessories2, filedlg | Font, Color, Open and Save |
| 07-start-run-welcome | everyday, startmenu | Run, Getting Started |
| 08-taskmanager | security | Task Manager. `w2k.py` there also draws the group boxes of the other security windows |
| 09-winver-controlpanel | branding, apps | About Windows, old Control Panel sheets |
| 10-printer-wizard | shellfolders | first page and header of the Wizard 97 windows; every wizard that uses `wizard97.py` gets it |
| 11-console-property-sheets | admintools | consoles, Registry Editor, property sheets of services and devices |

## 2. Files a patch cannot carry
`patches/BINARIES.txt` lists them. Copy each from `rootfs/<path>` to `<path>`, **with `cp -a`**: the pointers include symbolic links.
Every path begins with its module: accessories2, animations, apps2, appsnew, branding, cpl2, iefonts, theme-fixes. New files among them:
- theme-fixes: `paneless-btn*`, `paneless-sunken*`, `paneless-tab*`, `radio-*`, `scrollbar_button*`; cpl2: `dlg-check-*`, `dlg-radio-*`, `powercfg-20x-32*`
- apps2: `ruler-*.png`; accessories2: `opentype*.png`
- animations: `left_ptr`, `help` and their links. They must be copied after `fonts/`'s `xcursor-add-2x.py`; build.sh's order does that today.

After copying `lucon.ttf` (iefonts) and `PANELESS-MSShellDlg8.ttf` (appsnew) the build's `fc-cache` must run (it does, in chroot-setup.sh).

## 3. After the merge
1. `programs`' `build_accwiz.py` makes large pointers from the theme's arrow: run it again, or they keep the old arrow of Windows 95.
2. Area shell turns Search into a bar of Explorer. My lines about the window and the results list in `search.py` are then without effect; the pane's stay.
3. Area system's `list_only` and my `light_up` (cpl2 `w2kdlg.py`) both handle drop-down lists: keep both, tested together at 2x before my last corrections.
4. None of my files lies in `oexpress/`, `oedialogs/` or `oesweep/`.

## 4. Decisions for the owner or main
- Pointers "Working in Background" and "Busy": ours are the CD's moving, coloured ones; the reference with scheme "(None)" shows still black and white ones.
- Add Printer Wizard: the picture at the left of the reference is another one than ours.

## 5. Needs a patched package: described only
- marco: Maximize greyed in Calculator, Sound Recorder and Volume Control (fidelity4/INTEGRATION.md, item 6).
- xfdesktop: the second line "Places" of My Network Places stands 1 px too far right.
