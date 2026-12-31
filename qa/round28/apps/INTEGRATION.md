# Round 28, part apps

Changed files are already in the project's source folders; nothing to merge by hand.

- `linuxapps/`: `paneless-gtk3app.c` (Find bar gives way: field, then words of the buttons), `paneless-gtk4app.c` (scanner's ruler colour), both `.so` rebuilt; `tools/mk-app-icons.py` and the PDF icons it draws;
  `tools/mk-scan-ui.py` and `overlays/simple-scan/` (eight pictures, `map`); `tools/build_l10n.py` and `simple-scan.mo`.
- Type name "PDF Document": `explorer/` `shellns.py`, `wine/` `host-types.tsv`, `paneless-gtk3app.c`: keep the three equal.
- `cplreal/` `mmsys.py`: Volume grey without a device. `appsnew/` `sndvol32.py`: tip of Stereo Mix.
- `cpl2/` `intl.py`: what a locale itself brings is never refused; what the user types is checked as before. `printers.py`: the scanning program opens with the scanner that was double-clicked.
- `wine/` `winprogs`: `mshta` says "Windows cannot find" (Wine's is an empty stub); `paneless-mshta.desktop` no longer claims `application/hta`.
- `update/rules.json`: Setup's menu entry is a program file, not a live-only one, so updates replace the one of releases 1 to 23. Test: `update/tests/leftover-launcher.py make DIR`, then `run DIR` as root in a test machine.

Testing: a Control Panel window started from the serial console gets no password box (outside the logon session) and fails silently; start it with Start > Run. Never run `pkexec` on that console: it blocks it until a restart.

Left: "Monitor of ..." in Windows programs (Wine's winepulse.so); Find bar below about 320 px.
Rows still partly and why: no hardware (game controllers, CD and DVD, HDMI and headset, joystick, hinge, modem), needs a server (roaming profiles), owner's decision (CD autorun), dead things.
