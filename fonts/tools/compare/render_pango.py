#!/usr/bin/env python3
# usage: render_pango.py OUT.png "Font desc" scale "text" [antialias:none|gray] [hint:full|none|slight]
import sys, gi
gi.require_version('Pango','1.0'); gi.require_version('PangoCairo','1.0')
from gi.repository import Pango, PangoCairo
import cairo
out, desc, scale, text = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
aa = sys.argv[5] if len(sys.argv) > 5 else 'none'
hs = sys.argv[6] if len(sys.argv) > 6 else 'full'
W, H = 200, 24
surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W*scale, H*scale)
surf.set_device_scale(scale, scale)
cr = cairo.Context(surf)
cr.set_source_rgb(1,1,1); cr.paint()
fo = cairo.FontOptions()
fo.set_antialias({'none':cairo.ANTIALIAS_NONE,'gray':cairo.ANTIALIAS_GRAY,'default':cairo.ANTIALIAS_DEFAULT}[aa])
fo.set_hint_style({'full':cairo.HINT_STYLE_FULL,'none':cairo.HINT_STYLE_NONE,'slight':cairo.HINT_STYLE_SLIGHT,'default':cairo.HINT_STYLE_DEFAULT}[hs])
fo.set_hint_metrics(cairo.HINT_METRICS_ON)
layout = PangoCairo.create_layout(cr)
ctx = layout.get_context()
PangoCairo.context_set_font_options(ctx, fo)
PangoCairo.context_set_resolution(ctx, 96)
layout.context_changed()
layout.set_font_description(Pango.FontDescription.from_string(desc))
layout.set_text(text, -1)
cr.move_to(2, 2); cr.set_source_rgb(0,0,0)
PangoCairo.show_layout(cr, layout)
surf.write_to_png(out)
fm = ctx.load_font(Pango.FontDescription.from_string(desc))
print(fm.describe_with_absolute_size().to_string(), layout.get_pixel_size())
