# Updating an installed machine: design

## The idea
One **update file** (`Windows2000-Update-N.deb`) made from the released images. It brings every file of our layer that is different in *any*
supported older release, the packages we build ourselves or added, and an index with the SHA-256 of what each of those files looked like in every
older release. The machine therefore needs no history: each file is judged by what is really there now.

Why a `.deb`: it is the only installable file type that the fifth image (final11) opens on a double click, with the administrator's password, through
apt. The package itself holds only the setup program and a payload; it replaces nothing. The real work is done by our own engine afterwards, because
dpkg cannot ask, archive, undo, or skip a file the owner changed.

    double click -> (final11: its Setup Wizard) -> password -> package unpacked -> its postinst starts the engine (root, a systemd service)
                 -> Service Pack Setup Wizard (as the user, talks to the engine over a socket that only this user can open) -> restart

The password is asked once: whoever installed the package with it has already allowed root code from this file; the engine only takes fixed words
(`start`, `cancel`, `undo`, `info`) from that same user. Later releases skip the first wizard (patch for `paneless-pkgsetup` in INTEGRATION.md).

## Releases
`/usr/share/paneless/release` (`RELEASE=`, `NAME=`, `BUILT=`) from the next image on. final11 has none: it is release 1 and recognised by its files
(`identify`: the known release that most of the machine's files of ours match; below 60 % = "not a Windows 2000 this update knows").
`update/releases/N.json.xz` keeps every release's list (path, type, mode, owner, SHA-256; packages with version and `pkgsum`), so the old ISO is not needed again.

## What goes in, and how each class is treated
| Class | Example | Machine has the old one | Owner changed it | Owner deleted it |
|---|---|---|---|---|
| program | code, themes' CSS, modules, launchers | replaced | replaced, his copy is kept in the archive and named in the log | put back |
| config | everything in `/etc` | replaced | **kept**; the new one lies beside it as `FILE.dpkg-dist` (ignored by apt, systemd, grub, udev) | stays deleted |
| art | pictures, sounds, fonts | replaced | **kept** | stays deleted |
| state | updatesafe's manifest and copies, package lists of the image | replaced (entries the owner took out with `--forget` stay out) | same | put back |
| package | files dpkg owns | dpkg | dpkg (conf files: owner's stays) | dpkg |
| live | Setup, installer, try-out session | left out | | |
| cache | icon, schema, MIME, font, ld caches, bytecode of others | made again on the machine | | |
| never | `/home`, accounts and passwords, logs, dpkg's database, network profiles, `/opt/thunderbird`'s own files | not looked at | | |

Packages: installed if the machine's version is older (`dpkg --compare-versions`), or if the version is the same but it is another build (`pkgsum`: a hash
over the package's md5sums and maintainer scripts decides, in the release lists and on the machine). A version that is newer than ours, such as a security update, stays. A package
the owner removed stays removed. The whole set is tried first with `apt-get -s`; if anything would be removed, Setup stops before touching a file.
Diversions, alternatives, services (links in `/etc/systemd`), system users, udev, hwdb, sysctl, polkit are differences between the images like any
other and need no hand-written list. Pixelbook pieces: `pixelbook-setup` runs again only if its kit changed and DMI says Eve; it re-pins the speaker
profile and `--ucm-check` must agree afterwards.

## Order and safety
1. check (version, space, power, dpkg healthy) 2. unpack the payload to `/var/lib/paneless/update/stage`, every file against its SHA-256
3. work out the plan and write it down 4. archive what will be replaced, and pack the installed versions of the packages into .debs
-- until here nothing is touched and Cancel works --
5. mark `applying` on disk (fsync) 6. diversions, files, packages, services, caches 7. initrd and boot menu 8. release file, mark `done`.

- Every file: temp file beside it, fsync, rename. Every step looks at the machine first, so doing it twice does no harm.
- Killed: systemd starts the engine again and it goes on. Power lost: `paneless-update-resume.service` goes on before the logon screen. Three failed
  tries: everything is put back from the archive. It never blocks the start (time limit, no dependency).
- Boot files: dracut and grub-mkconfig write over the live file in stock Ubuntu (a cut there = no start). Here they write to a new file, it is
  checked, synced and renamed, and the old one stays under a second name until the next good start (GRUB does not read ext4's journal).
- "Done" is reported only when the block against shutdown is gone, so Finish can restart at once.
- Undo (Add/Remove Programs): only the newest update, newest first. It puts back every file that is still the one we installed, removes what we added, puts the old packages back. Not taken back: account settings that were
  changed at a logon, system users that an update created. The setup program itself goes at the next good start, together with the old boot files.
- An update that could not be finished after a restart and was taken back: every account that logs on during that start is told once.

## Accounts that exist already
`make-update` compares the defaults for new users (xfconf files in `/etc/xdg`, `/etc/skel`) between the releases and writes them as
"was X, is now Y". At each account's next logon `userstep` changes a value only if it is still X. What cannot be derived (values that our first-logon
scripts set) goes by hand into `update/user-steps.json`. Each account remembers the last release it went through, so a value the owner sets back
later is left alone.

## The new name (release 24)

Release 24 changes the internal name of everything: files, services, commands, settings. Two parts deal with the old one.

**Data that nobody migrates** (a stick, a network folder, an old backup): `paneless_oldname.py` is the only module that knows the old word. The programs
read both names and write the new one. An encrypted file's mark, a Deny entry, the keys of an encrypted backup and a shortcut's commands are looked up
there. Of two Deny entries the one that fits the file's present list counts, so none is lost. Never put the old word anywhere else.

**The computer** (`target/crossing.py`, used by the engine only while release 23's release file is there). A running session cannot lose its programs, so
Setup only unpacks, checks and plans; the old system stays complete. It then makes the link `/system-update`, and the next start is systemd's own offline
update: no logon, no other service. There the plan is made again (people went on working), everything is archived, the files are changed, the state folders
in `/var/lib`, `/var/log`, `/opt` are renamed, packages and alternatives are changed, each local account's settings are carried over, and the computer starts
again. New files come first, the old ones go last.
- After a power cut the computer starts normally, `paneless-update-resume` sees `pending` and goes back into the offline update; every step looks first
  whether it is done. After three failed tries the update is undone.
- `rootfs/usr/lib/paneless/oldname/carry.py` changes one account's settings, always run as that person. It also runs at each logon
  (`Xsession.d/19paneless-oldname`) for accounts that were away. Only listed places are touched; documents and paths into a person's own folders never.
- Undo goes the same way at the next start. What was set since the update is worked out first (`since()`) and comes back under the old names.
  An account that is away then finds `/etc/X11/Xsession.d/19*-carry` at its next logon.
- `wine-*-look` has a new package name and cannot be installed beside the old one: one `dpkg -i` replaces it, the old entry is purged afterwards. The undo
  removes the new one first, then installs the archived old one.
- The .deb has two old paths, taken away at the end: `usr/share/<old>/update/about` and the link `usr/lib/<old>/update/setup`. Release 23's Windows Update
  reads the one and starts the other.
- Coming from release 24 there is no crossing, so `launch()` in `engine.py` takes these two paths and their empty folders away itself (found with release 25).
- Comparing before and after an undo: Ubuntu's daily upgrade job may remove the older kernel meanwhile (41,000 "gone" files, `/var/lib/apt/periodic/upgrade-stamp` is new). That is not the update.
- Not carried back: a backup of encrypted files made by release 24 and Deny entries set by it are not known to release 23 (the file's list, which is
  what refuses the access, stays).

Taking the update off removes `paneless-update-offline.service` while it is running. systemd would then fall back to its short default time limit and stop the undo at 97 % (found with
release 22). `keep_unit()` in `target/engine.py` puts a copy into `/run/systemd/system` first.

## Where updates come from
See `ONLINE.md` (plan only).
