T=/home/test/Documents/own; H=/usr/local/libexec/paneless-owner-helper
j() { echo "{\"path\":\"$1\",\"to\":\"$2\",\"deep\":${3:-false}}"; }
go() { echo "-- $*"; j "$@" | PKEXEC_UID=1000 $H; echo "= $?"; }
rm -f /root/second; echo "other owners in /etc: $(find /etc -user test | wc -l)"
go $T me true; mount --bind /etc $T/deep/bind; go $T/deep/bind me true; go $T/deep/bind/hostname me; go $T/deep/disk me; stat -c '%U %n' $T/deep/disk /etc/hostname; umount $T/deep/bind
truncate -s 30M /root/d.img; mkfs.ext4 -q /root/d.img; mkdir -p /media/test/STICK; mount -o loop /root/d.img /media/test/STICK; mkdir /media/test/STICK/f
go /media/test/STICK me true; go /media/test me; stat -c '%U %n' /media/test /media/test/STICK /media/test/STICK/f
mkdir -p /mnt/sys; mount --bind /usr /mnt/sys; go /mnt/sys me; go /mnt/sys/bin me; umount /mnt/sys; rmdir /mnt/sys
for x in $T /media/test/STICK / /etc /home/test /usr/bin; do setpriv --reuid 1000 --regid 1000 --init-groups $H check $x; echo "check $x $?"; done
go $T administrators true
