<!-- written by guide/tools/make-docs.py: change guide/tools/content.py instead -->

# 1. Before you start

<a id="need"></a>

## What you need

- The Pixelbook and its 45 W USB-C charger.
- A USB stick of 8 GB or more, which will be erased. The Pixelbook has two USB-C ports and no USB-A, so an ordinary stick needs an adapter.
- A **second** USB stick for the firmware backup, if you still have to change the firmware.
- Wired headphones, for the sound checks.
- Another computer to make the stick, and your phone to read this.

<a id="backup"></a>

## Back up

Copy everything you want to keep off the Pixelbook, to Google Drive or another disk. It gets wiped twice on the way: once when you turn on developer mode, and again when you install. Check that you can open the copies on another device.

If a school or employer manages the Pixelbook, stop here. MrChromebox says not to modify a managed device without written permission.

<a id="fw-need"></a>

## Does the Pixelbook need new firmware?

**Yes, unless it has been done already.** Google's original firmware is made to start ChromeOS, not an ordinary PC installer like this one. The image was designed for MrChromebox's **UEFI (Full ROM)** firmware, which turns the Pixelbook into a normal UEFI PC. MrChromebox [lists the 2017 Pixelbook (board name EVE) as supported](https://docs.mrchromebox.tech/docs/supported-devices.html).

MrChromebox also offers a milder option, RW_LEGACY, which keeps ChromeOS and needs no hardware work. We have not planned for it or tested it with this image.

<a id="fw-check"></a>

## How to tell if it is already done

Shut the Pixelbook down fully, turn it on and watch the first screen.

| | |
|---|---|
| **ChromeOS starts, or a white screen says “OS verification is OFF”** | **Not done.** It has the original firmware (or RW_LEGACY). Read on. |
| **A coreboot logo (a brown hare), and pressing `Esc` opens a menu that includes “Boot Menu”** | **Done.** Go to [section 2](usb.md). |
| **Black screen with the text `Shell>`** | **Done**, but there is nothing to start from. Type `exit` and press Enter to reach the menu. |
| **The menu or logo shows a version older than 2603** | **Update it first**, with the same Firmware Utility Script. With older versions the Wi-Fi card can disappear after the laptop has slept. |
| **Still not sure** | MrChromebox's [Firmware Utility Script](https://docs.mrchromebox.tech/docs/fwscript.html) shows the firmware type and the write-protect state when it opens. Quit without choosing anything. |

<a id="fw-do"></a>

## If it is not done: what is involved

> [!CAUTION]
> **Read this before you decide**
>
> - Flashing firmware can leave the laptop unable to start (“bricked”). MrChromebox describes the risk as small, but repair needs extra hardware and some skill.
> - It removes ChromeOS and its recovery mode completely.
> - It is unsupported and may void a warranty.
> - Going back needs the backup of your original firmware. MrChromebox's script can no longer restore ChromeOS firmware once a model passes Google's update end date. [Google's list](https://support.google.com/chrome/a/answer/6220366?hl=en) currently shows **Aug 2027** for the Pixelbook.

MrChromebox suggests allowing 1 to 3 hours. The steps below are only an overview. **Take the commands from the official pages, not from here**, because they change.

1. **Read** [Getting Started](https://docs.mrchromebox.tech/docs/getting-started.html) and the [FAQ](https://docs.mrchromebox.tech/docs/faq.html) from start to finish. Charge the battery above 50 % and keep the charger plugged in.
2. **Turn on developer mode.** This erases the Pixelbook. In short: press `Esc` + `Refresh` + `Power` together, then `Ctrl` + `D`, then Enter. Official page: [Developer Mode](https://docs.mrchromebox.tech/docs/boot-modes/developer.html).
3. **Turn off firmware write protection.** This is the hardware step; choose one of the two methods below. Official page: [Disabling write protect](https://docs.mrchromebox.tech/docs/firmware/wp/disabling.html).
4. **Run the Firmware Utility Script** and choose the UEFI (Full ROM) option. Official page: [Flashing firmware](https://docs.mrchromebox.tech/docs/firmware/flashing-firmware.html).
5. **Say yes when it offers to back up the original firmware.** Save it to the second USB stick, then copy it to another computer or to cloud storage as well.
6. **If the script reports an error, do not shut down.** Use its menu to restore the backup, and keep the log file.
7. **When it succeeds, power off** from the script's own menu. If you unplugged the battery, reconnect it now.
8. **Be patient at the first start.** The screen can stay black for a minute. If nothing has happened after 2 minutes, press `Refresh` + `Power`.

> [!WARNING]
> **Skip the Pixelbook touchpad option**
>
> The script has an extra item that downgrades the Pixelbook's touchpad firmware. It is only for people installing the real Microsoft Windows. This image is Linux, whatever it looks like, so leave the touchpad firmware alone.

<a id="fw-wp"></a>

## The two ways to turn off write protection

MrChromebox lists the Pixelbook as “CR50 (SuzyQ, battery)”, which means that either method works. The warnings about “Ti50” on those pages are for newer Chromebooks.

| | |
|---|---|
| **Unplug the battery** | Open the case, unplug the battery from the main board, then run the laptop from a charger of at least 45 W while you flash. No special cable needed. iFixit's [back panel guide](https://www.ifixit.com/Guide/Google+Pixelbook+Battery+(Back+Panel)+Replacement/103036) rates opening it as moderate: T3 and T5 Torx screwdrivers, 20 screws, and rubber covers that must be prised off first. The battery is glued to the back panel, so do not try to separate the two. Shut down and unplug the charger before you touch the connector. |
| **Use a SuzyQable** | A special USB debug cable that lets you turn protection off without opening the case. It needs developer mode and typed commands from the official page. It is also the tool that can later help rescue a laptop that will not start, if you prepare for that *before* flashing; the official page explains how. |

---

[All pages](README.md) · [Make the USB stick →](usb.md)
