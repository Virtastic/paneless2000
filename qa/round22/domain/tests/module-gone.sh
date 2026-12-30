#!/bin/bash
# module-gone.sh: root, in a joined test machine with network. The owner takes libpam-winbind off while the computer is in a domain: the lockout policy must
# still be changeable, and installing it again must bring the domain's logon back. 0 = all passed.
bad=0; ok() { if [ "$2" = "$3" ]; then echo "pass  $1"; else echo "FAIL  $1: $2"; bad=1; fi; }
set_to() { python3 -I -c "import sys; sys.path[:0]=['/usr/local/lib/paneless/security']; import acctpolicy as a; a.change({'threshold': $1, 'duration': 30, 'reset': 30} if $1 else {'threshold': 0})" 2>&1 | tail -n 1; }
has() { grep -c pam_winbind /etc/pam.d/common-auth; }
apt() { DEBIAN_FRONTEND=noninteractive SYSTEMD_OFFLINE=1 apt-get -y --no-install-recommends "$@" >/dev/null 2>&1; }
ok 'joined' "$(has)" 1; ok 'lockout after 5 wrong passwords is set' "$(set_to 5)" ''
apt remove libpam-winbind; ok 'module gone: the logon files do not name it' "$(has)" 0; ok 'the lockout rule can be switched off' "$(set_to 0)" ''; ok 'and on again' "$(set_to 4)" ''
apt install libpam-winbind; ok 'module back: the domain is asked again' "$(has)" 1; ok 'by our profile, not by the one of the package' "$(grep -B1 pam_winbind /etc/pam.d/common-auth | grep -c pam_localuser)" 1; ok 'the lockout rule can be switched off' "$(set_to 0)" ''
exit $bad
