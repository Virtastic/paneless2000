# update/tests/vm/undo-*.sh (root, throw-away machine updated from an older release, password of its user in /root/pw): everything new on; a folder encrypted; opened again and the update taken off
# everything new is switched on, then the update is taken off
say() { echo "== $1"; }
say policy; python3 -I -c 'import sys; sys.path.insert(0,"/usr/local/lib/paneless/security"); import acctpolicy as a; print(a.change({"history":3,"max_age":42,"min_age":0,"min_len":8,"complex":1,"threshold":3,"duration":30,"reset":30}))'
grep -rlE "^[^#]*(pwquality|faillock|pwhistory)" /etc/pam.d
say hibernate; /usr/local/libexec/paneless-hibernate on; echo "rc $?"; ls -la /hiberfil.sys
say quota; echo '{"do":"settings","mount":"/","on":true,"deny":false,"limit":0,"warn":0,"log_limit":false,"log_warn":false}' | PKEXEC_UID=1000 /usr/local/libexec/paneless-quota-helper; echo "rc $?"; systemctl is-active paneless-quota
say ras; U=$(id -nu 1000); python3 -I - "$U" <<'P' | PKEXEC_UID=1000 /usr/local/libexec/paneless-ras-helper; echo "rc $?"; systemctl is-active paneless-ras; ss -lunp | grep -c "1701\|:500 "
import json,sys
print(json.dumps({"do":"set","name":"Incoming Connections","vpn":True,"users":[sys.argv[1]],"protect":True,"tray":True,"tcpip":{"access":False,"auto":True,"from":"","to":"","own":False},"passwords":{sys.argv[1]:open('/root/pw').read().strip()},"key":"abcdefghijklmnopqrstuvwxyz012345"}))
P
say fax; lpadmin -p Fax -E -v panelessfax:/ -m raw 2>&1 | tail -n 1; lpstat -v
say efs; python3 -I - <<'P'
import os,sys
P
systemctl --failed --no-legend
