import sys, gi
gi.require_version('Pango','1.0'); gi.require_version('PangoCairo','1.0')
from gi.repository import Pango, PangoCairo
import cairo
out=sys.argv[1]; cfgname=sys.argv[2]
rows=[("Tahoma 8","Tahoma 8: My Computer  OK  Cancel  Apply  12:12 PM"),("Tahoma Bold 8","Tahoma Bold 8: System Properties  Start"),
      ("Tahoma 9","Tahoma 9: The quick brown fox"),("Tahoma 10","Tahoma 10: The quick brown fox"),("Tahoma 12","Tahoma 12: The quick brown fox"),
      ("Tahoma 14","Tahoma 14 (>=17px: Win2K standard smoothing)"),("Liberation Sans 8","Arial 8 -> Liberation Sans: The quick brown fox"),
      ("Liberation Serif 10","Times New Roman 10 -> Liberation Serif"),("DejaVu Sans Mono 9","Monospace 9: C:\\WINNT\\system32>dir")]
S=2; W,H=520,24*len(rows)+30
surf=cairo.ImageSurface(cairo.FORMAT_RGB24,W*S,H*S); surf.set_device_scale(S,S)
cr=cairo.Context(surf); cr.set_source_rgb(0.831,0.816,0.784); cr.paint()
fo=cairo.FontOptions(); fo.set_antialias(cairo.ANTIALIAS_GRAY); fo.set_hint_style(cairo.HINT_STYLE_FULL); fo.set_hint_metrics(cairo.HINT_METRICS_ON); fo.set_subpixel_order(cairo.SUBPIXEL_ORDER_DEFAULT)
y=4
lay=PangoCairo.create_layout(cr); ctx=lay.get_context(); PangoCairo.context_set_font_options(ctx,fo); PangoCairo.context_set_resolution(ctx,96); lay.context_changed()
lay.set_font_description(Pango.FontDescription.from_string("Tahoma Bold 8")); lay.set_text(f"GTK scale 2, xsettings AA on + PANELESS fontconfig ({cfgname})",-1)
cr.move_to(4,y); cr.set_source_rgb(0,0,0.5); PangoCairo.show_layout(cr,lay); y+=22
for d,t in rows:
    lay.set_font_description(Pango.FontDescription.from_string(d)); lay.set_text(t,-1)
    cr.move_to(4,y); cr.set_source_rgb(0,0,0); PangoCairo.show_layout(cr,lay); y+=lay.get_pixel_size()[1]+6
surf.write_to_png(out)
