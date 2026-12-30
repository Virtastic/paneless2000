#!/usr/bin/python3 -I
"""webshot.py: draws web pages into pictures. Runs only inside the closed box that paneless-webdesk makes (bwrap: no home folder, no screen, no
session bus, own processes; pages from this disk have no network either). Standard input: {"scale": 1, "jobs": [{"id", "url", "w", "h",
"picture"}]}. Writes /out/ID.png and /out/ID.json (title, links, size of a picture, result) and nothing else.

The browser is Firefox without a window, driven over its Marionette port. It starts with an empty profile: no cookies, no passwords, no
history. What it writes is looked at again by paneless-webdesk before it is used."""
import base64
import ctypes
import json
import os
import shutil
import socket
import subprocess
import sys
import time

FIREFOX = '/usr/lib/firefox/firefox'
PROFILE = '/tmp/profile'
PREFS = {
    'marionette.port': 0, 'toolkit.legacyUserProfileCustomizations.stylesheets': True, 'browser.startup.homepage': 'about:blank', 'browser.startup.page': 0, 'browser.sessionstore.enabled': False,
    'app.update.enabled': False, 'app.normandy.enabled': False, 'datareporting.policy.dataSubmissionEnabled': False, 'toolkit.telemetry.enabled': False,
    'extensions.getAddons.cache.enabled': False, 'extensions.update.enabled': False, 'browser.aboutwelcome.enabled': False,
    'network.captive-portal-service.enabled': False, 'network.connectivity-service.enabled': False,
    # a page on the desktop asks for nothing and starts nothing
    'geo.enabled': False, 'dom.webnotifications.enabled': False, 'dom.push.enabled': False, 'dom.serviceWorkers.enabled': False,
    'media.peerconnection.enabled': False, 'media.navigator.enabled': False, 'media.autoplay.default': 5, 'media.volume_scale': '0.0',
    'dom.disable_open_during_load': True, 'dom.disable_beforeunload': True, 'permissions.default.desktop-notification': 2, 'permissions.default.geo': 2,
    'permissions.default.camera': 2, 'permissions.default.microphone': 2, 'webgl.disabled': True, 'dom.gamepad.enabled': False,
    'network.protocol-handler.external-default': False, 'browser.download.folderList': 2, 'browser.download.dir': '/tmp/none',
    'network.lna.enabled': True, 'network.lna.blocking': True, 'network.lna.block_trackers': True,       # a page of the Internet does not reach into the home network
    'dom.ipc.processCount': 1, 'dom.ipc.processPrelaunch.enabled': False, 'browser.cache.disk.enable': False,
}
# no window gets as narrow as a small item, and changing a page's frame from outside would need system rights: the window's own style sheet gives
# the frame its size, another one for each width of the window
FRAME = '''@media (min-width: %dpx) and (max-width: %dpx) {
 browser { width: %dpx !important; height: %dpx !important; min-width: %dpx !important; min-height: %dpx !important;
  max-width: %dpx !important; max-height: %dpx !important; flex: none !important; margin: 0 !important; } }
'''
LOOK = """
let [w, h, pic] = arguments, links = [], here = location.href;
let s = document.createElement('style'); s.textContent = 'html{overflow:hidden!important;scrollbar-width:none!important}';
if (!pic && document.head) document.head.append(s);
for (let a of document.querySelectorAll('a[href],area[href],input,select,textarea,button,iframe,summary')) {
  let to = a.localName == 'a' || a.localName == 'area' ? a.href : here;
  if (typeof to != 'string' || !/^(https?|ftp|mailto|file):/i.test(to) || to.length > 2000) continue;
  for (let r of a.getClientRects()) {
    let x = Math.max(0, r.left), y = Math.max(0, r.top), x2 = Math.min(w, r.right), y2 = Math.min(h, r.bottom);
    if (x2 - x >= 2 && y2 - y >= 2) links.push([Math.round(x), Math.round(y), Math.round(x2 - x), Math.round(y2 - y), to]);
    if (links.length >= 400) break;
  }
  if (links.length >= 400) break;
}
let i = pic && document.images[0];
return {title: document.title.slice(0, 200), links, size: i ? [i.naturalWidth, i.naturalHeight] : null, bytes: performance.getEntriesByType('resource')
  .concat(performance.getEntriesByType('navigation')).reduce((n, e) => n + (e.transferSize || e.decodedBodySize || 0), 0)};
"""


