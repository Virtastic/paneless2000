<!-- written by guide/tools/make-docs.py: change guide/tools/content.py instead -->

# 5. First boot on the Pixelbook

Do checks 1 to 5 from the USB stick before you install. After installing, do them all again, in this order.

> [!CAUTION]
> **Sound comes first, and quietly**
>
> On ChromeOS, special software protects the Pixelbook's small speakers from overload. Linux does not have it. The image replaces it with fixed low limits on the amplifier and a guard that puts them back if anything raises them. This has **never been heard on a real Pixelbook**. If it fails, loud sound could damage the speakers for good.
>
> - Windows' log-on sound plays **by itself** when the desktop appears. For the first start, have headphones plugged in (not on your ears), so that sound should go there and not to the speakers.
> - Press the **Mute** key as soon as the desktop is there. It is the eighth key in the top row.
> - Play nothing through the speakers until checks 1 and 2 have passed.
> - **If you hear buzzing, crackling or distortion, mute at once.**
> - Never raise “Speaker Volume” or similar amplifier controls in a mixer such as alsamixer.
> - Do not run Chromebook audio scripts from other guides. The image is already set up, and the general Chromebook speaker profile is louder than the one chosen here.

Most checks use the Command Prompt: **Start > Programs > Accessories > Command Prompt**. It looks like Windows, but Linux commands work in it. Capital and small letters matter.

<a id="check-1"></a>

### Check 1: Health report

**Do**

Run the built-in report. It only reads and changes nothing.

```bash
pixelbook-check
```

To keep a copy as a text file in your own folder:

```bash
pixelbook-check --no-color > ~/pbc.txt
```

On the USB stick that file is lost at restart, so photograph the screen instead.

Two more quick checks of the start-up:

```bash
journalctl -b | grep -i 'ordering cycle'
systemctl is-active systemd-udev-trigger
```

**You should get**

- **No `[FAIL]` lines.** The Summary at the end counts failures and warnings.
- `DMI product is EVE` and `pixelbook-setup has run`.
- In Audio: `snd_soc_avs loaded`, `gains within safe limits`, `pixelbook-amp-guard watcher active`, and a speaker card that uses `Google-Eve-1.0.conf`.
- The first start-up check prints nothing; the second says `active`.
- **Write down the card number** on the line with `driver=avs_max98927`, for example `card 1`. You need it in check 2.

**If not**

If a `[FAIL]` line is about **audio, speakers or the amplifier, stop here with sound.** Leave it muted and use the rest of the laptop. Most fail lines include the command that should repair them.

If there is no speaker card at all, the speakers simply will not work. We could not tell beforehand whether Ubuntu's kernel includes the right driver.

**Undo**

Nothing to undo.

<a id="check-2"></a>

### Check 2: Speaker guard (silent test)

**Do**

Make sure that **nothing is playing**. This test raises the amplifier setting on purpose and checks that the guard puts it back. Replace `N` with the card number from check 1.

```bash
amixer -c N cset name='Left Speaker Volume' 6
amixer -c N cget name='Left Speaker Volume'
```

**You should get**

The second command shows `values=3` within a second: the guard has pulled it back from 6. The guard also writes a line about it in its log, which you can read with `journalctl -t pixelbook-amp-guard`.

**If not**

If it still says 6, put it back yourself and **do not use the speakers**:

```bash
amixer -c N cset name='Left Speaker Volume' 3
```

