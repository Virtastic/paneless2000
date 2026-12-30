# installer2/ integration (remaining installer branding)

Patches go in `installer2/patches/`. Apply them from the project root with `patch -p1 < installer2/patches/NNNN-*.patch`.
Each one passes `--dry-run` cleanly against the current tree, alone or all together. They create or change files under
`installer/rootfs/`, plus `chroot-setup.sh` and `build.sh`. Regenerate them with `installer2/tools/make-patches.sh`
(`work/a` is a copy of the current tree, `work/b` is the edited copy).

| Patch | What | Tested |
|---|---|---|
| 0001-installer-windows2000-names | Live boot service `paneless-installer-strings` plus `/usr/local/bin/subiquity.os-prober`. See below. | Yes, in an own VM on the final ISO. The patched files were copied into the live session (`cmp`-identical to the patch output) and the unit was started there. (1) A full install completed to the done page; the install log ends in `finish: subiquity/Install/install: SUCCESS`. (2) Second live boot ("reinstall"): the existing install was detected and all pages were checked up to Review. The installed system was not booted: the patch only adds a unit that is condition-skipped there and a wrapper that just execs os-prober. |
| 0002-build-install-source-name | `install-sources.yaml` name "Windows 2000 Professional" and a new description (Applications and review pages). | Not built into an ISO. Simulated in the VM by bind-mounting the edited yaml over `/cdrom/casper/install-sources.yaml` and restarting subiquity-server: the pages showed the new text. The string is display-only in subiquity (`source.py`: only `name=` for the catalog). |
| 0003-setup-launcher-no-maximize | `paneless-setup` no longer asks marco to maximize the installer. It only raises it. The comments say why. | Yes (the window properties below) |
| 0004-OPTIONAL-welcome-cancel-button | Cancel button on the Win2K welcome page | Render only. **I recommend not applying it**: it is not authentic (see below). |

## 0001: what changes and how it stays safe
`installer/rootfs/usr/local/lib/paneless/installer/installer-strings` runs as root at live boot. The unit is
`paneless-installer-strings.service`: ConditionPathExists is `/snap/bin/ubuntu-desktop-bootstrap` and `/cdrom/.disk/info`
(live only); it runs After `snapd.seeded` and Before `display-manager`. It makes three read-only bind mounts of files in
`/run`. Nothing is written to disk, `/etc/os-release` is untouched, and the snap is neither modified nor rebuilt (it is
`confinement: classic`, so it sees host bind mounts).
1. **Flavor name "Xubuntu" becomes "Windows 2000"** in every page string ("Welcome to Windows 2000",
   "How would you like to install Windows 2000?", "Erase disk and install Windows 2000"...).
   - The installer's strings are compiled Dart (gen-l10n). They are built from `flavor.displayName`, and the whitelabel
     `flavor:` key only accepts Canonical's enum.
   - The name exists exactly once in `bin/lib/libapp.so`, as a Dart OneByteString in the AOT read-only image, with a
     32-byte allocation.
   - The script copies the file to `/run` and rewrites that object: payload, length Smi, and the 30-bit Dart string
     hash in the header. It recomputes the hash with the VM's algorithm, which I checked against "Xubuntu",
     "Kubuntu", "Lubuntu" and "Ubuntu MATE" in the same file. It then bind-mounts the copy with `exec` (`/run` is
     noexec).
   - **Guards:** the file's SHA-256 must equal the rev-589 value, the bytes and hash must be the expected ones, and the
     result must have the expected SHA-256. Otherwise the step is skipped and the installer keeps "Xubuntu". So a snap
     refresh or another ISO can never get a wrongly patched binary. Snap refresh is held in the live session anyway.
2. **Media name "Xubuntu 26.04.1 LTS" becomes "Windows 2000 Professional"** in the progress header, the review page
   partition row and the done page ("Windows 2000 Professional is installed and ready to use").
   - The Flutter `ProductService` reads `/cdrom/.disk/info` before os-release. A copy with the new name before the
     first quote is bind-mounted over it.
   - **Do NOT change `.disk/info` in build.sh instead.** casper derives the live user name and hostname from its
     first word (`scripts/casper` FLAVOUR, so the live user would become "windows"). It also derives the desktop
     launcher RELEASE from it (25adduser) and the pollinate serial (57pollinate). All of that runs in the initramfs,
     before this service.
   - Readers after boot: subiquity's refresh controller (`split()[1]` gives "stable/ubuntu-2000", then it returns
     early: the log shows "snap tracking 26.04/stable/ubuntu-26.04, not resetting based on .disk/info"), apport (only
     checks that the file exists) and the installer's error-report "Media" field. Neither subiquity nor curtin copies it
     to the target.
