#!/usr/bin/env python3
"""make_cmd_help.py <project> <dir with the expanded I386 files> > help.txt
The /? texts of Windows 2000's commands from the message tables of cmd.exe, ulib.dll and the small tools, and HELP's
list from DosHelp.hlp. Format: a line "==NAME NAME...", then the text. Run with python3 -I."""
import re, struct, sys
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1] + '/whatsthis/tools')
import pe
def table(name):
    out = {}
    for t, n, l, d in pe.PE('%s/%s' % (sys.argv[2], name)).resources():
        if t == 11:
            for i in range(struct.unpack_from('<I', d)[0]):
                lo, hi, off = struct.unpack_from('<III', d, 4 + 12 * i)
                for m in range(lo, hi + 1):
                    ln, fl = struct.unpack_from('<HH', d, off)
                    out[m] = d[off + 4:off + ln].decode('utf-16le' if fl & 1 else 'cp437').rstrip('\0'); off += ln
    return out
def text(*parts):                                       # FormatMessage escapes
    s = ''.join(parts).replace('\r\n', '\n')
    s = re.sub(r'%0\n*$', '', s)
    s = re.sub(r'%(.)', lambda m: {'%': '%', 'b': ' ', '.': '.', '!': '!', 'n': '\n', 'r': ''}.get(m.group(1), m.group(0)), s)
    return s.rstrip('\n') + '\n'
CMD = {'CD CHDIR': (0x237d, 0x23ae), 'CLS': (0x237e,), 'COPY': (0x237f,), 'DATE': (0x2380, 0x23b0), 'DEL ERASE': (0x2381, 0x23ad),
       'DIR': (0x2382,), 'EXIT': (0x2383,), 'MD MKDIR': (0x2384, 0x23af), 'PATH': (0x2385,), 'PROMPT': (0x2386, 0x23b2),
       'RD RMDIR': (0x2387,), 'REN RENAME': (0x2388,), 'SET': (0x2389, 0x23b5, 0x23b6, 0x23b7, 0x23b8), 'TIME': (0x238a, 0x23b1),
       'TYPE': (0x238b,), 'VER': (0x238c,), 'VERIFY': (0x238d,), 'VOL': (0x238e,), 'CALL': (0x238f, 0x23bb, 0x23bc), 'REM': (0x2390,),
       'PAUSE': (0x2391,), 'ECHO': (0x2392,), 'GOTO': (0x2393, 0x23b9), 'SHIFT': (0x2394, 0x23ba), 'IF': (0x2395, 0x23c5, 0x23c6),
       'FOR': (0x2396, 0x23c1, 0x23c2, 0x23c3, 0x23c4), 'START': (0x2397, 0x23bf, 0x23c0), 'BREAK': (0x2398,),
       'CMD': (0x2399, 0x239a, 0x239b, 0x239c, 0x239d, 0x239e), 'ASSOC': (0x23a2,), 'FTYPE': (0x23a4,), 'SETLOCAL': (0x2714, 0x23bd),
       'ENDLOCAL': (0x2715, 0x23be), 'TITLE': (0x2716,), 'MOVE': (0x2718,), 'PUSHD': (0x2719, 0x23b3), 'POPD': (0x271a, 0x23b4),
       'COLOR': (0x2723,)}
c = table('cmd.exe')
res = {k: text(*[c[i] for i in v]) for k, v in CMD.items()}
u = table('ulib.dll')
SPLIT = {'CHKDSK': (0x428, 0x429, 0x42a, 0x42b, 0x42c, 0x42d, 0x42e), 'LABEL': (0x1770, 0x1771), 'MODE': (0x5a0c,),
         'FORMAT': (0x811, 0x812, 0x813, 0x814, 0x815, 0x816, 0x817, 0x818, 0x822, 0x819, 0x81a, 0x81d, 0x81e, 0x81f, 0x820, 0x821),
         'DISKCOPY': (0x233c, 0x233d, 0x233f, 0x2340), 'DISKCOMP': (0x2720, 0x2721), 'RECOVER': (0x3aa3, 0x3aa4, 0x3aa5, 0x3aa6),
         'SUBST': (0x772b, 0x772d)}
def ulib(name):                                         # the message with "NAME <syntax>" at the start of a line
    if name in SPLIT: return text(*[u[m] for m in SPLIT[name]])
    hits = [m for m in sorted(u) if re.search(r'(?m)^%s( |\r?$)' % name, u[m])]
    return text(u[hits[0]]) if hits else None
for n in ('ATTRIB', 'CHKDSK', 'CHKNTFS', 'CHCP', 'COMP', 'CONVERT', 'DISKCOMP', 'DISKCOPY', 'DOSKEY', 'FC', 'FIND', 'FORMAT',
          'HELP', 'LABEL', 'MODE', 'MORE', 'PRINT', 'RECOVER', 'REPLACE', 'SORT', 'SUBST', 'TREE', 'XCOPY'):
    t = ulib(n)
    if t: res[n] = t
    else: print('no text for', n, file=sys.stderr)
for n in ('at', 'cacls', 'compact', 'findstr', 'ping'):
    t = table(n + '.exe')
    hits = [m for m in sorted(t) if re.search(r'(?m)^(Usage: )?%s( |\r?$)' % n, t[m], re.I) and '[' in t[m]]
    if hits: res[n.upper()] = text(t[hits[0]])
    else: print('no text for', n, [k for k in sorted(t)][:20], file=sys.stderr)
lst = [l for l in open(sys.argv[2] + '/doshelp.hlp', encoding='cp437').read().replace('\r', '').rstrip('\n\x1a').split('\n') if not l.startswith('@')]
print('=='); print('\n'.join(lst))
for k in sorted(res): print('==' + k); print(res[k], end='')
