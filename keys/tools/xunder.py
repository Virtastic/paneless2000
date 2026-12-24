"""which mapped top-level X windows cover a point, top first, with their input shape: xunder.py X Y"""
import ctypes as C, sys
X=C.CDLL('libX11.so.6'); E=C.CDLL('libXext.so.6')
X.XOpenDisplay.restype=C.c_void_p; X.XDefaultRootWindow.argtypes=[C.c_void_p]; X.XDefaultRootWindow.restype=C.c_ulong
class A(C.Structure): _fields_=[('x',C.c_int),('y',C.c_int),('w',C.c_int),('h',C.c_int),('bw',C.c_int),('depth',C.c_int),('visual',C.c_void_p),('root',C.c_ulong),('cls',C.c_int),('r',C.c_byte*200)]
class R(C.Structure): _fields_=[('x',C.c_short),('y',C.c_short),('w',C.c_ushort),('h',C.c_ushort)]
d=C.c_void_p(X.XOpenDisplay(None)); root=X.XDefaultRootWindow(d); px,py=map(int,sys.argv[1:3])
X.XSetErrorHandler(C.CFUNCTYPE(C.c_int,C.c_void_p,C.c_void_p)(lambda *a:0)) if False else None
E.XShapeGetRectangles.restype=C.POINTER(R)
def kids(w):
    r,p=C.c_ulong(),C.c_ulong(); l=C.POINTER(C.c_ulong)(); n=C.c_uint()
    X.XQueryTree(d,C.c_ulong(w),C.byref(r),C.byref(p),C.byref(l),C.byref(n)); return [l[i] for i in range(n.value)]
def name(w,dep=0):
    s=C.c_char_p()
    if X.XFetchName(d,C.c_ulong(w),C.byref(s)) and s.value: return s.value.decode('utf8','replace')
    for k in kids(w) if dep<3 else []:
        n=name(k,dep+1)
        if n: return n
    return ''
for w in reversed(kids(root)):
    a=A(); X.XGetWindowAttributes(d,C.c_ulong(w),C.byref(a))
    ms=C.cast(C.addressof(a)+92,C.POINTER(C.c_int))[0]
    if not (a.x<=px<a.x+a.w and a.y<=py<a.y+a.h): continue
    n=C.c_int(); o=C.c_int(); r=E.XShapeGetRectangles(d,C.c_ulong(w),2,C.byref(n),C.byref(o)); m=C.c_int(); b=E.XShapeGetRectangles(d,C.c_ulong(w),0,C.byref(m),C.byref(o))
    print(hex(w),name(w) or '-','%dx%d+%d+%d'%(a.w,a.h,a.x,a.y),'InputOnly' if a.cls==2 else '','map=%d'%ms,'input',[(r[i].x,r[i].y,r[i].w,r[i].h) for i in range(min(n.value,4))],'bounding',m.value,[(b[i].x,b[i].y,b[i].w,b[i].h) for i in range(min(m.value,2))])
