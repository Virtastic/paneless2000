import sys,re
A='/tmp/paneless-scratch/apt/'
F='/tmp/paneless-scratch/tf/full/var/lib/dpkg/status'
pk={};prov={}
for comp in ['main','universe']:
    for blk in open(A+comp).read().split('\n\n'):
        m=re.search(r'^Package: (\S+)',blk,re.M)
        if not m: continue
        f=lambda k:(re.search(r'^%s: (.*)'%k,blk,re.M) or [None,''])[1]
        a=f('Architecture')
        if a not in ('amd64','all'): continue
        n=m.group(1)
        pk[n]=dict(dep=f('Depends')+(', '+f('Pre-Depends') if f('Pre-Depends') else ''),fn=f('Filename'),ver=f('Version'),ma=f('Multi-Arch'))
        for p in f('Provides').split(','):
            p=p.strip().split(' ')[0]
            if p: prov.setdefault(p,[]).append(n)
inst=set()
for blk in open(F).read().split('\n\n'):
    m=re.search(r'^Package: (\S+)',blk,re.M)
    if m and re.search(r'^Status: install ok installed',blk,re.M):
        inst.add(m.group(1))
        for p in (re.search(r'^Provides: (.*)',blk,re.M) or [None,''])[1].split(','):
            p=p.strip().split(' ')[0]
            if p: inst.add(p)
want=[w for a in sys.argv[1:] for w in a.split()]
need=[];seen=set()
def sat(alt):
    return any(a in inst or a in seen for a in alt)
def add(n):
    if n in seen or n in inst: return
    if n not in pk:
        if n in prov: n=prov[n][0]
        else: print('MISSING',n,file=sys.stderr); return
        if n in seen or n in inst: return
    seen.add(n); need.append(n)
    for d in pk[n]['dep'].split(','):
        d=d.strip()
        if not d: continue
        alts=[re.sub(r'[ (\[].*','',x.strip()).split(':')[0] for x in d.split('|')]
        if sat(alts): continue
        add(alts[0])
for w in want: add(w)
for n in need: print(pk[n]['fn'])