Use Bluetooth headphones or a monitor with sound for now. To switch the built-in sound off completely, see “Built-in sound driver” in the [undo list](#undo).

**Undo**

The guard resets the value itself. Do not turn the guard off while you use the speakers.

<a id="check-3"></a>

### Check 3: Speakers, headphones and microphone

**Do**

Only if checks 1 and 2 passed. Unplug the headphones, click the speaker icon beside the clock and set the volume to about **20 %**. Unmute, then play a short test noise (a soft hiss, left and then right):

```bash
speaker-test -c 2 -t pink -l 1
```

Then play some music. Raise the volume in small steps and listen each time. Next, plug the headphones in. Last, record five seconds and play the file `t.wav` from your own folder:

```bash
arecord -D default -c 4 -f S16_LE -r 48000 -d 5 ~/t.wav
```

If you use a monitor with speakers over USB-C, try its sound too.

**You should get**

Clean sound from both sides. Sound moves to the headphones when you plug them in and returns when you unplug them. The recording is audible, though it may be quiet.

**If not**

**Any buzz or distortion:** mute at once and stay below that volume. If it only distorts near 100 %, lower the limit (on the installed system):

```bash
sudo sed -i 's/MAX_SPK=3/MAX_SPK=2/' /usr/local/sbin/pixelbook-amp-guard
sudo systemctl restart pixelbook-amp-guard
```

**Quiet microphone:** raise the recording level in the volume settings.

**Undo**

To undo the lower limit, run the same two commands with `MAX_SPK=2/MAX_SPK=3` in the first one.

<a id="check-4"></a>

### Check 4: Wi-Fi

**Do**

Double-click the network icon beside the clock (two small monitors). In “Connect to Wireless Network”, click your network and type its password twice. Then open Internet Explorer, which is really Firefox, and load a page.

**You should get**

The icon loses its red X and pages load.

**If not**

Wait a minute after logging on, because the icon appears late. Then try with the charger plugged in: Wi-Fi power saving is on only on battery. If it is bad only on battery, turn that saving off:

```bash
sudo sed -i '/WIFI_PWR_ON_BAT/s/=on/=off/' /etc/tlp.d/91-pixelbook-eve.conf
sudo tlp start
```

If Wi-Fi does not work at all, use a USB-C network adapter to get online.

**Undo**

Run the same two commands with `=off/=on` instead of `=on/=off`.

<a id="check-5"></a>

### Check 5: Touch screen and touchpad

**Do**

Tap and drag on the screen with a finger. On the touchpad, try a one-finger tap (click), a two-finger tap (right click) and two-finger scrolling.

**You should get**

Everything lands where you touch. Scrolling goes the classic way, not the “natural” way.

**If not**

Look for the `WCOM` (screen) and `18D1:5028` (touchpad) lines in the health report. If they are missing, the device was not found. A USB mouse will do for now.

**Undo**

To go back to standard touchpad behaviour, run this, then log off and on:

```bash
sudo rm /etc/X11/xorg.conf.d/40-pixelbook-touchpad.conf
```

<a id="check-6"></a>

### Check 6: Pixelbook Pen

**Do**

Hover the pen, tap with it, then draw in a program that supports pressure, such as Paint. Hold the side button and tap.

**You should get**

The pointer follows the pen, harder strokes look stronger, and the side button works as a right click. With an external monitor connected, pen and finger stay on the built-in screen.

**If not**

The pen uses the same sensor as touch, so check that touch works first.

**Undo**

The side button is `pen_button` in the tablet settings file. See “Tablet settings” in the [undo list](#undo).

<a id="check-7"></a>

### Check 7: Tablet mode and rotation

**Do**

Fold the screen all the way back. Turn the laptop to each side. Press some of the folded-back keys, then the volume buttons on the side.

**You should get**

The screen turns with you, the touchpad switches off. The folded keys type nothing; the volume buttons still work. Unfold it, and everything goes back. To type on the screen, start **Start > Programs > Accessories > Accessibility > On-Screen Keyboard** yourself; it never opens on its own.

**If not**

Ask the tablet program what it sees:

```bash
pixelbook-tablet --status
```

**It turns the wrong way:** swap `map_left_up` and `map_right_up` in the tablet settings file. **It turns when you don't want it to:** use “Screen Rotation Lock” in the Start menu.

**Undo**

Turn off rotation, or let the on-screen keyboard open by itself when you fold the screen (`osk = true`). See “Tablet settings” in the [undo list](#undo).

<a id="check-8"></a>

### Check 8: Suspend (Stand by)

**Do**

Save your work. Choose **Start > Shut Down > Stand by**, wait a minute and wake it with a key. Then do the same by closing the lid. Afterwards run:

```bash
cat /sys/power/suspend_stats/fail
```

**You should get**

It wakes within a few seconds and the number is `0`. Wi-Fi, touch, sound and the keyboard light still work. **Repeat check 2 after waking**, before you play any sound.

**If not**

If it does not wake, hold the power button until it turns off, then start it again. Until this is solved, shut down instead of closing the lid. In tablet mode, brushing the folded touchpad may wake it.

**Undo**

The image changes nothing here, so there is nothing to undo. Hibernate is separate, see [section 9](extras.md#hibernate).

<a id="check-9"></a>

### Check 9: Keyboard keys

**Do**

Try each of these:

| | |
|---|---|
| **Top row** | Back, Refresh, Full screen, Window overview, Brightness down and up, Play, Mute, Volume down and up |
| **`Search` tapped alone** | Start menu |
| **`Search` + top row** | `F1` to `F10` |
| **`Search` + arrows** | Left = Home, Right = End, Up = Page Up, Down = Page Down |
| **`Search` + `Backspace`** | Delete |
| **`Alt` + brightness keys** | Keyboard light |
| **`Ctrl` + `Alt` + `Backspace`** | Windows Security, the `Ctrl` + `Alt` + `Del` screen |

**You should get**

Each one does what the list says.

**If not**

See what a key sends (press `Ctrl` + `C` to stop):

```bash
sudo keyd monitor
```

**Undo**

See “Keyboard layout” in the [undo list](#undo). The top row then sends plain F1 to F10.

<a id="check-10"></a>

### Check 10: Battery and heat

**Do**

Look at “Power, suspend, battery” in the health report. Use the laptop on battery for an evening.

Optional: stop charging at 80 % to spare the battery. It works only while the system is running, and only if the Pixelbook's controller supports it:

```bash
sudo systemctl enable --now pixelbook-charge-limit
```

**You should get**

The battery line shows the charge, the health and the number of cycles. The report warns below 70 % health. The Pixelbook has no fan, so getting warm is normal. With the limit on, charging pauses at 80 % and starts again at 75 %.

**If not**

If battery life or speed is poor, note what the report says about TLP and thermald.

**Undo**

To let it charge to 100 % again:

```bash
sudo systemctl disable --now pixelbook-charge-limit
```

<a id="check-11"></a>

### Check 11: After the first updates

**Do**

Install the updates from **Start > Windows Update**, or type:

```bash
sudo apt update
sudo apt upgrade
```

Restart, then run the health report again.

**You should get**

Still no `[FAIL]` lines, and the speaker card still uses `Google-Eve-1.0.conf`.

**If not**

If a line says that the speaker profile was modified, keep the sound muted and run:

```bash
sudo apt install --reinstall alsa-ucm-conf
sudo pixelbook-setup --ucm-only
```

If the laptop no longer starts properly, use “Last Known Good Configuration” ([below](#rescue)).

**Undo**

Updates cannot be taken back as a whole. “Last Known Good Configuration” starts the previous kernel.

<a id="rescue"></a>

## If it does not start properly

The start-up menu is normally hidden. It appears by itself for 30 seconds after a failed start. Otherwise press `Esc` **once** just after the coreboot logo has gone. At the menu press `F8`, which should be the **Mute** key because the top row sends F1 to F10 at this stage. Choose an item, press Enter, then press Enter again to start.

| | |
|---|---|
| **Enable VGA Mode** | Basic graphics. For a black or broken picture. |
| **Last Known Good Configuration** | Starts the previous kernel. For trouble after an update. |
| **Safe Mode** | Asks for the user name and password of an administrator, then opens Ubuntu's recovery menu. |
| **Safe Mode with Networking** | Text only, with network. Log on with your user name and password. |
| **Safe Mode with Command Prompt** | Asks for the user name and password of an administrator, then opens a text screen with full administrator rights. Type EXIT instead of a name to restart. |

Keep your password safe: without it these modes do not open, and the computer can only be repaired from the installation stick.

If you end up at a `grub>` prompt (this can happen when `Esc` is pressed several times), hold the power button to turn the laptop off and start again.

<a id="undo"></a>

## Undo list

Each change can be undone by itself on the installed system. Type the commands in the Command Prompt.

<details>
<summary><b>Show all undo commands</b></summary>

**Keyboard layout.** The top row then sends plain F1 to F10.

```bash
sudo systemctl disable --now keyd
sudo rm /etc/keyd/cros.conf
```

**Keyboard key table:**

```bash
sudo rm /etc/udev/hwdb.d/61-pixel*-keyboard.hwdb /etc/udev/hwdb.d/62-paneless-eve-keyboard.hwdb
sudo systemd-hwdb update
sudo udevadm trigger -s input
```

**Built-in sound driver.** Afterwards only a monitor connected by USB-C can play sound; the speakers stay silent. Restart after it.

```bash
sudo rm /etc/modprobe.d/snd-avs.conf
```

**Volume limit at 100 %.** This is part of the speaker protection, so leave it in place if you use the speakers.

```bash
sudo rm /etc/wireplumber/wireplumber.conf.d/5{1,2}-*.conf
systemctl --user restart wireplumber
```

**Speaker guard.** Do not turn it off while you use the speakers. For a short, silent test only:

```bash
sudo systemctl stop pixelbook-amp-guard
```

**Power settings for the Pixelbook.** Afterwards it is slower on battery.

```bash
sudo rm /etc/tlp.d/91-pixelbook-eve.conf
sudo tlp start
```

**Touchpad settings.** Log off and on afterwards.

```bash
sudo rm /etc/X11/xorg.conf.d/40-pixelbook-touchpad.conf
```

**Tablet settings.** Make your own copy of the settings file and open it. Set `auto_rotate` or `disable_touchpad` to `false`, or `osk` to `true` if the on-screen keyboard should open by itself when you fold the screen. Save, then log off and on.

```bash
mkdir -p ~/.config
cp /usr/share/pixelbook-kit/paneless/pixelbook-tablet.conf.example ~/.config/pixelbook-tablet.conf
notepad ~/.config/pixelbook-tablet.conf
```

**Small memory and disk tuning:**

```bash
sudo systemctl disable pixelbook-tune
```

**Charge limit:**

```bash
sudo systemctl disable --now pixelbook-charge-limit
```

**Services we turned off** because the Pixelbook does not need them:

```bash
sudo systemctl enable --now ModemManager gpu-manager fwupd-refresh.timer snapd snapd.seeded snapd.apparmor
```

**Start over with the Pixelbook setup.** This does the opposite: it applies all the image's settings again at the next restart. Use it if you removed too much.

```bash
sudo rm /var/lib/pixelbook-kit/done
```

The log of that setup is `/var/lib/pixelbook-kit/setup.log`.

</details>

**Going back to ChromeOS** is a separate job: restore the original firmware from your backup, then use a ChromeOS recovery stick. See MrChromebox's [Reverting to stock](https://docs.mrchromebox.tech/docs/reverting/).

---

[← Install it](install.md) · [All pages](README.md) · [Add the games →](games.md)
