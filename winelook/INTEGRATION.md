# winelook/ - Windows programs under Wine look like Windows 2000 (round 2)

Round 1 (merged) set the registry look: colours, metrics, fonts, crash box and icons. Round 2 adds **one patch set on
Ubuntu's Wine source**, rebuilt and shipped as the package `wine-paneless-look`. It also extends the `apply-look` hook.

Everything below was tested in my own VM. The VM ran the current trial ISO in a live session at 2400x1600, with marco and
the PANELESS theme. Wine was Ubuntu's `10.0~repack-12ubuntu1`, with the real `wine/rootfs/.../paneless-wine` and its
prefix (Gecko included). The real Win2K Arial, Times New Roman and Courier New from `office/` were installed. Scales
were 1x and 2x. See "Test status" for what that covers and what it does not.

## Files
| Path | What |
|---|---|
| `rootfs/usr/lib/paneless/wine/apply-look` | Hook for wine/ (LOOK_VERSION 4). Idempotent. Takes `WINEPREFIX` from the environment and runs at prefix creation and at every login. See the table below. |
| `rootfs/usr/lib/paneless/wine/w2kicons.dll` | **Rebuilt.** Every image now also has a 32 bpp copy whose alpha comes from the AND mask. This removes the black boxes behind places-bar and Look-in icons at 1x. **My Computer** now uses explorer.exe #100 (Win2K's DefaultIcon is `explorer.exe,0`). **My Documents** now uses mydocs.dll #100. Round 1 had used shell32 #16, and mydocs #101, which is *My Pictures*. Sources are in `src/icons/` (alpha versions) and `src/w2kicons.rc`, made with `tools/ico-add-alpha.py`. |
| `rootfs/usr/lib/paneless/wine/drwtsn32.exe` | Unchanged since round 1 (Win2K crash box). |
| `debs/wine-paneless-look_10.0~repack-12ubuntu1+paneless1_amd64.deb` | **The rebuilt Wine files** (10 files, 9.7 MB, sha256 `fafa5bcf...dec51b`). It holds `x86_64-unix/win32u.so` and `winex11.so`, plus `user32.dll`, `comdlg32.dll`, `shell32.dll` and `winecfg.exe` for both `x86_64-windows` (64-bit programs) and `i386-windows` (32-bit programs through WoW64). |
| `patches/wine-10.0~repack-12ubuntu1-paneless.patch` | The source patch: 22 files, about 1370 lines, with a header that says what each DLL gets. It dry-runs clean against the pristine Ubuntu source (`git archive` of the quilt-applied tree). After `-p1` plus `src/wine/copy-into-tree.sh`, the six DLL directories are byte-identical to the tree I built and tested. |
| `src/wine/` + `copy-into-tree.sh` | Binary resources the patch refers to, because diff cannot carry them: Win2K message-box icons, Open-dialog places and toolbar art, the About banner (1x and 2x, from branding/'s winver art), and the Win2K Desktop icon. |
| `tools/configure-wine-source.sh`, `tools/build-wine-look-deb.sh` | Rebuild recipe (see "Wine updates"). |
| `patches/01-build-stage-winelook-debs.patch` | **Project patch** for build.sh: stage `winelook/debs`. Dry-runs clean with no fuzz on the current build.sh. |
| `patches/02-chroot-install-wine-paneless-look.patch` | **Project patch** for chroot-setup.sh: `dpkg -i` the package after flatpak-share and before cleanup, so before updatesafe. It installs only if the package's `Depends` names the exact installed libwine; otherwise it prints `!! wine-paneless-look not installed`. Dry-runs clean with no fuzz; `bash -n` passes. |
| `screenshots/compare-*.png`, `ours-*.png` | Real Win2K on the left, ours on the right. The 2x references are the real screenshot nearest-doubled, which is the target. |
| `refs/` | Real Win2K references. `ms-browseforfolder.gif` is new; see `refs/SOURCES.md`. |

The round-1 `wine-10.0-win32u-integer-dpi-scale-nearest.patch` is **gone**. It is now part of the big patch, so do not
apply it separately.

## Merge steps
1. `winelook/rootfs` is already copied by chroot-setup.sh (`cp -a "$S/winelook/rootfs/." /`). Nothing to add.
2. `patch -p1 < winelook/patches/01-build-stage-winelook-debs.patch` and `patch -p1 < winelook/patches/02-chroot-install-wine-paneless-look.patch`.
3. Build log: `winelook: Windows 2000 builds of Wine's ...` with no `!!` line after it.
4. Nothing for wine/ to change. `paneless-wine` already calls apply-look when it creates the prefix, at every login
   (`prefix --background`), and after a Wine update.

Without step 2 the image still gets everything that apply-look does: the registry look, Win2K names, icons, and doubled
Wine programs. It does not get the items marked **(pkg)** below.

## What the rebuilt Wine does (pkg)
| Item | Change | Tested |
|---|---|---|
| Wine glass in title bars | winex11: no IDI_WINLOGO fallback icon for WS_EX_DLGMODALFRAME windows. An unowned modal frame with no icon and no min/max box is typed `_NET_WM_WINDOW_TYPE_DIALOG`. | Message boxes, Open/Save, Browse, About, crash box: no icon, as on Win2K. Normal windows keep their own icon. |
| Message-box icons | user32 `oic_*.ico` = Win2K's exclamation, stop, information, question, application and Windows-logo icons. | All four types at 1x and 2x, 64- and 32-bit (`ours-messageboxes-1x.png`, `compare-messagebox-*.png`). |
| "?" caption button | user32 maps DS_CONTEXTHELP to WS_EX_CONTEXTHELP, as Windows does. winex11 puts `_NET_WM_CONTEXT_HELP` in WM_PROTOCOLS (helpbtn/'s marco then draws `? X`) and turns marco's click into SC_CONTEXTHELP. win32u implements SC_CONTEXTHELP: help cursor, then a click sends WM_HELP to the control under it; Esc or a right click cancels. | Open dialog and property dialog show `? X`. Clicking ?, then the Name box, gave the help cursor and WM_HELP for control 105 (`ours-contexthelp-1x.png`). Esc after ? cancels: no WM_HELP, and the dialog stays open. |
| Open / Save As | comdlg32 uses the Win2K layout. The places bar is dark grey (COLOR_3DSHADOW) with white labels, the current place sunken and the hot one raised. Labels: History, Desktop, My Documents, My Computer, My Network Places, with Win2K icons and real transparency. The toolbar has Back (greyed until you navigate), Up One Level, Create New Folder and a Views drop-down (Large Icons, Small Icons, List, Details), with no separator line and the Views icon placed as on Win2K. Labels "Save in:" and **"Save as type:"**. `? X` caption. | 1x and 2x, 64- and 32-bit (`compare-open-*.png`, `compare-save-1x.png`, `compare-open-lookin-1x.png`). |
| Browse for Folder | shell32: Desktop lists My Documents, My Computer, My Network Places, Recycle Bin in Win2K order (the tree is no longer sorted alphabetically at the Desktop level), with the Win2K Desktop icon. | 1x and 2x (`compare-browse-*.png`). |
| 2x = exact pixel doubling | win32u: DPI-unaware windows are scaled with a plain pixel copy (STRETCH_DELETESCANS) when the factor is an integer, instead of bilinear. | Measured on the 2x captures: **0 non-uniform 2x2 blocks** in message box, Open, Save, Browse, About, crash box, and the 32-bit Open and property dialog. In regedit the only mismatches were the 96 blocks under the mouse cursor. |
| Window placement | win32u: CW_USEDEFAULT windows cascade as on Win2K. Each new one steps by caption height + frame from the work-area origin and wraps after 1/4 of the work area. Default size is 3/4 of the work area. Dialogs that centre themselves still centre (installers use DS_CENTER or their own code). marco honours PPosition, so no WM change is needed. | Three CW_USEDEFAULT windows step diagonally (`ours-cascade-1x.png`). Notepad reopens where it was closed, as it does on Win2K. |
| About box | shell32 ShellAbout uses the Win2K layout: 413x303, Windows 2000 banner (a separate 2x banner, so 2x is not blurred), "Microsoft (R) <app> / Version 5.0 (Build 2195: Service Pack 4) / Copyright (C) 1981-1999 Microsoft Corp.", licensed to RegisteredOwner/Organization, an etched line, "Physical memory available to Windows: N KB", OK. Text that Wine's own programs pass ("Wine Notepad", author e-mails) is dropped. | Our test program and Wine Notepad > Help > About at 1x and 2x (`compare-about-*.png`, `compare-notepad-about-2x.png`). |
| No "About Wine" | user32: the system-menu entry is removed. | Not seen either way: under marco, Alt+Space and the caption icon open marco's own window menu. The change matters only for programs that pop up or read their system menu themselves. |
| Strings | shell32: "Control Panel", Win2K shutdown prompt, Run text ending "...and Windows will open it for you.", "Recycle Bin". winecfg: title "Application Compatibility". | winecfg title (`ours-winecfg-1x.png`). Run and shutdown were not opened. |

## What apply-look sets
Round 1's table still applies (colours, metrics, Tahoma, MS Sans Serif at 1x, LogPixels, crash box, sounds, places
bar, no virtual desktop). Round 2 adds or changes:

| Area | Setting | Why |
|---|---|---|
| Fonts | Real Win2K **Arial / Times New Roman / Courier New** whenever `/usr/share/fonts/truetype/paneless-win2k/{arial,times,cour}.ttf` exist (office/): their Wine `Fonts\Replacements` rows are deleted, so Wine finds the real faces through fontconfig. Liberation is used only for a missing file. The font state is part of the stamp (`fonts=www`; `l` = Liberation), so the look is reapplied when office/ adds or removes them. | Tested with the files installed (`fonts=www`), and earlier with them absent. |
| Desktop names | `LocalizedString` / default: My Documents, Recycle Bin, My Network Places. The "/" (Unix root) desktop item is removed: the Linux file system stays reachable as Z:. My Network Places and Recycle Bin are added to the desktop namespace. Written to both registry views (64-bit and Wow6432Node). | Wine says "Documents", "Trash", and has a "/" item. |
| Wine's own programs | Image File Execution Options `dpiAwareness=0` for clock, control, dxdiag, hh, msiexec, msinfo32, notepad, oleview, regedit, taskmgr, uninstaller, view, winecfg, winedbg, winefile, winemine, winver and wordpad (both views). | Their manifests declare them DPI-aware, so at 2x they drew natively (1-px lines, other font sizes; 2.7% of regedit's blocks were not doubled). Now they are doubled like every Win2K program (regedit: 0 apart from the mouse cursor). This includes the **MSI installer UI**. |
| Prefix DLL copies | Every login, at the cost of one `stat` per file: if the prefix's `system32`/`syswow64` copies of user32, comdlg32, shell32 or winecfg differ from the installed ones, they are copied over. Only copies carrying Wine's "Wine builtin DLL" mark are touched. | Wine loads DLLs from /usr/lib, but icons are read from the prefix copies (the Desktop icon is `shell32.dll,-35`), and wineboot refreshes those only when the Wine version changes. Covers installing and removing the package on existing prefixes. Tested: the first run copied, the next run took 0.08 s. |
| Stamp | `look=4 scale=S fonts=XXX wine=<wine --version>` | A Wine update re-applies the look, since `wineboot -u` resets some shell32 keys. |

