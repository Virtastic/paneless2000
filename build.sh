#!/usr/bin/env bash
# Build a Xubuntu 26.04.1 live/install ISO with the PANELESS (Windows 2000) look
# and Google Pixelbook (2017, "EVE") tuning baked in.
#
# How it works: the stock ISO boots a stack of squashfs layers
#   minimal -> minimal.standard -> minimal.standard.live
# We add one layer, "paneless", on top of minimal.standard (the installed system),
# and re-parent the live layer onto it:
#   minimal -> minimal.standard -> minimal.standard.paneless -> minimal.standard.paneless.live
# The installer's default source becomes minimal.standard.paneless, so whatever is
# in our layer ends up on the installed disk too. Boot config is replayed from
# the original ISO, so BIOS + UEFI boot stay exactly as Ubuntu built them.
#
# Usage: sudo ./build.sh [path/to/xubuntu-26.04.1-desktop-amd64.iso] [output.iso]
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
USER_HOME="$(getent passwd "${SUDO_USER:-$USER}" | cut -d: -f6)"
SRC_ISO="${1:-$USER_HOME/Downloads/xubuntu-iso/xubuntu-26.04.1-desktop-amd64.iso}"
OUT_ISO="${2:-$(dirname "$SRC_ISO")/xubuntu-26.04.1-paneless-pixelbook-amd64.iso}"
WORK="${WORK:-/var/tmp/paneless-build}"
LAYER=minimal.standard.paneless
VOLID="Windows 2000"   # max 32 chars

[ "$(id -u)" = 0 ] || { echo "run as root (sudo)"; exit 1; }
[ -f "$SRC_ISO" ] || { echo "missing $SRC_ISO"; exit 1; }
[ ! "$SRC_ISO" -ef "$OUT_ISO" ] || { echo "output would overwrite the source ISO"; exit 1; }
for t in unsquashfs mksquashfs xorriso git cpio rsync python3 curl; do command -v $t >/dev/null || { echo "need $t"; exit 1; }; done

M="$WORK/mnt"; ROOT="$WORK/root"; UPPER="$WORK/upper"; OVLW="$WORK/ovlwork"; OUT="$WORK/out"
mkdir -p "$M/iso" "$M/min" "$M/std" "$ROOT" "$WORK/src" "$OUT"

# umount that waits: a process of the chroot that is just ending keeps the folder busy for some seconds. Never forced, nothing is killed.
um() {
  local i
  for i in $(seq 45); do umount "$1" 2>/dev/null && return 0; mountpoint -q "$1" || return 0; [ $i = 3 ] && { echo "  waiting for $1, in use by:"; fuser -vm "$1" 2>&1 | head -8 || true; }; sleep 2; done
  umount "$1"
}
cleanup() {
  set +e
  for p in run dev/pts dev/shm dev sys proc; do mountpoint -q "$ROOT/$p" && umount -l "$ROOT/$p"; done
  mountpoint -q "$ROOT" && um "$ROOT"
  for p in a b std min; do mountpoint -q "$WORK/cmp/$p" && um "$WORK/cmp/$p"; done
  for p in std min iso; do mountpoint -q "$M/$p" && um "$M/$p"; done
}
trap cleanup EXIT
( cleanup ) || true      # left over from a build that stopped halfway
! mountpoint -q "$ROOT" || { echo "$ROOT is still mounted from an earlier build"; exit 1; }

# Outlook Express and Internet Explorer: rootfs/ holds the copy that ships. A change made in one place only must stop the build.
for d in oexpress oedialogs oesweep; do
  ( cd "$HERE/$d/rootfs" && find . -type f -print0 ) | while IFS= read -r -d '' f; do
    cmp -s "$HERE/$d/rootfs/$f" "$HERE/rootfs/$f" || { echo "$d/rootfs/$f differs from its copy in rootfs/"; exit 1; }
  done || exit 1
done

