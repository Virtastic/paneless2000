# boot: F8 pictures, clock, formats, VPN at logon, Outlook Express update, fonts for everybody

Files whole under `rootfs/`, a patch each in `patches/`. No new packages, no new units.

## Merge
1. `python3 -I qa/tools/merge-part.py qa/round26/boot`, then `--write`. After round 26's `cmd` (wincmd), `policy` and `consoles` (admintools), `print` (shellfolders): my changes there are small
2. New files the tool may only list: `paneless-clock-helper`, `org.paneless.clock.policy`, `paneless_clock.py`, `formats.py` (all `cpl2/`), `paneless-font-helper`, `org.paneless.fonts.policy` (`shellfolders/`)
3. Both helpers 755, root:root, both policies root:root 644. `chroot-setup.sh` has `chmod 755 /usr/local/libexec/paneless-*-helper`: check that it runs after `cpl2/` and `shellfolders/` are copied
4. `updatesafe/` and `oexpress/work-other/updatesafe/` hold the same `paneless-oe-update`: keep them equal

## What changed
- `grub/theme/ntldr/ntldr.cfg`: on EFI only `efi_gop`, no `all_video`. Cause: GRUB's `video_bochs` set 24 bits behind the firmware's back, the kernel drew with the firmware's old numbers. On the Pixelbook
  there is no such card; `efi_gop` sets the mode through the firmware itself, so the kernel gets the true one. If the module fails, the menu is text; the normal start has no line changed
- Clock: up to 2 minutes, or the zone alone: internet time stays on. More: question (Yes = keep mine and stop, No = set it and go on with the Internet, Cancel). While it is off, the next change offers to turn it
  on again; also `w32tm -s` and `net start w32time`. One password for zone and time together; the seconds the password took are added. The service is stopped, never disabled, while the clock is set
- Formats: `formats.py wine|office|live`; run at every logon by `apply-look`, before Office by `paneless-office`, and at Apply
- Logon box: the row exists only while a VPN for all users with a saved password exists (PPTP, WireGuard ...; never modems, never Incoming Connections' parts). It dials first, then logs on; a refused logon hangs up
- `paneless-oe-update`: 75 = not now (no network, no answer, hotel page, battery, Outlook Express open). systemd then waits 5 minutes, at last an hour. **Never add `SuccessExitStatus=75`: systemd 259 then does not
  try again.** A power cut between its two moves is repaired at the next run
- Fonts: `/usr/local/share/fonts/installed`; the helper opens the file with the user's rights, reads it as a font, writes beside and renames

## Test after merging
- `tests/f8.py QMP MODE` (safe, safenet, safecmd, bootlog, vga) with `-device VGA` and `ramfb`; one normal start each
- Date/Time: +1 hour, Cancel, No, Yes; `timedatectl show -p NTP`
- Regional Options: other decimal sign, Apply; `HKCU\Control Panel\International`; Excel after its next start
- Control Panel > Fonts > Install New Font: Cancel in the password question, then the password; delete it again
- `nmcli networking off; systemctl start --no-block paneless-oe-update; systemctl show paneless-oe-update -p SubState` = `auto-restart`
- `qa/smoke/every.py`, because `paneless_region.py` and `fontinfo.py` are shared

## Updated machines
- `engine.py` writes the boot menu again when `/usr/share/paneless/grub/` changes. Formats reach old Wine prefixes at the next logon. Fonts a user installed before stay theirs and still can be deleted without a password
- A machine whose internet time was turned off by an earlier hand-set clock stays off: Windows offers it at the next change of the time
- Taking the update off: installed fonts stay (they lie in /usr/local, not in the package)

## Owner's guide
- The clock is set from the Internet. If you set it by hand, Windows asks whether to stop that; to go back, change the time again and answer Yes
- Fonts you install are there for everybody on the computer and need the administrator's password
- "Log on using VPN connection" appears behind Options once a VPN "for all users" with its password saved exists
- Decimal sign, dates and currency from Regional Options reach Windows programs when they start; Word and Excel follow the locale, the order of dates and centimetres or inches, not single signs

## Open
- Office takes no single decimal sign, currency text or own date picture (LibreOffice has no such setting); running programs keep what they read at their start
- Safe Mode with Command Prompt: after the password `sulogin` still shows its own Linux lines and wants Enter once more, and the prompt is `root@...#` (round 23's design, not changed)
- Not tried to the end: No in the clock question for a big change (it runs the same helper line as a small correction, which was); an update file
- Not verified: the Pixelbook itself, a VPN with a real server that answers (only WireGuard without a peer, and an unreachable PPTP), a real standby during the update, a new Wine prefix, month names in other languages
