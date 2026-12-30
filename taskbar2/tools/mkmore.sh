# sourced by mkpatches.sh
TG=$TF/share/themes/PANELESS/gtk-3.0; KY=keys/rootfs/usr/local/lib/paneless/keys; DM=deskmenu/rootfs/usr/local/lib/paneless/deskmenu
mk 02-menu-metrics $TG/paneless-fixes.css $TF/local/lib/paneless/theme-fixes/paneless-msgbox-module.c $DM/paneless-deskmenu-module.c $KY/paneless-keys-module.c cmd/rootfs/usr/local/bin/paneless-console
# build.sh / chroot-setup.sh: always made from the current tree
for f in build.sh chroot-setup.sh; do cp $f taskbar2/work/b/$f; done
python3 - <<'PY'
def r(f,a,b):
    s=open(f).read(); assert s.count(a)==1 or b in s,(f,a,s.count(a)); open(f,"w").write(s.replace(a,b) if b not in s else s)
B="taskbar2/work/b/"
r(B+"build.sh",'"$HERE/hidpi2/marco/debs"','"$HERE/taskbar2/marco/debs"'); r(B+"build.sh",'"$HERE/tray/xfce4-panel/debs"','"$HERE/taskbar2/xfce4-panel/debs"')
r(B+"build.sh","# marco +paneless4, xfce4-panel +paneless2 (tray/: hidpi2's two patches and three more)","# marco +paneless5 (hidpi2's +paneless4 and 1005), xfce4-panel +paneless3 (tray's +paneless2 and 2006): system menu on taskbar buttons")
r(B+"chroot-setup.sh","# hidpi2/: +paneless4 = games2 +paneless3 (","# taskbar2/ (staged as hidpi2/marco): +paneless5 = 1005, the system menu for taskbar buttons, on hidpi2's +paneless4 = games2 +paneless3 (")
r(B+"chroot-setup.sh","xfce4-panel +paneless2 (2x taskbar icons = 16 px doubled, no tray arrow, Win2K tray cells and taskbar menu)","xfce4-panel +paneless3 (2x taskbar icons = 16 px doubled, no tray arrow, Win2K tray cells and taskbar menu, system menu on taskbar buttons)")
PY
mk 03-build-debs build.sh chroot-setup.sh
for f in $DM/libpaneless-deskmenu.so $KY/libpaneless-keys.so $(cd taskbar2/work/b && ls $TG/assets/*.png); do mkdir -p taskbar2/files/$(dirname $f); cp -p taskbar2/work/b/$f taskbar2/files/$f; done
