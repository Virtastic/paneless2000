#!/usr/bin/python3 -I
"""As root in a test machine: paneless-odbc-helper takes what the window sends and refuses everything that would load a library, store a password or break the file."""
import json, subprocess, sys
H = '/usr/local/libexec/paneless-odbc-helper'; F = '/etc/odbc.ini'
def run(j): 
    p = subprocess.run([H], input=j if isinstance(j, str) else json.dumps(j), text=True, capture_output=True); return p.returncode
def rd(): return open(F).read()
was, bad = rd(), 0
def check(name, ok):
    global bad; bad += not ok; print('PASS' if ok else 'FAIL', name)
K = {'Driver': 'SQL Server', 'Server': 'x'}
check('a source is stored', run({'do': 'save', 'name': 'T1', 'old': None, 'keys': K}) == 0 and '[T1]\nDriver=SQL Server\nServer=x\n' in rd())
check('renamed', run({'do': 'save', 'name': 'T2', 'old': 'T1', 'keys': K}) == 0 and '[T2]' in rd() and '[T1]' not in rd())
run({'do': 'save', 'name': 'T2', 'old': 'T2', 'keys': {**K, 'PWD': 'secret', 'Password': 'secret'}}); check('no password in the file', 'secret' not in rd())
now = rd()
for name, j in {'library path as driver': {'do': 'save', 'name': 'T3', 'keys': {'Driver': '/tmp/evil.so'}}, 'unknown driver': {'do': 'save', 'name': 'T3', 'keys': {'Driver': 'nothing'}},
        'Setup keyword': {'do': 'save', 'name': 'T3', 'keys': {**K, 'Setup': '/tmp/e.so'}}, 'Driver64 keyword': {'do': 'save', 'name': 'T3', 'keys': {**K, 'Driver64': '/tmp/e.so'}},
        'second driver key': {'do': 'save', 'name': 'T3', 'keys': {**K, 'driver': '/tmp/e.so'}}, 'LoadExt': {'do': 'save', 'name': 'T3', 'keys': {**K, 'LoadExt': '/tmp/e.so'}},
        'TraceFile': {'do': 'save', 'name': 'T3', 'keys': {**K, 'TraceFile': '/etc/x'}}, 'DumpFile': {'do': 'save', 'name': 'T3', 'keys': {**K, 'DumpFile': '/etc/x'}},
        'line break in a value': {'do': 'save', 'name': 'T3', 'keys': {**K, 'Server': 'a\nDriver=/tmp/e.so'}}, 'line break in a name': {'do': 'save', 'name': 'T3\n[x]', 'keys': K},
        'bracket in the name': {'do': 'save', 'name': 'T]3', 'keys': K}, 'the name ODBC': {'do': 'save', 'name': 'ODBC', 'keys': K}, 'no name': {'do': 'save', 'name': '', 'keys': K},
        'removing what is not there': {'do': 'remove', 'name': 'nobody'}, 'pool of an unknown driver': {'do': 'pool', 'timeouts': {'x]\n[y': 5}},
        'pool time': {'do': 'pool', 'timeouts': {'SQL Server': -1}}, 'pool time as text': {'do': 'pool', 'timeouts': {'SQL Server': '5\nDriver=/tmp/e.so'}},
        'unknown word': {'do': 'shell'}, 'no JSON': 'rm -rf /', 'a list': [1]}.items():
    check('refused: ' + name, run(j) == 1 and rd() == now)
check('removed', run({'do': 'remove', 'name': 'T2'}) == 0 and '[T2]' not in rd())
check('the rest of the file is as it was', rd().split() == was.split())
sys.exit(bool(bad))
