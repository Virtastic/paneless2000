# A file that cannot be written, as Office 2000 opens it: "(Read-Only)" in the title, it can be typed in, and Save asks for another name.
# LibreOffice locks such a document.  Here its lock is taken off and its place is forgotten, so that whatever saves it (Save, the question at closing) has to ask
# for a name, as for a new document: the file itself is never written.  Where that does not go, the document stays locked, as LibreOffice opens it.
import ctypes
import os
import sys

known = {}                                      # RuntimeUID -> (name, address) of the documents that were unlocked here


def of(model):
    """(name, address) if the document came from a file that cannot be written and has not been saved elsewhere since"""
    try:
        return known.get(model.RuntimeUID) if not model.URL else None
    except Exception:
        return None


def library():
    with open("/proc/self/maps") as f:
        path = next(line.split()[-1] for line in f if "libmergedlo.so" in line)
    lib = ctypes.CDLL(path)
    for name, back, args in (("Current", ctypes.c_void_p, []), ("SetNoName", None, [ctypes.c_void_p]), ("SetReadOnlyUI", None, [ctypes.c_void_p, ctypes.c_bool])):
        f = getattr(lib, "_ZN14SfxObjectShell%d%sE%s" % (len(name), name, "b" if len(args) == 2 else "v"))
        f.restype, f.argtypes = back, args
    look = lib._ZNK14SfxObjectShell12IsReadOnlyUIEv
    look.restype, look.argtypes = ctypes.c_bool, [ctypes.c_void_p]
    return lib, look


def unlock(model, name):
    """in the first thread, with the document in front"""
    if not model.isReadonly() or not model.URL.startswith("file:"):
        return False
    lib, locked = library()
    set_ = getattr(lib, "_ZN14SfxObjectShell13SetReadOnlyUIEb")
    it = getattr(lib, "_ZN14SfxObjectShell7CurrentEv")()
    if not it or not locked(it):
        return False
    set_(it, False)
    if model.isReadonly():                      # another document is in front
        set_(it, True)
        return False
    url = model.URL
    getattr(lib, "_ZN14SfxObjectShell9SetNoNameEv")(it)
    if model.URL or model.hasLocation():
        set_(it, True)
        return False
    known[model.RuntimeUID] = (name, url)
    model.setTitle(name)
    model.setModified(False)
    return True


def opened(ctx, model, name, then, tries=0):
    """after loading; then() is called when it is done"""
    from paneless_options import first_thread

    def go():
        try:
            if unlock(model, name):
                then()
            elif tries < 8 and model.isReadonly() and model.URL.startswith("file:"):
                import threading
                threading.Timer(0.4, opened, (ctx, model, name, then, tries + 1)).start()
        except Exception as e:
            print("paneless office: read-only:", type(e).__name__, e, file=sys.stderr)
    first_thread(ctx, go)
