# Control Panel: is it real?

2026-12-22. "Now" is the state with `patches/` and `rootfs/` merged.

**Words:** *real* = changes the system. *shows* = shows real data, changes nothing. *grey* = switched off because nothing real stands behind it.
*FAKE* = could be clicked but did nothing, or was made up. *modern* = opened a Xubuntu window.

**Proof:** *VM* = changed through the applet's own code in a running live session, then the system itself was asked (X server, PipeWire, systemd,
/etc, a new program). *logon* = still there after a real log off and log on. *seen* = looked at on screen. *code* = read in the source only.
*other* = tested by the agent who owns it, not by me. *no* = not tested.

## System
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| General | version, user, processor, memory | /proc, os-release | seen | shows | shows |
| Network Identification | Properties: computer name | `hostnamectl`, administrator | VM: name and /etc/hostname changed, running session and new programs fine | real | real |
| | Domain, workgroup, Network ID | smb.conf (shown) | code | shows / grey | same |
| Hardware | Hardware Wizard, Device Manager | our own windows | other | real | same |
| | Driver Signing | kernel module signature state | code | shows | same |
| | Hardware Profiles | none | seen | grey | grey |
| User Profiles | list | home folders, sizes | seen | shows | same |
| | Delete, Change Type, Copy To | none | seen | grey | grey |
| Advanced | Performance Options | swap, scheduler | code | shows, grey | same |
| | Environment Variables: user, New/Edit/Delete | `~/.config/environment.d`, read at logon | VM + logon: variable and longer PATH in the new session; harmful names (LD_PRELOAD) refused | no dialog | real |
| | Environment Variables: system, New/Edit/Delete | `/etc/environment` through a checked helper, administrator's password | VM + logon; cancelled prompt left the file untouched (`proof-password-prompt.png`) | no dialog | real |
| | Startup and Recovery | GRUB, journal, panic setting | code | shows, grey | same |

## Sounds and Multimedia
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| Sounds | Sound events + Name + Browse | sound theme in `~/.local/share/sounds` | VM: the system's event player opened the chosen file; "(None)" is silent | FAKE (shown only) | real |
| | Play | canberra | VM | real | real |
| | Scheme, Save As, Delete | sound themes | VM | list only | real |
| | log on and log off sound of an own scheme | session sound scripts | function tested, not heard at a logon | FAKE | real |
| | Volume, Mute | PipeWire | VM | real, no Mute | real |
| | Show volume control on the taskbar | tray switch | other | real | same |
| Audio | Preferred device, playing and recording | default sink and source | VM: stored by WirePlumber | real | real |
| | Volume (playing) | Volume Control | VM | real | real |
| | Volume (recording) | was pavucontrol, now `sndvol32 /r` (appsnew/) | VM: "Recording Control" opens | modern | real, needs appsnew/ |
| | Advanced (2) | opened the volume window, the wrong dialog | seen | FAKE | grey |
| | Use only preferred devices | none | seen | grey | grey |
| Hardware | list, Properties (status text is fixed, not checked) | sound cards, Device Manager | seen | shows | same |

## Game Controllers
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| General | list, Refresh | joystick devices | VM, virtual gamepad | shows | shows |
| | Properties > Test: axes, buttons, hat | live joystick input | VM, seen moving | missing | real |
| | Properties > Settings (calibrate) | possible in Linux, not built | seen | missing | grey |
| | Add, Remove, Troubleshoot | plugged in = there | seen | grey | grey |
| Advanced | controller IDs; Change, port driver | device numbers | seen | missing | shows / grey |

## Phone and Modem
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| Dialing Rules | locations, New, Edit, Delete | none; "My Location" was made up | seen | FAKE | grey, empty |
| Modems | list | ModemManager | VM, no modem present | shows | shows |
| | Add, Remove, Properties | none | seen | grey | grey |
| Advanced | providers | two Windows names were made up; now ModemManager if it runs | code | FAKE | shows |

