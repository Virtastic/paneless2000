# fidelity4: small Win2K look gaps

Six gaps were in scope. Items 1 to 5 are fixed; item 6 (the greyed Maximize button) is not done.
Every patch passes a dry run against the current tree (after hidpi2, deskmenu and the shell3 rebase),
both one at a time and applied in order. None of them has been applied.

```
for p in fidelity4/patches/*.patch; do patch -p1 < "$p"; done
```

| Patch | File(s) | What it changes |
|---|---|---|
| `01-desktop-icon-grid.patch` | theme-fixes `paneless-fixes.css` | Desktop icon grid pitch is 75 px (was 82–84) |
| `02-notebook-tabs-raised.patch` | theme-fixes `paneless-fixes.css` (appended at the end) | The selected tab is drawn raised, 2 px taller and wider than the others, as in Win2K |
| `03-shutdown-dialog-layout.patch` | sounds `shutdown-dialog.py` (shutdown_dialog only) | Shut Down Windows dialog laid out exactly as Win2K's |
| `04-filedlg-help-button.patch` | filedlg `paneless_filedlg/opensave.py` | Open/Save dialogs get the "?" caption button and What's This? |
| `05-build-caption-gradient.patch` | `build.sh`, `chroot-setup.sh` | Stages `fidelity4/fix-caption-gradient.py` and runs it after `wmpolish/fix-frames.py` |

New file: `fidelity4/fix-caption-gradient.py`, used by patch 05. Nothing needs a marco rebuild, and no new packages are needed.

## 1. Desktop icon grid (patch 01)
- **Change:** the `XfdesktopIconView` CSS goes from cell-padding 0 and proportion 2.5 to cell-padding 2, proportion 2.21875 and label-radius 1. That gives 75 px slots.
  - xfdesktop spreads leftover height over the rows. On the Pixelbook work area (772 px logical) the leftover is smaller than rows - 1, so the pitch is exactly 75.
  - label-radius 1 keeps "My Documents" on one line. The default radius of 4 clips it.
- **Test:** the real xfdesktop 4.20 under Xvfb at 2x, 2400x1600, with a 28 px strut (`tools/desk.sh`), measured with `tools/meas.py`.
  - Icon tops before: 10/94/178/263/346 (pitch 84). After: 13/88/163/239/313 (pitch 75).
  - Icon-to-label gap is 38 px, the same as Win2K.
  - Re-checked with the deskmenu module loaded: positions are unchanged. Arrange Icons > by Name puts the icons on the 75 px grid (14/88/163/238/313), because deskmenu uses xfdesktop's own slot functions.
- **Compares:** `compare/compare-01-desktop-icons.png`, `compare/compare-01b-deskmenu-arrange.png`.
- **Left:**
  - The first icon starts about 11 px from the top; Win2K starts at about 3.
  - The first column is about 9 px right of Win2K's.
  - At 1024x768 the pitch is 81 (was 80). At 800x600 it is 80 (was 95). xfdesktop spreads the remainder, so exactly 75 everywhere needs an xfdesktop patch.

## 2. Raised selected notebook tab (patch 02)
- **Change:**
  - Every top tab uses the `notebook_top_checked` border image (@2 at 2x). The inactive one has 3 transparent top rows, which made the tabs flat.
  - Inactive tabs get a 2 px top margin. The checked tab gets -2/-2/-1 px margins.
  - The header gets 2 px side margins.
- **Test:** Mouse and Display Properties tabs measured at 1x against the real dialogs. Tops are panel-20 (selected) and panel-18 (inactive). Label text is at panel-15 and panel-13. All match Win2K; before, they were -22/-19/-13/-13.
- **Compares:** `compare/compare-02-notebook-tabs.png`, `compare/compare-02b-display-tabs.png`.
- **Left:** horizontal label padding is about 1 px off.

