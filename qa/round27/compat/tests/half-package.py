#!/usr/bin/python3
"""In a VM where Setup has done its first part, as root: the engine is killed at the moment dpkg is half way with the package that changes its name,
then it takes the update back; there it is killed again while the old package comes. In the end dpkg is in order and has the old one."""
import json, os, re, signal, subprocess, sys, time
import paneless_oldname as O
E = '/usr/lib/paneless/update/engine'; P = '/var/lib/paneless/update/pending'; NEW, OLD = 'wine-%s-look' % O.NEW, 'wine-%s-look' % O.OLD
def st(p): return subprocess.run(['dpkg-query', '-W', '-f', '${db:Status-Abbrev}', p], capture_output=True, text=True).stdout
def until(what, limit=200):
    """run the engine until WHAT() is true, then kill all of it -> whether it came to that"""
    j = subprocess.Popen(['python3', '-I', E, 'offline'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True); t = time.time()
    while j.poll() is None and time.time() < t + limit:
        if what():
            os.killpg(j.pid, signal.SIGKILL); subprocess.run(['pkill', '-9', '-x', 'dpkg']); subprocess.run(['pkill', '-9', '-x', 'dpkg-deb']); j.wait(); time.sleep(1); return True
        time.sleep(.004)
    return False
def say(t): print(t, '| new %r old %r' % (st(NEW), st(OLD)), flush=True)
say('begin')
print('cut there:', until(lambda: re.match('.(H|.R)', st(NEW)))); say('half way there')
p = json.load(open(P)); assert p['phase'] == 'applying'; p['tries'] = 99; json.dump(p, open(P, 'w'))
print('cut back:', until(lambda: json.load(open(P))['phase'] == 'undoing' and st(NEW)[1:2] not in ('i', 'H', 'U', 'F') and re.match('.(H|.R|U)', st(OLD)))); say('half way back')
until(lambda: False); say('end'); print('pending left:', os.path.exists(P)); print('audit:', subprocess.run(['dpkg', '--audit'], capture_output=True, text=True).stdout or 'in order')
print(open('/usr/share/%s/release' % O.OLD).readline().strip()); print(subprocess.run("grep -a '!!' /var/log/svcpack.log; dpkg-divert --list | grep -c wine-", shell=True, capture_output=True, text=True).stdout)
