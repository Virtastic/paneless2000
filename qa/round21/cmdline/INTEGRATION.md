# cmdline (round 21): edit, debug, edlin, nbtstat, rsh/rcp/rexec, mode com

## Files (whole files in rootfs/, patches in patches/, `patch -p1` from the project folder)
New, in `cmd/rootfs/`:
- `usr/local/lib/paneless/cmd/dosedit` (755) the MS-DOS Editor
- `usr/local/lib/paneless/cmd/dosdebug` (755) debug
- `usr/share/paneless/cmd/edithelp.txt` (644) help pages of the editor

Changed:
- `cmd/rootfs/usr/local/lib/paneless/cmd/wintools`: edit, debug, edlin, nbtstat, rsh, rcp, rexec, mode com/lpt, print
- `cmd/rootfs/usr/local/lib/paneless/cmd/wincmd`: `lpt_route`, `to_serial`, copy to a rerouted LPT
- `cmd/rootfs/usr/local/lib/paneless/cmd/cmdlang`: `> lpt1` honours `mode lpt1=com1` (no gi)
- `cmd/rootfs/usr/local/bin/paneless-console`: Alt, Esc, Insert and mouse for edit, End Program box, size asked by a program
- `shell3/rootfs/usr/share/paneless/startmenu/programs.txt`: `edit` runs `cmd /c edit`

Order does not matter, but all go in together: dosedit and paneless-console share the marker file and the key codes.

## To decide before merging
`edithelp.txt` is EDIT.HLP's text nearly word for word (99.7 % of the words), in our own file format. The CD's file itself
is not shipped. If that text should not be in the image, replace this one file; the format is `==number`, title, text.

## How it works
- dosedit writes `$XDG_RUNTIME_DIR/paneless-dos-<process group>` ("pid 0|1", 1 = unsaved). The console reads it: only
  then are Esc (`ESC[27u`), Alt alone (`ESC[57443;1:1|2|3u`) and Shift/Ctrl+Insert sent to the program.
- Closing the window with unsaved text shows End Program; End Now leaves a copy in `~/.cache/Temp/EDIT-...`.
- Settings and colours: `~/.config/paneless/edit.ini`. In XDG_RUNTIME_DIR: `paneless-nbt.json` (names), `paneless-lpt<n>` (reroute).
- Nothing typed is given to a shell on this computer; no new helper, polkit rule, group or package.

## To test after merging
1. `qa/smoke/every.py` (not run by me).
2. finalize.py: `wintools` and `paneless-console` get the pyrun line as before; dosedit and dosdebug are loaded by wintools.
3. Start > Run `edit`; in cmd: `edit FILE`, Alt+F O, Esc and a letter at once, Ctrl+F6, close with unsaved text.
4. `debug FILE`: u, d, e, n + w; `edlin FILE`.
5. `mode con cols=100 lines=40`; `mode com1`; `copy FILE lpt1` with a printer.
6. Alt+Enter, Alt+Space, QuickEdit and the F7 list in a plain prompt (console code changed).

## Map rows
Take TABLE.tsv. rcp/rsh/rexec, mode com1 and net user stay partial. docs/features: edit is no longer Notepad.

## Not verified
.EXE/.HEX loading of debug against the original; a real Windows computer (nbtstat); a real rshd; a USB serial adapter; the Pixelbook.
