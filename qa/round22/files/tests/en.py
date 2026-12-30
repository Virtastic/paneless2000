import json,os,subprocess,time,glob,signal,sys
H='/usr/local/libexec/paneless-efs-helper'; U='/var/lib/paneless/efs/users/1001.json'
env=dict(os.environ,PKEXEC_UID='1001')
def go(kill=None,pw='anna-102'):
    p=subprocess.Popen([H],stdin=subprocess.PIPE,stderr=subprocess.PIPE,env=env,text=True,start_new_session=True)
    p.stdin.write(json.dumps({'do':'enroll','password':pw})); p.stdin.close()
    if kill is None: e=p.stderr.read(); return p.wait(),e.strip()[-160:]
    time.sleep(kill)
    try: os.killpg(p.pid,signal.SIGKILL)
    except ProcessLookupError: pass
    return p.wait()
print(go(pw='nonsense'))
for i in range(12):
    r=go(0.2+0.25*i); print(round(0.2+0.25*i,2), r, os.path.exists(U), len(os.listdir('/.fscrypt/protectors')), len(os.listdir('/.fscrypt/policies')))
    if os.path.exists(U): os.unlink(U)
print(go(), json.load(open(U)))
