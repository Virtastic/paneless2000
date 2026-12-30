# Developing Paneless 2000

For everybody who changes the project. Building the ISO for yourself is explained in the [README](../README.md#build-it-yourself).

## How it fits together

`build.sh` takes the stock Xubuntu ISO and adds one layer on top of it. Nothing of Ubuntu is rebuilt except a few packages (window manager, panel,
desktop, parts of Wine), so its security updates keep arriving.

| Step | File |
|---|---|
| Unpack the ISO, collect our files, write the new ISO | `build.sh` (on your PC, as root) |
| Install packages and our files inside the new system | `chroot-setup.sh` (runs in the new system) |
| Our files, laid out as they lie on the disk | `rootfs/` and `<part>/rootfs/` |

Each folder is one part: `explorer/`, `startmenu/`, `cplreal/` (Control Panel), `admintools/`, `wine/` and so on. Read [the rules](#the-rules-that-matter-most) before you change anything. Two places explain the parts:

- `INTEGRATION.md` in the part's folder: how it works, how to build and test it, what is still open.
- [Features](features.md): which part of the system stands behind each Windows 2000 function.

Several parts write the same file. The one that `build.sh` copies last wins, so check there before you wonder why a change has no effect.

## The rules that matter most

1. **Exact, not similar.** Compare every window with a real Windows 2000 screenshot, side by side. "Looks close" does not count.
2. **Nothing is fake.** A control changes the real system, or it is greyed out. Prove it by asking the system, not by looking at our own window.
3. **Hardware changes only on the Pixelbook.** They are tied to its model name ("eve"). Never raise the speaker limits: the speakers can be damaged.
4. **No silent rights.** Administrator work asks for the password every time.
5. **Leave other makers' programs alone** where their terms forbid changing them.

## Test a change

Test in a virtual machine, never first on your own computer.

| When | What |
|---|---|
| After each build | `qa/smoke/static.sh ISO` looks at the contents, `qa/smoke/boot.py ISO` starts it and tries the main windows. Again with `--hidpi` for the Pixelbook's screen |
| After changes to shared code, and before each release | `qa/smoke/every.py`, `arguments.py` and `buttons.py`: start every program, open every window, press every button. **Only in a machine you can throw away** |
| For rare faults | `qa/smoke/repeat.py` starts the same image again and again |
| By hand | `qa/smoke/interactive.py ISO` gives you a machine that takes commands. Its first lines explain them |

## Make an update file

Raise the number in `update/RELEASE` before the build. `update/make-update` then compares the new image with the older releases (`update/releases/`) and
writes one `Windows2000-Update-N.deb` that works on all of them. Details: [`update/INTEGRATION.md`](../update/INTEGRATION.md).

Try it on an installed machine with the oldest release and with the newest one. Take it off again too.

## Change these docs

| Page | Edit |
|---|---|
| Sections 1 to 9, and `guide/GUIDE.html` | `guide/tools/content.py`, then run `guide/tools/make-guide.py` and `guide/tools/make-docs.py` |
| [Features](features.md) | `qa/map/later.tsv`, then run `qa/map/recount.py` |
| README, NOTICE, LICENSE | in `repo/`. The sync copies them to the top |
| Contributing, security, forms for issues | in `.github/` (maintainers: `repo/github/`, the sync copies them) |
| Contents page, this page, changelog | directly in `docs/` |

## What is not in the repository

| Left out | Where it comes from |
|---|---|
| Xubuntu ISO | xubuntu.org |
| Wine Mono and Gecko (`*.msi`) | `repo/fetch-wine-addons.sh` (dl.winehq.org) |
| Visual Basic 5/6 and MFC libraries (`wine/rootfs/usr/lib/paneless/wine/w2k`) | `wine/tools/get-runtimes.sh` (your own Windows 2000 CD). Without them the build still works |
| The base theme, Redmond97 and the three Chromebook projects | `build.sh` fetches them from GitHub at fixed commits |
| Files from the Windows 2000 CD (`whatsthis/src`, `whatsthis2/src`) | your own CD. The build does not need them, only some tools that extract texts and pictures do |
| Test screenshots, comparisons and downloaded reference pictures | only on the maintainers' computer. Some notes and tools name them |
| Work folders, logs, virtual disks, finished ISOs | made again when needed. Finished ISOs are on the Releases page |
| Older versions of our rebuilt marco and xfce4-panel packages | replaced by those in `animations/` |

The full list is `repo/gitignore`. In scripts and notes, folders of the maintainers' computer are replaced by `/path/to/paneless2000`,
`/tmp/paneless-scratch` and `/home/user`: set them to your own before you run a test tool that uses them.

## Syncing and releasing

The work happens in a folder without git. In that folder:

```bash
repo/sync.sh                     # copy into the clone, check it, show what changed
repo/sync.sh commit "message"    # the same, then commit
repo/sync.sh push                # push, only if the repository is still private
repo/release.sh draft ISO UPDATE.deb    # split the ISO, upload everything as a draft that readers do not see
repo/release.sh publish                 # check the draft's files, then show it to everyone with access
```

The clone is `/var/tmp/paneless-repo` (`CLONE=folder` for another place). `repo/check.py` runs every time and stops at Windows
binaries, files over 50 MB, paths of the maintainers' computer and things that look like passwords or keys. Changes made directly in the
clone are lost at the next sync: make them in the working folder.

`repo/compare-stage.sh PROJECT CLONE EMPTY-FOLDER` proves that a clone gives `build.sh` the same files as the working folder.

---

[All pages](README.md) · [Changelog](changelog.md) · [Discord](https://discord.gg/PzFfDkbSue)
