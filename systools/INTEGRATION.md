# systools/ — Windows 2000 System Tools for PANELESS

Disk Cleanup, Disk Defragmenter, Backup and Magnifier, Win2K look on top of real Linux tools.
System Information is **not** here: admintools/ ships it (`msinfo32`, `winmsd`). Scheduled Tasks is
`paneless-cpl schedtasks` (apps/), Character Map is in accessories/: both are already linked by the Start menu.

## What ships (`rootfs/`, copy over `/`)
| Path | What |
|---|---|
| `usr/local/bin/paneless-cleanmgr` (+ `cleanmgr`) | Disk Cleanup. `/d C:` (also `-d`, `--drive`, `/dC`) picks the drive, else "Select Drive" when >1 volume |
| `usr/local/bin/paneless-dfrg` (+ `dfrg.msc`) | Disk Defragmenter (MMC console, volume list, analysis/defrag bars, report) |
| `usr/local/bin/paneless-ntbackup` (+ `ntbackup`) | Backup. `--tab welcome|backup|restore|schedule`, `--run-job FILE` (headless, used by timers) |
| `usr/local/bin/paneless-magnify` (+ `magnify`) | Magnifier: docked top window + Magnifier Settings + first-run notice |
| `usr/lib/paneless-systools/` | Python modules. `mmc.py`, `w2kui.py`, `w2kicons.py` are vendored from admintools (w2kicons points at our `icons/`); `sticons.py` is the copy our code always uses, so our icons load inside Computer Management as well |
| `usr/libexec/paneless-systools-helper` | The only root code: `apt-clean`, `analyze MNT`, `defrag PATH`, `trim MNT`. Run through pkexec |
| `usr/share/polkit-1/actions/org.paneless.systools.policy` | `auth_admin_keep` for the helper (exec.path annotation) |
| `usr/share/applications/paneless-{cleanmgr,dfrg,ntbackup,magnify}.desktop` | Win2K names and tooltips |
| `usr/share/icons/Win2K/*/apps/paneless-{cleanmgr,dfrg,ntbackup,magnify}.png` | Original SP4 icons (16/22/24/32/48 + @2) |