## Wine updates (coordinate with updatesafe/)
- `wine-paneless-look` has `Depends: libwine (= 10.0~repack-12ubuntu1)`. Its preinst diverts the 10 stock files to
  `FILE.ubuntu` (`dpkg-divert --package wine-paneless-look --rename`), and its postrm removes the diversions, which moves
  the stock files back.
- **`apt upgrade` and unattended-upgrades** never remove packages. A new libwine/wine/wine64 is therefore **held back**:
  Wine stays at the version our DLLs were built for and never mixes builds. Cost: Wine security updates wait for a
  rebuild of this package. They are rare; wine is in universe.
- **`apt full-upgrade`** (or `apt install wine`) removes `wine-paneless-look`, whose postrm restores the stock files, and
  then upgrades Wine. The result is coherent stock Wine plus the registry look, which apply-look re-applies because
  the stamp contains the Wine version. paneless-wine's `wineboot -u` and apply-look's copy refresh then make the prefix
  copies stock as well. What is lost: the (pkg) items above, until a rebuilt package is installed.
- **Tested in a throwaway fake-root Ubuntu 26.04** with the real debs, a libwine repacked as `10.0~repack-12ubuntu2`,
  and stubs for two libraries the test root lacked:
  - `dpkg -i` added 10 diversions, and `dpkg --verify libwine wine-paneless-look` was clean.
  - `dpkg -r` restored the stock md5s and left no `.ubuntu` files.
  - `apt-get install ./libwine_ubuntu2.deb` gave "REMOVED: wine-paneless-look", then the upgrade. Afterwards there were
    0 diversions, `dpkg --verify libwine` was clean, and no leftovers remained.
  - libwine's zlib1.dll trigger is unaffected, because our package does not ship zlib1.dll.