# the release this project is made for; another Xubuntu needs its own test first
ISO_SUM=0cd5160f72ae6b7a26be7a29248b60cbd579b9e6aa8fbd274e95264da0ade43d
if [ "${ANY_ISO:-0}" != 1 ]; then
  echo "== checking $(basename "$SRC_ISO")"
  [ "$(sha256sum < "$SRC_ISO" | cut -d' ' -f1)" = "$ISO_SUM" ] || { echo "$SRC_ISO is not the genuine xubuntu-26.04.1-desktop-amd64.iso (ANY_ISO=1 builds with it all the same)"; exit 1; }
fi

echo "== mounting base layers"
mountpoint -q "$M/iso" || mount -o loop,ro "$SRC_ISO" "$M/iso"
mountpoint -q "$M/min" || mount -o loop,ro "$M/iso/casper/minimal.squashfs" "$M/min"
mountpoint -q "$M/std" || mount -o loop,ro "$M/iso/casper/minimal.standard.squashfs" "$M/std"

echo "== fetching theme + Pixelbook sources (pinned below)"
fetch() { # repo commit dir
  local d="$WORK/src/$3"
  [ -d "$d/.git" ] || git clone -q "https://github.com/$1.git" "$d"
  git -C "$d" fetch -q --depth 1 origin "$2" 2>/dev/null || true
  git -C "$d" -c advice.detachedHead=false checkout -q "$2"
  [ "$(git -C "$d" rev-parse HEAD)" = "$2" ] || { echo "$1 is not at the pinned commit"; exit 1; }      # a branch or tag can have any name
}
# Pinned so rebuilds are reproducible; bump deliberately.
fetch User738git/MENT2K                 711173f06ffd6a88f4ac94fcca28baba5c749c99 base-theme
fetch matthewmx86/Redmond97              f33bc057a01f091de774adbbf6abe226f0cb46e0 Redmond97
fetch WeirdTreeThing/chromebook-linux-audio 84b700e271145df82ae71d0497af11705a2bb166 chromebook-linux-audio
fetch WeirdTreeThing/alsa-ucm-conf-cros  109a49349d5a9cd1a3a3e42c88da67453bc35ce9 alsa-ucm-conf-cros
fetch WeirdTreeThing/cros-keyboard-map   965a6839dcf17627e717dc07bfde0650f882679b cros-keyboard-map

echo "== assembling overlay (fresh upper layer)"
rm -rf "$UPPER" "$OVLW"; mkdir -p "$UPPER" "$OVLW"
mount -t overlay overlay \
  -o "lowerdir=$M/std:$M/min,upperdir=$UPPER,workdir=$OVLW,redirect_dir=off,metacopy=off,index=off,xino=off" "$ROOT"
mount -t proc proc "$ROOT/proc"
mount -t sysfs sysfs "$ROOT/sys"
mount --bind /dev "$ROOT/dev"
# read-only: device files still work, but a package that sets their owners (systemd's tmpfiles, with the image's group numbers) cannot
# reach those of the computer that builds. It took /dev/kvm away from it once (2026-12-29).
mount -o remount,bind,ro "$ROOT/dev"
mount -t tmpfs tmpfs "$ROOT/dev/shm"
mount --bind /dev/pts "$ROOT/dev/pts"
mount -t tmpfs tmpfs "$ROOT/run"          # /run never lands in the layer
mkdir -p "$ROOT/run/systemd/resolve"
cp -L /etc/resolv.conf "$ROOT/run/systemd/resolve/stub-resolv.conf"

