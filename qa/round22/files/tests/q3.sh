H=/usr/local/libexec/ment2k-quota-helper
systemctl stop ment2k-quota; mount -o remount,usrjquota= /; chattr -i /aquota.user; rm -f /aquota.user
systemctl start ment2k-quota; echo start=$?; grep " / " /proc/mounts; ls -la /.aquota.user
OFF='{"do":"settings","mount":"/","on":false,"deny":false,"limit":0,"warn":0,"log_limit":false,"log_warn":false}'
echo "$OFF" | $H; echo off=$?; grep " / " /proc/mounts; ls -a / | grep quota; ls /var/lib/ment2k/quota /run/ment2k-quota; systemctl is-enabled ment2k-quota; systemctl is-active ment2k-quota
# another drive
truncate -s 200M /root/e.img; mkfs.ext4 -q /root/e.img; mkdir -p /mnt/e; mount /root/e.img /mnt/e; chmod 777 /mnt/e
ON='{"do":"settings","mount":"/mnt/e","on":true,"deny":true,"limit":1048576,"warn":524288,"log_limit":true,"log_warn":true}'
echo "$ON" | $H; echo on=$?; echo "{\"do\":\"entries\",\"mount\":\"/mnt/e\",\"set\":[{\"uid\":1001,\"limit\":1048576,\"warn\":524288}]}" | $H; echo e=$?
su test -c "true"; umount /mnt/e; echo umount=$?; sleep 2; mount /root/e.img /mnt/e; sleep 2; grep /mnt/e /proc/mounts; repquota -u /mnt/e 2>/dev/null | tail -n 4
e2fsck -fn /root/e.img | tail -n 2
echo "$ON" | sed 's/"on":true/"on":false/' | $H; echo off=$?; ls -a /mnt/e; umount /mnt/e; e2fsck -fn /root/e.img | tail -n 1; systemctl is-active ment2k-quota
