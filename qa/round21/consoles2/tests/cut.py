#!/usr/bin/python3 -I
"""cut.py FILE [SET]: only in a test machine, as root.  Starts security-set and holds every process of it still at the moment FILE appears
(/etc/paneless/security-set.pending or, in the middle of the change of PAM, /etc/paneless/account-policy.pending).  Then cut the power
(t.sh NAME kill), start the machine again and look: everything of the set applies, no *.pending is left, logging on works."""
import json
import os
import signal
import subprocess
import sys
import time

SETS = {'high': {'policy': {'history': 10, 'min_age': 1, 'min_len': 12, 'complex': 1, 'threshold': 5, 'duration': 30, 'reset': 30},
                 'logon': {'show-shutdown': False, 'remember-last-user': False}, 'message': {'title': 'Notice', 'text': 'For test persons only.'},
                 'clear-pagefile': True, 'sharing': {'sign-client': True, 'sign-server': True, 'idle': 15}},
        'default': {'policy': {'history': 0, 'min_age': 0, 'min_len': 6, 'complex': 0, 'threshold': 0, 'duration': None, 'reset': None},
                    'logon': {'show-shutdown': True, 'remember-last-user': True}, 'message': {'title': '', 'text': ''},
                    'clear-pagefile': False, 'sharing': {'sign-client': False, 'sign-server': False, 'idle': 10080}}}
want = sys.argv[1]
p = subprocess.Popen(['/usr/local/libexec/paneless-admintools-helper', 'security-set'], stdin=subprocess.PIPE, text=True, start_new_session=True,
                     env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'PKEXEC_UID': '1000'})
p.stdin.write(json.dumps(SETS[sys.argv[2] if len(sys.argv) > 2 else 'high']))
p.stdin.close()
while p.poll() is None and not os.path.exists(want):
    pass
time.sleep(float(sys.argv[3]) if len(sys.argv) > 3 else 0)
if p.poll() is None:
    os.killpg(p.pid, signal.SIGSTOP)
    print('held at', want, [n for n in os.listdir('/etc/paneless') if n.endswith('.pending')])
else:
    print('too late, it has ended with', p.returncode)
