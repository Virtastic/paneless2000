#!/usr/bin/env python3
"""The two toolbar pictures of the Win2K Search pane (New, Help on searching), 16x16, taken from the
native-size reference in shell2/refs/gbg-search.png; the button face becomes transparent.
usage: make_search_icons.py <project> <out dir>"""
import os, sys
from PIL import Image
im = Image.open(os.path.join(sys.argv[1], 'shell2/refs/gbg-search.png')).convert('RGB')
for name, x, y in (('search-new', 12, 128), ('search-help', 74, 128)):
    a = im.crop((x, y, x + 16, y + 16)).convert('RGBA')
    a.putdata([(0, 0, 0, 0) if p[:3] == (212, 208, 200) else p for p in a.getdata()])
    a.save(os.path.join(sys.argv[2], name + '-16.png'))
    a.resize((32, 32), Image.NEAREST).save(os.path.join(sys.argv[2], name + '-16@2.png'))
    print(name, a.getbbox())
