echo "state $(systemctl is-active ment2k-quota) $(systemctl is-enabled ment2k-quota) options $(grep -c usrjquota /proc/mounts) json $(ls /var/lib/ment2k/quota 2>/dev/null | wc -l) failed $(systemctl --failed --no-legend | wc -l)"
if systemctl -q is-active ment2k-quota; then a=$(repquota -u / 2>/dev/null | awk '/^anna/{print $3}'); quotaoff -u / 2>/dev/null; quotacheck -um -F vfsv1 / 2>/dev/null; quotaon -u / 2>/dev/null; b=$(repquota -u / 2>/dev/null | awk '/^anna/{print $3}'); echo "used $a recounted $b"; fi
dmesg | grep -iE "ext4.*(error|warn|corrupt)" | head -n 3
