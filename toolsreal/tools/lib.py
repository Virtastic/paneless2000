# exec'd inside interactive.py: small helpers for the hand tests
import time, shlex, json
S='/path/to/paneless2000/toolsreal/work/shots/'
def go(cmd, wait=3, user=True):
    """Start like the desktop does: inside the user's session, so that the password prompt belongs to it."""
    sh("systemd-run --user -q --collect -E DISPLAY -E XAUTHORITY -E PATH sh -c %s" % shlex.quote('exec >/tmp/go.out 2>&1 </dev/null; ' + cmd), user, 20); time.sleep(wait)
def shot(n): t.m.screen(S+n+'.png'); print('shot', n)
def wins(): return sh('wmctrl -lGp').strip()
def shut():
    t.m.key('esc'); t.m.key('esc')
    sh("pkill -f admintools/main.py; pkill -f paneless-systools; true")
    for i in list(t.g.windows()): t.g.close(i)
    time.sleep(1)
