# Windows 2000 Professional: the "Windows Default" sound scheme

This mapping is taken from the setup INF files on the Windows 2000 Professional CD
(see `SOURCES.md`), not from memory. Setup writes these values into the default user hive
(`HKCU\AppEvents\Schemes\Apps\<app>\<event>\.Current` / `.Default`), so this is exactly
what a new user on a clean Win2K install heard. The INFs that matter:

- `HIVEDEF.INF`: base default-user hive. It creates every event label and sets the base values.
- `MMOPT.INF`: optional component "Sample Sounds" (`media_clips`). It is on in every setup mode
  (`Modes = 0,1,2,3`), so it is installed by default. It copies `notify.wav` and `recycle.wav`
  and (re)writes the system events with full paths.
- `IEUINIT.INF`: Internet Explorer 5 per-user setup. It adds the Windows Explorer navigation events.
- `MSOE50.INF`, `MSNETMTG.INF`, `HIVEDEF.INF [PowerCfg]`: Outlook Express, NetMeeting and power events.

## Windows (system) events: `AppEvents\Schemes\Apps\.Default`

| Control Panel name | Registry event | Default sound | Source line | freedesktop ID(s) in `theme/Windows2000` |
|---|---|---|---|---|
| Asterisk | SystemAsterisk | **chord.wav** | HIVEDEF / MMOPT | `dialog-information` |
| Close program | Close | *(none)* | HIVEDEF `""` | `window-close` → disabled |
| Critical Stop | SystemHand | **chord.wav** | HIVEDEF / MMOPT | `dialog-error` |
| Default sound (Default Beep) | .Default (SystemDefault) | **ding.wav** | HIVEDEF / MMOPT | `bell`, `bell-window-system`, `bell-terminal` |
| Exclamation | SystemExclamation | **chord.wav** | HIVEDEF / MMOPT | `dialog-warning` |
| Exit Windows | SystemExit | *(none)*, see note 1 | HIVEDEF `""` | `desktop-logout` = Windows Logoff Sound.wav (played by the PANELESS hook, switchable) |
| Maximize | Maximize | *(none)* | HIVEDEF `""` | `window-maximized` → disabled |
| Menu command | MenuCommand | *(none)* | HIVEDEF `""` | `menu-click` → disabled |
| Menu popup | MenuPopup | *(none)* | HIVEDEF `""` | `menu-popup` → disabled |
| Minimize | Minimize | *(none)* | HIVEDEF `""` | `window-minimized` → disabled |
| New Mail Notification | MailBeep | **notify.wav**, see note 2 | MMOPT | `message-new-email` |
| Open program | Open | *(none)* | HIVEDEF `""` | `window-new` → disabled |
| Program error | AppGPFault | *(none)* | HIVEDEF `""` | (no freedesktop equivalent) |
| Question | SystemQuestion | **chord.wav** | HIVEDEF / MMOPT | `dialog-question` |
| Restore Down | RestoreDown | *(none)* | HIVEDEF `""` | `window-unmaximized` → disabled |
| Restore Up | RestoreUp | *(none)* | HIVEDEF `""` | `window-unminimized` → disabled |
| Start Windows | SystemStart | **Windows Logon Sound.wav** | HIVEDEF `%WINDOWS_NT_LOGON_SOUND_WAV%` | `desktop-login` (played by the PANELESS logon hook) |
| Select / Show toolbar band | CCSelect / ShowBand | *(none)* | IEUINIT | disabled |

## Windows Explorer: `AppEvents\Schemes\Apps\Explorer`

| Name | Event | Default | Source | freedesktop |
|---|---|---|---|---|
| Empty Recycle Bin | EmptyRecycleBin | **recycle.wav** | MMOPT overrides HIVEDEF's `ding.wav` | `trash-empty` |
| Start Navigation | Navigating | **start.wav** (the folder "click") | IEUINIT | no freedesktop/XFCE event exists, so not mapped (note 3) |
| Complete Navigation | ActivatingDocument | *(none)* | IEUINIT | — |
| Move Menu Item | MoveMenuItem | *(none)* | IEUINIT | — |

