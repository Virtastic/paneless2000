import multiprocessing as _m; _m.set_start_method("fork")
import importlib.machinery, importlib.util, os, sys, shutil, types, subprocess, multiprocessing, ctypes, time
H=sys.argv[1]
def load():
    l=importlib.machinery.SourceFileLoader('efsh',H); s=importlib.util.spec_from_loader('efsh',l); m=importlib.util.module_from_spec(s); l.exec_module(m); return m
sys.dont_write_bytecode=True
W='/run/efstest'
me=1000
libc=ctypes.CDLL(None,use_errno=True)
def attacker(work,victim,stop):
    os.setgid(1000); os.setuid(1000)
    while not stop.is_set():
        try: names=os.listdir(work)
        except OSError: continue
        for n in names:
            if n.startswith('key-') and not os.path.islink(work+'/'+n):
                try: os.getxattr(work+'/'+n,'user.policy')
                except OSError: continue
                l=work+'/lnk'
                try: os.symlink(victim,l)
                except FileExistsError: pass
                libc.renameat2(-100,l.encode(),-100,(work+'/'+n).encode(),2)
                return
wins=0
N=30
for i in range(N):
    shutil.rmtree(W,ignore_errors=True)
    m=load(); m.BASE=W+'/efs'; m.META=W+'/meta'
    for d in ('efs/recovery','efs/users','efs/work','meta/policies','meta/protectors','victim'): os.makedirs(W+'/'+d)
    m.wrap=lambda raw,a:b'x'*300
    m.protector=lambda *a,**k:'a'*16
    m.logins=lambda n:['b'*16]
    m.add_login=lambda *a:None
    m.counted=lambda u:None; m.autologon=lambda:None
    def fs(*a,key=None,text=''):
        if a[0]=='metadata': open(W+'/meta/policies/'+os.urandom(16).hex(),'w').close()
        elif a[0]=='encrypt':
            os.setxattr(a[1],'user.policy',b'1'); subprocess.run(['/bin/true'])   # policy set, then the process ends
    m.fscrypt=fs
    os.makedirs(W+'/efs/work/%d'%me); os.chown(W+'/efs/work/%d'%me,me,me)
    st=multiprocessing.Event(); p=multiprocessing.Process(target=attacker,args=(W+'/efs/work/%d'%me,W+'/victim',st)); p.start(); time.sleep(.05)
    os.chown(W+'/victim',0,0); os.chmod(W+'/victim',0o755); u=types.SimpleNamespace(pw_uid=me,pw_gid=me,pw_name='x')
    m.new_policy(u,{},'pw',[])
    st.set(); p.join()
    if os.listdir(W+'/victim')==['recovery.key']: wins+=1
print('file landed in the victim folder: %d of %d'%(wins,N), os.stat(W+'/victim/recovery.key') if wins and os.path.exists(W+'/victim/recovery.key') else '')
shutil.rmtree(W,ignore_errors=True)
