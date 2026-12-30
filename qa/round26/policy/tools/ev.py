import sys,subprocess,json,time,collections
sys.path[:0]=['/usr/local/lib/paneless/admintools','/usr/lib/paneless','/usr/local/lib/paneless']
H='/usr/local/libexec/paneless-audit-helper'
def cat(v): 
    p=subprocess.run([H],input=json.dumps({'do':'category','values':v}),text=True,capture_output=True); print('set',v,p.returncode,p.stderr[-150:])
import snap_events as E
def look(since,what):
    c=collections.Counter(); ex={}
    for ev in E.Reader('sec',since=since):
        c[ev.event]+=1; ex.setdefault(ev.event,ev.message)
    print(what,dict(c)); return ex
t0=time.time()
time.sleep(1); cat({'Detailed Tracking':1,'Policy Change':3,'Account Logon':3}); time.sleep(3)
subprocess.run(['/usr/bin/id'],stdout=subprocess.DEVNULL); time.sleep(3)
ex=look(t0,'tracking on'); print(repr(ex.get('592'))); print(repr(ex.get('612'))[:150])
cat({'Detailed Tracking':0,'Policy Change':0,'Account Logon':0}); time.sleep(2); t1=time.time()+1; time.sleep(2)
subprocess.run(['/usr/bin/id'],stdout=subprocess.DEVNULL); time.sleep(2); look(t1,'off again')
look(0,'whole log'); print('sys',sum(1 for _ in E.Reader('sys',since=t0)))