## Other applications

| App | Event | Default | Source | freedesktop |
|---|---|---|---|---|
| Power Options (PowerCfg) | Low Battery Alarm | **ding.wav** | HIVEDEF | `battery-low` |
| Power Options (PowerCfg) | Critical Battery Alarm | **ding.wav** | HIVEDEF | `battery-caution` |
| NetMeeting | Receive Call / Receive Join | **ringin.wav** | MSNETMTG | `phone-incoming-call` |
| Phone Dialer | outgoing ring | ringout.wav (used by the app directly, no scheme entry) | — | `phone-outgoing-calling` |
| Media Player / Sound Recorder | Open / Close | *(none)* | HIVEDEF | — |
| Volume Control tray slider | (not a scheme entry) | plays the Default Beep (ding.wav) when you release the slider | sndvol32 behaviour | `audio-volume-change` |

Win2K has **no** device connect/disconnect events. Those arrived with Windows XP's
"Windows Hardware Insert/Remove". So `device-added`/`device-removed` are disabled.
Win2K also has no sounds for complete/copy, notifications, screen capture, lid, power
plug, network, suspend or lock, so all of those are disabled too.

Files in `C:\WINNT\Media` that the default scheme does **not** use: `chimes.wav`,
`tada.wav`, `The Microsoft Sound.wav`, `ir_begin/ir_end/ir_inter.wav` (used only by the
Wireless Link / infrared file transfer applet), `ringout.wav`, and the Utopia files
(the separate optional "Utopia Sound Scheme").

## Notes

1. **Exit Windows / logoff sound.** `HIVEDEF.INF` writes
   `AppEvents\Schemes\Apps\.Default\SystemExit\.Current = ""`, and `HIVEUSD.INF` does the same on upgrades.
   So a clean Win2K Pro install was silent at logoff, even though setup copies
   `Windows Logoff Sound.wav` into `C:\WINNT\Media`. The string `WINDOWS_NT_LOGOFF_SOUND_WAV`
   is defined in HIVEDEF but never used. winhistory.de reports the same: the file is
   present but not used in the default scheme. Many OEM images and later re-applied
   schemes did set it, which is why most people remember the shutdown sound. PANELESS plays it by
   default because the image owner asked for it. Set `LOGOFF_SOUND=0` in
   `/etc/paneless/sounds.conf` (or `~/.config/paneless/sounds.conf`) for the strict
   clean-install behaviour.
2. **New Mail Notification.** MMOPT ("Sample Sounds") writes `notify.wav` with no-clobber.
   Outlook Express's `MSOE50.INF` also has a no-clobber `chimes.wav` for `.Current`. Whichever
   runs first wins. On a standard install the OC Manager component (MMOPT) lands in the
   default hive before OE's per-user stub runs at first logon, so the result is `notify.wav`.
3. **Start Navigation (`start.wav`).** Win2K Explorer clicked when you opened a folder.
   Thunar emits no canberra event for this, and no freedesktop ID fits, so it is not
   mapped. Faking it with `button-pressed` would make every GTK button click, which is wrong.
4. **Startup vs logon.** On NT-family Windows the "Start Windows" event plays when the user
   shell starts after logon, not at boot. PANELESS therefore plays it when the XFCE desktop appears,
   and the boot splash (Plymouth) stays silent, which is also authentic.

## Freedesktop lookup detail

libcanberra shortens IDs on a miss (`message-new-email` → `message-new` → `message`)
and checks the implicit `freedesktop` fallback theme at each step. So every silent
event, including the short base names, has an explicit `<id>.disabled` file. Without them
the stock freedesktop sounds would leak through. The exceptions are `audio-channel-*` and
`audio-test-signal`, which are left to fall back so speaker tests keep working.
`tools/build-theme.sh` regenerates the theme from `wav/`.
