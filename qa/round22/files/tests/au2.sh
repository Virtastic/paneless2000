python3 - <<P
import json
p="/var/lib/ment2k/efs/users/1000.json"; a=json.load(open(p)); [a.pop(k,0) for k in ("auto","auto_for")]; json.dump(a,open(p,"w"))
P
echo '{"do":"autologin","name":"test"}' | PKEXEC_UID=1000 timeout 60 /usr/local/libexec/ment2k-lusrmgr-helper; echo rc=$?; cat /etc/lightdm/lightdm.conf.d/60*autolog*; ls -la /var/lib/ment2k/efs/auto; cat /var/lib/ment2k/efs/users/1000.json;  sync
