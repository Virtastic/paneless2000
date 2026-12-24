"""twice.py : the pictures taken at 2x against the 1x ones doubled (a perfect 2x is every pixel as 2x2)"""
import glob, os
from PIL import Image
import numpy as np
for f in sorted(glob.glob('ours/2x-*.png')):
    n = os.path.basename(f)[3:]; a = np.array(Image.open(f).convert('RGB')).astype(int)
    if not os.path.exists('ours/' + n): print(n, a.shape, 'no 1x picture'); continue
    b = np.array(Image.open('ours/' + n).convert('RGB')).astype(int).repeat(2, 0).repeat(2, 1)
    if a.shape != b.shape: print(n, 'size', a.shape[1::-1], 'doubled', b.shape[1::-1]); continue
    d = np.abs(a - b).max(2) > 8; print(n, int(d.sum()), 'px differ')
    H, W = d.shape; g = {}                     # places: 40 px squares, joined to their neighbours
    for y in range(0, H, 40):
        for x in range(0, W, 40):
            c = int(d[y:y + 40, x:x + 40].sum())
            if c: g[y // 40, x // 40] = c
    while g:
        todo, part = [next(iter(g))], []
        while todo:
            q = todo.pop()
            if q in g: part.append((q, g.pop(q))); todo += [(q[0] + i, q[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        ys, xs = [p[0][0] for p in part], [p[0][1] for p in part]
        print('    ', sum(p[1] for p in part), 'at', (min(xs) * 40, min(ys) * 40, max(xs) * 40 + 40, max(ys) * 40 + 40))
