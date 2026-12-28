#!/usr/bin/python3 -I
"""One ODBC connection for the window Data Sources: JSON on standard input {"connect", "query", "timeout"}, JSON on standard output.
A process of its own: a faulty driver ends only this one, and a password never stands on a command line."""
import ctypes as c
import json
import sys


def main():
    job = json.load(sys.stdin)
    lib = c.CDLL('libodbc.so.2')
    P, S, I = c.c_void_p, c.c_short, c.c_int
    for f, a in (('SQLAllocHandle', (S, P, P)), ('SQLSetEnvAttr', (P, I, P, I)), ('SQLSetConnectAttr', (P, I, P, I)), ('SQLGetDiagRec', (S, P, S, P, P, P, S, P)),
                 ('SQLDriverConnect', (P, P, c.c_char_p, S, P, S, P, c.c_ushort)), ('SQLExecDirect', (P, c.c_char_p, I)), ('SQLNumResultCols', (P, P)),
                 ('SQLFetch', (P,)), ('SQLGetData', (P, c.c_ushort, S, P, c.c_long, P)), ('SQLDisconnect', (P,)), ('SQLFreeHandle', (S, P))):
        getattr(lib, f).argtypes = a
        getattr(lib, f).restype = S
    out = {'ok': False, 'errors': [], 'rows': []}

    def said(kind, h):
        n = 1
        while n < 9:
            st, num, text, ln = c.create_string_buffer(6), I(), c.create_string_buffer(1024), S()
            if lib.SQLGetDiagRec(kind, h, n, st, c.byref(num), text, 1024, c.byref(ln)) not in (0, 1):
                break
            out['errors'].append([st.value.decode('ascii', 'replace'), num.value, text.value.decode('utf-8', 'replace')])
            n += 1
    env, dbc, st = P(), P(), P()
    lib.SQLAllocHandle(1, None, c.byref(env))
    lib.SQLSetEnvAttr(env, 200, P(3), 0)
    lib.SQLAllocHandle(2, env, c.byref(dbc))
    lib.SQLSetConnectAttr(dbc, 103, P(int(job.get('timeout') or 15)), 0)
    r = lib.SQLDriverConnect(dbc, None, job['connect'].encode(), -3, None, 0, None, 0)
    if r not in (0, 1):
        said(2, dbc)
        print(json.dumps(out))
        return
    out['ok'] = True
    if job.get('query'):
        lib.SQLAllocHandle(3, dbc, c.byref(st))
        if lib.SQLExecDirect(st, job['query'].encode(), -3) in (0, 1):
            n = S()
            lib.SQLNumResultCols(st, c.byref(n))
            while len(out['rows']) < 2000 and lib.SQLFetch(st) in (0, 1):
                row = []
                for i in range(1, n.value + 1):
                    b, got = c.create_string_buffer(1024), c.c_long()
                    lib.SQLGetData(st, i, 1, b, 1024, c.byref(got))
                    row.append(b.value.decode('utf-8', 'replace') if got.value >= 0 else None)
                out['rows'].append(row)
        else:
            said(3, st)
        lib.SQLFreeHandle(3, st)
    lib.SQLDisconnect(dbc)
    print(json.dumps(out))


main()
