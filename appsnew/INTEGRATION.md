# appsnew: Windows 2000 programs that were still missing

State 2026-12-22 12:45. **Shipped: Volume Control, CD Player, HyperTerminal, Narrator.** Left out: Synchronize, Accessibility Wizard, Fax,
NetMeeting, Phone Dialer (reasons at the end). Nothing here has run in a built ISO or on the Pixelbook; everything below was tried in the
harness only (Xvfb, the Ubuntu 26.04 programs, all rootfs folders on top, private sound server with a null sink).

## Merge
**Already in the tree since 12:38 (the main session): all five patches, 04 too. Do not apply them again;** they are kept as a record, and each
one comes off cleanly in a reverse dry-run (12:41).

1. `patches/01-build.patch`: stages `appsnew/rootfs` in build.sh (after tray/), copies it in chroot-setup.sh (before winupdate/), makes sure
   of the packages speech-dispatcher, speech-dispatcher-espeak-ng, gir1.2-atspi-2.0, gir1.2-vte-2.91, and adds the four Help topics.
2. `patches/02-tray-opens-sndvol32.patch`: double-click on the speaker, "Open Volume Controls" and `paneless-tray --mixer` start `sndvol32`.
3. `patches/03-start-menu.patch`: CD Player, HyperTerminal and Narrator prefer ours (`PREFER`).
4. `patches/05-utility-manager-narrator.patch`: Utility Manager starts and stops our Narrator instead of the Orca window (else both could talk).
5. `patches/04-OPTIONAL-serial-access.patch`: **a permission change, please confirm that it is wanted** (to undo it, delete that block in
   chroot-setup.sh). Without it only root and the group dialout may open a USB serial adapter,
   so for a normal user HyperTerminal answers "Unable to open COM3. Please check your port settings". With it, whoever is logged on at the screen may use USB
   adapters (udev `uaccess`); built-in ports stay with dialout.

`python3 tools/mkpatches.py WORKDIR` makes the patches again from the current tree and says which are merged.
For Sounds and Multimedia (cplreal/): the volume button should run `sndvol32`, for recording `sndvol32 /r`. I did not touch that applet.
Start > Run and cmd already know all four names (`programs.txt` of shell3/). gtkterm and orca stay installed.

## What drives what
| Program | Behind it | Greyed or missing, because nothing real is behind it |
|---|---|---|
| `sndvol32` (`/r` recording, `/p` Properties, `/t` tray volume) | PipeWire/PulseAudio volumes, never above 100 %, never ALSA controls | Wave with nothing playing; Advanced Controls; no Ctrl+S small view |
| `cdplayer` (`/play`, `/track:N`, `/dev/srN`) | drive ioctls (tracks, eject) + GStreamer cdparanoia | Internet commands, Advanced Audio, "Automatically stop playback on exit". No drive: the original "no CD-ROM player attached" box |
| `hypertrm` (`[file.ht]`, `/t host[:port]`) | serial ports through termios, Telnet, VTE terminal; Xmodem, 1K Xmodem, Ymodem | phone fields and Wait for a Call (no modem), printing, Input Translation; Zmodem and Kermit are not offered |
| `narrator` | AT-SPI (what is on screen) + speech-dispatcher/eSpeak (voice) | nothing greyed; one start at a time |

COM names: built-in ttyS0 = COM1 and so on, only if the port exists; USB adapters from COM3. Sessions: `~/.config/paneless/hypertrm/*.ht` (own
format, not Microsoft's). Narrator never reads what is in or typed into a password box.

## Compared with real Windows 2000
| Picture | Result |
|---|---|
| `compare-sndvol32.png`, `-2x` | client area 365 of 47520 pixels differ (status text, window edge) |
| `compare-cdplayer.png`, `-2x` | 398 of 72000 pixels: clock digits, volume knob position, disc animation, the rounded corners |
| `compare-hypertrm.png`, `-2x` | below the title bar 2744 of 150520: grid phase of the scroll bar track, clock, cursor blink, "9600 8-N-1" |
| `narrator-no-reference.png` | **no real screenshot found**; built from the original dialog templates, so its look is not verified |

At 2x (2400x1600) text and artwork of CD Player and Narrator are exact 2x2 pixels. Not exact: the title bar (finer colour steps) and, in Narrator, the title icon
and the check boxes. Those bitmaps come from the theme, whose doubling step runs in chroot-setup.sh and not in the harness, so look at them in the build.

In today's harness the title bar is 19 px high, in the real picture 18. That is the window manager, not these programs; it was 18 earlier today, so
please look at one title bar in the next build.

## Tested in the harness
- Volume Control (`tools/test-sndvol.py`, 27 checks, all passed): every control moved with mouse or keyboard, the result read from the sound server itself,
  and the other way round. The volume of the Pixelbook speaker itself was never tried.
- CD Player (`tools/test-cdplayer.py`, 30 checks, all passed): with a PRETEND disc. **Never with a real drive or disc.** Preview was only switched on.
- HyperTerminal (`tools/test-hypertrm.py`, 32 checks, all passed): port settings, typing, Ctrl+C and F1 to the line, files both ways with the same bytes (one packet
  damaged on purpose), capture, save and open, port pulled out, Telnet, refused and closed connections.
  The other end was a pseudo terminal and a small Telnet server. **Never with a real adapter or a real device.** Terminal Setup, ASCII Setup and Font were
  opened and looked at; their options were not tried one by one.
- Narrator (`tools/test-narrator.py`, 23 checks, all passed): with one GTK test window; the words come from its own log, and the voice was seen as a stream at the
  sound server, but nobody has listened to it. Also a short try, no full test: it read window titles, fields and menus of Mousepad, HyperTerminal and Volume
  Control; of Calculator only the title. **Not tried:** Firefox, LibreOffice, Qt programs, the taskbar and Start menu.
- Not tested at all: starting any of them from the real Start menu, tray, Utility Manager or Sounds and Multimedia; the package step in the chroot.

## Left out
- **Synchronize** (mobsync): "Items to Synchronize" lists offline web pages and network files. Nothing in the image keeps offline copies, so every entry
  would be fake. The Start menu role `sync` is unchanged.
- **Accessibility Wizard** (accwiz): could be real, it would write the same settings as Accessibility Options (cpl2/access.py). Not started, no time.
- **Fax:** needs a fax modem or a paid fax service; the Pixelbook has neither. **Phone Dialer:** the same, a modem; an internet telephone account could
  stand behind it, but that is a new service. **NetMeeting:** its H.323 servers are gone; a video call program could stand behind it, not the original
  functions.

## Notes for other folders
- Theme: greyed scroll arrows get an extra light line (`gtk-scrollbar.css`, inset 1px 1px); menu bars of the accessories are 21 px, really 19 (HyperTerminal
  sets both itself). The font list shows "Ubuntu", "Ubuntu Mono", "Ubuntu Sans".
- Dialogs with "MS Shell Dlg" use Microsoft Sans Serif 8 in Windows 2000: class `w2k-mssans`, font `PANELESS MS Shell Dlg` (hidden from font lists).
- An audio CD that is inserted could start `cdplayer /play` (not hooked up).
- Never ship `whatsthis/src/`: `tools/build_assets.py` and the `make-*.py` scripts read an expanded copy of the CD files, only their results are in rootfs/.
