#!/usr/bin/python3 -I
"""set-test.py HELPER: the word security-set of paneless-admintools-helper with its files in a temporary folder.  A power failure (the process
ends at once) and a refusal after every single write: afterwards everything is as wanted or everything is as before, never a mixture."""
import importlib.machinery
import importlib.util
import json
import os
import shutil
import sys
import tempfile

T = tempfile.mkdtemp()
OLD = {'greeter': '[greeter]\nshow-shutdown=true\n', 'smb': '[global]\n   workgroup = WORKGROUP\n', 'policy': '{"min_len": 6, "threshold": 0}'}
SET = {'policy': {'min_len': 8, 'threshold': 5}, 'logon': {'show-shutdown': False, 'require-ctrl-alt-del': True}, 'message': {'title': 'Notice', 'text': 'Hello'},
       'clear-pagefile': True, 'sharing': {'sign-server': True}}


class Power(BaseException):
    pass


class Rules:
    """acctpolicy.py's part, with its own way back"""
    class Refused(Exception):
        pass
    refuse = False

    @staticmethod
    def checked(p):
        if p.get('min_len', 6) < 6:
            raise Rules.Refused('Invalid value.')

    @staticmethod
    def change(p):
        if Rules.refuse:
            raise Rules.Refused('refused')
        step()
        open(T + '/policy', 'w').write(json.dumps(p))
        try:
            step()
        except OSError:
            open(T + '/policy', 'w').write(OLD['policy'])
            raise

    @staticmethod
    def write(path, data, mode=0o644):
        h_write(path, data, mode)

    @staticmethod
    def sync_folder(path):
        pass


count, stop, how = 0, None, None


def step():
    global count
    count += 1
    if count == stop:
        if how == 'power':
            raise Power
        raise OSError('disk full')


def load(path):
    loader = importlib.machinery.SourceFileLoader('helper', path)
    sys.dont_write_bytecode = True
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader('helper', loader))
    loader.exec_module(m)
    return m


def begin():
    shutil.rmtree(T)
    os.mkdir(T)
    for k, v in OLD.items():
        open(T + '/' + k, 'w').write(v)


def state():
    return {n: open(T + '/' + n).read() for n in sorted(os.listdir(T)) if not n.startswith('pending')}


h = load(sys.argv[1])
h_write = h.write
h.GREETER, h.LOGON_MESSAGE, h.CLEAR_PAGEFILE, h.SMB, h.SECURITY = (T + '/' + n for n in ('greeter', 'message', 'clear', 'smb', 'pending'))
h.SECURITY_FILES = (h.GREETER, h.LOGON_MESSAGE, h.CLEAR_PAGEFILE, h.SMB)
h.account_rules = lambda: Rules
h.os = type('os', (), {**{k: getattr(os, k) for k in dir(os)}, 'open': staticmethod(lambda p, *a: os.open(T + '/lock' if p.startswith('/run/') else p, *a))})


def write(path, text, mode=0o644):
    step()
    h_write(path, text, mode)
    step()


h.write = write


def share(cmd, **k):
    if cmd[0] == h.SHARE_HELPER:
        write(h.SMB, OLD['smb'] + '   server signing = mandatory\n')
    return type('p', (), {'returncode': 0, 'stderr': ''})


h.subprocess = type('subprocess', (), {'run': staticmethod(share)})
begin()
h.security_set(json.dumps(SET))
steps, wanted, before, bad = count, state(), None, 0
begin()
open(T + '/lock', 'w').close()
before = state()
assert wanted != before and not os.path.exists(h.SECURITY)
for how in ('power', 'refusal'):
    for stop in range(1, steps + 1):
        begin()
        open(T + '/lock', 'w').close()
        count = 0
        try:
            h.security_set(json.dumps(SET))
        except Power:
            h.security_finish(Rules)                       # the next start
        except SystemExit:
            pass
        now = state()
        end = 'set' if now == wanted else 'before' if now == before else 'MIXED'
        bad += end == 'MIXED' or os.path.exists(h.SECURITY) or how == 'refusal' and end == 'set'
        print('%-8s after step %2d of %d: %s' % (how, stop, steps, end))
stop = None
for new in ({}, [], {'x': 1}, {'logon': {'greeter': True}}, {'logon': {'show-shutdown': 1}}, {'policy': {'min_len': 0}}, {'message': {'title': 'a\nb'}},
            {'message': {'text': 'x' * 3000}}, {'sharing': {'idle': -1}}, {'sharing': {'idle': True}}, {'sharing': {'path': '/etc'}}, {'clear-pagefile': 'on'}):
    begin()
    open(T + '/lock', 'w').close()
    try:
        h.security_set(json.dumps(new))
        print('TAKEN', new)
        bad += 1
    except SystemExit:
        bad += state() != before
shutil.rmtree(T)
print('bad:', bad)
sys.exit(bool(bad))
