#!/usr/bin/python3
"""In a VM where Setup has done its first part, as root: the engine's work is killed again and again, and after each kill an account logs on (PAM, services
login, lightdm): the right password is taken, a wrong one is not. halfway.py USER PASSWORD [seconds between kills]"""
import ctypes as C, json, os, random, signal, subprocess, sys, time
U, P = sys.argv[1:3]; every = float(sys.argv[3]) if len(sys.argv) > 3 else 2
libpam, libc = C.CDLL('libpam.so.0'), C.CDLL(None); libc.calloc.restype = C.c_void_p; libc.strdup.restype = C.c_void_p
class Msg(C.Structure): _fields_ = [('style', C.c_int), ('msg', C.c_char_p)]
class Resp(C.Structure): _fields_ = [('resp', C.c_void_p), ('rc', C.c_int)]
F = C.CFUNCTYPE(C.c_int, C.c_int, C.POINTER(C.POINTER(Msg)), C.POINTER(C.POINTER(Resp)), C.c_void_p)
class Conv(C.Structure): _fields_ = [('f', F), ('d', C.c_void_p)]
def logon(service, pw):
    @F
    def talk(n, m, r, d):
        a = C.cast(libc.calloc(n, C.sizeof(Resp)), C.POINTER(Resp))
        for i in range(n):
            if m[i][0].style in (1, 2): a[i].resp = libc.strdup(pw.encode())
        r[0] = a; return 0
    h = C.c_void_p(); c = Conv(talk, None); libpam.pam_start(service.encode(), U.encode(), C.byref(c), C.byref(h))
    a = libpam.pam_authenticate(h, 0); b = libpam.pam_acct_mgmt(h, 0) if not a else -1; s = -1
    if not a and not b: s = libpam.pam_open_session(h, 0); s or libpam.pam_close_session(h, 0)
    libpam.pam_end(h, 0); return a, b, s
E = next(e for e in ('/usr/lib/paneless/update/engine',) if os.path.exists(e)); V = '/var/lib/paneless/update/'; bad = n = 0; seen = set()
def test(what):
    global bad
    for s in ('login', 'lightdm'):
        g, w = logon(s, P), logon(s, P + 'x'); subprocess.run(['faillock', '--user', U, '--reset'], capture_output=True)
        if g != (0, 0, 0) or w[0] == 0: bad += 1; print('BAD', what, s, g, w, flush=True)
test('before')
while os.path.exists(V + 'pending'):
    p = json.load(open(V + 'pending')); p['tries'] = 0; json.dump(p, open(V + 'pending', 'w'))
    j = subprocess.Popen(['python3', '-I', E, 'offline'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try: j.wait(random.uniform(.2, 2 * every) + n * .4); break_ = True
    except subprocess.TimeoutExpired: os.killpg(j.pid, signal.SIGKILL); j.wait()
    n += 1; old = sum(os.path.exists(x) for x in ('/usr/share/ment2k', '/etc/ment2k', '/var/lib/ment2k')); new = sum(os.path.exists(x) for x in ('/usr/share/paneless/release', '/etc/paneless', '/var/lib/paneless/themes'))
    w = subprocess.run("grep -l paneless /etc/pam.d/common-* | wc -l; tail -1 /var/log/svcpack.log | cut -c21-90", shell=True, capture_output=True, text=True).stdout.split('\n'); ph = p['phase']
    print('cut', n, ph, 'old', old, 'new', new, 'pam files new:', w[0], '|', w[1], flush=True); test('cut %d' % n)
test('after'); print(n, 'runs,', bad, 'bad')
