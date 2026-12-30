H=/usr/local/libexec/paneless-quota-helper
quotaoff -u / 2>/dev/null; mount -o remount,usrjquota= /; chattr -i /aquota.user; rm -f /aquota.user; grep " / " /proc/mounts
cat > /root/q.py <<'P'
import sys,json; sys.path.append('/usr/lib/paneless'); import diskquota as Q
print(json.dumps(Q.ask('all',mount='/')))
P
S='{"do":"settings","mount":"/","on":true,"deny":true,"limit":104857600,"warn":83886080,"log_limit":true,"log_warn":true}'
rm -f /home/anna/big
echo "$S" | (time $H); echo rc=$?; systemctl is-active paneless-quota; systemctl is-enabled paneless-quota
python3 /root/q.py; ls -la /var/lib/paneless/quota /aquota.user
useradd -m -s /bin/bash carl; sleep 1; python3 /root/q.py
echo '{"do":"entries","mount":"/","set":[{"uid":1001,"limit":31457280,"warn":20971520}]}' | $H; echo rc=$?
U=$(id -u anna); echo anna=$U; echo "{\"do\":\"entries\",\"mount\":\"/\",\"set\":[{\"uid\":$U,\"limit\":31457280,\"warn\":20971520}]}" | $H; echo rc=$?
su anna -c 'dd if=/dev/zero of=~/big bs=1M count=40; ls -l ~/big; python3 -c "
import sys;sys.path.append(\"/usr/lib/paneless\");import diskquota as Q;print(Q.mine(\"/home\"),Q.space(\"/\",10**11,10**10))
try: print(Q.ask(\"all\",mount=\"/\"))
except Exception as e: print(e)"' 2>&1 | grep -v 3008
sleep 1; journalctl -b -t ntfs-quota -o json --output-fields=MESSAGE,OBJECT_UID,MESSAGE_ID,_UID | cut -c1-400
su test -c 'dd if=/dev/zero of=~/big bs=1M count=200; rm ~/big' 2>&1 | grep -v 3008; journalctl -b -u paneless-quota -o cat | tail -n 8