echo "== staging payload"
STAGE="$ROOT/tmp/paneless-stage"
rm -rf "$STAGE"; mkdir -p "$STAGE"
cp -a "$HERE/rootfs" "$STAGE/rootfs"
cp -a "$HERE/pixelbook/rootfs" "$STAGE/pixelbook-rootfs"
cp -a "$HERE/evepower/rootfs" "$STAGE/evepower-rootfs"
cp -a "$HERE/chroot-setup.sh" "$STAGE/"
cp -a "$HERE/plymouth" "$STAGE/plymouth"
cp -a "$HERE/sounds" "$STAGE/sounds"
mkdir -p "$STAGE/wmpolish" && cp -a "$HERE/wmpolish/fix-frames.py" "$STAGE/wmpolish/"
mkdir -p "$STAGE/fidelity4" && cp -a "$HERE/fidelity4/fix-caption-gradient.py" "$STAGE/fidelity4/"   # Win2K caption gradient

mkdir -p "$STAGE/hidpi2/marco/debs" "$STAGE/hidpi2/xfce4-panel" && cp -a "$HERE"/animations/marco/debs/*+paneless15_*.deb "$STAGE/hidpi2/marco/debs/" \
  && cp -a "$HERE/animations/xfce4-panel/debs" "$STAGE/hidpi2/xfce4-panel/" && cp -a "$HERE/hidpi2/rootfs" "$STAGE/hidpi2/"   # marco +paneless15 only, older ones may lie next to it (taskbar2's +paneless5, 1006 flying captions, 1007 keyboard focus), xfce4-panel +paneless5 (taskbar2's +paneless3, 2007 flashing buttons, 2008, 2009 Quick Launch takes, moves and loses icons)
mkdir -p "$STAGE/syserr" && cp -a "$HERE/syserr/rootfs" "$STAGE/syserr/"
mkdir -p "$STAGE/panelmenus" && rsync -a --exclude __pycache__ "$HERE/panelmenus/rootfs" "$STAGE/panelmenus/"
mkdir -p "$STAGE/taskbar3" && rsync -a --exclude __pycache__ "$HERE/taskbar3/rootfs" "$STAGE/taskbar3/"
mkdir -p "$STAGE/animations" && rsync -a --exclude __pycache__ "$HERE/animations/rootfs" "$STAGE/animations/"
mkdir -p "$STAGE/dragicons" && cp -a "$HERE/dragicons/rootfs" "$HERE/dragicons/xfdesktop/debs" "$STAGE/dragicons/"   # dragging icons; xfdesktop4 +paneless2 (3001, 3002 centred names)
mkdir -p "$STAGE/tray" && cp -a "$HERE/tray/rootfs" "$STAGE/tray/"
mkdir -p "$STAGE/appsnew" && rsync -a --exclude __pycache__ "$HERE/appsnew/rootfs" "$STAGE/appsnew/"
mkdir -p "$STAGE/whatsthis" && rsync -a "$HERE/whatsthis/rootfs" "$STAGE/whatsthis/"   # never stage whatsthis/src (Microsoft CD files)
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude debs --exclude "marco/source" "$HERE/helpbtn/" "$STAGE/helpbtn/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/filedlg/" "$STAGE/filedlg/"
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude patches "$HERE/combos/" "$STAGE/combos/"
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude patches "$HERE/deskmenu/" "$STAGE/deskmenu/"
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude patches --exclude prebuilt "$HERE/keys/" "$STAGE/keys/"
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude patches "$HERE/linuxapps/" "$STAGE/linuxapps/"
mkdir -p "$STAGE/pkginstall" && cp -a "$HERE/pkginstall/rootfs" "$STAGE/pkginstall/"
mkdir -p "$STAGE/popups" && cp -a "$HERE/popups/rootfs" "$STAGE/popups/"
mkdir -p "$STAGE/shell3" && cp -a "$HERE/shell3/rootfs" "$STAGE/shell3/"
mkdir -p "$STAGE/cplreal" && rsync -a --exclude __pycache__ "$HERE/cplreal/rootfs" "$STAGE/cplreal/"
mkdir -p "$STAGE/appsreal" && rsync -a --exclude __pycache__ "$HERE/appsreal/rootfs" "$STAGE/appsreal/"
mkdir -p "$STAGE/toolsreal" && rsync -a --exclude __pycache__ "$HERE/toolsreal/rootfs" "$STAGE/toolsreal/"
mkdir -p "$STAGE/sweep" && rsync -a --exclude __pycache__ "$HERE/sweep/rootfs" "$STAGE/sweep/"
mkdir -p "$STAGE/shellnet" && rsync -a --exclude __pycache__ "$HERE/shellnet/rootfs" "$STAGE/shellnet/"
mkdir -p "$STAGE/domain" && rsync -a --exclude __pycache__ "$HERE/domain/rootfs" "$STAGE/domain/"
mkdir -p "$STAGE/offline" && rsync -a --exclude __pycache__ --exclude "*.c" "$HERE/offline/rootfs" "$STAGE/offline/"
mkdir -p "$STAGE/winupdate" && rsync -a --exclude __pycache__ "$HERE/winupdate/rootfs" "$STAGE/winupdate/"
mkdir -p "$STAGE/futureapps" && cp -a "$HERE/futureapps/rootfs" "$STAGE/futureapps/"
mkdir -p "$STAGE/shellfolders" && cp -a "$HERE/shellfolders/rootfs" "$STAGE/shellfolders/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/cpl2/" "$STAGE/cpl2/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/screensavers/" "$STAGE/screensavers/"
rsync -a --exclude screenshots --exclude refs --exclude games-overlay "$HERE/apps2/" "$STAGE/apps2/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/shell2/" "$STAGE/shell2/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/systools/" "$STAGE/systools/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/explorer/" "$STAGE/explorer/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/cmd/" "$STAGE/cmd/"
rsync -a --exclude screenshots --exclude tools "$HERE/theme-fixes/" "$STAGE/theme-fixes/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/admintools/" "$STAGE/admintools/"
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude sources "$HERE/network/" "$STAGE/network/"
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude icon-sources "$HERE/apps/" "$STAGE/apps/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/everyday/" "$STAGE/everyday/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/accessories/" "$STAGE/accessories/"
mkdir -p "$STAGE/accessories2" && cp -a "$HERE/accessories2/rootfs" "$STAGE/accessories2/"   # original cards, icons and dialog layouts
rsync -a --exclude screenshots --exclude tools --exclude refs --exclude l10n "$HERE/branding/" "$STAGE/branding/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/security/" "$STAGE/security/"
rsync -a --exclude screenshots --exclude research "$HERE/fonts/" "$STAGE/fonts/"
rsync -a --exclude screenshots --exclude tools --exclude refs "$HERE/startmenu/" "$STAGE/startmenu/"
rsync -a "$HERE/installer/rootfs" "$STAGE/installer/"
mkdir -p "$STAGE/slim" && cp -a "$HERE/slim/drop-snaps.py" "$STAGE/slim/"
mkdir -p "$STAGE/perf" && cp -a "$HERE/perf/rootfs" "$STAGE/perf/"
cp -a "$HERE/gtk4/theme/gtk-4.0" "$STAGE/gtk-4.0"
rsync -a --exclude screenshots --exclude tools "$HERE/logon-browser/" "$STAGE/logon-browser/"
mkdir -p "$STAGE/inetcpl" && cp -a "$HERE/inetcpl/rootfs" "$STAGE/inetcpl/"   # rootfs only
for d in iefonts winelook office office-excel office-ppt office-word officedlg wine; do mkdir -p "$STAGE/$d" && cp -a "$HERE/$d/rootfs" "$STAGE/$d/"; done   # rootfs only
cp -a "$HERE/winelook/debs" "$STAGE/winelook/" 2>/dev/null || true   # wine-paneless-look (6 rebuilt Wine DLLs)
rsync -a --exclude screenshots --exclude tools "$HERE/grub/" "$STAGE/grub/"
rsync -a --exclude README.md "$HERE/games/" "$STAGE/games/"
cp -a "$HERE/games/README.md" "$STAGE/games/" 2>/dev/null || true
cp -a "$HERE/icons/theme/Win2K" "$STAGE/Win2K-icons"
for r in chromebook-linux-audio alsa-ucm-conf-cros cros-keyboard-map; do
  rsync -a --exclude .git "$WORK/src/$r" "$STAGE/"
done
# The theme we started from (credit: NOTICE.md) under our own internal name; its licence, credits and read-me stay word for word
rsync -a --exclude .git "$WORK/src/base-theme/" "$STAGE/PANELESS/"
python3 -I "$HERE/repo/rename/rename.py" "$STAGE/PANELESS" >/dev/null
for f in README.md CREDITS $(cd "$WORK/src/base-theme" && ls -d LICENSE* 2>/dev/null); do [ ! -f "$WORK/src/base-theme/$f" ] || cp -a "$WORK/src/base-theme/$f" "$STAGE/PANELESS/$f"; done
mkdir -p "$STAGE/Redmond97"
cp -a "$WORK/src/Redmond97/Theme/no-csd/Redmond97 Millennium" "$STAGE/Redmond97/"
cp -a "$WORK/src/Redmond97/LICENSE"* "$STAGE/Redmond97/" 2>/dev/null || true

mkdir -p "$STAGE/update" && rsync -a "$HERE/update/RELEASE" "$STAGE/update/"   # release number only: the setup program comes with each update file
rsync -a "$HERE/updatesafe/rootfs" "$STAGE/updatesafe/"

# The payload is copied with `cp -a`, which keeps the project owner's uid (1000 = the first user of an installed
# system, who could then edit /etc and /usr). Everything we ship belongs to root.
chown -hR 0:0 "$STAGE"

echo "== running chroot setup"
chroot "$ROOT" /usr/bin/env -i HOME=/root TERM=xterm PATH=/usr/sbin:/usr/bin:/sbin:/bin \
  DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 bash /tmp/paneless-stage/chroot-setup.sh

echo "== live boot splash: append PANELESS Plymouth theme to casper/initrd"
IRD="$WORK/initrd-extra"; rm -rf "$IRD"
mkdir -p "$IRD/usr/share/plymouth/themes" "$IRD/etc/plymouth"
cp -a "$ROOT/usr/share/plymouth/themes/paneless" "$IRD/usr/share/plymouth/themes/"
cp "$IRD/usr/share/plymouth/themes/paneless/paneless.plymouth" "$IRD/usr/share/plymouth/themes/default.plymouth"
# DeviceScale=1: the art is pre-rendered at native size; at plymouth's automatic 2x on the
# Pixelbook (234 DPI) Window.GetWidth() is 1200 and it stretched the 640x480 fallback (blurry)
printf '[Daemon]\nTheme=paneless\nDeviceScale=1\n' > "$IRD/etc/plymouth/plymouthd.conf"
( cd "$IRD" && find . | cpio -o -H newc -R 0:0 --quiet ) > "$OUT/initrd-extra.cpio"
[ $(( $(stat -c %s "$M/iso/casper/initrd") % 4 )) = 0 ] || { echo "initrd not 4-byte aligned"; exit 1; }
cat "$M/iso/casper/initrd" "$OUT/initrd-extra.cpio" > "$OUT/initrd"

rm -rf "$STAGE"
for p in run dev/pts dev/shm dev sys proc; do umount -l "$ROOT/$p"; done
um "$ROOT"

# Things that must never ship in the layer
rm -rf "$UPPER/tmp/"* "$UPPER/var/tmp/"* "$UPPER/var/cache/apt/archives/"*.deb "$UPPER/root/.bash_history" 2>/dev/null || true
rmdir "$UPPER/run" 2>/dev/null || true

bad="$(find "$UPPER" -xdev \( -uid +999 -o -gid +999 \) ! -uid 65534 ! -gid 65534 -print -quit)"
[ -z "$bad" ] || { echo "layer has files owned by a normal user, e.g. $bad"; exit 1; }
echo "== packing $LAYER.squashfs"
rm -f "$OUT/$LAYER.squashfs"
mksquashfs "$UPPER" "$OUT/$LAYER.squashfs" -comp xz -b 1M -noappend -xattrs -quiet -mem 3G -processors 16
du -sb "$UPPER" | cut -f1 > "$OUT/$LAYER.size.layer"

echo "== stock layers without the files our layer hides"      # see slim/strip-hidden.py
SLIM="${WORK:?}/slimtree"; rm -rf "${WORK:?}/cmp"; mkdir -p "$WORK/cmp/a" "$WORK/cmp/b" "$WORK/cmp/std" "$WORK/cmp/min"
for l in minimal minimal.standard; do
  rm -rf "$SLIM" "$OUT/$l.squashfs"
  unsquashfs -q -n -d "$SLIM" "$M/iso/casper/$l.squashfs"
  freed="$(python3 -I "$HERE/slim/strip-hidden.py" "$SLIM" "$UPPER")"
  [ $l = minimal.standard ] || freed=$(( freed + $(python3 -I "$HERE/slim/strip-hidden.py" "$SLIM" "$M/std") ))
  mksquashfs "$SLIM" "$OUT/$l.squashfs" -comp xz -b 1M -noappend -xattrs -quiet -mem 3G -processors 16
  echo $(( $(cat "$M/iso/casper/$l.size") - freed )) > "$OUT/$l.size"
  if [ $l = minimal ]; then d=min; else d=std; fi
  mount -o loop,ro "$OUT/$l.squashfs" "$WORK/cmp/$d"
done
rm -rf "$SLIM"
mount -t overlay overlay -o "ro,lowerdir=$UPPER:$M/std:$M/min" "$WORK/cmp/a"
mount -t overlay overlay -o "ro,lowerdir=$UPPER:$WORK/cmp/std:$WORK/cmp/min" "$WORK/cmp/b"
same=0; python3 -I "$HERE/slim/same-tree.py" "$WORK/cmp/a" "$WORK/cmp/b" || same=1
um "$WORK/cmp/a"; um "$WORK/cmp/b"; um "$WORK/cmp/std"; um "$WORK/cmp/min"; rm -rf "${WORK:?}/cmp"
[ $same = 0 ] || exit 1
echo $(( $(cat "$OUT/minimal.standard.size") + $(cat "$OUT/$LAYER.size.layer") )) > "$OUT/$LAYER.size"

echo "== live layer: package database and caches of our layer"      # see live/merge-dpkg.py
LIVE="${WORK:?}/live"; rm -rf "$LIVE" "${WORK:?}/liveovl"; mkdir -p "$WORK/liveovl"
unsquashfs -q -n -d "$LIVE" "$M/iso/casper/minimal.standard.live.squashfs"
python3 -I "$HERE/live/merge-dpkg.py" "$M/std" "$UPPER" "$LIVE"
python3 -I "$HERE/slim/drop-snaps.py" "$LIVE" bare firefox firmware-updater gnome-46-2404 gtk-common-themes mesa-2404 snap-store snapd-desktop-integration thunderbird
mount -t overlay overlay \
  -o "lowerdir=$UPPER:$M/std:$M/min,upperdir=$LIVE,workdir=$WORK/liveovl,redirect_dir=off,metacopy=off,index=off,xino=off" "$ROOT"
mount -t tmpfs tmpfs "$ROOT/run"
chroot "$ROOT" /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C.UTF-8 sh -c '
  ldconfig; gtk-update-icon-cache -qf /usr/share/icons/hicolor
  dpkg --audit | sed "s/^/  !! live: /" | head -20
  apt-get check -qq 2>&1 | sed "s/^/  !! live: /" | head -20; true'
um "$ROOT/run"; um "$ROOT"
rmdir "$LIVE/run" 2>/dev/null || true
rm -f "$OUT/$LAYER.live.squashfs"
mksquashfs "$LIVE" "$OUT/$LAYER.live.squashfs" -comp xz -b 1M -noappend -xattrs -quiet -mem 3G -processors 16
rm -rf "$LIVE" "${WORK:?}/liveovl"

echo "== installer + boot config"
python3 - "$M/iso/casper/install-sources.yaml" "$OUT/install-sources.yaml" "$LAYER" "$(cat "$OUT/$LAYER.size")" <<'EOF'
import sys
src, dst, layer, size = sys.argv[1:]
text = open(src).read()
# Default source -> our layer.
old = """  id: xubuntu-desktop
  locale_support: langpack
  name:
    en: Xubuntu Desktop
  path: minimal.standard.squashfs"""
assert old in text, "install-sources.yaml layout changed; update build.sh"
text = text.replace(old, f"""  id: xubuntu-desktop
  locale_support: langpack
  name:
    en: Windows 2000 Professional
  path: {layer}.squashfs""")
# name/description are display-only (installer "Applications" and review pages); id/path/variant decide
text = text.replace("en: A full featured Xubuntu Desktop.",
                    "en: Windows 2000 Professional with the Pixelbook drivers and settings.")
import re
# Drop the "Xubuntu Minimal" choice: it would install plain Xubuntu without PANELESS.
text, n = re.subn(r"- default: false\n  description:\n    en: A minimal installation of the Xubuntu Desktop\.\n(?:  .*\n)*?  variant: desktop\n", "", text)
assert n == 1, "could not drop the minimal install source"
text = re.sub(r"(path: %s\.squashfs\n  size: )\d+" % re.escape(layer), r"\g<1>" + size, text)
open(dst, "w").write(text)
EOF

# noprompt: casper-stop must not wait for "remove the installation medium, then press ENTER"
# locale: without it casper sets C.UTF-8 and programs show their untranslated names (our Win2K wording is an English translation)
# behind the Plymouth "Please wait..." screen (live shutdown/restart stays unattended)
for cfg in grub.cfg loopback.cfg; do
  [ -f "$M/iso/boot/grub/$cfg" ] || continue
  sed -e "s|Try or Install Xubuntu|Try or Install Windows 2000|" \
      -e "s|\(linux  */casper/vmlinuz\)|\1 layerfs-path=$LAYER.live.squashfs hostname=WIN2K-PRO noprompt locale=en_US.UTF-8 systemd.wants=paneless-installer-strings.service|" \
      "$M/iso/boot/grub/$cfg" > "$OUT/$cfg"