## 3. Shut Down Windows dialog (patch 03; the coordinator's follow-up items are included)
This patch is rebased on hidpi2. It replaces hidpi2's `set_pixel_size(32)` line: the new icon is 32 px art as well.

- **Change:**
  - **Icon:** the original shell32.dll icon 262 (monitor on a base unit), 32x32, embedded as base64. At 2x it is doubled nearest-neighbour. Against the real screenshot, 0 px differ.
  - **Layout:** a GtkFixed with Win2K's dialog-template positions, measured at 1x: icon (20,11), question (66,11), list 260x21 at (66,33), description 260 px wide at (66,65), OK / Cancel / Help 75x23 at x 164/245/326, y 133. The description now wraps after "so that", as in Win2K.
  - **Window size:** 417x269, the same as Win2K.
  - **Default button:** OK takes the default. The list's internal toggle button gets `receives-default=FALSE`, so the black ring is there from the start, with or without the combos GTK module.
  - **Keyboard:**
    - A dialog key handler makes Enter press OK while the list has the focus.
    - Enter on a focused Cancel or Help still presses that button.
    - Arrow keys still change the choice.
- **Tests:**
  - At 1x, 18 px of the whole dialog differ from the real one: 10 anti-aliasing pixels in the caption text and 8 button-corner pixels.
  - At 2x, everything below the banner is the exact double of 1x.
  - Keys, with and without the combos module (`tools/sdkeys.sh`): Return gives halt, Down+Return gives reboot, Up+Return gives halt, Escape cancels, Tab+Return gives OK, Tab+Tab+Return gives Cancel, Alt+Down Down Return Return gives reboot.
- **Log Off:** that dialog's layout belongs to shell3 patch 02, so patch 03 leaves it alone.
  - shell3 02 applies before or after patch 03, with an identical result.
  - Tested together at 1x with the new caption: 234 px differ from the real dialog (all caption text anti-aliasing plus 4 corner pixels).
  - At 2x, 4 px differ from doubled 1x.
  - Keys: Return gives logout, Escape cancels, Tab+Return gives No.
- **Compares:** `compare/compare-03-shutdown-dialog.png` (2x: before | after | real x2), `compare/compare-03b-shutdown-1x.png`, `compare/compare-03c-logoff-2x.png`.
- **Left:** the 2x banner is the security workstream's redrawn `banner-small-2x.png`. It is not the doubled original: the flag is smaller and the green swoosh is missing. At 1x the banner is exact.

## 4. "?" on the Open/Save dialogs (patch 04)
- **Change:**
  - The dialog announces `_NET_WM_CONTEXT_HELP` through `paneless_helpbtn.enable()` (helpbtn's What's This? mode). That import is guarded.
  - On realize, the dialog sets the WM functions to move, resize and close. helpbtn's marco shows "?" only on windows without Minimize/Maximize.
- **Test:** the "?" is drawn at the same x as the real one (523). Clicking it gives What's This? mode, and clicking a control shows "No Help topic is associated with this item." with no traceback.
- **Compares:** `compare/compare-04-open-dialog-help.png`, `compare/compare-04b-open-caption-x4.png`, `compare/compare-04c-open-whatsthis.png`.
- **Left:**
  - whatsthis/ has no comdlg32 texts, so every control gets the generic text.
  - Escape right after a What's This? popup did not visibly close the dialog. Not investigated.

## 5. Caption gradient ends at the caption buttons (fix-caption-gradient.py + patch 05)
This is done in the metacity theme format. No marco change is needed.