## Mouse
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| Buttons | right / left-handed | libinput | VM | real, picture did not follow | real |
| | single / double click to open | Explorer, desktop | code | real | same |
| | Double-click speed | GTK setting | VM: new programs see it | real | real |
| Pointers | Scheme | cursor theme | VM + logon | reset at every logon; with a pointer theme set elsewhere that lacks a picture (Adwaita) the applet did not open | real |
| | Customize list | the theme's pictures | seen | shows | shows |
| | Browse, Use Default, shadow | none | code | grey | grey |
| Motion | Speed, Acceleration | libinput speed and profile | VM, still there after the settings service restarted | FAKE: always slowest | real |
| | Snap to default | none | seen | grey | grey |
| Hardware | list, Properties (status text is fixed, not checked) | input devices, Device Manager | seen | shows | same |

## Keyboard
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| Speed | delay, rate | X server key repeat | VM: `xset q` | real | real |
| | cursor blink | GTK setting | code | real | same |
| Input Locales | layouts, Add, Remove, default, key sequence | X keyboard layouts | code (layout list seen) | real | same |
| | Caps Lock / Shift to turn off, indicator | none | seen | grey | grey |
| Hardware | list, Properties (status text is fixed, not checked) | input devices | seen | shows | same |

## Display
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| Background | picture, Browse, Picture Display | desktop wallpaper | VM at 2x: Chateau set, seen tiled on the desktop | real | same |
| | Pattern | none | seen | grey | grey |
| Screen Saver | saver, Wait | xfce4-screensaver | VM: Starfield came after 1 minute (`proof-starfield-after-1-minute.png`) | real | real |
| | Password protected | locks the session | VM: "Computer Locked" after the saver | real | real |
| | Settings, Preview | our savers | other | real | same |
| | Power | opens Power Options | code | real | same |
| Appearance | Scheme: Windows Standard, large, extra large | text size | VM: new programs use it | real | real |
| | 21 other schemes (36 in all) | only saved, nothing changed colour | VM | FAKE | not offered |
| | High Contrast schemes | set, but our theme overrides it; unreadable when forced | VM | FAKE | not offered |
| | Item + Color: Desktop | desktop colour | VM | real, showed the scheme's colour | real |
| | Item: all other colours, sizes, fonts | none | seen | FAKE | grey |
| | Save As, Delete | only a message | seen | FAKE | grey |
| Web | Show Web content | only a message | seen | FAKE | grey |
| Effects | Transition effects | menus, tooltips, lists, chosen item, flying captions (animations/) | VM: filmed on and off | GTK animations only | real |
| | Smooth edges of screen fonts | font smoothing | VM + logon | reset at every logon | real |
| | Use large icons | desktop icon size | VM | real | real |
| | Show window contents while dragging | window manager | VM: setting changed, dragging not watched | real | real |
| | fade or scroll | menus and tooltips (animations/), also in running programs | VM: both filmed | grey | real |
| | all colors, Change/Default Icon | none | seen | FAKE / grey | grey |
| | Hide keyboard navigation indicators | GTK ignores the setting | VM | FAKE | grey (on) |
| Settings | Screen area | X server, stored for the next logon | VM + logon; goes back after 15 s without an answer (code) | lost at log off | real |
| | Colors | always 32 bit | seen | shows | shows |
| | Troubleshoot | Help | code | real | same |
| | Advanced > Adapter, List All Modes, Monitor | graphics driver, screen data, modes | VM at 2x: 1920x1080 at 50 Hz applied and stored; "No" went back | modern | real |

## Accessibility
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| Keyboard | StickyKeys + Settings | X server XKB | VM | real | real |
| | FilterKeys | X server XKB | VM | real | real |
| | FilterKeys Settings: times | X server XKB | VM | FAKE | real |
| | ToggleKeys | none | seen | grey | grey |
| | Show extra keyboard help | GTK ignores the setting | VM | FAKE | grey |
| Sound | SoundSentry + Settings | window manager flash | VM: a window covers the screen for a moment at a beep, none when off | real | real |
| | ShowSounds | none | seen | grey | grey |
| Display | High Contrast + Settings | our theme overrides it | VM | FAKE | grey |
| Mouse | MouseKeys | X server XKB | VM | real | real |
| | MouseKeys Settings: speeds | X server XKB | VM | FAKE | real |
| General | all | none | seen | grey | grey |