done
grep -q "layerfs-path=$LAYER.live.squashfs" "$OUT/grub.cfg" || { echo "grub.cfg edit failed"; exit 1; }
"$HERE/grub/iso/apply-iso.sh" "$OUT"     # NTLDR menu; kernel lines kept verbatim
grep -q "layerfs-path=$LAYER.live.squashfs" "$OUT/grub.cfg" || { echo "NTLDR rewrite lost layerfs-path"; exit 1; }

python3 -I "$HERE/slim/pool-dups.py" "$M/iso" "$UPPER/var/lib/dpkg/status" > "$OUT/pool-drop"      # install packages that are in the system already
while read -r f; do [ -f "$M/iso$f" ] || { echo "not on the disc: $f"; exit 1; }; done < "$OUT/pool-drop"
mapfile -t DROP < "$OUT/pool-drop"

# The live session checks the medium against /md5sum.txt (casper-md5check): list what is really on this ISO
python3 -I - "$M/iso/md5sum.txt" "$OUT" "$LAYER" "$HERE/grub/theme/ntldr" > "$OUT/md5sum.txt" <<'EOF'
import hashlib, os, sys
src, out, layer, theme = sys.argv[1:]
def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return h.hexdigest()
sums = {}
for line in open(src):
    h, _, p = line.rstrip("\n").partition("  ")
    sums[p] = h
