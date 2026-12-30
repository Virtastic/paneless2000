# Round 11, area tools: how to merge

1. From the project root, in this order (names sort the same way): `for p in qa/round11/tools/patches/*.patch; do patch -p1 < "$p"; done`.
   `tools/mkpatches.sh` rebuilds them and tries them in sequence on a copy of the untouched project; result equals `rootfs/` here.
2. Pictures (no text patch): every line of `patches/FILES.txt`, copied from `rootfs/` here to the same path in the project.
3. No new Ubuntu package, no new sudoers or polkit rule, no build step, no service.

## New files
| File | Module | What |
|---|---|---|
| `usr/local/lib/paneless/admintools/w2klist.py` | admintools | lists and trees of the consoles, drawn as comctl32 5.81 does |
| `.../admintools/owncerts.py`, `certwiz.py` | admintools | the user's own certificates (`~/.pki/nssdb`), Import and Export Wizard |
| `.../admintools/dxtest.py` | admintools | tests of the DirectX Diagnostic Tool |
| `usr/share/paneless/cpl2/dlg/msinfo32/DIALOG_970.txt`, `dlg/dxdiag/DIALOG_117.txt` | admintools | dialog templates |
| `usr/lib/paneless-systools/bkwizard.py` | systools | Backup and Restore Wizards; the certificate wizards use it too |
| `usr/lib/paneless/cpl2/progdefaults.py` | cpl2 | Set Program Access and Defaults |
| pictures: 10 admintools icons (5 in 16, 5 in 16@2), 5 systools `pictures/`, 2 cpl2 `img/appwiz-defaults-lg*` | as the path says | 32 more admintools icons are replaced |

## Things to know
- `10-sharing-page.patch` first if only one can go out: release 6 lost the Sharing and Security pages of every folder and the Properties of drives (see REPORT.md).
- `15-server-addresses.patch` changes `linuxapps/rootfs/etc/xdg/xfce-mimeapps.list` and the MimeType line of `paneless-explorer.desktop`: `update-desktop-database` must run afterwards (the build does).
  It touches `shellns.py` and `explorer.py`, which frames' `08-explorer-folders.patch` changes in other places.
- **Clash with frames:** `06-explorer-web-pane.patch` and frames' `08-explorer-folders.patch` both correct the letters of the big web view title in `w2kdraw.py`. If frames goes in first,
  take `patches-after-frames/06-explorer-web-pane.patch` instead (mine for the title, because it also breaks the lines by the real widths; the rest of frames' changes stays).
  Order dialogs, frames, tools with this file: everything applies and parses (`patches-after-frames/`). The mix itself has not run in a machine yet.
- `06z-pane-paragraphs.patch` touches `shellfolders.py`, which the dialogs agent also edits.
- `01b-event-viewer`, `09-disk-management` and `01` belong together (`on_line()`, `popped` in `mmc.py`).
- `16-performance-toolbar` belongs to `01`: without it Performance shows one toolbar button.
- A running Explorer keeps the old modules until the next logon.
