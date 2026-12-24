#!/usr/bin/python3 -I
"""One-line X state: active window, managed windows (minimised/maximised), mapped popups with geometry, keyboard focus."""
import ctypes as C
X = C.CDLL('libX11.so.6'); W = C.c_ulong; P = C.c_void_p
X.XOpenDisplay.restype = P; d = P(X.XOpenDisplay(None)); X.XDefaultRootWindow.restype = W; X.XDefaultRootWindow.argtypes = [P]
X.XInternAtom.restype = W; X.XInternAtom.argtypes = [P, C.c_char_p, C.c_int]; root = X.XDefaultRootWindow(d)
H = C.CFUNCTYPE(C.c_int, P, P)(lambda *_: 0); X.XSetErrorHandler(H)
class Attr(C.Structure):
    _fields_ = [('x',C.c_int),('y',C.c_int),('w',C.c_int),('h',C.c_int),('bw',C.c_int),('depth',C.c_int),('visual',P),('root',W),('cls',C.c_int),
                ('bg',C.c_int),('wg',C.c_int),('bs',C.c_int),('bpl',W),('bpx',W),('su',C.c_int),('cm',W),('mi',C.c_int),('map',C.c_int),
                ('aem',C.c_long),('yem',C.c_long),('dnp',C.c_long),('ovr',C.c_int),('scr',P)]
def prop(w, name):
    a = X.XInternAtom(d, name.encode(), 0); t = W(); f = C.c_int(); n = W(); left = W(); data = C.POINTER(C.c_ubyte)()
    X.XGetWindowProperty(d, W(w), W(a), C.c_long(0), C.c_long(4096), 0, W(0), C.byref(t), C.byref(f), C.byref(n), C.byref(left), C.byref(data))
    if not data or not n.value: return None
    if f.value == 32: return list(C.cast(data, C.POINTER(W))[:n.value])
    return bytes(data[:n.value]).split(b'\0')
def name(w):
    v = prop(w, '_NET_WM_NAME') or prop(w, 'WM_NAME'); c = prop(w, 'WM_CLASS')
    s = v[0].decode('utf-8', 'replace') if v and isinstance(v[0], bytes) else ''
    return s or '<%s>' % (c[0].decode() if c else '?')
X.XGetAtomName.restype = C.c_char_p; X.XGetAtomName.argtypes = [P, W]
act = (prop(root, '_NET_ACTIVE_WINDOW') or [0])[0]
out = []
for w in prop(root, '_NET_CLIENT_LIST') or []:
    st = [X.XGetAtomName(d, a).decode().replace('_NET_WM_STATE_', '') for a in prop(w, '_NET_WM_STATE') or []]
    ty = [X.XGetAtomName(d, a).decode() for a in prop(w, '_NET_WM_WINDOW_TYPE') or []]
    if any(t.endswith(('_DOCK', '_DESKTOP')) for t in ty): continue
    flag = '-min' * ('HIDDEN' in st) + '+max' * ('MAXIMIZED_VERT' in st) + '+full' * ('FULLSCREEN' in st)
    out.append(name(w) + flag)
r = W(); pa = W(); ch = C.POINTER(W)(); n = C.c_uint(); X.XQueryTree(d, W(root), C.byref(r), C.byref(pa), C.byref(ch), C.byref(n))
pop = []
for w in ch[:n.value]:
    a = Attr(); 
    if X.XGetWindowAttributes(d, W(w), C.byref(a)) and a.map == 2 and a.ovr and a.w > 4 and a.h > 4 and a.x > -a.w and a.y > -a.h and a.cls == 1:
        if prop(w, 'WM_CLASS') or prop(w, 'WM_NAME') or prop(w, '_NET_WM_NAME'): pop.append('%s %dx%d+%d+%d' % (name(w), a.w, a.h, a.x, a.y))
print('active=%s | windows=%s%s' % (name(act) if act else 'desktop/none', ', '.join(out) or 'none', ' | popups=' + '; '.join(pop) if pop else ''))