- **updatesafe:** `paneless-reapply --build` skips every path that dpkg has diverted (`p in div`) and records only
  local (`:`) diversions. Our files belong to `wine-paneless-look` with matching md5sums, so they are neither "divert" nor
  "lost" entries, and paneless-reapply never restores our DLLs over a newer Wine. I checked this against its source and
  did not run it. The package version `10.0~repack-12ubuntu1+paneless1` sorts below `...ubuntu1.1` and `ubuntu2`, so
  pins and security-safe-version rules are not affected.
- **Rebuild for a new Ubuntu Wine (about 15 min on 12 threads):**
  1. `apt-get source wine=<new>`.
  2. `patch -p1 < winelook/patches/wine-...-paneless.patch`, then `src/wine/copy-into-tree.sh <tree>`.
  3. Install the Build-Depends.
  4. Run `tools/configure-wine-source.sh`.
  5. `make -j12 dlls/win32u/all dlls/winex11.drv/all dlls/user32/all dlls/comdlg32/all dlls/shell32/all programs/winecfg/all`.
  6. Set `WINEVER` in `tools/build-wine-look-deb.sh`, then run `build-wine-look-deb.sh <tree> <outdir>`.

  If the patch no longer applies, the build log's `!!` line says the package was skipped, and the image falls back to stock Wine plus the registry look.

