"""Commands inside the test machine, over a virtio-serial port (no network, no shared folder, nothing in the ISO).

The agent below is handed to the guest's systemd as a boot credential (SMBIOS string), so the ISO stays as built.
If that does not work, boot.py types a one-line bootstrap at the text console instead."""
import base64, json, re, select, socket, time

PORT = "/dev/virtio-ports/paneless.smoke"

AGENT = r'''
import os,sys,json,subprocess,time,pwd,signal
if 'f' not in globals():
    for _ in range(600):
        try:
            f=os.open('%s',os.O_RDWR); break
        except OSError: time.sleep(.2)
    else: sys.exit(0)
def session():
    for p in os.listdir('/proc'):
        if not p.isdigit(): continue
        try:
            if open('/proc/%%s/comm'%%p).read().strip()!='xfce4-session': continue
            u=os.stat('/proc/'+p).st_uid
            if u<1000: continue
            e=dict(x.split('=',1) for x in open('/proc/%%s/environ'%%p,errors='replace').read().split('\0') if '=' in x)
        except OSError: continue
        w=pwd.getpwuid(u); e.setdefault('DISPLAY',':0'); e.setdefault('XAUTHORITY',w.pw_dir+'/.Xauthority')
        e.setdefault('HOME',w.pw_dir); e.setdefault('XDG_RUNTIME_DIR','/run/user/%%d'%%u)
        e.setdefault('DBUS_SESSION_BUS_ADDRESS','unix:path=/run/user/%%d/bus'%%u)
        return w,e
def run(r):
    k={}; e=dict(os.environ,LC_ALL='C'); d='/'
    if r.get('user'):
        s=session()
        if not s: return {'rc':-2,'out':'no xfce4-session'}
        w,x=s; e=dict(x,LC_ALL='C'); d=w.pw_dir
        k=dict(user=w.pw_uid,group=w.pw_gid,extra_groups=os.getgrouplist(w.pw_name,w.pw_gid))
    p=subprocess.Popen(['bash','-c',r['cmd']],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=e,cwd=d,start_new_session=True,**k)
    try: o=p.communicate(timeout=r.get('timeout',15))[0]; c=p.returncode
    except subprocess.TimeoutExpired:
        os.killpg(p.pid,signal.SIGKILL); o=p.communicate()[0]; c=-1
    return {'rc':c,'out':o[-400000:].decode('utf-8','replace')}
def put(o):
    b=json.dumps(o).encode()+b'\n'
    while b: b=b[os.write(f,b):]
put({'hello':os.getpid()})
q=b''
while 1:
    try: d=os.read(f,65536)
    except OSError: d=b''
    if not d: time.sleep(.2); continue
    q+=d
    while b'\n' in q:
        l,q=q.split(b'\n',1)
        try:
            r=json.loads(l)
            try: a=run(r)
            except Exception as x: a={'rc':-3,'out':repr(x)}
            a['id']=r.get('id'); put(a)
        except ValueError: pass
''' % PORT


def _b64(s):
    return base64.b64encode(s.encode()).decode()


def credentials(scale=None):
    """SMBIOS type 11 strings: a transient unit that runs the agent, and optionally the forced 2x setting."""
    unit = ("[Unit]\nDescription=PANELESS smoke test agent (test machine only)\nDefaultDependencies=no\n"
            "After=systemd-udevd.service\nConflicts=shutdown.target\nBefore=shutdown.target\n[Service]\n"
            "ExecStart=/usr/bin/python3 -c \"import base64;exec(base64.b64decode('%s'))\"\nKillMode=process\n"
            "TimeoutStopSec=2\n" % _b64(AGENT))
    creds = {"systemd.extra-unit.paneless-smoke.service": unit,
             "systemd.unit-dropin.sysinit.target": "[Unit]\nWants=paneless-smoke.service\n"}
    if scale:
        creds["tmpfiles.extra"] = "f+ /etc/paneless/scale 0644 root root - %d\n" % scale
    return ["io.systemd.credential.binary:%s=%s" % (k, _b64(v)) for k, v in creds.items()]


