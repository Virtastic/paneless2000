"""resolve.py FOLDER: settles the conflicts in FOLDER/{nm_backend,netconns,netprops,netconwiz}.py, made by
git merge-file -L telephony -L tree -L vpn TELEPHONY TREE VPN ; stops if vpn has changed one of the places since 2026-12-27 17:19"""
import re,sys,os
d=sys.argv[1]
def fix(name, picks):
    p=os.path.join(d,name); s=open(p).read(); n=iter(picks)
    s=re.sub(r'<<<<<<< telephony\n(.*?)=======\n(.*?)>>>>>>> vpn\n', lambda m: next(n)(m[1],m[2]), s, flags=re.S)
    assert '<<<<<<<' not in s and next(n,None) is None; compile(s,name,'exec'); open(p,'w').write(s)
def sub(a,b):
    def f(m,v):
        assert a in v,(a,v); return v.replace(a,b,1)
    return f
both=lambda m,v:m+v
fix('nm_backend.py',[sub("service.endswith('.pptp')","service.endswith(('.pptp', '.Dialup'))")])
fix('netconns.py',[both,both,sub("('vpn', 'pppoe')","('vpn', 'pppoe', 'dialup')"),
 lambda m,v:v[:v.index('        self.call(PATH')]+m,
 lambda m,v:"""            words = dict(self.password) if isinstance(self.password, dict) else {'password': self.password} if self.password or not self.more else {}
            s = {'secrets': V('a{ss}', dict(self.more, **words))} if setting == 'vpn' else {'password': V('s', self.password)}
"""])
fix('netprops.py',[sub("if c.kind == 'vpn'","if c.kind == 'dialup' or c.kind == 'vpn'"),sub("(self.c.kind == 'pppoe')","(self.c.kind in ('pppoe', 'dialup'))")])
fix('netconwiz.py',[lambda m,v:v+"        if n == 'phone':\n            return dialup.wizard_ready(self)\n",sub("{'vpn'","{'dialup': 'phone', 'vpn'"),
 sub("        if k == 'pppoe'","        if k == 'dialup':\n            s = dialup.wizard_profile(self, name, uuid, all_)\n        elif k == 'pppoe'")])
