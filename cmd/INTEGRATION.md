# cmd/ - Windows 2000 Command Prompt: integration

The Command Prompt is a dedicated GTK3 + VTE program, `paneless-console`. It draws its own
Win2K console chrome: caption, 4 px frame, sunken client edge and classic scrollbar. It has
no menu bar, toolbar, tabs, info bars or modern right-click menu. Inside it runs a bash
"cmd mode" that only this window loads. Normal bash, scripts and ssh are not touched.

## Files (`cmd/rootfs/` → `/`)

| Path | Mode | What |
|---|---|---|
| /usr/local/bin/paneless-console | 755 | The console window (Python, GTK3, VTE 2.91). `--title`, `--working-directory`, `-x/-e CMD...` |
| /usr/local/bin/paneless-cmd | 755 | Start-menu "Command Prompt" (the startmenu replica role `terminal` already calls it). Title "Command Prompt", cwd `%USERPROFILE%` |
| /usr/local/bin/cmd, cmd.exe (symlink) | 755 | `cmd [/c|/k] [command]`. On a tty: nested interpreter. Otherwise a window titled `C:\WINNT\System32\cmd.exe` (Run dialog → `cmd`) |
| /usr/local/lib/paneless/cmd/cmd-shell | 755 | `bash --rcfile /usr/share/paneless/cmd/cmdrc -i` |
| /usr/local/lib/paneless/cmd/wincmd | 755 | Python helpers that print exact Win2K output: dir, copy, del, move, ren, type, md, rd, attrib, xcopy, find, more, sort, tree, ipconfig, ping, tracert, chkdsk (read-only), date, time, vol, tlist, help |
| /usr/share/paneless/cmd/cmdrc | 644 | The cmd-mode bash rc: banner, `C:\...>` prompt, DOS commands, Windows syntax (`cd\`, backslashes, `%VAR%`), "is not recognized" |
| /usr/local/share/applications/paneless-cmd.desktop | 644 | "Command Prompt" (Accessories), icon `utilities-terminal` |
| /usr/local/share/xfce4/helpers/paneless-cmd.desktop | 644 | exo helper: lets Command Prompt be the preferred TerminalEmulator |
| /usr/share/fonts/truetype/paneless/TerminalVector.ttf | 644 | Win2K "Terminal" 8x12 raster font, vector redraw (public domain) |
| /usr/share/fonts/truetype/paneless/BigBlue_TerminalPlus.ttf | 644 | Fallback for glyphs TerminalVector lacks (CC BY-SA 4.0) |
| /usr/share/fonts/truetype/paneless/PANELESS-MSSansSerif8.ttf | 644 | MS Sans Serif 8 (Wine, LGPL) as pixel outlines, for the console dialogs ("MS Shell Dlg" on Win2K) |
| /usr/share/doc/paneless-cmd/* | 644 | Font licences (`copyright`, TerminalVector.txt, BigBlue licence and readme) |

The fonts are crisp at 1x and 2x: every outline lies on the pixel grid, and grey-AA renders
with exactly 2 colours at 11/12 px and 22/24 px.

## chroot-setup.sh

```bash
# PKGS += (Command Prompt)
  gir1.2-vte-2.91 python3-gi-cairo gir1.2-pango-1.0 traceroute wmctrl   # cmd/: console window, tracert, tlist titles

# after the rootfs overlay is copied (cmd/rootfs is merged into rootfs/):
chmod 755 /usr/local/bin/paneless-console /usr/local/bin/paneless-cmd /usr/local/bin/cmd \
          /usr/local/lib/paneless/cmd/cmd-shell /usr/local/lib/paneless/cmd/wincmd
ln -sf cmd /usr/local/bin/cmd.exe
fc-cache -f /usr/share/fonts/truetype/paneless
```

`python3-gi`, `gir1.2-gtk-3.0` and `fonts-wine` are already in PKGS. `traceroute` and `wmctrl`
are optional. Without traceroute, `tracert` prints Win2K's "Unable to contact IP driver" line.

## paneless-session-setup (per user, first login)

```bash
# Command Prompt is the preferred terminal (Thunar "Open Terminal Here", Terminal=true apps)
mkdir -p ~/.config/xfce4
if grep -q '^TerminalEmulator=' ~/.config/xfce4/helpers.rc 2>/dev/null; then
  sed -i 's/^TerminalEmulator=.*/TerminalEmulator=paneless-cmd/' ~/.config/xfce4/helpers.rc
else
  echo 'TerminalEmulator=paneless-cmd' >> ~/.config/xfce4/helpers.rc
fi
# Win2K caret/cursor blink rate (530 ms on, 530 ms off)
xfconf-query -c xsettings -p /Net/CursorBlinkTime --create -t int -s 1060

# xfce4-terminal, if someone starts it directly: Win2K console look, no menus/toolbar
xt() { xfconf-query -c xfce4-terminal -p "/$1" --create -t "$2" -s "$3"; }
xt font-use-system bool false
xt font-name string 'TerminalVector 9'
xt font-allow-bold bool false
xt color-use-theme bool false
xt color-foreground string '#C0C0C0'
xt color-background string '#000000'
xt color-bold-is-bright bool false
xt color-palette string '#000000;#800000;#008000;#808000;#000080;#800080;#008080;#C0C0C0;#808080;#FF0000;#00FF00;#FFFF00;#0000FF;#FF00FF;#00FFFF;#FFFFFF'
xt color-cursor-use-default bool true
xt misc-menubar-default bool false
xt misc-toolbar-default bool false
xt misc-borders-default bool true
xt misc-cursor-shape string TERMINAL_CURSOR_SHAPE_UNDERLINE
xt misc-cursor-blinks bool true
xt misc-default-geometry string 80x25
xt misc-confirm-close bool false
xt misc-show-unsafe-paste-dialog bool false
xt misc-highlight-urls bool false
xt misc-always-show-tabs bool false
xt misc-right-click-action string TERMINAL_RIGHT_CLICK_ACTION_PASTE_CLIPBOARD
xt scrolling-bar string TERMINAL_SCROLLBAR_RIGHT
xt scrolling-lines uint 300
xt scrolling-unlimited bool false
xt overlay-scrolling bool false
xt title-initial string 'Command Prompt'
xt title-mode string TERMINAL_TITLE_REPLACE
xt run-custom-command bool true
xt custom-command string /usr/local/lib/paneless/cmd/cmd-shell
```

(xfce4-terminal's palette is in ANSI order. The values above are the Windows console colours
mapped to it. Its 9 pt TerminalVector is 12 px at 96 dpi.)

## Changes needed in other folders (for the main session)

- **branding/**: `/usr/local/share/applications/xfce4-terminal.desktop` (marked "owner: cmd")
  still runs `xfce4-terminal`. Set `NoDisplay=true` there, because `paneless-cmd.desktop` is
  the visible "Command Prompt". Alternatively change its `Exec=` to `paneless-cmd` and drop
  the "Terminal Preferences" action.
- **startmenu/**: optionally add `"paneless-cmd.desktop"` at the front of the `W2K_APPS["terminal"]`
  list. The replica role already runs `paneless-cmd` when it is on PATH.
- **fonts/** (finding): the caption title is drawn with Tahoma Bold 8, and the window compare
  shows that PANELESS-Tahoma11-Bold differs from real Win2K. Our title is 96 px wide against
  101 px on Win2K, and "C" and "m" have different shapes (`m` is 9 px wide on Win2K, 7 px in
  ours). This affects every marco title bar too. Evidence: `screenshots/compare-window.png`,
  caption row y=7..18.
- **theme** (finding): the PANELESS GTK radio button's inner ring is black, but Win2K uses 404040.
  Visible in `compare-props-colors.png`.

## How it behaves (Win2K references in refs/)

- Window 668x331 at 80x25 with the 8x12 Terminal font, 300-line buffer. The text area,
  scrollbar, frame and icon are **pixel-identical** to `refs/win2k-advserver-cmd-window.png`.
  Only the caption title glyphs differ (fonts/ finding above).
- System menu: click on the icon, right-click on the caption, or Alt+Space. Items: Restore,
  Move, Size, Minimize, Maximize, Close (bold), then Edit ▸, Defaults, Properties. Marlett
  glyphs, 17 px rows, 107 px width and the 3 px raised frame were measured on the refs.
  The caption stays active while the menu is open.
- Edit ▸ Mark / Copy (Enter) / Paste / Select All / Scroll / Find... Mark, Select and Scroll
  put their prefix in the title. QuickEdit is on (as for Win2K's Start-menu shortcut):
  dragging selects, Enter or right-click copies, and right-click with no selection pastes.
- Properties / Defaults: the Options, Font, Layout and Colors tabs on a 370x436 client area
  laid out with the real dialog's pixel positions, followed by "Apply Properties" (300x114).
  Text uses MS Sans Serif, as on Win2K. Settings are stored per title in
  `~/.config/paneless/console.ini` (Win2K uses HKCU\Console\<title>).
- Alt+Enter toggles full screen. Cursor: underline when Small (25 % of the cell, like Win2K),
  50 % when Medium, block when Large.
- cmd mode:
  - Banner "Microsoft Windows 2000 [Version 5.00.2195]" / "(C) Copyright 1985-2000
    Microsoft Corp." (SP builds; RTM showed 1985-1999).
  - Prompt `C:\Documents and Settings\<User>>`, with the blank line before the prompt only
    after a command, as in cmd.
  - Drive letters come from branding's `/run/paneless-drives`. C: is `/`.
- Commands (Win2K output formats): dir (/w /b /s /a /o), cd/chdir, cd\, D:, cls, copy,
  del/erase, move, ren/rename, type, md/mkdir, rd/rmdir (/s /q), ver, vol, echo, set (/a /p),
  path, prompt, title, color, pause, date /t, time /t, attrib, xcopy, more, find, sort, tree,
  ipconfig (/all, /flushdns), ping (-t -n -l -w), tracert, chkdsk (read-only, never fsck),
  tlist (Resource Kit-style process list; Win2K has no tasklist/taskkill), start, help,
  exit.
  - edit and notepad open Notepad (mousepad); calc, mspaint, explorer, taskmgr, regedit,
    winver and others open the PANELESS replicas.
  - Unknown names print "'foo' is not recognized as an internal or external command,
    operable program or batch file." A name that exists on PATH runs (case-insensitive,
    `.exe` stripped). Linux tools that share a name with a DOS command (dir, find, sort,
    more, tree, date, time, mkdir, rmdir, rename, type) still run when they are given
    Linux-style `-` options, or via `command NAME`.
- systeminfo, tasklist and taskkill are XP-era and deliberately absent: they print the
  not-recognized message, as on Win2K.

## Known limitations

- Alt+Space is a marco keybinding (window menu). If marco grabs it, marco's menu appears
  instead of ours. Click the icon or right-click the caption for the Win2K menu.
- Dialog captions come from marco (Win2K frame), but there is no "?" help button.
- Cursor sizes are approximated: Small 25 %, Medium 50 %, Large block.
- No rectangular (block) selection and no horizontal scrollbar (screen buffer width =
  window width).
- `cd D:\x` changes drive as well, where real cmd needs `cd /d`.
- The `help` command list and the `time /t` format are reconstructed from documentation
  (low confidence). chkdsk shows the summary only, without the verification stages
  (nothing is ever run on the disk).
- Raster sizes other than 8x12 are TerminalVector scaled; only 8x12 is pixel-exact.
- The console Find dialog was not compared: no Win2K reference was found.
- Typing ahead while a command runs is echoed by the tty (Unix behaviour). Windows defers it.

## QA (see screenshots/)

compare-window, compare-sysmenu, compare-sysmenu-edit (Japanese ref), compare-props-options
(Japanese ref), compare-props-font, compare-props-layout (Japanese ref), compare-props-colors,
compare-apply-properties, compare-dir. Also ours-ipconfig.png and ours-help.png.
Tested without sudo on Xvfb with VTE 0.84, the PANELESS theme and the PANELESS fonts. The cmd-mode
functions were tested in a pty with HOME overridden.