# typed at the console when the credentials did not start the agent; the agent itself then comes over the port
TYPED = ("sudo systemd-run --collect -q python3 -c \"import os;f=os.open('%s',2);"
         "exec(os.fdopen(os.dup(f)).readline())\"" % PORT)


class GuestGone(Exception):
    pass


class Guest:
    def __init__(self, path, slow=1.0):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.connect(path)
        self.buf, self.n, self.ready, self.slow = b"", 0, False, slow
        self.sticky = set()

    def _line(self, deadline):
        while b"\n" not in self.buf:
            left = deadline - time.monotonic()
            if left <= 0 or not select.select([self.s], [], [], left)[0]:
                return None
            d = self.s.recv(65536)
            if not d:
                raise GuestGone("the machine closed the test port")
            self.buf += d
        line, self.buf = self.buf.split(b"\n", 1)
        try:
            return json.loads(line)
        except ValueError:
            return {}

    def hello(self, timeout):
        end = time.monotonic() + timeout
        while not self.ready:
            m = self._line(end)
            if m is None:
                return False
            self.ready = "hello" in m
        return True

    def send_agent(self):
        self.s.sendall(b"import base64;exec(base64.b64decode('%s'))\n" % _b64(AGENT).encode())

    def run(self, cmd, user=False, timeout=15):
        """(exit code, output) of a shell command, as root or as the logged-on user inside the session."""
        if not self.ready:
            raise GuestGone("no agent")
        timeout *= self.slow
        self.n += 1
        self.s.sendall(json.dumps({"id": self.n, "cmd": cmd, "user": user, "timeout": timeout}).encode() + b"\n")
        end = time.monotonic() + timeout + 10 * self.slow
        while True:
            m = self._line(end)
            if m is None:
                raise GuestGone("no answer to: " + cmd[:80])
            if m.get("id") == self.n:
                return m["rc"], m["out"]

    # ---- windows -----------------------------------------------------------------------------------------
    def windows(self):
        """{id: title} of all framed windows and dialogs (desktop and taskbar excluded)."""
        for _ in range(5):                      # a window that closes while wmctrl looks at it: BadWindow, ask again
            rc, out = self.run("wmctrl -lGp", user=True)
            if rc == 0 or "BadWindow" not in out:
                break
            time.sleep(0.3)
        if rc != 0:
            raise GuestGone("wmctrl: " + out.strip()[:200])
        self.sticky, w = parse_wmctrl(out)
        return w

    def popups(self):
        """{id: (x, y, w, h)} of the visible menus and other windows without a frame."""
        rc, out = self.run("for i in $(xwininfo -root -children | sed -n 's/^ *\\(0x[0-9a-f]*\\) .*/\\1/p'); do "
                           "xwininfo -id $i; done 2>/dev/null", user=True)
        return parse_xwininfo(out)

    def menus(self, scale):
        """Popups of the size of a menu: no tooltips, no screen-filling backdrops."""
        return {i: g for i, g in self.popups().items()
                if 60 * scale < g[2] < 900 * scale and 60 * scale < g[3] and g[0] > -50 and g[1] > -50}

    def close(self, wid):
        self.run("wmctrl -i -c %s" % wid, user=True)


def parse_wmctrl(out):
    """(ids of windows shown on every workspace, {id: title})"""
    sticky, w = set(), {}
    for line in out.splitlines():
        p = line.split(None, 8)
        if len(p) < 8 or not p[0].startswith("0x"):
            continue
        title = p[8].strip() if len(p) > 8 else ""
        if p[1] == "-1":
            if re.fullmatch(r"Desktop|xfdesktop.*|xfce4-panel.*|", title):
                continue
            sticky.add(p[0])
        w[p[0]] = title
    return sticky, w


def parse_xwininfo(out):
    r = {}
    for block in out.split("xwininfo: Window id: ")[1:]:
        v = dict((a.strip(), b.strip()) for a, _, b in (x.partition(":") for x in block.splitlines()[1:]) if b)
        if v.get("Map State") != "IsViewable" or v.get("Override Redirect State") != "yes":
            continue
        try:
            g = tuple(int(v[k]) for k in ("Absolute upper-left X", "Absolute upper-left Y", "Width", "Height"))
        except (KeyError, ValueError):
            continue
        r[block.split(None, 1)[0]] = g
    return r
