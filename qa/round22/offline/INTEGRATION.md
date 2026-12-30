# Briefcase, Offline Files, Synchronization Manager

## Merge
1. `qa/tools/merge-part.py qa/round22/offline` (three ways; made against the project of 2026-12-27 evening). `patches/` holds the same.
2. New part `offline/`: build.sh has to stage it, chroot-setup.sh copies it (`cp -a "$S/offline/rootfs/." /`) after `explorer`, `cpl2`, `shell2`, `shellfolders`, `sweep`, `shellnet` and before the last `gtk-update-icon-cache ... Win2K`, `perf`, `updatesafe`.
3. Two prebuilt programs. `libpaneless-deskmenu.so` (reported as BINARY): if another part changed `paneless-deskmenu-module.c` too, build it again from the merged source:
   `gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-deskmenu.so paneless-deskmenu-module.c $(pkg-config --libs gtk+-3.0) -ldl`. `offlinefs`: command at the top of `offlinefs.c`.
4. Also touched by other parts of this round: `svcnames.py`, `procnames.py`, `update/target/engine.py`. No new package, no polkit action, no root part, no system service.
5. `offlined.py`, `paneless-mobsync` start with `python3 -I`: leave them out of `pyrun` (`KEEP` in `perf/finalize.py`), or test them again.

## What is where
| Where | What |
|---|---|
| `offline` `safecopy.py` | every write of both functions: new file beside the old one, written out, read back, compared, then exchanged; leftovers go with the next `sweep` |
| `offline` `briefcase.py`, `briefui.py` | Briefcase: database in the folder itself (`Briefcase Database`), windows of syncui.dll |
| `offline` `netpath.py` | the lasting path of a network folder for Explorer, Wine's drives, cmd, Map Network Drive |
| `offline` `/usr/lib/paneless/offline` | `offlinefs` (FUSE), `offlined.py` (one process per user), `engine.py` (synchronizing), `store.py` (index), `ui.py`, `syncmgr.py`, `policy.py` (caching setting of the share) |
| `explorer`, `deskmenu`, `sweep`, `shell2`, `shellfolders`, `wine`, `cmd`, `shellnet`, `rootfs` `end_session.py` | menus, overlay, columns, pages, Scheduled Tasks, drives, logoff |

## Design
- A folder made available offline lives at `/run/user/UID/net/SERVER/share`: online it leads to GVfs, offline to `~/.local/share/paneless/offline` (0700, files 0600). Same path both ways.
- Enabled as in Windows 2000 Professional, but nothing is stored and nothing runs until the user chooses "Make Available Offline". Automatic caching works only on shares where he did that.
- No password is kept, only the user name. A synchronization on idle or at logoff never asks for one.
- Where the same path cannot be kept: a program that opened the file by its old GVfs path before the folder was made available works online only.
- Offline, a folder that lies on the server cannot be renamed (as in Windows 2000). On a read-only share offline changes are refused at the synchronization and stay in the cache.
- Merge is never offered; "connect automatically" (dial-up) is greyed; scheduled synchronizations run only while the user is logged on; about 20 small files a second.
- Outlook Express had no entries in Synchronization Manager. Offline web pages of Internet Explorer are not built.

## Turning it on (owner's guide)
1. My Network Places > open the shared folder of the other computer > right-click a folder or file > Make Available Offline. The first time a wizard asks three things.
2. Two blue arrows mark what is kept. Without the network the same folder opens as before; the small computer near the clock says "Offline Files".
3. Back at the network: click that icon, or Start > Programs > Accessories > Synchronize. Changed on both sides: Windows asks which one to keep, or keeps both.
4. Settings: any folder > Tools > Folder Options > Offline Files.
5. Briefcase: right-click the desktop > New > Briefcase. Drag files into it, move the Briefcase to a USB stick, work on them elsewhere, then Briefcase > Update All at home.
6. Take the stick out with "Unplug or Eject Hardware". The copies are not encrypted, neither on the stick nor in the cache.

## Updated instead of newly installed
Same files; nothing starts by itself. Log off and on once. Removing the update is refused while files changed offline are not on their server yet (`unsent()` in `engine.py`); the cache itself is never deleted.

## Test after merging
1. `every.py`, `buttons.py`; Folder Options, all four pages. 2. Two machines: make a folder available, cut the network, change, delete, reconnect, both sides changed. 3. Log off and on with the server gone.
4. Briefcase to a stick and back. 5. `tests/`: `test_briefcase.py`, `test_engine.py`, `fs_try.sh`, `power.py` (test machine only, they delete files).

## Not verified
Pixelbook (Wi-Fi loss, sleep and wake, real sticks), a real Windows server or NAS (only Samba), the update wizard's refusal (its check alone was run). The Briefcase's second computer was the same test machine
with changed machine and disk identities. Compared with the CD's templates; no real screenshot of the Offline Files Wizard, the Scheduled Synchronization Wizard or the Briefcase's welcome box was found.
No comparison picture: Resolve File Conflicts, Synchronizing, Idle Settings, Offline Files Wizard (looked at in the machine only).