3. **Partition icon.** A product name containing "windows" makes the review page use the snap's `windows.svg`, the
   modern blue 4-pane logo. The Win2K flag (`assets/reference/Windows_Logo_(1992-2001).svg`, copied to
   `/usr/share/paneless/installer/storage-windows.svg`) is bind-mounted over that one asset.
4. **Existing PANELESS install: "Ubuntu 26.04.1 LTS" becomes "Windows 2000 Professional"** (reinstall and alongside
   pages).
   - probert runs the first of `subiquity.os-prober` and `os-prober` on PATH. The server's PATH includes
     `/usr/local/bin` (checked in `/proc/<pid>/environ`).
   - The wrapper runs `/usr/bin/os-prober` and only rewrites the human-readable `long` field. It does so only for an
     ext4 partition that it mounts `ro,noload` (no journal replay) inside probert's private `unshare -m` namespace and
     on which it finds `/usr/share/paneless` plus `/usr/local/bin/paneless-session-setup`.
   - label, type and path are untouched. subiquity's server only checks `partition.os is None`, and the client only
     displays `long`.
   - On any failure the real output passes through unchanged. Outside the live session (no `/cdrom/casper`) it just
     execs os-prober.
- Each step runs separately in try/except. The script always exits 0, and the unit uses `ExecStart=-`.
  `ExecStop` unmounts all three.

## Window not maximized: correct this in installer/INTEGRATION.md
The installer cannot be maximized. Its window is a fixed-size dialog: `WM_NORMAL_HINTS` min = max = 970x690,
`_NET_WM_WINDOW_TYPE_DIALOG`, and `_NET_WM_ALLOWED_ACTIONS` has no maximize. It was centred in all runs. marco honours
the hints, so `wmctrl -b add,maximized_*` is a no-op (tried by hand in the VM). Forcing a size would need GTK hacks
inside the snap, which is not robust. A fixed, centred wizard is also how real Win2K GUI-mode Setup looks. Possible
next step, not done: keep the welcome page's teal Setup background up behind the installer, as real GUI Setup does.
That needs careful stacking and focus testing, and a background that steals focus would break the install.

## Cancel button: the real Win2K GUI Setup Wizard has none
Both real GUI-mode Setup captures (installer/refs `gbg-installation-complete` and `-copying`) show only `< Back` and
`Next >`/`Finish`, with the empty Cancel slot at the right. See
`installer2/screenshots/compare-welcome-cancel.png`. Patch 0004 adds Cancel in that Wizard97 slot (exit 10, the same
as the close box and Esc). It is optional and goes against the "exact" rule, so leave it out unless the user wants it
anyway.

## Still not changeable without rebuilding the snap
- In-window Yaru header bar, rounded white CSD frame and Flutter widgets (Ubuntu font, Yaru radio buttons, page
  illustrations).
- Strings that do not use the flavor name ("Interactive installation", "Create your account"...).
- The "Windows" in the RST/BitLocker texts of the patched strings now reads e.g. "turn off RST in Windows ... install
  Windows 2000". Those pages only appear on Intel RST or BitLocker machines, which do not include the Pixelbook.

## Results (compare-*.png, before = qa/install shots, after = own VM)
- `compare-locale-title`: "Welcome to Xubuntu" becomes "Welcome to Windows 2000".
- `compare-install-type`: "How would you like to install Windows 2000?"
- `compare-applications`: "Windows 2000 Professional".
- `compare-disk-setup`: "Erase disk and install Windows 2000".
- `compare-reinstall-existing-os`: "Erase Windows 2000 Professional and install Windows 2000".
  - The "alongside" option missing in the after shot is a test artefact. I powered the VM off with `/target`
    mounted, so the ext4 had `needs_recovery`, and `resize2fs -P` failed in the first probe of that boot (10:53:17),
    before the wrapper was even installed.
- `compare-review`: type, applications, and the partition "Windows 2000 Professional" with the Win2K flag instead of
  the orange Ubuntu logo.
- `compare-progress`: header "Windows 2000 Professional".
- `compare-done`: "Windows 2000 Professional is installed and ready to use".
- `compare-welcome-cancel`: real refs compared with before and after of patch 0004.

## Bugs caught during testing (already fixed in the patches)
- The libapp.so bind mount from `/run` inherited `noexec`, so the installer could not mmap it. It is now remounted
  `ro,exec`. If that fails it is unmounted again, so the original is used.
- `[ -x ]` is always false on the wrapper's noexec probe mount, so the wrapper now uses `-f`.
- systemd expands `$S` inside ExecStop, so the unit uses `$$S`.

## QA
Own VM: VNC :13, `/var/tmp/paneless-installer2`, booted from the final ISO read-only, blank 40G raw disk. Tools are in
`installer2/tools` (copies of the qa/install ones with paths changed).
- Before: qa/install shots. After: `/var/tmp/paneless-installer2/shots`.
- Compares: `installer2/screenshots/compare-*.png`.
