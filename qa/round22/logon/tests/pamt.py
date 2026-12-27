#!/usr/bin/python3
"""pamt.py SERVICE USER auth|change|expired|acct [answers...]: what PAM says and does (test machine only)"""
import ctypes as C, sys
P=C.CDLL('libpam.so.0'); L=C.CDLL('libc.so.6'); L.strdup.restype=C.c_void_p; L.calloc.restype=C.c_void_p
class M(C.Structure): _fields_=[('s',C.c_int),('m',C.c_char_p)]
class R(C.Structure): _fields_=[('r',C.c_void_p),('c',C.c_int)]
CB=C.CFUNCTYPE(C.c_int,C.c_int,C.POINTER(C.POINTER(M)),C.POINTER(C.c_void_p),C.c_void_p)
class V(C.Structure): _fields_=[('f',CB),('p',C.c_void_p)]
svc,user,op,*ans=sys.argv[1:]
def conv(n,ms,rs,_):
    a=L.calloc(n,C.sizeof(R)); arr=C.cast(a,C.POINTER(R))
    for i in range(n):
        m=ms[i][0]; q=m.s in (1,2); v=ans.pop(0) if q and ans else ''
        print('   ',{1:'?hidden',2:'?',3:'!error',4:'info'}[m.s],repr(m.m.decode()),'<- answered' if q else '')
        if q: arr[i].r=L.strdup(v.encode())
    rs[0]=a; return 0
cb=CB(conv); h=C.c_void_p(); P.pam_start(svc.encode(),user.encode(),C.byref(V(cb,None)),C.byref(h)); P.pam_strerror.restype=C.c_char_p
def do(n,f):
    r=f; print(' ',n,r,P.pam_strerror(h,r).decode()); return r
if op=='auth':
    if do('authenticate',P.pam_authenticate(h,0))==0: do('acct',P.pam_acct_mgmt(h,0))
elif op=='acct': do('acct',P.pam_acct_mgmt(h,0))
elif op=='change': do('chauthtok',P.pam_chauthtok(h,0))
elif op=='expired':
    if do('authenticate',P.pam_authenticate(h,0))==0 and do('acct',P.pam_acct_mgmt(h,0))==12: do('chauthtok',P.pam_chauthtok(h,0x20))
P.pam_end(h,0)
