# as root in the machine: test set-up for the owner helper
useradd -m bob 2>/dev/null; T=/home/test/Documents/own; rm -rf $T; mkdir -p $T/deep/er; echo a > $T/a.txt; echo b > $T/deep/b.txt; echo c > $T/deep/er/c.txt
ln -s /etc/hostname $T/deep/link; ln $T/a.txt /root/second 2>/dev/null; cp /bin/true $T/deep/suid; mknod $T/deep/disk b 254 0; mkdir $T/deep/bind; mount --bind /etc $T/deep/bind
chown -R root:root $T; chmod 4755 $T/deep/suid; chmod 700 $T/deep; ln -s /etc /home/test/Documents/etclink; mkdir -p /home/bob/closed/x; chown -R bob: /home/bob
H=/usr/local/libexec/paneless-owner-helper
j() { echo "{\"path\":\"$1\",\"to\":\"$2\",\"deep\":${3:-false}}"; }
go() { echo "-- $*"; j "$@" | PKEXEC_UID=1000 $H; echo "= $?"; }
go /etc/hostname me; go /usr/bin me true; go /home/test me; go /home me true; go /home/bob me true; go /home/bob/closed/x me; go /home/test/Documents/etclink me; go /home/test/Documents/etclink/hostname me
go /home/test/../../etc/hostname me; go $T/deep/bind me; go $T/deep/bind/hostname me; go /home/test//Documents me; go /var/tmp me; go /root/x me; go /mnt me; go $T/a.txt bob; go $T/a.txt 0; go "" me; go /home/nobody/x me
echo '{"path":"/home/test/Documents","to":"me","deep":"yes"}' | PKEXEC_UID=1000 $H; echo "= $?"; echo 'xx' | PKEXEC_UID=1000 $H; echo "= $?"; echo '[]' | PKEXEC_UID=1000 $H; echo "= $?"; $H; echo "= $?"
stat -c '%U %a %n' /etc /etc/hostname /etc/passwd /home /home/test /home/bob /home/bob/closed/x
go $T me true; find $T -xdev -printf '%u:%g %m %y %p\n'; stat -c '%U %a %n' /etc /etc/hostname /etc/shadow /root/second
go $T administrators true; find $T -xdev -printf '%u:%g %m %p\n'
umount $T/deep/bind
