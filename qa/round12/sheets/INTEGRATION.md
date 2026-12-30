# sheets: how to merge

From the project root, in number order (checked in sequence against the untouched tree, December 24, 15:00):

    for p in qa/round12/sheets/patches/*.patch; do patch -p1 < "$p"; done

then copy what a patch cannot carry: every line of `patches/BINARIES.txt` from `qa/round12/sheets/rootfs/PATH` to `PATH` (mode in the last column).
`tools/mkpatches.sh` makes all of it again and proves that patches + copies = `rootfs/`.

No new package, no sudoers line, no polkit rule, no group.

| Patch | Modules | What |
|---|---|---|
| 01-kit | cpl2 `w2kdlg.py` | frameless read-only fields, the font of a whole sheet, `make_lower()`, class names with a space ("Link Window"), flat list headers always 17 px |
| 02-control-panel | cplreal, apps, cpl2 | System Properties (`sysdm.py`) and Phone and Modem Options (`telephon.py`); the old classes leave `paneless-cpl`, which hands both names over |
| 03-page-edge | theme-fixes `paneless-fixes.css` | the page edge that was missing at random |
| 04-alt-letters | keys, source and prebuilt `libpaneless-keys.so` | underlined letters stay after Alt until the window closes |
| 05-explorer-windows | explorer, cpl2 (templates, icons) | Properties of files, folders, shortcuts, several items; delete, replace, move and rename questions; Change Icon; Column Settings |
| 06-open-with | shell2 | Open With, both forms |

01 comes first: 02, 05 and 06 need it. 03 and 04 stand alone. 06 needs the templates of 05.

## New files (below `MODULE/rootfs/`)
| Module | File |
|---|---|
| cplreal | `usr/lib/paneless/cpl2/sysdm.py`; `usr/share/paneless/cpl2/dlg/sysdm/`; `ico/sysdm-*`, `ico/netid-*`; `img/sysdm-computer*` |
| cpl2 | `usr/lib/paneless/cpl2/telephon.py`; `usr/share/paneless/cpl2/dlg/modemui/`, `dlg/tapiui/`, `dlg/shell32/DIALOG_10*.txt`; `ico/shell32-134*`, `ico/shell32-142*` to `148*`, `ico/modemui-5100*`, `ico/tapiui-201*` |
| explorer | `usr/lib/paneless-explorer/fileprops.py` |

No icon belongs to the theme, so nothing goes to `apps2/`. The files copied by hand are 644, `libpaneless-keys.so` 755; `paneless-cpl` and `paneless-cpl2` keep 755.

## Watch out
- `props.py` keeps `PropertiesDialog(...)` as a function; the page `Shortcut` and the window class are in `fileprops.py`. Whoever adds a page to
  Properties still does it in `pages.py`.
- `cpl.Sheet(..., parent=None, main=True)`: Explorer passes `main=False`, or closing Properties would end Explorer.
- Explorer loads the kit only through `pages.load()`; call it before `import w2kdlg`.
- `fileops.confirm()` answers No (or Cancel, if there is one) to Esc and the Close button. Plain letters never answer it (keys module), Alt+letter does.

## Test after the build
1. Right-click My Computer > Properties: 410x461, five pages, every button opens its window.
2. Properties of a file, a folder, a shortcut and several files; tick Read-only on a folder: the question about subfolders comes.
3. Delete a file: 419x133, Yes and No at the right. Shift+Delete, a folder, several, a shortcut (with the link).
4. Copy a file onto one of the same name: No leaves the old one, Yes to All asks once.
5. Alt once in Mouse Properties: the letters stay.