## Regional Options
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| General | Your locale | LC_* for programs, taskbar clock | VM + logon; a missing language was generated | FAKE for programs | real |
| | language groups, Advanced | all installed | seen | shows | shows |
| Numbers, Currency, Time, Date | all lists | the chosen locale's formats | VM, compared for nl, en, de | shows | shows; long date now in the right order |
| Input Locales | same page as Keyboard | | | | |

## Power Options
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| Power Schemes | scheme, Save As, Delete | power manager values | VM: scheme changed the system; Save As, Delete by code | could show old values | real, always the present values |
| | Turn off monitor | X server | VM: `xset q` | real | real |
| | Turn off hard disks | UDisks2 | stored in a VM; no real disk tried | FAKE | real, grey where no disk can (the Pixelbook's cannot) |
| | System standby | power manager | VM: the suspend service ran after 1 minute (suspend itself replaced by a stand-in) | real | real |
| | System hibernates | not set up | seen | grey | grey |
| Advanced | icon on the taskbar | tray switch | other | real | same |
| | Prompt for password | lock before standby | VM (`proof-locked-after-standby.png`) | real | real |
| | power button, sleep button, lid | power manager | VM: value only, no button pressed | real | same |
| Hibernate, APM | all | none | seen | grey | grey |
| UPS | Select | only a message | seen | FAKE | grey |
| | Configure / About | none / text | seen | grey / text | same |

## Date/Time
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| Date & Time | date, time | `timedatectl`; turns the internet time off, as it must | VM (time) | real, could also change the zone | real |
| Time Zone | zone | `timedatectl` | VM, 5 zones | Tokyo became a fixed "GMT-9"; opening it in Amsterdam and pressing OK gave Berlin | real |
| | Adjust for daylight saving | zone with or without summer time | VM | wrong for zones without it | real, grey there |

## Users and Passwords
| Tab | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| Users | Users must enter a user name | LightDM | VM: restarted, anna's desktop came by itself; switched back, the Log On screen came | only undid its own setting | real |
| | Add | new account | VM; an empty password is refused | an empty password left half an account | real |
| | Remove | account goes, files stay | VM | could remove the last administrator | refused |
| | Properties: name, level | full name, groups | VM, all levels | a lower level kept the rights; errors hidden; last administrator could be demoted | real |
| | Set Password | `chpasswd` | VM | real | real |
| Advanced | New Certificate, Certificates | opened the Gnome key ring, not certificates | seen | modern | grey |
| | Advanced | Computer Management | code | real | same |
| | Require Ctrl-Alt-Del | none | seen | grey | grey |

## Add/Remove Programs, Fonts, Scanners
| Item | Control | In Xubuntu | Proof | Before | Now |
|---|---|---|---|---|---|
| Add/Remove | list, Remove | programs added after Setup | VM: a test package was listed, removed, gone from the system | real | same |
| | Change, Support Info, Add New, Components | package tools | no | real by code | same |
| Fonts | Install New Font | user fonts | VM: programs find the font | real | same |
| | view, delete (Explorer folder) | | other | | |
| Scanners | list, Add | SANE, simple-scan | code, no scanner here | real; Add opens the scan program | same |
| | Remove, Troubleshoot, Properties | none | seen | grey | grey |

## Checked only, belongs to others
| Item | Result |
|---|---|
| Folder Options | VM: hidden files, extensions, full path in the title, single click all reach Explorer. **Faults for shell2/:** (1) *Show My Documents on the Desktop* does nothing until the desktop reloads: run `xfdesktop --reload` after `apply_mydocs_desktop()`. (2) FAKE, nothing reads them: *Enable Active Desktop*, *Display compressed files with alternate color*, *Hide protected operating system files*, *Launch folder windows in a separate process*: grey them. (3) *pop-up description* reaches the desktop only, not Explorer. |
| Internet Options | not run by me; its own INTEGRATION.md lists several controls as untested |
| Automatic Updates | not run by me; winupdate/ reports real runs in a VM |
| Network connections, Printers, Scheduled Tasks, hardware wizard | not run by me. apps/`paneless-cpl` line 1454 still tells the user to read "man systemd.timer" (old Scheduled Tasks window, fallback only) |
