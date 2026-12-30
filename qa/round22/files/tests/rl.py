import json,os,subprocess,time,glob,signal
H='/usr/local/libexec/paneless-efs-helper'; U='/var/lib/paneless/efs/users/1000.json'
pol=json.load(open(U))['policies'][0]; key=open(glob.glob('/var/lib/paneless/efs/work/1000/key-%s/recovery.key'%pol)[0],'rb').read()
key=key.hex() if len(key)==32 else key.decode().strip()
req=json.dumps({'do':'relink','policies':{pol:key},'password':'files-102'})
env=dict(os.environ,PKEXEC_UID='1000')
def lock(): return subprocess.run(['fscrypt','lock','/var/lib/paneless/efs/work/1000/key-'+pol,'--all-users','--quiet'],capture_output=True).returncode
def go(kill=None):
    p=subprocess.Popen([H],stdin=subprocess.PIPE,stderr=subprocess.PIPE,env=env,text=True,start_new_session=True)
    p.stdin.write(req); p.stdin.close()
    if kill is None: e=p.stderr.read(); return p.wait(),e.strip()
    time.sleep(kill)
    try: os.killpg(p.pid,signal.SIGKILL)
    except ProcessLookupError: pass
    return p.wait()
def state():
    a=json.load(open(U)); pr=sorted(os.listdir('/.fscrypt/protectors')); return a['login'] in pr, len(pr), len(os.listdir('/var/lib/paneless/efs/old')), len(set(__import__('re').findall(rb'[0-9a-f]{16}',open('/.fscrypt/policies/'+pol,'rb').read())))
os.makedirs('/var/lib/paneless/efs/old',exist_ok=True); print('lock',lock()); t=time.time(); print(go(), 'whole run', round(time.time()-t,2), state())
n=time.time()-t
bad=0
for i in range(14):
    k=n*(0.05+0.068*i); lock(); r=go(k); s=state(); g=go(); s2=state(); print(round(k,2), r, s, '->', g, s2)
