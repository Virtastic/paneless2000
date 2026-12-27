#!/bin/bash
# this-computer.sh NAME < its password: root, in a joined test machine. A local account with a Samba password must not get in as THISPC\NAME, where no lockout
# counts wrong passwords: winbind knows it and accepts the password, the name service does not. 0 = it is refused, and NAME itself still gets in.
n=$1; read -r p; h=$(hostname -s | tr a-z A-Z); printf '%s\n%s\n' "$p" "$p" | smbpasswd -s -a "$n" >/dev/null
try() { P=$p python3 -I - "$1" <<'X'
import os, pty, re, select, sys, time
pid, fd = pty.fork()
if pid == 0:
    os.setgid(65534); os.setuid(65534); os.chdir('/'); os.execve('/usr/bin/su', ['su', '-l', sys.argv[1], '-c', 'echo IN-$(id -u)'], {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'TERM': 'dumb'})
out, sent, t = '', False, time.time()
while time.time() - t < 60:
    if select.select([fd], [], [], .5)[0]:
        try: out += os.read(fd, 4096).decode(errors='replace')
        except OSError: break
        if not sent and re.search(r'assword[^\n]*:\s*$', out): os.write(fd, os.environ["P"].encode() + b'\n'); sent = True
print(out)
sys.exit(not re.search(r'IN-\d', out))
X
}
wbinfo -n "$h\\$n"; bad=0
for x in "$h\\$n" "\\$n" "BUILTIN\\$n" "$n@$h"; do if try "$x"; then echo "FAIL  $x got in"; bad=1; else echo "pass  $x is refused"; fi; done
if try "$n" >/dev/null; then echo "pass  $n gets in"; else echo "FAIL  $n is refused"; bad=1; fi
smbpasswd -x "$n" >/dev/null; exit $bad
