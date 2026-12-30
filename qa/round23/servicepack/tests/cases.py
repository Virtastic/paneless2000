#!/usr/bin/python3 -I
"""cases.py [WORD]: as root in the test machine, after prepare.sh and with server.py running. Runs the real svcpack.py and helper (copies whose last step, the opening of
Setup, is a stub that only notes the file). Each check is also tried with its code taken out: the same case must then go wrong, or the check proves nothing."""
import json, os, re, shutil, subprocess, sys, time
L, T, W = '/usr/lib/paneless/winupdate', '/usr/lib/paneless/sp-test', 'https://updates.test/'
CONF, SIGNERS, STUB, MARK = '/etc/paneless/update-source', '/usr/share/paneless/update-signers', '/root/sp/stub', '/root/sp/opened'
want = sys.argv[1] if len(sys.argv) > 1 else ''; bad = 0
os.umask(0o022)
with open(STUB, 'w') as f: f.write('#!/bin/sh\necho "$2 $(stat -c %U:%a "$2")" >> ' + MARK + '\necho STATUS 100 shortcuts\n')
os.chmod(STUB, 0o755); open('/root/sp/requests.log', 'w').close()


def build(out=()):
    """a copy of the programs, without the pieces named in out: (file, text, replacement)"""
    shutil.rmtree(T, ignore_errors=True); shutil.copytree(L, T); h = open(T + '/helper').read(); assert "SETUP = '/usr/lib/paneless/pkginstall/helper'" in h
    open(T + '/helper', 'w').write(h.replace("SETUP = '/usr/lib/paneless/pkginstall/helper'", "SETUP = '%s'" % STUB))
    for f, a, b in out:
        t = open(T + '/' + f).read(); assert t.count(a) == 1, (f, a, t.count(a)); open(T + '/' + f, 'w').write(t.replace(a, b))


def offer():
    r = subprocess.run(['setpriv', '--reuid', '1000', '--regid', '1000', '--init-groups', 'env', '-i', 'HOME=/tmp/sp-home', 'python3', '-I', T + '/svcpack.py', 'offer'], capture_output=True, text=True, timeout=200)
    return json.loads(r.stdout or '{}'), r.stderr.strip()


def install(n, stop=None, clean=True):
    if clean: shutil.rmtree('/var/cache/paneless-svcpack', ignore_errors=True)
    if os.path.exists(MARK): os.unlink(MARK)
    p = subprocess.Popen(['python3', '-I', T + '/helper', 'service-pack', str(n)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ, PKEXEC_UID='1000')); lines = []
    for l in p.stdout:
        lines.append(l.strip())
        if stop and l.startswith('D ') and int(l[2:]) > stop: p.stdin.write('cancel\n'); p.stdin.flush(); stop = None
    p.wait(); return lines[-1] if lines else '', open(MARK).read().strip() if os.path.exists(MARK) else '', lines


def say(ok, name, text):
    global bad
    bad += not ok; print('%s  %-34s %s' % ('PASS' if ok else 'FAIL', name, text), flush=True)


def source(s): open(CONF, 'w').write('# test\n%s\n' % s)


def signers(on):
    if os.path.lexists(SIGNERS): os.unlink(SIGNERS)
    if on: shutil.copy('/root/sp/signers', SIGNERS); os.chmod(SIGNERS, 0o644)


def case(name, place, offered, says='', n=21, out=(), key=True, wrong=None):
    """offered: number or 0. says: how the helper must end ('OK' = Setup was opened). out: the check itself; without it `wrong` must happen: 'offered' or 'opened'"""
    if want not in name: return
    source(place); signers(key); build(); o, e = offer(); last, opened, _ = install(n); d = '/var/cache/paneless-svcpack'; left = [x for x in os.listdir(d) if x != 'lock'] if os.path.isdir(d) else []
    ok = o.get('release', 0) == offered and (last == 'OK' if says == 'OK' else says in last and last.startswith('FAIL')) and bool(opened) == (says == 'OK')
    say(ok, name, 'offered %s; %s%s%s' % (o.get('release', 'nothing'), last[:150], '; Setup got ' + opened if opened else '', '; left: %s' % left if left else ''))
    if out:
        build(out); o2, _ = offer(); last, opened, _ = install(n); hit = bool(opened) if wrong == 'opened' else bool(o2.get('release'))
        say(hit, '  without its check', 'offered %s; %s%s' % (o2.get('release', 'nothing'), last[:90], '; Setup got the file' if opened else ''))


