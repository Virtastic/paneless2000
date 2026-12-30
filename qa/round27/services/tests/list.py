import sys; sys.path.insert(0,'/usr/local/lib/paneless/admintools')
import systemd, collections
l=systemd.list_services(); v=[s for s in l if systemd.shown(s)]
print('all',len(l),'shown',len(v))
for s in v: print('|'.join([s.display,s.name,s.description[:70],s.status,s.startup,s.logon,s.unit]))
c=collections.Counter(s.display for s in l); print('twice',[k for k in c if c[k]>1])
print('no row',[s.unit for s in l if not systemd.svcnames.lookup(s.unit)])
