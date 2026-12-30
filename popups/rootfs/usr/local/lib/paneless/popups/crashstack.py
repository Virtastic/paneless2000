"""Runs inside gdb (crashlog.py collect starts it): prints a memory dump the way drwtsn32.log shows a process.
W2K_LINES: how many instructions; W2K_ALL: 1 = every thread, else only the one that failed."""
import os
import re

import gdb

LINES, ALL = int(os.environ.get('W2K_LINES', '10')), os.environ.get('W2K_ALL') == '1'
DEEP, THREADS = 64, 64


def run(cmd):
    try:
        return gdb.execute(cmd, to_string=True)
    except gdb.error:
        return ''


def module(pc):
    return re.sub('paneless-?', '', os.path.basename(gdb.solib_name(pc) or (gdb.current_progspace().filename or ''))) or '<unknown>'


def modules():
    out = []
    for o in gdb.objfiles():
        if o.is_valid() and o.filename and o.owner is None:
            out.append(o.filename)
    ranges = {}
    for line in run('info proc mappings').splitlines():
        w = line.split()
        if len(w) >= 5 and w[0].startswith('0x') and w[-1].startswith('/'):
            a, b = int(w[0], 16), int(w[1], 16)
            lo, hi = ranges.get(w[-1], (a, b))
            ranges[w[-1]] = min(lo, a), max(hi, b)
    print('*----> Module List <----*')
    real = {os.path.realpath(f) for f in out}
    for f, (a, b) in sorted(ranges.items(), key=lambda x: x[1]):
        if os.path.realpath(f) in real and 'paneless' not in os.path.basename(f):       # the parts that make the desktop look like this one
            print('(%012x - %012x) %s' % (a, b, os.path.basename(f)))
    print()


def registers(frame):
    row = []
    for r in ('rax', 'rbx', 'rcx', 'rdx', 'rsi', 'rdi', 'r8', 'r9', 'r10', 'r11', 'r12', 'r13', 'r14', 'r15', 'rip', 'rsp', 'rbp', 'eflags'):
        try:
            row.append('%s=%016x' % (r, int(frame.read_register(r)) & 0xffffffffffffffff))
        except (ValueError, gdb.error):
            pass
    for i in range(0, len(row), 4):
        print(' '.join(row[i:i + 4]))
    print()


def thread(t, failed):
    t.switch()
    f = gdb.newest_frame()
    print('State Dump for Thread Id 0x%x\n' % (t.ptid[1] or t.num))
    registers(f)
    if LINES:
        print('function: %s' % (f.name() or '<nosymbols>'))
        try:
            for i in f.architecture().disassemble(f.pc(), count=LINES):
                print('%s %012x %s' % ('FAULT ->' if failed and i['addr'] == f.pc() else '        ', i['addr'], i['asm'].replace('\t', ' ')))
        except gdb.error:
            print('        <the instructions at this address cannot be read>')
        print()
    print('*----> Stack Back Trace <----*\n\nStackPtr         Address      Function Name')
    n = 0
    while f is not None and n < DEEP:
        try:
            sp, pc = int(f.read_register('rsp')), f.pc()
            print('%016x %012x %s!%s' % (sp, pc, module(pc), f.name() or '<nosymbols>'))
            f, n = f.older(), n + 1
        except gdb.error:
            break
    print()


try:
    modules()
    every = sorted((gdb.selected_inferior().threads()), key=lambda t: t.num)
    first = gdb.selected_thread()                 # gdb selects the thread that failed
    if first is not None:
        thread(first, True)
        if ALL:
            for t in [t for t in every if t.num != first.num][:THREADS]:
                thread(t, False)
except gdb.error as e:
    print('The memory dump could not be read: %s' % e)
