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
- Device Manager Disable: not kept over a restart (second pass: restarted, driver was bound again)
First pass: 28 boxes by use (18 pass, 7 stored value only, 3 fail); Disable was added in the second.

## Second pass, by use
PASS (15): Windows Components (IIS installed, answers), Add User and Remove, time zone, setting the date, Install New Font, Windows Update scan and 6 of its pages/links, task wizard to a real timer, Getting Started's 3 links, tray menus (volume, network, language: EN to DE switched), Volume Control balance on two devices, Phone and Modem location, Windows Security box, lock and unlock, Log Off, Restart (desktop) and Shut down (logon box).
FAIL (2): dial-up box at logon (ticked, logged on, nothing dials), Disable after a restart.
Looked at only: hardware wizard (troubleshoot branch), scanner wizard, Add New Programs page, Change Password, Stand by in the list. Hibernate was not in the list.

## Alternatives tried in the machine
Script blocking per page, rating filter, script error listener (Firefox 162); pstore after a crash; WakeSystem timer; resample.quality; locale by localedef. Versions from `apt-cache policy`; none of the proposed packages was installed.

## Not reached
- Support info and Repair (no program in the list offered them), removing a program or service pack, CD or Floppy, installing an update, the rest of Windows Update's links (code only), power icon (no battery)
- User Properties: opened, a group change was not confirmed. Set Password, Certificates, Advanced not used
- Deleting an own font, font views, modem wizard with a modem, Notify of missed tasks
- CD dialogs without a template of ours (appwiz 305/306, hotplug 600-603, winlogon 900/910, unimdm 1150/1400, printui)
- Bluetooth, brightness, scanner, joystick, audio CD: no hardware. Standby: left to the coordinator
