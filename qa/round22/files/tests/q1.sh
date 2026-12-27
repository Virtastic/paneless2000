set -x
grep " / " /proc/mounts; swapon --show
time mount -o remount,usrjquota=aquota.user,jqfmt=vfsv1 /; echo rc=$?; grep " / " /proc/mounts
time quotacheck -ucmv -F vfsv1 / ; echo rc=$?; ls -la /aquota.user; lsattr /aquota.user
quotaon -u /; echo on=$?; quotaon -pu /
repquota -u / | head -n 20
setquota -u anna 0 20480 0 0 /; su anna -c 'dd if=/dev/zero of=~/big bs=1M count=40'; repquota -u / | grep anna
systemctl is-enabled quota quotaon.service systemd-quotacheck.service quotarpc 2>&1; systemctl cat systemd-quotacheck systemd-quotacheck-root quotaon-root 2>&1 | head -n 60; cat /etc/cron.daily/quota /etc/default/quota | head -n 60
