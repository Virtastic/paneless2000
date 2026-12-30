# dlgbuttons: Win2K caption buttons on dialogs

## What real Windows 2000 shows (refs/, see refs/SOURCES.md)
| Window | Real Win2K | PANELESS before | PANELESS with these patches |
|---|---|---|---|
| Property sheets (Display, Power, Date/Time, Accessibility, Regional, Mouse), Taskbar and Start Menu Properties, Folder Options | `? X` | `X` | `X` (unchanged: they already set MWM functions) |
| Run | `? X` | `_ X` | `X` |
| About Windows (winver) | `X` | `_ X` | `X` (exact) |
| Getting Started | `X` (no `_`: checked against the guidebookgallery first-run shot) | `_ X` | `X` (exact) |
| Drive Properties (branding), file Properties (explorer props.py) | `? X` | `_ X` | `X` |
| Shut Down / Log Off, message boxes | `X` | `X` | `X` (already exact, not touched) |

Evidence: `screenshots/compare-*.png` (columns: before | ours patched | real, plus a 4x zoom of the caption buttons).
Raw grabs: `screenshots/before/`, `screenshots/ours/`.

## Patches (dry-run clean from the project root)
```
for p in dlgbuttons/patches/*.patch; do patch -p1 < "$p"; done
```
- `branding-dialog-caption.patch`: `winver`, `paneless-drive-properties`
- `startmenu-dialog-caption.patch`: `RunDialog` in `paneless-startmenu`
- `everyday-dialog-caption.patch`: `paneless-welcome` (Getting Started)
- `explorer-dialog-caption.patch`: `props.py` (file/folder Properties sheet). This uses the same one-line pattern, but I did not grab it in the harness.

Each patch adds one line on realize: `get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE)`.
This is the same pattern `apps/paneless-cpl` Sheet, `cpl2/w2kdlg.py` and `shell2/w2kui.no_min_max` already use. No build-script change is needed.
Regenerate the patches with `tools/mkpatches.sh` (the edits are in `tools/edits.py`).

### Why MWM functions, not only the type hint or resizable flag
marco (`core/window.c` `recalc_window_features`) removes min/max only for window types other than NORMAL and DIALOG.
A `DIALOG`-hinted window keeps **Minimize**. `set_resizable(False)` only removes Maximize.
Minimize goes away only through `_MOTIF_WM_HINTS` functions (`mwm_has_minimize_func`), or for a transient modal dialog (MODAL_DIALOG type).
That is why winver, Run and Getting Started showed `_ X` even though they were already DIALOG and non-resizable.
Verified via `_NET_WM_ALLOWED_ACTIONS`: MINIMIZE is gone on all three. The tools/survey.sh output is listed below.

## The "?" (context help) button: not possible with stock marco. Documented limit.
I checked this against marco's source (mate-desktop/marco master, `src/core/prefs.c`, `src/ui/theme.c`, `src/core/frame.c`):
1. **button-layout is global.** `org.mate.Marco.general button-layout` is one string for all windows.
   There is no per-window or per-window-type layout, and themes cannot change it.
2. **There is no help button function.** Valid names are menu, appmenu, minimize, maximize, close, shade, above and stick (plus spacer).
   `appmenu` is never shown: `META_FRAME_ALLOWS_APPMENU` is never set.
3. **Toggle buttons cannot be per-window.** shade, above and stick can only be drawn with a theme of format 2 or later.
   The Redmond97 Millennium theme is `metacity-theme-1.xml`.
   The layout parser always adds the opposite button too (stick plus unstick, and so on), and exactly one of each pair is visible on every window.
   So repurposing `stick` as "?" (drawn as "?" in `dialog_set` and blank in `normal_set`, with the app watching `_NET_WM_STATE_STICKY` to enter What's This? mode) would put a 17 px dead zone in **every** normal window's caption.
   That zone would have its own tooltip, would not drag, and would toggle sticky when clicked. I rejected it: it breaks normal windows to fake dialogs.
4. Drawing "?" client-side inside the GTK window cannot sit in the marco caption, so it would break the frame look (excluded by the brief).

**Result:** dialogs now have the right *absence* of `_` and `[]`. Run, property sheets, Taskbar, Folder Options and Properties still lack the "?" that Win2K draws left of X.

**Path to an exact "?"** (needs a rebuilt marco package, not done here):
- Patch `rect_for_function()` so `META_BUTTON_FUNCTION_STICK` is shown only for frames of type DIALOG or MODAL_DIALOG that do not allow minimize.
  Alternatively, add a real `help` function keyed on a window property such as `_PANELESS_HELP_BUTTON` or `_NET_WM_CONTEXT_HELP`.
- Ship a theme of format 2 or later with `?` draw_ops, and relabel the tooltip in `theme-fixes/marco-win2k.po` to "Help".
- The app reacts to the click by entering What's This? mode (a ? cursor, then a tooltip-style popup).

That costs a marco source rebuild in the chroot (`apt-get build-dep marco`). It is too risky for today's deadline.

## Testing
- `tools/run.sh`: Xvfb on a free display (never :5) with bwrap over the extracted Ubuntu 26.04 root.
  It runs marco and the PANELESS / Redmond97 Millennium themes from the scratch build tree (`tf/`).
  The app rootfs trees are assembled into a scratch dir, with the patches applied when `PATCHED=1`.
- `tools/survey.sh OUT`: opens every dialog, grabs it with its frame, and prints type, MWM hints and allowed actions.
- `tools/compare.py`: makes the three-column compares.

Survey after the patches: winver, run and welcome have `mwm=[0x1, 0x24, ...]` and actions MOVE, SHADE, CHANGE_DESKTOP, CLOSE, ABOVE, BELOW (no MINIMIZE, no MAXIMIZE).
Everything else is unchanged.

## Not in scope / noticed
- Other DIALOG-hinted windows without MWM functions: accessories `calc.py`, apps2 `dlu.py`, apps `paneless-notepad`, filedlg dialogs, explorer `fileops.py`, network `bluetooth.py`.
  Some are correctly NORMAL-like in Win2K (Calculator has `_ X`), and modal transient ones already lose `_`. Check each owner's dialogs against refs before applying the same line.
- marco's window menu (Alt+Space) on dialogs still lists Roll Up / Always on Top. Win2K shows only Move and Close.
