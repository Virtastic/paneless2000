import sys, gi
gi.require_version('GdkPixbuf','2.0')
from gi.repository import GdkPixbuf
f=sys.argv[1]; x0=int(sys.argv[2]); y0=int(sys.argv[3]); y1=int(sys.argv[4])
pb=GdkPixbuf.Pixbuf.new_from_file(f); W=pb.get_width(); H=pb.get_height()
d=pb.get_pixels(); rs=pb.get_rowstride(); n=pb.get_n_channels()
def px(x,y): o=y*rs+x*n; return tuple(d[o:o+3])
bg=px(x0,y0)
prev=None
for x in range(x0,W):
  col=[px(x,y) for y in range(y0,y1)]
  nb=[p for p in col if p!=bg]
  k=(len(nb)>0, nb[0] if len(nb)==len(col) else 'mixed' if nb else None)
  if k!=prev: print(x, len(nb), k[1]); prev=k
