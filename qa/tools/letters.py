"""Lists menu and dialog texts of ours whose underlined letter differs from every original file. Run in the project folder; a hit is a hint,
not a fault: check with menus.py that the text comes from the same original window."""
import re,subprocess,sys,glob,collections
orig=collections.defaultdict(collections.Counter)
for f in ["whatsthis/src/exp/shell32.dll","/var/tmp/paneless-oesweep/cd/shdoclc.dll"]+glob.glob("whatsthis/src/exp/*.dll")+glob.glob("whatsthis/src/exp/*.cpl"):
    try: t=subprocess.run(["strings","-el","-n","3",f],capture_output=True,text=True).stdout
    except Exception: continue
    for l in set(t.splitlines()):
        for l in l.split("\t")[:1]:
            for k in (0,1):                 # string tables put one length character in front
                s=l[k:]
                if "&" in s and len(s)<60: orig[s.replace("&","").strip().lower()][(s.strip(),f.split("/")[-1])]+=1
src={"desk":"deskmenu/rootfs/usr/local/lib/paneless/deskmenu/paneless-deskmenu-module.c"}
seen=set()
def cmp(where,lab):
    k=lab.replace("&","").strip().lower()
    if (where,lab) in seen or k not in orig: return
    seen.add((where,lab)); o={s for s,f in orig[k]}
    if not any(s.lower()==lab.lower() for s in o): print("%-12s ours %-34s real %s"%(where,lab,sorted({(s,f) for s,f in orig[k]})[:4]))
for m in re.finditer(r'(?:item|sub|check) \(\w+, "([^"]+)"',open(src["desk"]).read()): cmp("desktop",m.group(1))
G=[p for d in ("shell2","shell3","sweep","filedlg","cpl2","cplreal","appsreal","toolsreal","admintools","systools","network","everyday","security","tray","taskbar","fidelity4","linuxapps","accessories2","accessories","popups","keys") for e in ("py","c") for p in glob.glob(d+"/rootfs/**/*."+e,recursive=True)]
for f in G:
    t=open(f,errors="replace").read()
    for m in re.finditer(r'''['"]([^'"\n]*_[A-Za-z][^'"\n]*)['"]''',t):
        s=m.group(1)
        if re.match(r"^[A-Z_][A-Za-z_ .,'()/&]*$",s) and s.count("_")==1: cmp(f.split("/")[-1],s.replace("_","&"))
    for m in re.finditer(r'"([^"\n]*&[A-Za-z][^"\n]*)"',t):
        if f.endswith(".c"): cmp(f.split("/")[-1],m.group(1))