class Browser:
    def __init__(self, scale, sizes):
        os.makedirs(PROFILE + '/chrome')
        self.widths = {wh: max(w for w, _h in sizes) + 520 + 20 * n for n, wh in enumerate(sorted(sizes))}
        with open(PROFILE + '/chrome/userChrome.css', 'w') as f:
            f.write(''.join(FRAME % ((w - 9, w + 9) + wh * 3) for wh, w in self.widths.items()))
        try:                                                    # or Internet Explorer's set-up (paneless.cfg) puts its own window in this one's place
            shutil.copy('/usr/share/paneless/firefox/chrome/paneless-version', PROFILE + '/chrome/')
        except OSError:
            pass
        prefs = dict(PREFS, **{'layout.css.devPixelsPerPx': '%g' % scale})
        with open(PROFILE + '/user.js', 'w') as f:
            f.writelines('user_pref(%s, %s);\n' % (json.dumps(k), json.dumps(v)) for k, v in prefs.items())
        self.p = subprocess.Popen([FIREFOX, '--headless', '--marionette', '--no-remote', '--profile', PROFILE, 'about:blank'],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.monotonic() + 40
        while True:
            try:
                with open(PROFILE + '/MarionetteActivePort') as f:
                    port = int(f.read())
                break
            except (OSError, ValueError):
                if time.monotonic() > end or self.p.poll() is not None:
                    raise SystemExit('the browser does not start') from None
                time.sleep(.05)
        s = socket.create_connection(('127.0.0.1', port), 60)
        self.s, self.f, self.n = s, s.makefile('rb'), 0
        self.read()
        self('WebDriver:NewSession', capabilities={'alwaysMatch': {'acceptInsecureCerts': False, 'pageLoadStrategy': 'normal',
                                                                   'timeouts': {'pageLoad': 30000, 'script': 5000},
                                                                   'unhandledPromptBehavior': 'dismiss'}})

    def read(self):
        n = b''
        while (c := self.f.read(1)) != b':':
            if not c:
                raise SystemExit('the browser has ended')
            n += c
        return json.loads(self.f.read(int(n)))

    def __call__(self, name, **args):
        self.n += 1
        d = json.dumps([0, self.n, name, args]).encode()
        self.s.sendall(b'%d:' % len(d) + d)
        while True:
            r = self.read()
            if r[0] == 1 and r[1] == self.n:
                break
        if r[2]:
            raise RuntimeError('%s: %s' % (r[2].get('error'), r[2].get('message')))
        return r[3]

    def js(self, script, *args):
        return self('WebDriver:ExecuteScript', script=script, args=list(args))['value']

    def fit(self, w, h):
        """the page gets w x h: see FRAME"""
        width = self.widths[(w, h)]
        for _ in range(40):
            self('WebDriver:SetWindowRect', width=width, height=h + 200)
            if self.js('return [innerWidth, innerHeight]') == [w, h]:
                return
            time.sleep(.05)


def draw(b, job):
    w, h, out = job['w'], job['h'], {'result': 'ok'}
    b('WebDriver:Navigate', url='about:blank')
    b.fit(w, h)
    url = job['url']
    if job['picture']:
        esc = url.replace('&', '&amp;').replace('"', '&quot;')
        url = 'data:text/html;charset=utf-8;base64,' + base64.b64encode((
            '<body style="margin:0;overflow:hidden"><img src="%s" style="width:100vw;height:100vh;display:block">' % esc).encode()).decode()
    try:
        b('WebDriver:Navigate', url=url)
    except RuntimeError as e:
        out['result'] = 'timeout' if 'imeout' in str(e) else 'connect' if 'neterror' in str(e) or 'ot found' in str(e) else 'error'
        out['why'] = str(e)[:200]
    time.sleep(1)                                               # what the page's scripts still draw
    try:
        out.update(b.js(LOOK, w, h, job['picture']))
        if job['picture'] and not (out.get('size') or [0])[0]:
            out['result'] = 'error'
        r = b('WebDriver:TakeScreenshot', full=False)
        with open('/out/%s.png' % job['id'], 'wb') as f:
            f.write(base64.b64decode(r['value']))
    except RuntimeError as e:
        out.setdefault('why', str(e)[:200])
        out['result'] = 'error'
    with open('/out/%s.json' % job['id'], 'w') as f:
        json.dump(out, f)


def no_way_out():
    """The box shares the computer's network, and with it the nameless sockets of programs outside, the screen's among them: Landlock closes
    those (scope 1, abstract sockets). No page is drawn without it"""
    class Rules(ctypes.Structure):
        _fields_ = [('fs', ctypes.c_uint64), ('net', ctypes.c_uint64), ('scoped', ctypes.c_uint64)]
    libc = ctypes.CDLL(None, use_errno=True)
    r = Rules(0, 0, 1)
    libc.prctl(38, 1, 0, 0, 0)                                  # PR_SET_NO_NEW_PRIVS
    fd = libc.syscall(444, ctypes.byref(r), ctypes.sizeof(r), 0)
    if fd < 0 or libc.syscall(446, fd, 0):
        raise SystemExit('Landlock: %s' % os.strerror(ctypes.get_errno()))
    os.close(fd)


def main():
    todo = json.load(sys.stdin)
    no_way_out()
    b = Browser(todo['scale'], {(j['w'], j['h']) for j in todo['jobs']})
    for job in todo['jobs']:
        draw(b, job)
    b.p.kill()


main()
