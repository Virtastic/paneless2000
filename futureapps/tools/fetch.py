#!/usr/bin/python3 -I
"""fetch.py GROUP pkg... : resolve against the image's dpkg status, download from archive.ubuntu.com, check SHA256, extract to fa/pk/GROUP"""
import re, sys, os, subprocess, hashlib, urllib.request
S='/tmp/paneless-scratch'; FA=S+'/fa'
def load(f):
    d={}
    for p in open(f,errors='replace').read().split('\n\n'):
        m=re.match(r'Package: (.*)',p)
        if m: d.setdefault(m.group(1),p)
    return d
def g(p,k):
    m=re.search(rf'^{k}: (.*)',p,re.M); return m.group(1) if m else ''
pk={}
for c in ('main','universe','multiverse'):
    for k,v in load(f'{S}/apt/{c}').items(): pk.setdefault(k,v)
inst=set(); prov=set()
for k,p in load(S+'/la/layer/var/lib/dpkg/status').items():
    if 'install ok installed' in p:
        inst.add(k); prov|={x.split()[0] for x in g(p,'Provides').split(', ') if x}
provby={}
for k,p in pk.items():
    for x in g(p,'Provides').split(', '):
        if x: provby.setdefault(x.split()[0].split(':')[0],[]).append(k)
dry='-n' in sys.argv; args=[a for a in sys.argv[1:] if a!='-n']; group=args[0]
todo=list(args[1:]); want=[]
while todo:
    n=todo.pop(0).split(':')[0]
    if n in inst or n in prov or n in want: continue
    if n not in pk:
        c=provby.get(n)
        if not c: print('  ??',n); continue
        if any(x in want or x in inst for x in c): continue
        n=c[0]
        if n in want: continue
    want.append(n)
    for k in ('Pre-Depends','Depends'):
        for dep in g(pk[n],k).split(', '):
            if not dep: continue
            alts=[a.split()[0].split(':')[0] for a in dep.split(' | ')]
            if any(a in inst or a in prov or a in want for a in alts): continue
            todo.append(alts[0])
tot=sum(int(g(pk[n],'Size')) for n in want); ti=sum(int(g(pk[n],'Installed-Size') or 0) for n in want)
print(group,len(want),'packages',tot//1000,'kB download',ti//1000,'MB installed'); print(' '.join(want))
if dry: sys.exit()
out=f'{FA}/pk/{group}'; os.makedirs(out,exist_ok=True)
for n in want:
    fn=g(pk[n],'Filename'); f=f'{FA}/debs/'+os.path.basename(fn)
    if not os.path.exists(f):
        urllib.request.urlretrieve('http://archive.ubuntu.com/ubuntu/'+fn,f+'.part'); os.rename(f+'.part',f)
    if hashlib.sha256(open(f,'rb').read()).hexdigest()!=g(pk[n],'SHA256'): print('BAD HASH',n); os.unlink(f); continue
    m=[x for x in subprocess.run(['ar','t',f],capture_output=True,text=True).stdout.split() if x.startswith('data.tar')][0]
    p1=subprocess.Popen(['ar','p',f,m],stdout=subprocess.PIPE)
    subprocess.run(['bsdtar','-x','-f','-','-C',out],stdin=p1.stdout,check=True)
print('ok')
