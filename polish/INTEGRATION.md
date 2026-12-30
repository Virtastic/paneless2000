# polish/ : QA round-3 polish (Getting Started, Explorer C:\, LAN Status, Run)

Apply from the project root (each patch is independent; all `patch -p1 --dry-run` clean vs the tree of 2026-12-22 ~05:45):

    for p in polish/patches/*.patch; do patch -p1 < $p; done
    cp -a polish/rootfs-add/. .      # 4 new PNGs (binary, can't ride in a text patch)

No chroot-setup.sh change is needed: everyday/rootfs is copied after line ~115, and the hicolor cache is rebuilt
later (chroot-setup.sh line ~335 `gtk-update-icon-cache -f -t -q /usr/share/icons/hicolor`).

| Patch | Files | What |
|---|---|---|
| 01-everyday-welcome | everyday paneless-welcome, paneless-welcome.desktop (applications + autostart) | Caption + taskbar icon = welcome.exe's own flag icon (`paneless-welcome`, fallback `start-here`); window type NORMAL (marco draws no caption icon on DIALOG; MWM functions still leave only X). Exit button: Tahoma **bold** #808080 on white with #808080 1 px border (= real welcome.exe, measured on 2 refs), always-visible E underline, dotted focus rectangle shown from the start, Alt+E. |
| (rootfs-add) | everyday/rootfs/usr/share/icons/hicolor/{16x16,16x16@2,32x32,32x32@2}/apps/paneless-welcome.png | Extracted from Win2K SP4 welcome.exe GROUP_ICON_1 (16+32, 4-bit); @2 = nearest-neighbour doubles. |
| 02-explorer-c-live-mounts | explorer shellns.py/model.py/views.py, branding root.hidden | `shellns.root_noise()`: at C:\ hide rofs/cdrom/cow/casper/isodevice/target/livecd/media/mnt/snap and any real mount point (not symlinks) - list + Folders tree, presentation only. root.hidden also gains casper/cow/isodevice/rofs (helps GTK file dialogs). |
| 03-network-status | network nm_backend.py, status.py | Wired Speed falls back to /sys/class/net/IF/speed, else "100.0 Mbps" (NDIS always reported a link speed, Win2K never showed it blank). Support tab removed (XP; Win2K = General only). "? X" caption via paneless_helpbtn when present (as in the ref). |
| 04-startmenu-run-arrow | startmenu paneless-startmenu | Run combo arrow always enabled/black (`set_button_sensitivity(ON)`); with empty history the click just doesn't drop an (empty, large) list. |

Not changed, on evidence (see compare-02):
- Web-view pie: real Win2K high-colour web view (wh-win2000_03) is 3D-face grey (used) / white (free) - explorer already matches.
  Blue/magenta belongs to the drive **Properties** pie (compare-02b ref); Explorer has no drive Properties sheet yet.
- Folders tree horizontal scrollbar: real Win2K shows one whenever an item overflows (wh-win2000_03 bottom). Ours appears
  for the same reason ("Documents and Settings" at depth 3 in a ~180 px pane). Not a bug.

Test: `polish/tools/run.sh` (helpbtn harness + network/, `PATCHED=1` applies polish/patches + rootfs-add,
`ROOTLAYER=dir` adds an overlay with fake /rofs,/cow). `polish/tools/netstatus_eth.py` = mock connected NIC w/o speed.
`polish/tools/compare.sh` rebuilds polish/compare/*.png from polish/shots/.
