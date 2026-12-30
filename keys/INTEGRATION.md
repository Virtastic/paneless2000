# keys/: Windows 2000 keyboard and mouse shortcuts

## Merge (from the project root)
    for p in keys/patches/*.diff; do patch -p1 < "$p"; done
    install -m755 keys/prebuilt/libpaneless-deskmenu.so deskmenu/rootfs/usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so

| Patch | What |
|---|---|
| 01-session-setup-keys | calls keys-setup at first login; drops Win+L (XP) and the old Win+M/D bindings |
| 02-startmenu-stuck-button-utilman | Start button no longer stays pressed; Utility Manager entry |
| 03-explorer-keys-mouse-clipboard | Explorer keys, tree keys, slow second click, drops onto subfolders, clipboard shared with the desktop |
| 04-desktop-icons-keys-rename | desktop icon keys, on top of deskmenu round 3 (its F2 and edit box are kept) |
| 05-f1-help-in-dialogs | F1 shows the What's This text of the focused control |
| 06-pixelbook-keyd-chords | Win+F1, Win+Break, Alt+PrtSc on the Pixelbook keyboard (file is installed on eve only) |
| 07-build-stage-and-chroot-setup | stages keys/ and installs it after deskmenu/ |

- 07 copies `keys/rootfs`, sets the exec bits, rebuilds libpaneless-keys.so with gcc and compiles the schemas.
- qa/round4 09 (Win+D) must stay out: it changes the same lines as 01.
- New accounts and existing accounts both go through `/usr/local/lib/paneless/keys/keys-setup`.
- `PANELESS_REAL_KEYS=1` turns the GTK module off for one program.

## Plain letters in dialogs (safety rule)
Windows presses a button when its underlined letter is typed. The module does that only when it cannot answer a safety question:
- never in polkit prompts, in dialogs with the GTK style class `paneless-no-letter-keys` (on the window or on any widget in it), or
  in dialogs whose title or text mentions deleting, formatting, erasing, removing, replacing, permissions, passwords or "Are you sure";
- otherwise not for 500 ms after the dialog opened or got the focus, and while keys keep coming, not until a 500 ms pause.
Alt+letter always works. Enter and Space are GTK's own and are not delayed.

## Pixelbook keys
Search = Win. Search+top row = F1-F10. Search+Backspace = Delete. Search+arrows = Home/End/PgUp/PgDn. Search+. = Insert.
Ctrl+Brightness down = PrtSc. Ctrl+Alt+Brightness down = Alt+PrtSc (new). Search+Alt+Back = Win+F1 (new).
Search+Alt+Play/Pause = Win+Break (new). Search+Shift+Back = Shift+F1. Ctrl+Alt+Backspace = Ctrl+Alt+Del.

## Tested
In the harness only (Xvfb, real marco, xfsettingsd, xfdesktop, xfce4-panel), with XTEST key and mouse events; scripts in
tools/tests. Everything at 1x. At 2400x1600 2x: PrtSc, desktop F2, Undo, Run box edit menu and F1, Alt underlines, title-bar and
system-menu double-click, Win+D, Win+U, Alt+F4, right-drag menu.

## Not tested
- The real Pixelbook keyboard and the keyd layout (keyd's own key list accepts the names; the layout was never loaded).
- The trial ISO, the chroot step, a real polkit prompt and the real Claude permission box (stand-in dialogs were used).
- Slow second click in Explorer at 2x (the test click missed).

## Known differences from Windows 2000
See the report. Main ones: a plain Y/N does not answer delete questions; Win+Tab activates windows; Tab/F6 on the desktop does not
reach the taskbar; after undoing a desktop rename the icon is not selected; no StickyKeys on five Shift presses.
