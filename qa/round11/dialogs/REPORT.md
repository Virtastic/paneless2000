# Round 11, area "dialogs"

17 windows measured against real pictures (`TABLE.tsv`), five functions added, 11 patches (`INTEGRATION.md`). Test machines: live 1x and 2x (final18), an installed one, two virtual monitors (vkms). Never on the Pixelbook.

## Windows (px different at 1x, release 6 -> now)
- **Pixel-equal:** Date/Time 128 -> 0.
- **Equal in the few colours of the only real picture:** TCP/IP Properties 16245 -> 0 (below the title bar), Add Printer Wizard first page 4058 -> 1 (its left picture only against a JPEG, equal within the JPEG's blur).
- **Equal but for contents:** Appearance 505 -> 17, Open 229 -> 16, Color 15358 -> 205, Getting Started 959 -> 221, Regional Date 2127 -> 593, Font 2414 -> 1743, Display Settings 1767 -> 1225;
  the inner pages of both wizards by eye and by region (the references are JPEG or show other devices: no number).
- **Equal but for greyed controls:** UPS 1068 -> 150, Regional General 1940 -> 359, Effects 3920 -> 2760.
- **Still different:** LAN Properties 24170 -> 4265: Sharing page missing (Internet Connection Sharing, see Owner). Mouse Pointers 2515, unchanged: our pointers are the coloured moving ones (see Owner).
- Both numbers of a pair are measured the same way and in the same state (exception Color: another colour was chosen before). An earlier version of the table had larger "before" numbers for Date/Time, TCP/IP, LAN,
  Font and Add Printer (other state, or a reference cut 1 px off): wrong, corrected.
- At 2x all of them and the new windows were looked at: crisp, on the same pixels as the doubled 1x picture except for title letters and contents.

## Functions added (each tried with real mouse and keys)
- **Display > Settings > Advanced > Troubleshooting:** hardware acceleration in six steps, password, restart question; on the installed machine the X log shows the step, back to Full removes both files.
  Not tried on i915: see the check in INTEGRATION.md.
- **Color Management:** add, remove, default profile through colord.
- **Same picture on all monitors** (Advanced > Rotation page; turning the picture there was tried too), "Monitor Settings" question counting down 15 s; no answer takes it back, Yes survives a new logon.
- **A monitor plugged in:** the question "Another monitor is now connected..." did not come when a virtual monitor was plugged in, and the desktop shrank to the new monitor's size: Xfce had switched the new one on itself a moment
  before. Now it comes, once; Extend, Same picture (answered No), Only this one, Cancel, no answer, pulled out while asking, pulled out after "only this one" (the old screen comes back) all tried; "Do not use" not pressed (same path as Cancel).
  It asks at every plugging-in (Xfce applies stored places only at logon). A new monitor gets the wallpaper of the others.
- **Sounds > Hardware > Properties:** device on/off, output (analog, digital, HDMI, headset) as the device offers it; remembered. Tried with a USB sound card, no HDMI or Bluetooth headset at hand.
- **Computer name and primary DNS suffix:** Windows' own checks and messages, password, restart question; `/etc/hosts` follows (the old rename left the new name out of it). Domains stay greyed.

## Owner decides
1. **Mouse pointers:** the still black and white default set of the real picture, or the coloured moving ones of now.
2. **Internet Connection Sharing** (LAN Properties > Sharing): NetworkManager can do it ("shared"); it opens the computer's network to others, so it was not built without a question.
3. **UPS "Select...":** needs package `nut` and a UPS; greyed until then.

## For others
- **frames / theme:** in GTK 3 windows with tabs, `notebook > stack:not(:only-child)` loses the page edge at random (about 1 opening in 6); cpl2 windows avoid it with the class `paneless-sheet`, others do not.
  A notebook with a single tab stands 1 px too low (put right only in cpl2 `fit_sheet`). GTK rounds the scroll box 1 px shorter than Windows and starts the dither at the widget's corner.
- **frames / theme:** changed here for every program: grey of the scroll box, greyed arrow of lists, height of the focus dots, greyed underlines.
- **keys:** after a tap on Alt, Windows leaves the underlined letters visible until the window closes; ours show only while Alt is held.
- **tools:** `setupapi.dll` on the CD holds the strip of the device class icons (bitmap 1201) for Device Manager. `paneless-cpl2` was left alone here because tools changes it.
- **next round:** System Properties (apps `paneless-cpl`, 416x434 by hand) is 404x448 in the original (templates in sysdm.cpl, netid.dll) and was never measured.

## Not done
- TCP/IP port wizard has no side picture (tcpmonui.dll 108/109); .icc files have a plain icon; Regional "Set default..." stays greyed.
- `MAP.tsv`: nine rows of round 9's map with a new state (eight work, sound outputs partial). Not proven here for lack of the thing itself: phones, cameras, Bluetooth, modems, battery alarms, SSH/FTP servers, btrfs and
  BitLocker disks, i915.
- Seen once, cause not found: in a session whose clock I had set to 2003 and back, the test machine's screen stopped at the next change of mode (X itself went on). In a fresh session the same steps worked.
