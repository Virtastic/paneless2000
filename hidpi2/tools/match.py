import sys, gi
gi.require_version('GdkPixbuf','2.0')
from gi.repository import GdkPixbuf
shot=GdkPixbuf.Pixbuf.new_from_file(sys.argv[1]); ic=GdkPixbuf.Pixbuf.new_from_file(sys.argv[2])
k=int(sys.argv[3]); x0,y0,x1,y1=map(int,sys.argv[4:8])
ic=ic.scale_simple(ic.get_width()*k, ic.get_height()*k, GdkPixbuf.InterpType.NEAREST)
sd=shot.get_pixels(); sr=shot.get_rowstride(); sn=shot.get_n_channels()
idd=ic.get_pixels(); ir=ic.get_rowstride(); iN=ic.get_n_channels()
W,H=ic.get_width(), ic.get_height()
opq=[(x,y,tuple(idd[y*ir+x*iN:y*ir+x*iN+3])) for y in range(H) for x in range(W) if iN<4 or idd[y*ir+x*iN+3]==255]
best=None
for oy in range(y0,y1):
  for ox in range(x0,x1):
    bad=0
    for x,y,c in opq:
      o=(oy+y)*sr+(ox+x)*sn
      if tuple(sd[o:o+3])!=c:
        bad+=1
        if best and bad>=best[0]: break
    if best is None or bad<best[0]: best=(bad,ox,oy)
print("mismatching opaque px: %d of %d at %d,%d"%(best[0],len(opq),best[1],best[2]))