### chroot-setup.sh
```sh
cp -a systools/rootfs/. /
chmod 755 /usr/libexec/paneless-systools-helper /usr/local/bin/paneless-{cleanmgr,dfrg,ntbackup,magnify}
gtk-update-icon-cache -f /usr/share/icons/Win2K || true
apt-get install -y python3-gi gir1.2-gtk-3.0 e2fsprogs util-linux policykit-1 x11-utils zstd   # most already present
# optional: gir1.2-atspi-2.0 (Magnifier follows keyboard focus / text caret)
```
Python 3.14 `tarfile` handles `w:zst` natively (checked in the image's python 3.14.4); otherwise the engine pipes through `zstd`.

### Patches (apply from the project root with `patch -p1`)
- `patches/startmenu-systools.patch`: PREFER entries backup/cleanup/defrag/magnifier → paneless-ntbackup/-cleanmgr/-dfrg/-magnify (sysinfo → msinfo32), `paneless-*` icon names first, Run-box aliases `cleanmgr`, `magnify`, `dfrg.msc`, `ntbackup`, `msinfo32` (replaces baobab / xfce4-accessibility-settings).
- `patches/admintools-use-systools.patch`: Computer Management > Storage > **Disk Defragmenter** uses our snap-in when `/usr/lib/paneless-systools/defrag.py` exists (falls back to admintools' layout-only view); drive Properties: **Disk Cleanup** button runs `paneless-cleanmgr /d X:`, Tools tab **Backup Now...** → `paneless-ntbackup --tab backup`, **Defragment Now...** → `paneless-dfrg`. Tested: `screenshots/compmgmt-defrag-snapin.png`.

## Defrag snap-in API (for Computer Management or anything MMC-based)
```python
sys.path.append('/usr/lib/paneless-systools')   # append: keeps the host's mmc/w2kui modules
import defrag
node = defrag.make_node()                      # mmc.Node('Disk Defragmenter', 'defrag', view=defrag.DefragView)
# or embed the panel yourself:
panel = defrag.DefragPanel(list_view, get_parent, set_status, set_progress)
panel.analyze(); panel.defragment(); panel.view_report()
```
Behaviour: Analyze = helper `analyze` (dumpe2fs block-group map + `e4defrag -c`, via pkexec; no polkit → unprivileged approximation).
Defragment: **SSD/NVMe** → Win2K-style box explaining it will run TRIM (`fstrim`) instead so the SSD isn't worn needlessly →
"Optimization Complete" + report; **ext4 on HDD** → `e4defrag -v`, then re-analysis for the Defragmentation display;
other filesystems → explanation box. Pause/Resume/Stop send SIGSTOP/SIGCONT/SIGTERM to the helper.
**The bars are approximate**: one column per slice of block groups, colours from free/metadata blocks per group and the
e4defrag fragmentation ratio (red/blue spread pseudo-randomly by a hash), not a real per-file extent map.

## Disk Cleanup
Categories → locations (never anything else; every file re-checked: real path inside the root, owned by the user, not a directory):
Downloaded Program Files = `/var/cache/apt/archives/*.deb` (deleted only by the helper `apt-get clean`, polkit prompt);
Temporary Internet Files = Firefox `cache2` (~/.cache/mozilla, snap, flatpak); Recycle Bin = `~/.local/share/Trash` and `<mount>/.Trash-UID`;
Temporary files = `~/.cache` (minus Firefox/thumbnails), `/tmp`, `/var/tmp` user-owned and untouched for 7 days;
Catalog files for the Content Indexer = `~/.cache/thumbnails`; Compress old files = greyed. Confirmation: "Are you sure you want to perform these actions?".
More Options: Windows components / Installed programs → `paneless-appwiz`, `paneless-cpl appwiz` if supported, else synaptic-pkexec / gnome-software.

## Backup
`.tar.zst` archives (written to `NAME.part`, renamed when complete), catalog `~/.local/share/paneless/ntbackup/catalog.json`,
Win2K-format logs `backup01.log`… (Report... opens them in Notepad). Default excludes: `~/.cache`, Trash, swap files.
"Append" to an existing file creates `NAME (2).tar.zst`. Restore never replaces existing files (`filter='data'`), to the original or an alternate folder.
Schedule Jobs: calendar; Add Job writes `~/.config/systemd/user/paneless-backup-N.{service,timer}` (+ job JSON) and enables the timer.
Emergency Repair Disk and System State are greyed.

## Magnifier
Dock window (`_NET_WM_STRUT_PARTIAL` via xprop) at the top, height 1/8 of the screen, root window read every 50 ms, nearest-neighbour 1–9x,
invert colours. Settings persist in `~/.config/paneless/magnify.ini`. X11 only.

## Testing (no host disks touched)
`PANELESS_SYSTOOLS_MOCK=1`: mock volumes (C: ext4 NVMe 125 GB, D: FAT32 USB), helper runs `--mock` (simulated output, no root),
Disk Cleanup deletes nothing, no systemctl. Harness: `tools/run.sh start` (Xvfb -displayfd + marco + PANELESS theme from the
extracted image in bwrap), `tools/shoot.sh CMD OUT SECS [autotest.py]`, comparisons: `tools/compare.py`.
Other env: `PANELESS_SYSTOOLS_LIB`, `_HELPER`, `_ICONS`, `_AUTOTEST`, `_HOLD_CALC`, `_REAL_VOLUMES`.

## QA comparisons (`screenshots/`)
compare-dfrg, compare-cleanmgr-calculating, compare-cleanmgr-main, compare-ntbackup-welcome, compare-ntbackup-backup,
compare-magnify-settings, compare-magnify-docked, compmgmt-defrag-snapin. References and URLs: `refs/SOURCES.md`.

## Known gaps
- No "?" (context help) caption button on Disk Cleanup (marco frames have none).
- Backup tree has no +/- expander boxes (PANELESS GTK tree style); Win2K Backup window opens larger (it remembers size).
- Backup Wizard watermark is drawn (navy gradient + icon), not the original bitmap.
- Magnifier reference is XP (no Win2K capture found); Disk Cleanup references are Japanese Win2K.
- Comparisons are at GDK_SCALE=1; a 2x smoke test (Backup tab) renders crisp with the @2 icons, the rest should be checked on the Pixelbook.
- Real (non-mock) helper paths (pkexec, e4defrag, fstrim, apt-get clean) were not run on this host by design.
