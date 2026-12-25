# what each handler finds, by name (run as the user): the original program's handlers, or ours
import sys, threading
sys.path.insert(0, sys.argv[1])
import cleanmgr, st_common as st
v = [x for x in st.volumes() if x.letter == 'C'][0]
for h in cleanmgr.handlers():
    h.scan(v, threading.Event()); print(h.key, st.fmt_kb(h.size), len(h.files), hash(tuple(sorted(h.files))) if 0 else '', *[f for f in h.files if h.key != 'tif'][:12])
