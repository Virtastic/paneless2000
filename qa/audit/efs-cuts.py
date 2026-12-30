import json,os,subprocess,time,glob,signal,sys,secrets,random
H='/usr/local/libexec/paneless-efs-helper'
PW=secrets.token_hex(8)+'Aa1'
subprocess.run(['userdel','-r','u31'],capture_output=True)
subprocess.run(['useradd','-m','-s','/bin/bash','u31'],check=True); subprocess.run(['chpasswd'],input='u31:'+PW,text=True,check=True)
import pwd; uid=pwd.getpwnam('u31').pw_uid
U='/var/lib/paneless/efs/users/%d.json'%uid; WK='/var/lib/paneless/efs/work/%d'%uid
env=dict(os.environ,PKEXEC_UID=str(uid))
def go(kill=None,pw=PW):
    p=subprocess.Popen([H],stdin=subprocess.PIPE,stderr=subprocess.PIPE,env=env,text=True,start_new_session=True)
    p.stdin.write(json.dumps({'do':'enroll','password':pw})); p.stdin.close()
    if kill is None: e=p.stderr.read(); return p.wait(),e.strip()[-200:]
    time.sleep(kill)
    try: os.killpg(p.pid,signal.SIGKILL)
    except ProcessLookupError: pass
    return p.wait()
subprocess.run("openssl req -x509 -newkey rsa:2048 -nodes -keyout /root/ra.key -out /root/ra.pem -days 30 -subj /CN=Administrator -addext extendedKeyUsage=1.3.6.1.4.1.311.10.3.4.1 2>/dev/null",shell=True)
p=subprocess.run([H],input=json.dumps({'do':'agent-add','agent':open('/root/ra.pem').read()}),env=env,text=True,capture_output=True); print('agent',p.returncode,p.stderr)
print('wrong password',go(pw='nonsense'))
t=time.time(); 
cut=0
for i in range(14):
    if go(random.uniform(.05,2.2))!=0: cut+=1
    if os.path.exists(U) and json.load(open(U)).get('policies'): break
print('cut off',cut,'times'); print('then',go())
print(json.load(open(U)).get('policies'), os.listdir('/var/lib/paneless/efs/new'), os.listdir(WK))
subprocess.run('ls -la %s %s/key-*; stat -c "%%U %%a %%n" /var/lib/paneless/efs/*'%(WK,WK),shell=True)
pol=json.load(open(U))['policies'][0]
sh=lambda c: subprocess.run(['runuser','-u','u31','--','sh','-c',c],capture_output=True,text=True)
print(sh('cat %s/key-%s/recovery.key | wc -c'%(WK,pol)))
print(subprocess.run(['fscrypt','status','%s/key-%s'%(WK,pol)],capture_output=True,text=True).stdout)
subprocess.run(['userdel','-r','u31'],capture_output=True)