H, S = 'helper', 'svcpack.py'; NO = 'could not be downloaded'; GH = 'https://api.github.com/repos/Virtastic/paneless2000/releases/latest'
SIG = (H, "not 0 < siglen <= sp.MAX_SIG or not signed(part, sigf, sp)", "False"); INSIDE = (H, "if release_inside(part) != n:", "if False:"); SUM = (H, "if got != digest:", "if False:")
HTTP = (S, "urllib.request.HTTPSHandler(", "urllib.request.HTTPHandler(), urllib.request.HTTPSHandler("); NEWER = (S, "if n <= paneless_release.release():", "if False:")
case('newer', W + 'newer/', 21, 'OK')
case('same release', W + 'same/', 0, 'already installed', 20, [NEWER], wrong='offered')
case('older release', W + 'older/', 0, 'already installed', 19, [NEWER, (H, "if n <= paneless_release.release():", "if False:")], wrong='opened')
case('404', W + 'nothing/', 0, NO)
hosts = open('/etc/hosts').read(); case('the real address of today', GH, 0, NO)       # over the Internet, without a name: the project is private and answers 404
open('/etc/hosts', 'w').write(hosts + '127.0.0.1 api.github.com\n')
try:
    case('private project (404)', GH, 0, NO); open('/root/sp/public', 'w').close(); case('public project', GH, 21, 'OK'); os.unlink('/root/sp/public')
finally:
    open('/etc/hosts', 'w').write(hosts)
