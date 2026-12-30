#!/usr/bin/python3
"""Test machine only, as root: interrupts a change of the account policies at a random moment, again and again (SIGKILL for the whole
process group, as a power failure does it to programs), and looks after each one: can people still log on (files sound), does `finish`
complete the change, are the files Ubuntu's own again when every policy is off.   interrupt.py [ROUNDS]"""
import json, os, random, signal, subprocess, sys, time
sys.path.insert(0, '/usr/local/lib/paneless/security')
import acctpolicy as a
ON = {'history': 3, 'max_age': 42, 'min_age': 2, 'min_len': 8, 'complex': 1, 'threshold': 3, 'duration': 30, 'reset': 30}
OFF = {'history': 0, 'max_age': 0, 'min_age': 0, 'min_len': 6, 'complex': 0, 'threshold': 0}
files = [a.PAM + 'common-' + s for s in ('auth', 'account', 'password', 'session', 'session-noninteractive')] + [a.DEFS, '/etc/shadow']
CODE = 'import sys,json; sys.path.insert(0,"/usr/local/lib/paneless/security"); import acctpolicy as a; a.change(json.loads(sys.argv[1]))'
a.finish()
a.change(OFF)
fresh = {f: a.text(f) for f in files}
bad = cut = forced = 0
for i in range(int(sys.argv[1]) if len(sys.argv) > 1 else 40):
    new = ON if i % 2 == 0 else OFF
    p = subprocess.Popen([sys.executable, '-c', CODE, json.dumps(new)], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(random.uniform(.03, .6))
    if p.poll() is None:
        os.killpg(p.pid, signal.SIGKILL)
        cut += 1
    p.wait()
    ok = a.sound('common-auth') and a.sound('common-password')
    subprocess.run([sys.executable, '-I', a.__file__, 'finish'])
    ok2 = a.sound('common-auth') and a.sound('common-password') and not os.path.exists(a.PENDING)
    whole = a.read() in ({**a.read(), **new}, {**a.read(), **(OFF if new is ON else ON)}) and a.in_use() == a.wanted_profiles(a.read())
    if not (ok and ok2 and whole):
        bad += 1
        print('round', i, 'sound while broken:', ok, 'after finish:', ok2, 'one whole set:', whole)
    if a.read()['threshold'] and new is OFF or not a.read()['threshold'] and new is ON:
        a.change(new)
a.change(OFF)
print('interrupted', cut, 'times, faults', bad, '- files as before:', all(a.text(f) == t for f, t in fresh.items()))
