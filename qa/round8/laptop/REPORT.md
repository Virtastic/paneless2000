# Round 8, laptop: what a laptop owner does every day

Tested on 2026-12-23 in one VM (final12.iso, live session, 2400x1600 at 2x) with real pointer and key events, a fake battery (kernel module
`test_power`), a fake touchpad and fake hinge switches (uinput). No Pixelbook was available. "Before" is final12.iso. The new pointer size
files of the main session were not in this VM. Pictures: `shots/`.

## Battery icon: what was found

The user has no battery icon on the real Pixelbook. The old tray asked UPower once, when it started. **If UPower was not there yet, the icon
never came: reproduced.** That is a likely cause, not a proven one. On the Pixelbook `paneless-tray --power-report` prints what the kernel,
UPower and the settings say about the battery and why the icon is shown or not.

| Case (fake battery) | Before | Now |
|---|---|---|
| UPower missing when the tray starts, coming later | no icon, ever | icon |
| UPower stopped while running | not tried | icon stays and follows the kernel (`/sys/class/power_supply`) |
| UPower restarted; battery driver removed and loaded late | not tried | icon comes back |
| Battery gone | not tried | icon goes |

## Features

| Feature | Source | Before | Now | How tested |
|---|---|---|---|---|
| Battery, plug, plug with bolt; full, half, low, empty pictures | batmeter.dll, stobject.dll | partly | works | 80/50/20/8 %, charging, mains |
| Click: scheme menu; right click; double click; Power Meter window | stobject.dll | partly | works | scheme changed, `xfce4-power-manager` values asked |
| Power Options: Alarms, Alarm Actions, Power Meter, battery details | powercfg.cpl, batmeter.dll | missing | works | level by slider, file read; boxes at 12 % and 5 %; standby, program and sound calls caught by stand-ins |
| Power Options: Advanced (lid, power button, dim), Hibernate | powercfg.cpl | works | same | lid set to "No action", dim ticked: values asked. Hibernate is greyed (no room for it in the live session) |
| Power key | | works | same | opens Shut Down Windows; see "open" |
| Wrong tablet signal on an open laptop | | touchpad dead | touchpad works | switch stuck on "tablet" at 120 degrees; no angle sensor; unfold; key press. `hinge-test.py`: 16 of 16 |
| libinput switching the pad off by itself | | yes | no | the quirk with a wildcard machine name, X restarted: log says "unreliable tablet mode switch", pointer moves |
| On-Screen Keyboard only when started, normal window | | works | same | moved, typed with, closed |
| Tap, two-finger tap and press, two-finger scroll | | works | same | fake touchpad |
| Mouse Properties: speed, acceleration, left-handed | main.cpl | **no effect on the Pixelbook's touchpad** (wrong device name) | works | libinput properties asked |
| Mouse Properties: pointer scheme list and preview | main.cpl | showed the wrong pointers | works | three schemes |
| Keyboard: repeat delay, rate, blink | main.cpl | works | same | `xset q` |
| Language icon EN/DE, menu, Left Alt+Shift, "Enable indicator" | internat.exe, intl.cpl | missing | works | German added, switched, typed |
| Shift five times: StickyKeys question; icon showing the held keys | winlogon.exe 4656, stobject.dll 300-315 | missing | works | OK, Cancel, off again, shortcut off |
| Right Shift 8 seconds: FilterKeys; icons for FilterKeys and MouseKeys | winlogon.exe, stobject.dll 316, 326 | missing | works | same |
| Accessibility: "Use shortcut", "Show ... status on screen" | access.cpl | greyed | works for StickyKeys; built the same way for FilterKeys and MouseKeys (only the icon) | StickyKeys clicked; the FilterKeys and MouseKeys boxes were not |
| Size and Move with the arrow keys | | Size 2 pixels a key, Move half a step | 20 pixels (10 at 1x) | Notepad; Esc; a console still sizes by its letters |
| All other window actions (8 edges, caption, Alt+Space, Alt+Tab, Alt+Esc, Alt+F4) | | works | same | Notepad. Grab area 8 pixels at 2x, as wide as Win2K's |
| Outline instead of window contents while dragging | desk.cpl | works | same | outline seen, window lands there |
| Display: wallpaper, saver preview, wait, password, 15 s question | desk.cpl | works | same | saver came after 1 minute and locked, unlocked; resolution went back by itself |
| Time zone: taskbar clock | timedate.cpl | **kept the old time until the next log on** | changes at once | two zones |
| Date | timedate.cpl | works | same | day changed, `date` asked |
| Volume popup, mute, mute key | sndvol32 | works | same | `pactl` asked |
| System sounds | | **silent while anything else used the sound card**; went past the volume control | works | recorded in the VM: sound present, also with another sound running |
| Removing a USB stick | hotplug.dll | works | same | opened, stopped, "Safe To Remove Hardware" |

**Log off and on, twice:** wallpaper, saver, power scheme, lid, alarms, mouse, repeat rate, layouts, language icon, shortcuts, time zone and
volume were compared before and after: no difference (the first time a NumLock entry was added).

## Open

- **On the Pixelbook itself nothing is tested.** Most of all: the battery icon, the hinge angle, and the speaker with the new sound path.
- Brightness and keyboard light keys, the Search key (keyd runs only on the Pixelbook), really closing the lid, real standby and waking up.
- The power key did nothing once, out of about a dozen presses. Not reproduced, cause unknown.
- The low battery levels (10 % and 5 %, sound and text) are my choice; the real Windows 2000 defaults were not found.
- The tooltips "charging" and "On AC power" were not seen on screen. The alarm's standby and shutdown were not really carried out.
- New windows come from the original dialog resources; they were not laid next to real Windows 2000 screenshots.
- Shortcuts of MouseKeys, ToggleKeys and High Contrast are not built. ToggleKeys has no counterpart in GTK and stays greyed.
- Still greyed: mouse schemes Save As/Delete/Browse, pointer shadow, Snap to default, Caps Lock choice, "Force standby".
- Not tried: the Appearance tab's schemes, pulling a USB stick without stopping it, windows larger than the screen.
- A program running before the time zone changes keeps the old zone until it is started again; only the clock is told.
