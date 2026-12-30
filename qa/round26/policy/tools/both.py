import ctypes,ctypes.util,sys,subprocess,json,importlib.util,hashlib
def load(n):
    s=importlib.util.spec_from_file_location(n,'/usr/local/lib/paneless/security/%s.py'%n);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
H=load('logonhours')
L=ctypes.CDLL('libpam.so.0')
CB=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p)
class C(ctypes.Structure): _fields_=[('c',CB),('d',ctypes.c_void_p)]
calloc=ctypes.CDLL(None).calloc; calloc.restype=ctypes.c_void_p; calloc.argtypes=[ctypes.c_size_t]*2
def cb(n,m,r,d):
    ctypes.cast(r,ctypes.POINTER(ctypes.c_void_p))[0]=calloc(n,16); return 0
conv=C(CB(cb),None)
def acct(service,user):
    h=ctypes.c_void_p()
    assert L.pam_start(service.encode(),user.encode(),ctypes.byref(conv),ctypes.byref(h))==0
    x=L.pam_acct_mgmt(h,0); L.pam_end(h,x); return x
def rights(d):
    p=subprocess.run(['/usr/local/libexec/paneless-admintools-helper','rights-set'],input=json.dumps(d),text=True,capture_output=True); return p.returncode,(p.stdout+p.stderr).strip()[:150]
def show(w): print('%-38s'%w,{(s,u):acct(s,u) for s in('lightdm','login','sudo') for u in('mary','test','root')})
S=lambda: hashlib.md5(open('/etc/pam.d/common-account','rb').read()).hexdigest()[:8]
f=S(); show('nothing')
print(rights({'deny-logon':['user:mary']})); show('denied')
H.set_hours('mary',[0]*7); show('denied + no hours')
print(rights({'deny-logon':[]})); show('hours only'); 
print(rights({'deny-logon':['user:mary']})); H.set_hours('mary',H.ALWAYS); show('denied again, hours gone')
H.set_hours('mary',[0xFFFFFF]*6+[0xFFFFFE]); print(rights({'deny-logon':[]})); show('allowed by both (now)')
H.set_hours('mary',H.ALWAYS); show('all gone'); print('common-account as before',f==S())
