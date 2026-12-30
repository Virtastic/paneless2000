#!/bin/bash
# Real apt/dpkg on the real image, without root, a VM or any change to the image: user namespace + overlay + bwrap.
#   sandbox.sh run NAME CMD...    run CMD as root in the image plus the changes collected in $WORK/sc/NAME
#   sandbox.sh cp FROM TO | rm NAME
# LOWER  colon list of unpacked image layers, topmost first (e.g. paneless:standard:minimal)
# WORK   scratch folder (default /var/tmp/updatesafe-test); $WORK/share is /mnt inside
# FAKEDMI=DIR  bind DIR over /sys/class/dmi/id (tests/dmi-eve = Pixelbook)
set -e
: "${LOWER:?set LOWER to the unpacked image layers}"; export LOWER WORK=${WORK:-/var/tmp/updatesafe-test} FAKEDMI
cmd=$1; shift
ns() { exec unshare --user --map-root-user --map-auto --mount bash -c "$@"; }
case $cmd in
run)
  export s=$1; shift; [[ $s =~ ^[A-Za-z0-9_-]+$ ]] || exit 2
  mkdir -p "$WORK/sc/$s"/{up,wk,root} "$WORK/share"
  ns '
  R=$WORK/sc/$s
  mount -t overlay overlay -o "userxattr,lowerdir=$LOWER,upperdir=$R/up,workdir=$R/wk" "$R/root" || exit 9
  B=(--bind "$R/root" / --proc /proc --dev /dev --perms 0755 --tmpfs /run --perms 0755 --dir /run/systemd --perms 0755 --dir /run/systemd/resolve
     --perms 0755 --dir /run/lock --ro-bind /etc/resolv.conf /run/systemd/resolve/stub-resolv.conf --bind "$WORK/share" /mnt
     --unshare-pid --unshare-ipc --unshare-uts --hostname WIN2K-PRO --die-with-parent --clearenv
     --setenv PATH /usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin --setenv HOME /root --setenv LC_ALL C.UTF-8 --setenv TERM dumb --cap-add ALL)
  [ -n "$FAKEDMI" ] && B+=(--ro-bind "$FAKEDMI" /sys/class/dmi/id)
  exec bwrap "${B[@]}" "$@"' _ "$@" ;;
cp) ns 'cd "$WORK/sc" && mkdir -p "$2"/{wk,root} && cp -a --reflink=auto "$1/up" "$2/up"' _ "${1:?}" "${2:?}" ;;
rm) [[ $1 =~ ^[A-Za-z0-9_-]+$ ]] || exit 2; ns 'cd "$WORK/sc" || exit; chmod -R u+rwX "./$1/wk" 2>/dev/null; rm -rf -- "./$1"' _ "$1" ;;
*) sed -n 2,8p "$0"; exit 2 ;;
esac
