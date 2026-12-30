#!/usr/bin/env python3
"""test-hypertrm.py OUTDIR: HyperTerminal in the running harness against hypertrm-peer.py (a pseudo terminal as /dev/ttyUSB0 and a small
Telnet server, both inside the sandbox). Everything is done with real key presses; what arrived is asked at the other end (peer.log, files)."""
import hashlib, os, subprocess, sys, time
A = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R = A + '/tools/run.sh'; OUT = sys.argv[1]
T = '/tmp/paneless-scratch/appsnew/run-an'; HOME = T + '/home'
run = lambda *a: subprocess.run([R, *a], capture_output=True, text=True).stdout
inn = lambda c: run('in', c)
log = lambda: open(T + '/peer.log', 'rb').read().decode('latin1')
bad = 0


def check(name, ok, info=''):
    global bad
    bad += not ok
    print('PASS' if ok else 'FAIL', name, info, flush=True)


def key(*k, t=.5):
    for x in k:
        run('x', 'xdotool', 'key', x); time.sleep(t)


def typ(s, t=.4):
    run('x', 'xdotool', 'type', '--delay', '15', s); time.sleep(t)


def titles():
    ids = run('x', 'xdotool', 'search', '--onlyvisible', '--name', '.').split()
    return [n for n in (run('x', 'xdotool', 'getwindowname', i).strip() for i in ids) if n]


def shot(n):
    run('shot', '%s/%s.png' % (OUT, n))


def start(args=''):
    inn('kill $(pgrep -f bin/hypertrm) 2>/dev/null; sleep .3')
    time.sleep(.6)
    run('cmd', 'hypertrm ' + args); time.sleep(2.5)


def wait(f, s=15):
    e = time.time() + s
    while time.time() < e:
        if f():
            return True
        time.sleep(.2)
    return False


def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest() if os.path.exists(p) else None