- **How it works:** the theme's `title` piece covers exactly the caption between the icon and the first right-hand button.
  - In that piece the script draws the gradient again, from its left edge (or, in dialog styles with no icon, from the caption's left edge, using a negative x) to its right edge.
  - The button cells are made caption-high (18 px) and filled with the end colour (#A6CAF0 active, #C0C0C0 inactive). The old artwork is included 1 px lower, so it does not move.
  - The icon cell is filled with the start colour.
  - The right titlebar edge is filled with the end colour.
  - In dialog styles the title text is drawn in the titlebar piece, so it is drawn again in the title piece. The two halves join seamlessly because the title piece is clipped.
- **Scope:** about 10 frame styles (normal, fixed, maximized, dialog; focused and unfocused). Utility styles are untouched.
- **Build behaviour:** the script is idempotent (marker comment) and edits `metacity-theme-3.xml`, which marco uses.
  - It must run after `helpbtn/make-theme3.py` and `wmpolish/fix-frames.py`. Patch 05 puts it right after fix-frames.
  - If it fails, the build continues with the old gradient (`|| echo "!! ..."`).
- **Tests:** marco +paneless3 (wmpolish build) and the hidpi2 +paneless4 debs, both under Xvfb.
  - Shut Down caption: 3506 px differed from real before, 10 after (title-text anti-aliasing).
  - Notepad caption from x=130 (after the title text): 4426 differed before, 0 after.
  - Open dialog caption: 5995 before, 75 after (text only).
  - Unfocused, maximized and fixed-size windows were checked as well.
  - 2x output is the exact double of 1x with both marco builds.
- **Compares:** `compare/compare-05-caption-gradient.png` (Notepad, Shut Down and Open; before | after | real), `compare/compare-05b-caption-unfocused-max.png`.
- **Left:** in dialog styles the first 18 px keep the old full-width ramp, at most 1 colour level off.

## 6. Calculator's greyed Maximize: not done
- marco has no disabled-button state, and the theme format cannot detect "minimize without maximize". A theme-only trick would put the visible Minimize where clicks do not minimize, so it was rejected.
- It needs a marco patch on top of hidpi2's `marco/build-marco.sh` (patches 1001–1004, version +paneless5). The design:
  1. In `meta_frame_layout_calc_geometry` (`src/ui/theme.c`), still lay out the maximize slot when the frame flags have ALLOWS_MINIMIZE but not ALLOWS_MAXIMIZE, for normal (non-dialog) windows.
  2. Draw that slot with a spare theme function's ops (for example `unstick` normal), which `fix-caption-gradient.py` (or a sibling script) fills with greyed maximize artwork.
  3. In `src/ui/frames.c` (`get_control` / prelight / press), make the slot return `META_FRAME_CONTROL_NONE`, so it never prelights, presses or maximizes.
- Calculator then shows Minimize, greyed Maximize and Close, matching `qa/refs/gbg_applications_office_calculator_win2000pro.png` (see `compare/compare-05b-caption-unfocused-max.png`).

## Notes for the merge
- **Overlaps:**
  - shell3 02 (Log Off) is compatible in either order.
  - shellfolders `08-shellfolders-theme-fixes.patch` already fails against the current tree in its hunk 2 (line 46). That is unrelated to patches 01 and 02, and it fails the same way with or without them.
- **Host change at 08:34 today:** the host's Xvfb was upgraded from 21.1.26 to 26.1.0. That version reports its RandR monitor as 1280x1024 whatever `-screen` says.
  - This breaks Xvfb harnesses: maximized windows become 1280 px wide, and xfdesktop lays out on the wrong monitor size.
  - `tools/desk.sh` now starts Xvfb with `-noreset` and runs `xrandr --setmonitor eDP-1 WxH...`. Other harnesses (for example `helpbtn/tools/run.sh`) need the same fix.
- **Tools:**
  - `tools/desk.sh`: desktop harness.
  - `tools/cgtry.sh` and `tools/cgshots.sh`: caption tests on top of `helpbtn/tools/run.sh`.
  - `tools/sdkeys.sh`: dialog key tests.
  - `tools/capcmp.py`: row diffs.
  - `tools/sbs.py`: compare sheets (`SBS_VERT=1` stacks them).
  - `tools/meas.py`: icon rows.
  - `tools/nbtry.sh` and `tools/sdtry.sh`: earlier tab and dialog probes.
  - These are test helpers; none of them is staged into the ISO.