## Other checks asked for
- **Wine Start-menu or Open With entries:** the file lists of wine, wine64, libwine, wine-common and fonts-wine contain no
  `/usr/share/applications`, menu or mime files. They ship only `/usr/share/doc/wine/examples/wine.desktop`, which is not
  installed as an entry, a hicolor `wine-stable.svg` and the `*-stable` launchers. Nothing to hide. paneless-wine
  already disables winemenubuilder while it builds the prefix.
- **Top-left windows:** fixed by the cascade above (pkg). Without the package, Wine still asks for (0,0) and marco
  honours it.

## Test status
**Tested** (my VM, the real paneless-wine, real Win2K fonts, the exact files of the shipped deb, 64-bit `ctltest.exe` and
32-bit `ctltest32.exe` from `tools/ctltest.c`):
- message boxes (four types)
- Open, Save As and Look in
- Browse for Folder
- ShellAbout and Notepad About
- crash box
- `?` + WM_HELP
- cascade
- winecfg title
- regedit and Notepad at 2x
- exact doubling measured on every 2x capture
- apply-look at 1x and 2x, idempotence, the copy refresh

**Tested only in the harness:**
- Wine came from bind-mounted package contents, not from `dpkg -i` in the VM: the live /cow was too small for libwine.
  The package install, remove and update path was tested in a fake-root Ubuntu instead, so the two halves were tested
  separately.
- The scale was switched with `PANELESS_SCALE` / `paneless-hidpi --apply`, not on a Pixelbook.

**Not tested:**
- the chroot-setup block in a real build
- a real installer (.msi/.exe)
- Run and Shut Down dialogs
- Wine Explorer windows
- tray icons
- sounds (no audio in the VM)
- real Pixelbook hardware

## Gaps (honest list)
1. Win2K greys the caption X on Yes/No message boxes. marco cannot draw a disabled close button, so ours stays active
   (pressing it does nothing).
2. Look in shows Wine's drives: (Z:) for the Linux root, the live CD as "(D:)" with its volume label, and (E:). This is
   wine/'s drive mapping.
3. The Views drop-down button is drawn raised, not sunken, while its menu is open (comctl32, not rebuilt). Its arrow
   sits 2 px further right than on Win2K. Open-dialog client width differs from Win2K by 1-2 px.
4. winecfg's tabs and text still say Wine. Only the title is changed, and it is hidden from menus by wine/.
5. Wine's regedit and Notepad are Wine's programs: grey hive icons in regedit, the status bar shows the computer name,
   the menus are Wine's. Real Win2K programs are not affected.
6. The places-bar sunken/raised frames are drawn by us in custom draw. They match the reference at 1x and 2x, but hover
   timing follows Wine's toolbar.

## Evidence
`screenshots/`:
- message boxes: `compare-messagebox-1x/2x`
- file dialogs: `compare-open-1x/2x`, `compare-open-lookin-1x`, `compare-save-1x`, `compare-browse-1x/2x`
- About boxes: `compare-about-1x/2x`, `compare-notepad-about-2x`
- regedit: `compare-regedit-2x`
- our own captures: `ours-messageboxes-1x`, `ours-contexthelp-1x`, `ours-cascade-1x`, `ours-controls32-2x`, `ours-crash-2x`, `ours-winecfg-1x`

Round-1 images (`compare-notepad-*`, `compare-regedit-1x`, `compare-crash-1x`, `ours-controls-*`) are unchanged.

## +paneless3 (2026-12-25)
Adds the script host (vbscript, jscript, wscript, cscript, wshom.ocx, scrrun) and user32's own message box layout. The four icons of wscript.exe (`w2k_*.ico`) are binary: the patch
does not carry them, they lie in `src/wine/tree/programs/wscript/`. `apply-look` is at LOOK_VERSION 8 (`script_types()`). What it does and how it was tested: `winapps/PLAN.md`.
