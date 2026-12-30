cd /home/test; rm -f t.inf t.sdb t.log full.inf
W=/usr/local/lib/paneless/cmd/wintools
u() { runuser -u test -- env DISPLAY=:0 HOME=/home/test XDG_RUNTIME_DIR=/run/user/1000 "$@"; }
s() { echo "> secedit $*"; u $W secedit "$@"; echo "= $?"; }
s /export /cfg full.inf /areas SECURITYPOLICY /quiet; grep -c = full.inf
s /validate full.inf
printf '[System Access]\r\nMinimumPasswordLength = 6\r\n[Privilege Rights]\r\nSeShutdownPrivilege = Users\r\n[Version]\r\nsignature="$CHICAGO$"\r\n' > t.inf; chown test: t.inf
s /analyze /db t.sdb /cfg t.inf /log t.log /verbose
s /analyze /cfg t.inf
s /analyze /db t.sdb /cfg nothing.inf
s /validate
s /refreshpolicy machine_policy
s /refreshpolicy
