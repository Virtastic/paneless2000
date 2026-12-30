# whatsthis2: the last What's This? gaps, popup colour, paragraph spacing

This folder builds on whatsthis/ and helpbtn/, which are already merged. It adds four things:
- the real Win2K text for each item of the Folder Options **Advanced settings** tree and the Taskbar **Start Menu
  Settings** list, shown when you click that item;
- the drive label field, the file name field and the drive Hardware list;
- WinHelp's 5 px gap between paragraphs;
- a decision on the popup colour: it stays #FFFFE1, see below.

As before, no text is written by hand.

## Coverage
These numbers come from the in-process audit, `tools/audit.py` → `data/audit/*.json`. The audit now also looks up
every row of a tree or list at that row's own click point.

| | before (whatsthis/) | now |
|---|---|---|
| Controls with real Win2K text | 256 / 265 | **261 / 265** |
| Win2K NO_HELP (no popup) | 2 | 2 |
| Missing | 7 | 2 |
| Advanced settings items (13) + Start Menu Settings items (8) | 0 / 21 | **21 / 21** |

- **Newly covered:** the drive label field, the file name field, and the drive Hardware "All disk drives:" list,
  plus both lists.
- **How the lists count:** clicking an item shows that item's text. Clicking the empty area of the list shows no
  popup, as in Win2K (see below).
- **Still missing (2):**
  - The Power **APM** checkbox. There is no text for it in powercfg's table.
  - The Mouse **Customize** list. Win2K maps it to 0, so it says "No Help topic…" there too.

## Where the list texts come from
- Win2K builds both lists with its "regtreeop" code (`HKLM\Software\Microsoft\Windows\CurrentVersion\Explorer\
  Advanced\Folder\*` and `...\Explorer\StartMenu\*`). Each key has `Text` and `HelpID`, for example
  `"%SHELL_HLP%#51130"`.
- Those keys are written by the **REGINST INF resources embedded in `shell32.dll`** and, for "Show My Documents on
  the Desktop" only, **`mydocs.dll`**. They are not in hivedef.inf.
- `tools/build2.py` reads the REGINST resource with whatsthis' data-only PE reader. It expands `[Strings]` and
  resolves every HelpID against the `[MAP]` and topics of the decoded `shell.hlp` and `windows.hlp`.
- All 22 keys resolve: 13 under Folder, and 9 under StartMenu including the "Start Menu Settings" group itself.
  The full trail (key, HelpID, context name, text, source INF) is in `data/regitems-full.json`.
- Items are matched by their exact Win2K wording, so ours have to read the same. shell2 already does:
  `lwc-w2k-folderoptions-view.gif` shows the same 13 rows in the same order.
- **Hit-testing follows Win2K's fldset WM_HELP code.** It hit-tests the tree at the mouse position:
  - an item there gets `ShowHelp(item)`;
  - no item means no popup;
  - F1 would use the selected item, but we have no F1 path.

## The three single controls
- **Drive Hardware list.** The label stays **"All disk drives:"**: that is authentic.
  - devmgr's own template (dialog 1410) says "&Devices:".
  - shell32 overrides that label with its string **9044 "All disk &drives:"**. Mouse's Hardware tab keeps "Devices:".
  - So we map that label to devmgr 1410's list view (1412, `idh_devmgr_hardware_listview`).
  - Nothing in branding/ changes.
- **Drive label field and file name field.**
  - In Win2K the "&Label:" and "File name:" statics exist but are hidden, so the edit has no visible caption.
  - The rule: the first visible `Gtk.Entry` on the page uses the dialog's `first_entry` control:
    - shell32 1080 / 14401, `IDH_FCAB_DRV_LABEL`;
    - shell32 1041 / 13156, `IDH_FPROP_GEN_NAME`;
    - the folder variant 1044 reuses 1041's entry: same edit ID, same dialog proc, and the text says "file or
      folder".
- These three fix-ups are data. They live in `regitems.json` (`assoc`, `first_entry`) next to the list items.

## Popup colour: #FFFFE1 is correct, so it stays
The task brief called the Microsoft capture white. It is not evidence of white:
- **`ms-uxguide-win2k-whatsthis-mouse.gif` cannot separate them.** It is a greyscale GIF with only 23 grey levels
  (0, 47…191, 196, 208, 255). #FFFFE1 (luma 252) and white both quantize to 255.
- **The Sams *Windows 2000 Professional in 10 Minutes* fig. 5.3 is a real Win2K What's This? popup.** It is a
  256-level greyscale scan, and it does separate them:
  - the popup interior measures **241**;
  - the white Preview field next to it measures **254**;
  - the dialog face measures 216.
- **A white popup would scan at 254.** #FFFFE1 through the scan's lightness conversion ((max+min)/2) gives 240.
  Our own popup run through the same conversion measures 238. See `screenshots/compare-popup-colour.png`.