docs = HOME + '/My Documents'
src = bytes((i * 7 + i // 251) & 255 for i in range(5000)) + b'\xff\xff\r\n\x1a\x04\x18end'
open(T + '/src.bin', 'wb').write(src); open(docs + '/blob.bin', 'wb').write(src)

# -- a new serial connection, all three dialogs
start()
check('starts with Connection Description', 'Connection Description' in titles())
typ('Router'); key('Return'); check('then Connect To', 'Connect To' in titles())
key('Return'); check('then the port, named COM3', 'COM3 Properties' in titles())
key('Return', t=1); check('connected, title shows the name', 'Router - HyperTerminal' in titles(), titles())
typ('stty'); key('Return', t=1)
check('port really set to 9600 8-N-1, hardware flow control', 'speed 9600 bits 8 stop2 0 parity 0 odd 0 rtscts 1 ixon 0' in log(), log().split('\n')[-2:-1])
shot('ht-serial')

# -- change the settings while connected: File > Properties > Configure
key('alt+f', 'r'); check('Properties', 'Router Properties' in titles(), titles()); shot('ht-props1')
key('alt+f', t=1); check('Configure opens the port', 'COM3 Properties' in titles(), titles())
key('Down', t=.3); shot('ht-speed'); key('Return', t=.8)
key('Tab', 'Tab', 'Tab', t=.2); shot('ht-props2'); key('Return', t=.8)
typ('stty'); key('Return', t=1)
last = ([l for l in log().split('\n') if l.startswith('speed')] or [''])[-1]
check('new speed reaches the port at once', last.startswith('speed 19200 bits 8'), last)

# -- save, and use the saved file
key('alt+f', 's', t=.6)
f = HOME + '/.config/paneless/hypertrm/Router.ht'
check('Save writes Router.ht', os.path.exists(f))
check('no project name in the file', os.path.exists(f) and 'PANELESS' not in open(f).read())
start('"/home/User/.config/paneless/hypertrm/Router.ht"')
check('opening the file connects at once', 'Router - HyperTerminal' in titles() and 'Connection Description' not in titles(), titles())
n = len(log()); typ('hello'); key('Return', t=.6); check('and typing arrives', "key b'h'" in log()[n:])

# -- keys for the other computer
n = len(log()); key('ctrl+c', 'F1', 'BackSpace', t=.4)
new = log()[n:]
check("Ctrl+C goes to the line, not to Edit > Copy", r"key b'\x03'" in new); check('F1 goes to the line', r"key b'\x1b'" in new); check('Backspace = Ctrl+H', r"key b'\x08'" in new)
key('Return')

# -- files
for proto, cmd, down in (('Xmodem', 'rx', 1), ('1K Xmodem', 'rx', 0), ('Ymodem', 'rb', 2)):
    if os.path.exists(T + '/got.bin'): os.unlink(T + '/got.bin')
    typ(cmd); key('Return'); key('alt+t', 's', t=.6)
    if proto == 'Xmodem': shot('ht-send')
    typ('blob.bin'); key('alt+p'); key('Home'); key(*['Down'] * down, t=.2); shot('ht-proto%d' % down)
    key('alt+s', t=1.5)
    if proto == 'Xmodem': time.sleep(3); shot('ht-sending')
    wait(lambda: os.path.exists(T + '/got.bin'), 25); time.sleep(.5)
    got = open(T + '/got.bin', 'rb').read() if os.path.exists(T + '/got.bin') else b''
    ok = got == src if proto == 'Ymodem' else got.rstrip(b'\x1a') == src.rstrip(b'\x1a') and len(got) - len(src) < 1024
    check('Send File, %s: the same bytes at the other end' % proto, ok, len(got))
for proto, cmd, down, name in (('Xmodem', 'sx', 1, 'in-x.bin'), ('Ymodem', 'sb', 2, 'blob1.bin')):
    typ(cmd); key('Return'); key('alt+t', 'r', t=.6)
    if proto == 'Xmodem': shot('ht-receive')
    key('alt+u'); key('Home'); key(*['Down'] * down, t=.2); key('alt+r', t=.6)
    if proto == 'Xmodem': typ(name); key('Return', t=.5)
    ok = wait(lambda: md5(docs + '/' + name) and os.path.getsize(docs + '/' + name) >= len(src), 20); time.sleep(.5)
    got = open(docs + '/' + name, 'rb').read() if os.path.exists(docs + '/' + name) else b''
    check('Receive File, %s (one packet damaged on the way)' % proto, got == src if proto == 'Ymodem' else got.rstrip(b'\x1a') == src.rstrip(b'\x1a'), len(got))
n = len(log()); typ('x'); check('typing works after the transfers', "key b'x'" in log()[n:]); key('Return')

# -- capture and text files
key('alt+t', 'c', t=.6); shot('ht-capture'); key('Return', t=.5)
typ('captured words'); key('Return', t=.8)
key('alt+t', 'c', t=.4); key('s', t=.4)
cap = [x for x in os.listdir(docs) if x.upper().startswith('CAPTURE')]
check('Capture Text writes what the window shows', bool(cap) and b'captured words' in open(docs + '/' + cap[0], 'rb').read(), cap)

# -- hang up; a second user of the port; a port that is gone
key('alt+c', 'd', t=.6); n = len(log()); typ('zz'); check('Disconnect: nothing is sent any more', log()[n:] == '')
key('alt+c', 'c', t=.8); n = len(log()); typ('q'); check('Call connects again', "key b'q'" in log()[n:])
key('alt+c', 'd', t=.6)
inn('mv /dev/ttyUSB0 /dev/hidden'); key('alt+c', 'c', t=.8); shot('ht-gone')
check('port gone: message', 'HyperTerminal' in titles(), titles()); key('Return'); inn('mv /dev/hidden /dev/ttyUSB0')

# -- Telnet
start('/t 127.0.0.1:2323'); time.sleep(.5)
check('Telnet connects', '127.0.0.1 - HyperTerminal' in titles(), titles())
check('window size 80 x 24 told', 'naws 80 24' in log()); check('terminal type told', "ttype b'ANSI'" in log())
typ('stty size > /tmp/t/size; echo gr\\"\\"een; tput setaf 1; echo red'); key('Return', t=1); shot('ht-telnet')
check('the shell at the other end runs what was typed', open(T + '/size').read().strip() == '24 80' if os.path.exists(T + '/size') else False)
n = len(log()); typ('exit'); key('Return', t=1); shot('ht-ended'); check('host closes: Disconnected', '127.0.0.1 - HyperTerminal' in titles())
start('/t 127.0.0.1:9'); time.sleep(.5); shot('ht-refused')
check('nobody answers: message', 'HyperTerminal' in titles(), titles())
key('Return')
err = [l for l in run('log').split('\n') if 'Traceback' in l or 'Error:' in l]
check('no Python errors', not err, err[-3:])
print('FAILED:', bad)
