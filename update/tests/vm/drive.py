#!/usr/bin/python3 -I
"""Runs as root in a test VM: the wizard without a window. drive.py "start archive" | "undo N" | info [seconds until it leaves]"""
import json, os, socket, subprocess, sys, time
s = socket.socket(socket.AF_UNIX)
for i in range(200):
    try: s.connect('/run/paneless-update/sock'); break
    except OSError: time.sleep(.2)
f = s.makefile('r'); last = ''; cut = float(os.environ.get('CUT', 999)); how = os.environ.get('HOW', 'power')      # HOW=kill: kill -9 the engine; power: tell the host to pull the plug
if sys.argv[1].startswith('start'): s.sendall(b'info\n')
else: s.sendall((sys.argv[1] + '\n').encode())
for l in f:
    m = json.loads(l)
    if m['type'] == 'ready': print('ready', flush=True); s.sendall((sys.argv[1] + '\n').encode()) if sys.argv[1].startswith('start') else sys.exit(0)
    elif m['type'] == 'progress':
        if m['pct'] >= cut and m['title'] != 'Extracting Files':
            print('CUT at', m['pct'], m['title'], m['detail'], flush=True)
            if how == 'kill': subprocess.run(['pkill', '-9', '-f', 'update/engine serve']); sys.exit(0)
            time.sleep(float(os.environ.get('LATER', 0))); print('CUTNOW', flush=True); time.sleep(60)
        if m['title'] != last: last = m['title']; print('%3d %s | %s' % (m['pct'], m['title'], m['detail']), flush=True)
    else:
        print(l.strip(), flush=True)
        if m['type'] in ('done', 'error', 'cancelled'): break