- **The only colour WinHelp 4 capture is pale yellow** (`ms-foxpro-whatsthis-popup.gif`, dithered at 256 colours).
- **Not verified:** I did not find a full-colour Win2K capture. The decision rests on the measurement above.
- **What changed:** nothing in the code. A comment in `_Popup` records the reasoning.

## Paragraph spacing
- Every WinHelp popup topic paragraph is `\pard\sb75\sl-235…`. 75 twips is **5 px** at 96 dpi.
- `_Popup` now lays out each paragraph (`\n`) as its own Pango layout and stacks them 5 px apart, because Pango has
  no space-before attribute. Inline `{bmc}` bitmaps are handled per paragraph.
- Single-paragraph popups are unchanged: `mouse-motion-speed` is 0 px different from whatsthis/'s capture. So is the
  bitmap popup `mouse-motion-groupbox`.
- 165 of the shipped control entries have multi-paragraph text, for example Read-only and the Display monitor icons. See
  `screenshots/compare-paragraph-spacing.png`.

## What ships
- **`rootfs/usr/share/paneless/whatsthis/regitems.json`** (8 KB): only extracted text and IDs.
- **`patches/whatsthis-whatsthis2.patch`** changes `whatsthis/rootfs/.../paneless_whatsthis.py`:
  - `lookup(widget, pos=None)`: a new step 0 hit-tests trees and lists against `regitems.json`, scoped by window
    title and tab;
  - merges the `assoc`/`first_entry` fix-ups into dialogs on load;
  - the first-entry rule.
  - Without `regitems.json` it behaves exactly as before.
- **`patches/helpbtn-whatsthis2.patch`** changes `helpbtn/rootfs/.../paneless_helpbtn.py`:
  - passes the click point, in target-widget coordinates, to `lookup()`. A `TypeError` fallback covers an older
    module;
  - lays paragraphs out 5 px apart;
  - adds the colour note.
- **Both patches dry-run clean** against the current tree.

## Merge steps
```
patch -p1 < whatsthis2/patches/whatsthis-whatsthis2.patch
patch -p1 < whatsthis2/patches/helpbtn-whatsthis2.patch
cp whatsthis2/rootfs/usr/share/paneless/whatsthis/regitems.json whatsthis/rootfs/usr/share/paneless/whatsthis/
```
- Copying the file into whatsthis/rootfs means the existing `cp -a "$S/whatsthis/rootfs/." /` line in
  chroot-setup.sh ships it.
- The alternative is to add `cp -a "$S/whatsthis2/rootfs/." /` after that line.
- Do not copy `src/` or `data/` into the image. `src/` holds MYDOCS.DL_/mydocs.dll from the CD.

## Rebuild / test
- `tools/extract2.sh`: takes MYDOCS.DL_ from whatsthis/src's CD ISO (sha256 in `src/cd-files.SHA256SUMS`) and runs
  `build2.py`. It needs whatsthis/src.
- Python runs with `-I`. Nothing from the CD is executed.
- `tools/run.sh` is whatsthis' Xvfb/bwrap harness, adapted for the merged tree:
  - it starts from helpbtn/rootfs + whatsthis/rootfs;
  - it applies this folder's patches and data;
  - `BASE=1` gives the tree without them.
- `tools/shots.py` and `tools/mkcompares.sh` make `screenshots/{before,ours,ours-2x}` and `compare-*.png`.
- `tools/mkpatches.sh` regenerates the patches from `stage/`.

**Compares** (each is before | ours | real Win2K):
- `compare-folderoptions-adv-hideext.png`: the item popup; the real Win2K tree shows the same rows.
- `compare-folderoptions-adv-hidden.png`: the group item.
- `compare-taskbar-sm-cpanel.png`
- `compare-driveprops-label.png`
- `compare-driveprops-hardware.png`
- `compare-fileprops-name.png`
- `compare-paragraph-spacing.png`: zoomed, next to the WinHelp 4 colour capture.
- `compare-popup-colour.png`
- 2x grabs are in `screenshots/ours-2x/`. The paragraph gap doubles cleanly.

## Caveats
- **No real capture of these exact popups.** I found none for the Advanced-settings or Start-Menu-Settings item
  popups, so their text fidelity rests on the decode. I also found no real Win2K screenshot of the Taskbar >
  Advanced tab.
- **Keyboard F1 / Shift+F1 on a selected tree item** (Win2K uses the selection) is not wired. helpbtn's Shift+F1
  only enters click mode.
- **Bulleted popup topics** (`\fi`/`\li` hanging indent, e.g. the drive "Type:" text) still render the tab after
  the bullet as Pango's default tab, not WinHelp's hanging indent. This was not in scope.
