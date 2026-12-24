# GDI-like renderer: FreeType mono, per-glyph hinted/bitmap advances, no kerning.
import freetype, sys
from PIL import Image
def render(fontpath, ppem, text, flags_extra=0, adv_mode='ft'):
    f=freetype.Face(fontpath); f.set_pixel_sizes(0,ppem)
    W=ppem*len(text)+20; H=ppem*2+4
    im=Image.new('L',(W,H),255); px=im.load()
    pen=2; base=ppem+2
    upm=f.units_per_EM
    for ch in text:
        f.load_char(ch, freetype.FT_LOAD_RENDER|freetype.FT_LOAD_TARGET_MONO|flags_extra)
        g=f.glyph; b=g.bitmap
        for y in range(b.rows):
            for x in range(b.width):
                if b.buffer[y*b.pitch + x//8] & (0x80>>(x%8)):
                    X=pen+g.bitmap_left+x; Y=base-g.bitmap_top+y
                    if 0<=X<W and 0<=Y<H: px[X,Y]=0
        if adv_mode=='ft': pen+= (g.advance.x+32)>>6
        else:
            f2=freetype.Face(fontpath); f2.load_char(ch, freetype.FT_LOAD_NO_SCALE)
            pen+= round(f2.glyph.advance.x*ppem/upm)
    return im
if __name__=='__main__':
    out, path, ppem, text = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    mode = sys.argv[5] if len(sys.argv)>5 else 'ft'
    render(path, ppem, text, 0, mode).save(out)