sums.pop("./casper/minimal.standard.live.squashfs", None)            # replaced by ours
for p in open(f"{out}/pool-drop").read().split("\n"):
    sums.pop("." + p, None)
for e in ("size", "manifest", "manifest.full"):          # the -move lines below
    old = f"./casper/minimal.standard.live.{e}"
    if old in sums:
        sums[f"./casper/{layer}.live.{e}"] = sums.pop(old)
new = {f"./casper/{n}": f"{out}/{n}" for n in ("minimal.squashfs", "minimal.size", "minimal.standard.squashfs", "minimal.standard.size", f"{layer}.squashfs", f"{layer}.live.squashfs", f"{layer}.size", "install-sources.yaml", "initrd")}
new.update({f"./boot/grub/{n}": f"{out}/{n}" for n in ("grub.cfg", "loopback.cfg") if os.path.exists(f"{out}/{n}")})
for root, _, files in os.walk(theme):
    for n in files:
        p = os.path.join(root, n)
        new["./boot/grub/themes/ntldr/" + os.path.relpath(p, theme)] = p
sums.update({k: md5(v) for k, v in new.items()})
for p in sorted(sums):
    print(f"{sums[p]}  {p}")
EOF

echo "== writing $OUT_ISO"
rm -f "$OUT_ISO"
C=/casper
xorriso -indev "$SRC_ISO" -outdev "$OUT_ISO" \
  -boot_image any replay \
  -volid "$VOLID" \
  -map "$OUT/$LAYER.squashfs" "$C/$LAYER.squashfs" \
  -map "$OUT/$LAYER.size" "$C/$LAYER.size" \
  -map "$OUT/minimal.standard.squashfs" "$C/minimal.standard.squashfs" \
  -map "$OUT/minimal.standard.size" "$C/minimal.standard.size" \
  -map "$OUT/minimal.squashfs" "$C/minimal.squashfs" \
  -map "$OUT/minimal.size" "$C/minimal.size" \
  -rm "$C/minimal.standard.live.squashfs" "${DROP[@]}" -- \
  -map "$OUT/$LAYER.live.squashfs" "$C/$LAYER.live.squashfs" \
  -move "$C/minimal.standard.live.size" "$C/$LAYER.live.size" \
  -move "$C/minimal.standard.live.manifest" "$C/$LAYER.live.manifest" \
  -move "$C/minimal.standard.live.manifest.full" "$C/$LAYER.live.manifest.full" \
  -map "$OUT/install-sources.yaml" "$C/install-sources.yaml" \
  -map "$OUT/initrd" "$C/initrd" \
  -map "$OUT/md5sum.txt" /md5sum.txt \
  -map "$HERE/grub/theme/ntldr" /boot/grub/themes/ntldr \
  -map "$OUT/grub.cfg" /boot/grub/grub.cfg \
  $( [ -f "$OUT/loopback.cfg" ] && echo -map "$OUT/loopback.cfg" /boot/grub/loopback.cfg ) \
  -compliance no_emul_toc -padding included 2>&1 | { grep -vE "^xorriso : UPDATE" || true; } \
  || { echo "xorriso reported a failure: $OUT_ISO is not usable"; rm -f "$OUT_ISO"; exit 1; }

[ -s "$OUT_ISO" ] || { echo "ISO not written"; exit 1; }
[ -n "${SUDO_USER:-}" ] && chown "$SUDO_USER:" "$OUT_ISO"
( cd "$(dirname "$OUT_ISO")" && sha256sum "$(basename "$OUT_ISO")" > "$(basename "$OUT_ISO").sha256" )
echo "== done: $OUT_ISO ($(du -h "$OUT_ISO" | cut -f1))"
