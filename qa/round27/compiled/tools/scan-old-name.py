import os,re,sys
R=sys.argv[1]; P=re.compile(rb'm\0?e\0?n\0?t\0?2\0?k',re.I)
for a,ds,fs in os.walk(R):
    for f in fs:
        p=a+'/'+f
        if os.path.islink(p) or not os.path.isfile(p): continue
        try: b=open(p,'rb').read()
        except OSError: continue
        m=P.search(b)
        if m: print(p[len(R)+1:], repr(b[max(0,m.start()-30):m.end()+30])[:130])
