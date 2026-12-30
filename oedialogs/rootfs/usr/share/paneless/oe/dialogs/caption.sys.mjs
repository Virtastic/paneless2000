// Windows 2000 caption buttons for Thunderbird dialogs: no Minimize/Maximize, and "?" where the original dialog has it.
// The window manager (patched marco, see helpbtn/) decides by _MOTIF_WM_HINTS functions and _NET_WM_CONTEXT_HELP in WM_PROTOCOLS;
// Gecko has no way to set those, so they are set through the GDK that Thunderbird already uses. Nothing happens outside X11.
const { ctypes } = ChromeUtils.importESModule("resource://gre/modules/ctypes.sys.mjs");
let L = null;
function libs() {
  if (L) return L;
  const gdk = ctypes.open("libgdk-3.so.0"), x = ctypes.open("libX11.so.6"), p = ctypes.voidptr_t, C = ctypes.default_abi, ul = ctypes.unsigned_long, i = ctypes.int;
  L = {
    top: gdk.declare("gdk_window_get_toplevel", C, p, p), func: gdk.declare("gdk_window_set_functions", C, ctypes.void_t, p, i),
    disp: gdk.declare("gdk_window_get_display", C, p, p), xdisp: gdk.declare("gdk_x11_display_get_xdisplay", C, p, p), xid: gdk.declare("gdk_x11_window_get_xid", C, ul, p),
    push: gdk.declare("gdk_x11_display_error_trap_push", C, ctypes.void_t, p), pop: gdk.declare("gdk_x11_display_error_trap_pop_ignored", C, ctypes.void_t, p),
    atom: x.declare("XInternAtom", C, ul, p, ctypes.char.ptr, i),
    getp: x.declare("XGetWMProtocols", C, i, p, ul, ul.ptr.ptr, i.ptr), setp: x.declare("XSetWMProtocols", C, i, p, ul, ul.ptr, i), free: x.declare("XFree", C, i, p),
    prop: x.declare("XGetWindowProperty", C, i, p, ul, ul, ctypes.long, ctypes.long, i, ul, ul.ptr, i.ptr, ul.ptr, ul.ptr, p.ptr), ul, i, p,
  };
  return L;
}
function handle(win) {
  const h = win.docShell.treeOwner.QueryInterface(Ci.nsIInterfaceRequestor).getInterface(Ci.nsIBaseWindow).nativeHandle;
  if (!/^0x[0-9a-f]{4,}$/i.test(h || "")) return null;
  const l = libs(), g = l.top(l.p(ctypes.UInt64(h)));
  return g.isNull() ? null : g;
}
/** o.help: show "?" (onhelp is called when it is clicked) */
export function caption(win, o = {}) {
  if (win.windowUtils && Services.env.get("WAYLAND_DISPLAY") && !Services.env.get("DISPLAY")) return false;
  if (win.browsingContext?.topChromeWindow != win) return false;                    // a page inside another window: that window keeps its buttons
  const g = handle(win); if (!g) return false;
  const l = libs(); l.func(g, 4 | 32 | (o.resizable ? 2 : 0));                    // GDK_FUNC_MOVE | GDK_FUNC_CLOSE
  if (!o.help) return true;
  const gd = l.disp(g), d = l.xdisp(gd), id = l.xid(g), arr = l.ul.ptr(), n = l.i(0);
  l.push(gd);
  try {
    const help = l.atom(d, "_NET_WM_CONTEXT_HELP", 0), list = [];
    if (l.getp(d, id, arr.address(), n.address())) { const a = ctypes.cast(arr, l.ul.array(n.value).ptr).contents; for (let k = 0; k < n.value; k++) list.push(a[k]); l.free(ctypes.cast(arr, l.p)); }
    if (!list.some(v => String(v) == String(help))) { list.push(help); const b = l.ul.array(list.length)(list); l.setp(d, id, b.addressOfElement(0), list.length); }
  } finally { l.pop(gd); }
  if (o.onhelp) {
    const at = l.atom(d, "_PANELESS_CONTEXT_HELP", 0); let first = null;
    const read = () => {
      const ty = l.ul(0), fm = l.i(0), cnt = l.ul(0), left = l.ul(0), data = l.p(); let v = 0;
      l.push(gd);
      try { if (l.prop(d, id, at, 0, 1, 0, 6, ty.address(), fm.address(), cnt.address(), left.address(), data.address()) == 0 && String(cnt.value) == "1") v = String(ctypes.cast(data, l.ul.ptr).contents); if (!data.isNull()) l.free(data); } finally { l.pop(gd); }
      return v;
    };
    first = read();
    const t = win.setInterval(() => { try { if (win.closed) return; const v = read(); if (v != first) { first = v; o.onhelp(); } } catch (e) { win.clearInterval(t); } }, 200);
  }
  return true;
}
/** title bar and taskbar icon of a window: chrome:// addresses of PNG files, small one first */
export function windowIcon(win, urls) {
  if (win.browsingContext?.topChromeWindow != win) return false; const g = handle(win); if (!g) return false;
  const reg = Cc["@mozilla.org/chrome/chrome-registry;1"].getService(Ci.nsIChromeRegistry), p = ctypes.voidptr_t, C = ctypes.default_abi;
  const pb = ctypes.open("libgdk_pixbuf-2.0.so.0"), gl = ctypes.open("libglib-2.0.so.0"), go = ctypes.open("libgobject-2.0.so.0"), gdk = ctypes.open("libgdk-3.so.0");
  try {
    const load = pb.declare("gdk_pixbuf_new_from_file", C, p, ctypes.char.ptr, p), app = gl.declare("g_list_append", C, p, p, p), free = gl.declare("g_list_free", C, ctypes.void_t, p), un = go.declare("g_object_unref", C, ctypes.void_t, p), set = gdk.declare("gdk_window_set_icon_list", C, ctypes.void_t, p, p);
    let list = p(0); const all = [];
    for (const u of urls) { const f = reg.convertChromeURL(Services.io.newURI(u)).QueryInterface(Ci.nsIFileURL).file.path, i = load(f, p(0)); if (!i.isNull()) { all.push(i); list = app(list, i); } }
    if (all.length) set(g, list); free(list); all.forEach(i => un(i)); return all.length > 0;
  } finally { pb.close(); gl.close(); go.close(); gdk.close(); }
}
