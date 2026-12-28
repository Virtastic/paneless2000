# controls: greyed settings of Control Panel that work now

Whole files in `rootfs/<part>/rootfs/...`. No new packages, no marco or panel patch.

## Merging
`qa/tools/merge-part.py qa/round24/controls` finds no conflict, neither with the project of 11:15 (`fresheyes` and `consoles` in it) nor with `shell` merged first (tried in a
copy). Merged three ways: `display.py`, `wintools`, `ie5.sys.mjs` (two copies), `ment2k-greeter-lockaware.py`, `ment2k-office`. `traywatch.py` starts from the file with
`consoles` in it. `boxes.sys.mjs(.in)` and `soffice` have the lines of `fresheyes`; both copies of `boxes.sys.mjs` were made with the new `make-boxes.py`.
`chroot-setup.sh` needs one line beside the other modules (the built module lies in the folder as well):
`gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o /usr/local/lib/ment2k/cues/libment2k-cues.so /usr/local/lib/ment2k/cues/ment2k-cues-module.c $(pkg-config --libs gtk+-3.0) || true`
Executable: `ment2k-control`, `ment2k-access-helper` (owner root), `accessdefaults.py`, `schemes/app-css`.

## Files
| What | Where |
|---|---|
| closed lid | `popups/lidwatch.py` (new), `traywatch.py`, `balloon_rules.py`, `10-ment2k-standby.rules` (new), `xfce4-power-manager.xml` |
| keyboard indicators, extra keyboard help, Snap To | `keys/.../cues/` + `68ment2k-cues` (new), `cpl2/cues.py` (new), `mouse.py`, `display.py`, `ment2k-console`, `ment2k-startmenu` |
| pointer shadow; 16-colour icons, Change Icon | `cpl2/pointershadow.py`, `sixteen.py` (new), `themes.py`, `display.py`, `ment2k-session-setup` |
| colour schemes | `oe/live.sys.mjs`, `schemes/office-env`, `schemes/app-css` (new), `oe`, `ie5`, Office's starters, `launch`, single programs |
| logon desktop, new users, wizard | `access/accessdefaults.py`, `ment2k-access-helper`, `org.ment2k.access.policy` (new), `access.py`, `accwiz.py`, greeter |
| preferred devices only | `wireplumber/scripts/ment2k/preferred-only.lua`, `60-ment2k-preferred-only.conf` (new), `mmsys.py` |
| Certificates; game controllers | `cpl2/certstores.py`, `joycal.py`, `joywiz.py`, their dialog templates (new), `users.py`, `joy.py` |
| ShowSounds | `mplayer2.py` |
| page number after a .cpl | `ment2k-control` (new), `ment2k-startmenu`, `cmdlang`, `wintools`, `cmdrc` |

## Rights
`org.ment2k.access.helper` asks for the administrator's password every time. The helper takes `logon` and `newusers` and known names with yes/no or a number within
its limits, and writes two files in `/etc/ment2k`. The polkit rule only refuses: a session that is not in front may not ask for standby. `hibernate-multiple-sessions`
stays forbidden.

## Turning it on
1. Display > Effects: "Show icons using all possible colors", "Hide keyboard navigation indicators", Change Icon.
2. Mouse > Pointers: "Enable pointer shadow"; Motion: "Move pointer to the default button in dialog boxes".
3. Accessibility Options > Keyboard, Sound, General. Apply asks for the password for the two boxes under Administrative options.
4. Sounds and Multimedia > Audio: "Use only preferred devices".
5. Users and Passwords > Advanced > Certificates. Gaming Options > Properties > Settings > Calibrate.

## On an updated machine
Everything is off or as before until its owner changes it, with one exception, a repair: on a computer where the lid was never set, closing it now means standby, as
Power Options says; the power manager's own default only locked the screen and the laptop stayed on. Whoever chose something keeps it.
Works after the next logon: Start > Run with a page number, indicators, Snap To, preferred devices (greyed until the sound service has started anew).
"Enable pointer shadow" is ticked on a fresh Windows 2000 (see compare-mouse.png); here it stays off, because it would change the look of every machine. Owner's decision.

## Test after merging
1. Two users logged on, lid set to Hibernate, close it: standby. `tests/lid.sh` does it in the test machine. On the Pixelbook: not tried yet.
2. High Contrast Black: Internet Explorer, Outlook Express, Word, then back to Windows Standard.
3. `tests/pages.sh` as root in the machine: 21 times ok. `tests/preferred.sh`, `tests/inet.py` (Internet Explorer open; one line BAD for printing backgrounds: an empty
   setting comes back as a written "no", which means the same).
4. Accessibility Options > General > "Apply all settings to logon desktop", log off: StickyKeys as set.

## Left
See TABLE.tsv. The graph of Disk Management and Performance and the page of Imaging keep light colours in High Contrast Black.
