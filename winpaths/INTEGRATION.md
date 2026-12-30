# winpaths: Windows 2000 paths everywhere (presentation only, reversible)

## What was wrong (verified in the Xvfb harness, see screenshots/compare-*.png)
- Explorer already mapped home and removable media (`explorer/.../shellns.py`), but:
  - system folders showed as `C:\usr\bin`, `C:\opt`...;
  - typing `%USERPROFILE%`, `%SystemRoot%\system32` or `My Documents\Projects` in the Address bar gave "Cannot find";
  - `C:\WINNT\...` only worked through the `/WINNT` symlink, case-sensitively.
- Open/Save dialog: the File name history list showed POSIX paths. `%USERPROFILE%\...\a.txt` gave "File not found",
  and `sub\file.txt` was taken as a filename with a backslash in it.
- Print to File: `%USERPROFILE%\out.prn` was saved under My Documents as a literal name.
- Start > Run: `C:\WINNT\system32`, `%USERPROFILE%`, `"C:\Program Files\x\y.exe" arg` were all "Cannot find the file".
  Browse... wrote a POSIX path into the box.
- Game setup dialogs (yad/zenity) showed `/home/<user>/Games/...`, `/media/...`, `/usr/share/...`.

## Design: no new module
- **GTK/Python apps** use the existing explorer module `shellns` (Explorer, filedlg and now the Run dialog).
- **Shell scripts** use cmd's existing `wincmd winpath` (the exact mapping behind the cmd prompt).
- shellns gains:
  - `ALIASES`: built at import from branding's `/usr/share/paneless/drive-c` (data-driven: whatever links
    branding puts there). Examples: `system32 -> /usr/bin`, `Fonts`, `Media`, `Temp -> /var/tmp`,
    `Web\Wallpaper`, `Program Files -> /opt`. It also has `~/.config` = `...\<user>\Application Data`.
    A real path is shown under its Win2K name, and the Win2K name resolves back.
  - Lookup order for `C:\...`:
    1. special folders;
    2. profile aliases;
    3. the profile;
    4. an existing logical path at `/`, so `/WINNT/system32` stays on the symlink and the Folders tree stays in sync;
    5. the other aliases;
    6. `C:\` + the path.
  - `expand_env()` handles `%USERPROFILE% %HOMEDRIVE% %HOMEPATH% %SystemRoot% %windir% %ProgramFiles%
    %CommonProgramFiles% %ALLUSERSPROFILE% %APPDATA% %TEMP% %TMP% %USERNAME% %COMPUTERNAME%`, with the same values
    as cmd's cmdrc. Unknown names fall back to the real environment.
  - `resolve_ci()` resolves case-insensitively (`c:\winnt\SYSTEM32`). Quoted input is accepted, and so is
    `My Documents\sub` / `Desktop\x`. `display_name()` and `parent_of()` know alias roots: `/usr/bin` is titled
    "system32" and Up goes to C:\WINNT.
  - New helpers: `to_win(path)` and `from_win(text)`.
  - POSIX input (`/...`, `~/...`, `$HOME/...`) and URIs work as before.
- Unmappable paths stay `C:\` + the path with backslashes, as in cmd. Removable media keep the branding/udev
  letters through `DRIVES`.

## Patches (`patch -p1 < winpaths/patches/NN-*.patch` from the project root, all dry-run clean)
| Patch | File(s) |
|---|---|
| 01-explorer-shellns-winpaths.patch | explorer/rootfs/usr/lib/paneless-explorer/shellns.py |
| 02-filedlg-winpaths.patch | filedlg/.../paneless_filedlg/opensave.py: the MRU list shows Win paths; `%VAR%`, `My Documents\x` and `sub\f.txt` are accepted. printdlg.py: Print to File expands `%VAR%` and `C:\` |
| 03-startmenu-run-winpaths.patch | startmenu/rootfs/usr/local/bin/paneless-startmenu: Run resolves Win paths through shellns (lazy import from `$PANELESS_EXPLORER_DIR` or `/usr/lib/paneless-explorer`; if it is missing, Run behaves as before). Browse... fills in the Win path |
| 04-games-dialog-winpaths.patch | games/paneless-game: `wp()` calls `wincmd winpath` (with an inline cmdrc-equivalent fallback). Every dialog path is wrapped. Backslashes are doubled because yad/zenity `--text` run g_strcompress, so `\n` inside `...\User\nethack` would otherwise break the line (this was verified with zenity) |

Apply order: 01 first; 02 and 03 depend on it at runtime. 04 is independent.
No chroot-setup.sh change is needed: the files are already installed by the existing copy steps. Explorer is
byte-compiled by `compileall` there.

## Tests
- `tools/test_shellns.py <libdir>`: round trip real path -> Win text -> real path for 11 paths, plus 13 typed
  forms. With `PANELESS_DRIVE_C=branding/rootfs/usr/share/paneless/drive-c` it shows 0 failures.
- `tools/shots.sh before|after DIR`: runs in the filedlg harness (`filedlg/tools/run.sh`, two instances; for after,
  set `EXTRA_BINDS="--ro-bind <stage> /tmp/st --ro-bind <patched opensave.py> ... "`). `tools/compare.sh DIR`
  builds `screenshots/compare-*.png`.
- `py_compile` passes for shellns.py, opensave.py, printdlg.py and paneless-startmenu. `bash -n` passes for paneless-game.

## Remaining / not done
- cmd itself is unchanged. `cd /usr/bin` there still shows `C:\usr\bin`, while Explorer now shows
  `C:\WINNT\system32` for the same folder. `cd C:\WINNT\system32` is the same in both. To align them, wincmd's
  `winpath` and cmdrc's `_m2k_winpath` would need the same drive-c alias table.
- `paneless-explorer %USERPROFILE%` on the command line is not expanded: `resolve_arg` only sends `X:\` forms to
  parse_address. This is a one-line follow-up in explorer.py.
- Run opens a resolved folder with the default folder handler. That is Explorer on the image; in the harness it
  was baobab.
- `%TEMP%` maps to `C:\WINNT\Temp` (/var/tmp), not Win2K's per-user `Local Settings\Temp` short-name path.
  `%ALLUSERSPROFILE%` has no real folder behind it.
- yad itself was not available in the harness. The games dialog was verified with the zenity fallback, which
  uses the same `--text` escaping.
- No real Win2K capture with a deep `C:\Documents and Settings\...` Address bar was found online (see refs/SOURCES.md).
