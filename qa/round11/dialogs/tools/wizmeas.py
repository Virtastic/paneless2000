"""wizmeas.py OURS...: first page of the Add Printer Wizard, the two real pictures together.
Texts and buttons: every pixel right of the picture against the Resource Kit GIF, ours brought to its few colours first.
Picture at the left: against the digi.com JPEG, both averaged over 8x8 (JPEG blurs the checkerboard): greatest and mean distance."""
import sys
import numpy as np
from PIL import Image
R = '../../../shellfolders/refs/'
A = lambda p: np.asarray(Image.open(p).convert('RGB')).astype(int)[:385, :503]
rk, digi = A(R + 'reskit-add-printer-welcome.gif'), A(R + 'digi-addprinter-1-welcome.jpg')
pal = np.array(sorted({tuple(v) for v in rk[22:, 167:].reshape(-1, 3)})); print('colours of the reference:', [tuple(int(x) for x in v) for v in pal])
MAP = {(64, 64, 64): (0, 0, 0), (212, 208, 200): (192, 192, 192)}
for f in sys.argv[1:]:
    a = A(f); m = a.copy()
    for k, v in MAP.items():
        m[(a == k).all(2)] = v
    d = (m != rk).any(2); d[:22] = False; d[:, :167] = False
    ys, xs = np.nonzero(d)
    b = lambda i: i[22:22 + 312, 3:3 + 160].reshape(39, 8, 20, 8, 3).mean((1, 3))
    t = np.abs(b(a) - b(digi)).max(2)
    print(f, 'texts and buttons differ:', int(d.sum()), (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1) if d.any() else '', '| picture, 8x8 means: greatest %.0f, mean %.1f of 255' % (t.max(), t.mean()))
    from collections import Counter
    print('   ', Counter((tuple(int(v) for v in m[y, x]), tuple(int(v) for v in rk[y, x])) for y, x in zip(ys, xs)).most_common(4))
