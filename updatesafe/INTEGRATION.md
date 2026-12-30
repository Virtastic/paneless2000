# updatesafe: PANELESS changes survive Ubuntu updates

## Apply
1. `patch -p1` from the project root, in this order (0004 was already applied by the main session):
   - `0001-build-stage-updatesafe.patch`: stages `updatesafe/rootfs`. It must stay above the `chown -hR 0:0 "$STAGE"` line.
   - `0002-chroot-setup-updatesafe.patch`: one block in the cleanup section, after the last apt run.
   - `0003-pixelbook-setup-pin-speaker-profile.patch`: speaker profile pinned (EVE only).
   - `0005-xfce4-panel-version-below-security-updates.patch`: version string in hidpi2's panel build script. tray/'s script
     (+paneless2) already has the right one, so nothing to patch there. Independent of which of the two builds is installed.
2. Only if the image still installs `hidpi2/xfce4-panel/debs` (or any other debs versioned `X-1+panelessN`): run
   `updatesafe/tools/security-safe-version.sh FOLDER` on that folder. It renames `4.20.7-1+paneless1` to
   `4.20.7-1build1+paneless1` without a rebuild; the program files stay identical. Reason: `+` sorts after letters, so
   `4.20.7-1+paneless1` is *newer* than a security update `4.20.7-1ubuntu0.1`, which would never install.
   If this is forgotten, the build prints `!! updatesafe: xfce4-panel ... sorts above a security update`.
3. The `apt-mark hold` lines can stay. `paneless-reapply --build` releases the holds and writes pins instead.

**Order matters:** the block in 0002 must run after every other step that changes files or runs apt. A file changed later
is not in the manifest.

Build log lines to look for: `updatesafe: manifest: ...`, `30-libreoffice-start: ok`, and no `!! updatesafe`.

## How it works
`paneless-reapply --build --stage DIR` compares the finished image with the dpkg database and writes
`/usr/share/paneless/reapply/manifest.json`. No list of files is kept anywhere, so new workstreams are covered by themselves.

| What we did to the file | Kind | Protection |
|---|---|---|
| replaced a package's data file | `divert` | `dpkg-divert`; updates land in `FILE.distrib` |
| deleted a package's file | `absent` | diverted too |
| diverted it in a build step (Word menus, issue, ...) | `diverted` | not diverted again; same checks and fallback |
| changed a config file (`sofficerc`, xsettings.xml, ...) | `conffile` | `--force-confdef --force-confold`; new version in `FILE.dpkg-dist` |
| added a file at a path a package could ship later | `added` | put back and diverted if a package overwrites it |
| edited a program in place | `recipe` | redone on the new version by `/usr/lib/paneless/reapply.d/*` |
| replaced a program without a recipe | `lost` | none: the build prints a `!!` warning |

It runs after every dpkg run (`99paneless-reapply`, 0.1 s with nothing to do, cannot make apt fail) and 3 minutes after boot.
A file is only put back if it is exactly the package's version. Files the user changed or deleted are left alone.

**Commands on the installed system**
- `paneless-reapply --check`: drifted files, files using Ubuntu's version, newer Ubuntu versions. Exit 1 = something needs repair.
- `sudo paneless-reapply`: repair now. Log: `/var/log/paneless-reapply.log`.
- `sudo paneless-reapply --ubuntu '*/scalc/*'` and `--ours '*/scalc/*'`: switch files to Ubuntu's version and back.
- `sudo paneless-reapply --forget PATH`: stop looking after a file.

**LibreOffice**
- If an update changes the root element or namespace of a diverted `.xml` file, the package's version is used automatically.
  In our test a menu file in an unknown format crashed Calc at start. Renamed or removed commands do no harm.
- After each LibreOffice update, `30-libreoffice-start` converts a small file with an empty profile. If only our settings
  stop it from starting, the `paneless-*.xcd` to blame is renamed to `.xcd.off` and tried again after the next update.

**Our own package builds** (any version with `+paneless`): `/etc/apt/preferences.d/paneless-own-builds` ignores ordinary updates
but lets the security pocket through. The program then looks like Ubuntu's until the next rebuild. Base new builds on
`<ubuntu version>build1+panelessN`; the build warns if a version would sort above a security update.

## For other workstreams
- Nothing to do for data and config files.
- Edited a program in place? Add an executable `/usr/lib/paneless/reapply.d/NN-name`: `$1` is `check` or `apply`; exit 0 = fine,
  10 = drift found / redone (one line of output each), 75 = not now. Header lines: `# paneless-watch: GLOB` (run only when these
  files change) and optionally `# paneless-build: yes` (also run once in the image build).

## Other files here
- `52paneless-unattended-upgrades`: lets unattended-upgrades install Firefox from packages.mozilla.org.
- `paneless-oe-update` + timer: daily security updates for `/opt/thunderbird` (signature checked, skin put back, skipped while open).
- `release-upgrades.d/zz-paneless.cfg`: no offer to upgrade to the next Ubuntu release.
- `usr/share/pixelbook-kit/ucm-eve-safe/`: the reviewed speaker profile (Intel's, unchanged).

## Checked, no patch needed: snaps in the live session
The stock live layer's `seed.yaml` still lists the Firefox and Thunderbird snaps whose seed files we delete. snapd does not
read it again (its `state.json` says preseeded, seeding in progress) and the snaps themselves are still in
`/var/lib/snapd/snaps`. Trial ISO live boot, 22 Dec 09:31: no failed unit, no snapd message about it.
What does cost time there is that both snaps are still installed: their hooks ran about 22 s of the 46 s between snapd and
the login screen, and `paneless-firefox-snap-cleanup` then took 72 s in the background (one VM boot on a busy host). Removing
them from snapd's state in both layers would save that. It means repacking the live layer and needs a boot test; not done.

## Guide text to change
`guide/tools/content.py`, "Speaker profiles" in the undo list: reinstalling alsa-ucm-conf no longer undoes it, because the
profile is now pinned on purpose. Better to drop that item. If it stays, the undo is, for each file in
`grep avs_max98927 /var/lib/dpkg/diversions`: `sudo rm FILE; sudo dpkg-divert --local --rename --remove FILE`, after
removing `/usr/lib/paneless/reapply.d/20-pixelbook-speakers` and `/etc/apt/apt.conf.d/99pixelbook-ucm`.

## Tests
`LOWER=<unpacked layers, topmost first> updatesafe/tests/run-tests.sh [quick]`: real apt and dpkg on the real image in a
user namespace, no root and no VM. `quick` = build + repairs on a fake Pixelbook.