case('nobody there', 'https://127.0.0.1:9/', 0, NO)
case('no address', '', 0, NO)
case('http address', 'http://updates.test/newer/', 0, NO, out=[(S, "return p.scheme == 'https' and", "return p.scheme in ('http', 'https') and"), (S, "if place.startswith('https://') and good_url(place):", "if good_url(place):"), HTTP], wrong='opened')
case('unknown certificate', 'https://unknown.test:8443/newer/', 0, NO, out=[(S, "context=ssl.create_default_context()", "context=ssl._create_unverified_context()")], wrong='opened')
case('redirect to https', W + 'redirect/', 21, 'OK')
case('redirect to http', W + 'tohttp/', 21, 'completely', out=[(S, "        if not good_url(newurl):\n            raise No('redirected to an address that is not https')\n", ""), HTTP], wrong='opened')
case('cut 3 times, goes on', W + 'cut/', 21, 'OK')
case('cut, server starts again', W + 'norange/', 21, 'OK')
case('cut for good', W + 'cutalways/', 21, 'completely')
case('wrong checksum', W + 'wronghash/', 21, 'damaged', out=[SUM, (H, " if got == digest else 0\n", "\n")], wrong='opened')
case('longer than announced', W + 'longer/', 21, 'damaged', out=[(H, "stream(url, have, size + 1, f, each)", "stream(url, have, size, f, each)")], wrong='opened')
case('changed file, old signature', W + 'changed/', 21, 'digital signature', out=[SIG], wrong='opened')
case('signed by a stranger', W + 'stranger/', 21, 'digital signature', out=[SIG], wrong='opened')
case('signed for another purpose', W + 'purpose/', 21, 'digital signature', out=[(H, "'-n', sp.NAMESPACE", "'-n', 'file'"), (H, "'-f', sp.SIGNERS", "'-f', '/root/sp/anyuse'")], wrong='opened')
case('no signature', W + 'nosig/', 21, 'digital signature', out=[SIG], wrong='opened')
case('21 offered as 22', W + 'replay/', 22, 'is not Windows 2000 Service Pack 6', 22, [INSIDE], wrong='opened')
case('note inside disagrees', W + 'note/', 21, 'is not Windows 2000 Service Pack 5', out=[INSIDE], wrong='opened')
case('huge file announced', W + 'huge/', 0, NO, out=[(S, "or not 0 < size <= MAX_FILE", "or not 0 < size")], wrong='offered')
case('huge latest.json', W + 'bigjson/', 0, NO, out=[(S, "    if len(b) > limit:\n        raise No('too large')\n", ""), (S, "f.read(limit + 1)", "f.read()")], wrong='offered')
case('file name is a path', W + 'path/', 0, NO, out=[(S, "j.get('file') != name or ", "")], wrong='offered')
case('file name is an option', W + 'option/', 0, NO)
case('wrong types', W + 'types/', 0, NO)
case('no JSON', W + 'list/', 0, NO)
case('no signers file', W + 'newer/', 21, 'publisher', key=False, out=[(H, "if not trusted_file(sp.SIGNERS):", "if False:"), SIG], wrong='opened')
case('local folder, private', '/root/sp/www/newer', 0, NO)      # not readable for the person who asks, so root does not read it either
shutil.rmtree('/srv/sp', ignore_errors=True); shutil.copytree('/root/sp/www/newer', '/srv/sp'); case('local folder', '/srv/sp', 21, 'OK')
if want in 'network folder' and shutil.which('smbd'):
    os.makedirs('/root/sp/smb', exist_ok=True); c = '/root/sp/smb/conf'; d = '/root/sp/smb'
    open(c, 'w').write('[global]\nmap to guest = Bad User\ninterfaces = lo\nbind interfaces only = yes\nprivate dir = %s\nlock directory = %s\nstate directory = %s\ncache directory = %s\npid directory = %s\nncalrpc dir = %s/n\nlog file = %s/log\ndisable spoolss = yes\n[packs]\npath = /srv\nguest ok = yes\nread only = yes\n' % ((d,) * 7))
    p = subprocess.Popen(['smbd', '-F', '--no-process-group', '-s', c], start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(3)
    case('network folder', '\\\\localhost\\packs\\sp', 21, 'OK'); case('network folder, command in it', '\\\\localhost\\packs\\sp";!touch /tmp/owned;"', 0, NO); say(not os.path.exists('/tmp/owned'), '  nothing was run', ''); p.terminate(); p.wait()

if want in 'signers file others can write':
    source(W + 'newer/'); signers(True); os.chmod(SIGNERS, 0o666); build(); last, opened, _ = install(21); say('publisher' in last and not opened, 'signers file others can write', last[:100])
if want in 'cancel and go on':
    source(W + 'slow/'); signers(True); build(); last, opened, a = install(21, stop=20000); d = '/var/cache/paneless-svcpack/'; n = max(os.path.getsize(d + f) for f in os.listdir(d))
    say(last == 'FAIL canceled' and not opened and n > 20000, 'cancel', '%s, kept %d bytes' % (last, n)); source(W + 'newer/'); last, opened, b = install(21, clean=False)
    log = [json.loads(l) for l in open('/root/sp/requests.log')][-2:]; say(last == 'OK' and any(x['headers'].get('Range') == 'bytes=%d-' % n for x in log), '  goes on where it stopped', '%s, Range: %s' % (last, [x['headers'].get('Range') for x in log]))
if want in 'texts':
    source(W + 'markup/'); signers(True); build(); o, _ = offer(); say(o.get('name') == 'Service Pack 5' and not re.search('[\x00-\x09\x0b-\x1f\u202e]', o['changes']) and 'Virtastic' not in json.dumps(o), 'hostile texts', repr(o.get('changes'))[:170])
    source(W + 'owner/'); o, _ = offer(); say(o.get('release') == 21 and o['changes'] == '', 'text that names the place', repr(o.get('changes')))
if want in 'words of the helper':
    build(); r = [subprocess.run(['python3', '-I', T + '/helper', *a], capture_output=True, text=True, stdin=subprocess.DEVNULL).stderr.startswith('usage') for a in (['service-pack'], ['service-pack', '21; id'], ['service-pack', '-1'], ['service-pack', '../x'], ['service-pack', '21', 'x'], ['service-pack', '021'])]
    say(all(r), 'words of the helper', 'numbers only')
if want in 'what is sent':
    log = [json.loads(l) for l in open('/root/sp/requests.log')]; keys = sorted({k for x in log for k in x['headers']}); agents = {x['headers'].get('User-Agent') for x in log}
    say(set(keys) <= {'Host', 'User-Agent', 'Accept-Encoding', 'Connection', 'Range'} and agents == {'Windows-Update-Agent'}, 'what is sent', '%s, %s' % (keys, agents))
shutil.rmtree('/usr/lib/paneless/sp-test', ignore_errors=True); shutil.rmtree('/var/cache/paneless-svcpack', ignore_errors=True); shutil.rmtree('/srv/sp', ignore_errors=True); signers(False)
print('%d wrong' % bad); sys.exit(bool(bad))
