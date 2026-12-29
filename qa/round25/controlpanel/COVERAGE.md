# Coverage: controlpanel (release 22, machine r25controlpanel, 2026-12-29)

Compared: 806 dialog templates listed from the CD's dll and cpl files, our own programs (code), 192 rows of MAP.tsv (areas `controlpanel` and `system`), and the running machine.
The template list was compared by script for controls no code mentions; those hits are candidates, only the ones in FINDINGS.tsv were followed up.

## "Works" rows tested against the real system
PASS (real setting changed, seen in the machine):
- Display Effects: all colours off, large icons, smooth edges, window contents while dragging, transition effects (5)
- Mouse and Keyboard: pointer shadow, snap to default button, left-handed, repeat rate and cursor blink (4)
- Accessibility: MouseKeys (1)
- Sounds: scheme No Sounds (1)
- Power Options: scheme Portable/Laptop, password after standby (2)
- System: restart by itself (kernel.panic=10; a provoked crash did restart), seconds of the system list (grub.cfg), Virtual Memory shows real sizes (3)
- Users and Passwords: Ctrl-Alt-Delete before logon, also seen at the next start (1)
- Fax: help button (1)

Only the stored value was seen, not its effect:
- keyboard indicators, extra keyboard help, preferred sound devices, Accessibility for logon desktop and new users, Fax Status Monitor boxes (5)
- High Contrast: only switching off was seen (1)
- Automatic Updates "notify me": two apt files disagree ("0" and "1"); the effective value was not read (1)

FAIL:
- Regional Options, single formats: do not reach Windows programs
- Internet Options, zones: saved only (the programs row says works)
- ShowSounds: a flag nobody reads
- Device Manager Disable: not kept over a restart (read in the code, not restarted)

Boxes tested by use: 28 (18 pass, 7 stored value only, 3 fail). One more failure was only read in the code. Some are several boxes of one map row.

## Alternatives tried in the machine
Script blocking per page, rating filter, script error listener (Firefox 162); pstore after a crash; user timer with WakeSystem; resample.quality; own locale by localedef.
Package versions come from `apt-cache policy` in the machine; none was installed.

## Not reached
- Add/Remove Programs and Add/Remove Hardware pages, Fonts, Date/Time, Users properties, Windows Update window, first-use wizards, tray settings, lock and shutdown screens
- Greeter dial-up box: code only. CD dialogs without a template of ours (appwiz 305/306, hotplug 600-603, winlogon 900/910, unimdm 1150/1400, printui): not checked one by one
- Bluetooth, brightness, scanner, joystick, audio CD: no hardware
- Standby: the test machine did not come back in three tries (see FINDINGS.tsv); cause unknown
