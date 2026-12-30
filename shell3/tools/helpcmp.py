"""helpcmp.py SCREENSHOT: cuts the Help window out of a harness picture and puts it next to the real one"""
import os, sys
from PIL import Image, ImageDraw
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
R = Image.open('../qa/round4/refs/gbg_system_features_help_win2000pro.png').convert('RGB'); im = Image.open(sys.argv[1]).convert('RGB')
bg = im.getpixel((5, 5)); m = im.height // 2; xs = [i for i in range(im.width) if im.getpixel((i, m)) != bg]
ys = [j for j in range(im.height) if im.getpixel((xs[0] + 200, j)) != bg]; o = im.crop((xs[0], ys[0], xs[-1] + 1, ys[-1] + 1)); print('ours', o.size, 'real', R.size)
c = Image.new('RGB', (R.width + o.width + 30, max(R.height, o.height) + 24), 'white'); d = ImageDraw.Draw(c)
d.text((8, 6), 'real Windows 2000 (guidebookgallery.org)', 0); d.text((R.width + 30, 6), 'PANELESS', 0); c.paste(R, (0, 24)); c.paste(o, (R.width + 30, 24)); c.save('compare/compare-help-contents.png')
