# cplreal/: Control Panel items that really work

Final, 2026-12-22 12:20. One row for every control: `REALITY.md`. What was tested and what was not: see below.

## Merge
1. Apply `patches/01` to `patches/12` in order with `patch -p1 --no-backup-if-mismatch` from the tree root (each is also clean on its own). Line numbers shift between them; without that option `patch` leaves `paneless-cpl.orig` and `paneless-cpl2.orig` in the payload.
2. Copy `rootfs/` over the payload **after shell3/** (both ship `usr/share/paneless/cpl2/dlg/sysdm/strings.txt`; mine holds the lines of both).
3. `usr/local/libexec/paneless-env-helper` must be root-owned, mode 755. build.sh's `chown -hR 0:0` covers the owner.
4. No new packages. No new sudo or polkit rule without a prompt: `org.paneless.environment.policy` asks for an administrator's password every time.
5. `apps/.../paneless-cpl` is also changed by `toolsreal/patches/01-performance-console.patch`: both fit, in either order.

## Patches
| Patch | What was wrong, what happens now |
|---|---|
| 01 mouse speed | The old code always gave the slowest speed on libinput. Speed and acceleration now reach the X driver and last. |
| 02 logon | Every logon reset the pointer scheme and font smoothing. It no longer does. |
| 03 accessibility | FilterKeys and MouseKeys Settings are real; High Contrast and "show extra keyboard help" did nothing and are grey. |
| 04 display | A new resolution was lost at log off. Advanced opened the Xfce window: now the original Adapter and Monitor pages. Appearance offers only what is applied and shows the real desktop colour. The Web tab did nothing and is grey. |
| 05 power | "Turn off hard disks" is stored in UDisks2; grey when no disk can do it. The dialog always opens with the present values. UPS "Select" is grey. |
| 06 environment variables | New dialog (user and system variables). |
| 07 sounds, game controllers | Every event has its own sound, schemes can be saved; the joystick test page is live. The two Volume buttons start `sndvol32` and `sndvol32 /r`; without appsnew/ they fall back to the old volume window. |
| 08 regional | Formats reach programs at logon and the taskbar clock at once; missing languages are generated. The long date has the right order. |
| 09 users | A lower level now really takes the rights away; the last administrator cannot be removed or demoted; a failed step is reported; automatic logon set by the installer can be switched off. |
| 10 date/time | Changing only the time could change the zone (Tokyo became "GMT-9", Amsterdam became Berlin). |
| 11 phone and modem | Invented location and telephony providers removed. |
| 12 mouse | Mouse Properties did not open with a pointer theme that lacks a picture (Adwaita). |

## Tested
- **In a VM at 1x** (trial2 live session with these files): everything marked *VM* or *logon* in `REALITY.md`, by calling the applet's own code
  and then asking the system. Mostly not by hand with the mouse.
- **In a VM at 2x** (trial3 live session): all 12 patches installed; Sounds, Audio, Environment Variables, Adapter, joystick test, FilterKeys and
  MouseKeys settings, Appearance, Users opened and looked at (`dialogs-2x.png`); a display mode applied, refused and stored; wallpaper.
  Not opened at 2x: Power, Date/Time, Regional, Phone and Modem.
- **Against real Windows 2000 screenshots:** `compare-*.png` (Mouse, Power, Accessibility, Time Zone, Display). I found no real screenshot of
  Sounds, Environment Variables, Game Controllers or the Adapter page: these are built from the original dialog templates only.
- **Only the code run, not the real event:** log on sound of an own scheme; long date order (checked on the build PC, not in the VM);
  hard disk timer (stored, no real disk); standby (the suspend command was replaced by a stand-in).

## Not tested
- Anything on a Pixelbook or on an installed system.
- Typing a correct password in the prompt for system variables (the prompt and Cancel were tested; the live user is never asked).
- Lid, power and sleep buttons; a modem; a scanner; a real game controller; Keyboard > Input Locales changes.
- Internet Options, Automatic Updates, Network, Printers, Scheduled Tasks, hardware wizard: not run by me.

## Left
- The other 33 colour schemes and High Contrast: the theme has one set of colours, so they are not offered. Needs a theme per scheme.
- Hardware tabs (Sounds, Mouse, Keyboard): the device list is real, but "This device is working properly" and the manufacturer line are fixed
  text, not a check of the device.
- Game controller calibration is grey, though Linux could do it.
- After a computer name change /etc/hosts keeps the old name. No fault seen.

## Faults for other folders
- **shell2/ Folder Options:** four options are saved and read by nothing (*Enable Active Desktop*, *Display compressed files with alternate
  color*, *Hide protected operating system files*, *Launch folder windows in a separate process*): grey them. *Show My Documents on the
  Desktop* waits for the next logon: run `xfdesktop --reload` after `apply_mydocs_desktop()`. *Pop-up description* does not reach Explorer.
- **apps/ `paneless-cpl`, old Scheduled Tasks window (fallback only):** still tells the user to read "man systemd.timer".
