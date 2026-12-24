# Paneless 2000 (branch `windows-2000`)

Scripts and files that turn the stock Xubuntu 26.04.1 live ISO into an installer ISO that looks and behaves like
Windows 2000 Professional, tuned for the Google Pixelbook 2017 ("eve"). It also starts in a virtual machine and on other PCs.

> **Keep this repository private.** It holds Microsoft's Windows 2000 artwork, icons, wallpapers, sounds, texts and fonts
> (Tahoma, Arial, Times New Roman, Verdana and others). They are for one personal image and may not be published or passed on.
> The same goes for the ISO that comes out of it.

## Build

You need a Linux PC with root rights, about 30 GB of free space in `/var/tmp`, an internet connection (the build fetches
Ubuntu packages and five GitHub projects at fixed commits, listed in `build.sh`), and these programs:
`unsquashfs`, `mksquashfs`, `xorriso`, `git`, `cpio`, `rsync`, `python3`, `curl`.

1. Download `xubuntu-26.04.1-desktop-amd64.iso` from xubuntu.org and check its checksum.
2. Clone this branch and prepare the clone once:

   ```
   git clone -b windows-2000 https://github.com/Virtastic/paneless2000.git
   cd paneless2000
   repo/prepare-clone.sh
   ```

   This puts back what git does not keep (empty folders) and gets Wine Mono and Wine Gecko (185 MB) from dl.winehq.org,
   checked against `wine/ADDONS.sha256`.
3. Build, giving both file names:

   ```
   sudo ./build.sh path/to/xubuntu-26.04.1-desktop-amd64.iso path/to/windows-2000-pixelbook-amd64.iso
   ```

4. Test the result: `qa/smoke/static.sh ISO`, then `qa/smoke/boot.py ISO`.

How to write the ISO to a USB stick and install it: `guide/GUIDE.html`.

## What is where

- `build.sh` runs on the PC, `chroot-setup.sh` runs inside the new system. Together they show what goes in, and in which order.
- `rootfs/` and every `<part>/rootfs/` are copied over `/` of the new system.
- Each folder is one part (Explorer, Start menu, Control Panel, boot screen, ...). Its `INTEGRATION.md` explains it.
- `CLAUDE.md` has the goal, the rules and a table of all parts. Read it before changing anything.
- `qa/` has the test tools and reports.
- `repo/` has the tools for this repository.

## What is not in the repository

| Left out | Where it comes from |
|---|---|
| Xubuntu ISO | xubuntu.org |
| Wine Mono and Gecko (`*.msi`) | `repo/fetch-wine-addons.sh` (dl.winehq.org) |
| MENT2K, Redmond97 and the three Chromebook projects | `build.sh` fetches them from GitHub |
| Files from the Windows 2000 CD (`whatsthis/src`, `whatsthis2/src`) | your own CD. The build does not need them, only some tools that extract texts and pictures do |
| Screenshots, comparisons and downloaded reference pictures (`screenshots/`, `refs/`, `shots/`, ...) | only on the main PC. The build does not need them. Some notes and comparison tools name them |
| Work folders, logs, virtual disks, finished ISOs | made again when needed |
| Older versions of our rebuilt marco and xfce4-panel packages | replaced by those in `animations/` |

The full list is `repo/gitignore`. In scripts and notes, folders of the main PC are replaced by `/path/to/paneless2000`,
`/tmp/ment2k-scratch` and `/home/user`: set them to your own before you run a test tool that uses them.

## Updating the repository from the working folder

The work happens in a folder without git. In that folder:

```
repo/sync.sh                     # copy into the clone, check it, show what changed
repo/sync.sh commit "message"    # the same, then commit
repo/sync.sh push                # push, only if the repository is still private
```

The clone is `/var/tmp/ment2k-repo` (`CLONE=folder` for another place). `repo/check.py` runs every time and stops at Windows
binaries, files over 50 MB, paths of the main PC and things that look like passwords or keys. Changes made directly in the
clone are lost at the next sync: make them in the working folder.

`repo/compare-stage.sh PROJECT CLONE EMPTY-FOLDER` proves that a clone gives `build.sh` the same files as the working folder.
