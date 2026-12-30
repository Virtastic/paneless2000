# PANELESS Explorer - pages of the Properties window that come from the Control Panel's module folder: Sharing, Security, and the
# Advanced Attributes box (shell32 dialogs 1054, 1055). They are loaded when the first Properties window opens.
import os
import re
import subprocess
import sys
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib
import shellns as ns

CPL2_LIB = os.environ.get('PANELESS_CPL2_LIB', '/usr/lib/paneless/cpl2')
ARCHIVE, FOLDER = 0x20, 0x10
CSS = b"""
.paneless-dlgpage .paneless-button, .paneless-cpl2-sized { min-width: 0; min-height: 0; padding: 0 2px; }
.paneless-cpl2-sized { padding-bottom: 2px; }
.paneless-sheet > stack { padding: 0; }
"""
_ready = []


def load():
    """the shared dialog modules, with their styles"""
    if not _ready:
        if CPL2_LIB not in sys.path:
            sys.path.append(CPL2_LIB)        # after Explorer's own modules: that folder has generic names (display, fonts ...)
        import cplbase
        for css in (cplbase.cpl.CSS, CSS):
            prov = Gtk.CssProvider()
            prov.load_from_data(css)
            Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        _ready.append(True)


def sharing_here():
    return os.path.exists('/usr/sbin/smbd') and os.path.exists(os.path.join(CPL2_LIB, 'sharing.py'))


def can_share(it):
    if not it.path or re.match(r'/run/user/\d+/(gvfs|net)/', it.path):      # a folder of another computer (ftp, sftp, a network share)
        return False
    return bool(it.is_dir and not it.link and it.kind != 'trashitem' and sharing_here())


def compatibility(it, changed):
    """[the Compatibility tab] of a Windows program or a shortcut to one, the tabs of an MS-DOS program"""
    if it.is_dir or it.kind not in ('file', 'launcher') or not os.path.exists('/usr/lib/paneless/wine/dosrun.py'):
        return []
    try:
        load()
        import compat
        p = compat.page(it, changed)
        if p:
            return [p]
        path = compat.program(it, ('dos', 'pif'))            # an MS-DOS program: Program, Font, Memory, Screen, Misc
        if path:
            import dospages
            return dospages.tabs(path, changed)
        return []
    except Exception as e:
        sys.stderr.write('Compatibility: %s: %s\n' % (type(e).__name__, e))
        return []


def pages(it, changed):
    """[page] for one item; each has a title, apply() -> False = stay open"""
    out = compatibility(it, changed)
    try:
        import briefcase
        if it.path and briefcase.home_of(os.path.dirname(it.path)):      # a sync copy: Update Status, Update Info
            import briefui
            out += briefui.sheet_pages(it, changed)
    except Exception as e:
        sys.stderr.write('Briefcase pages: %s: %s\n' % (type(e).__name__, e))
    if not it.path or it.link or it.kind not in ('file', 'folder', 'launcher', 'dir') or not os.path.exists(os.path.join(CPL2_LIB, 'sharing.py')):
        return out
    try:
        load()
        import security
        import sharing
        if security.possible(it.path):
            out.insert(0, security.SecurityPage(it.path, it.is_dir, changed))
        if can_share(it):
            out.insert(0, sharing.SharingPage(it.path, it.name, changed))
    except Exception as e:                   # the General page works without them
        sys.stderr.write('Properties pages: %s: %s\n' % (type(e).__name__, e))
    return out


# ---- Advanced Attributes
def dos(path):
    try:
        return int(os.getxattr(path, ns.DOS).split(b'\0')[0], 16)
    except (OSError, ValueError):
        return FOLDER if os.path.isdir(path) else ARCHIVE            # a file nobody backed up yet, as Windows marks new ones


def state(path):
    """{'archive', 'compress', 'encrypt'}; compress and encrypt are None where the file system cannot"""
    fs = subprocess.run(['findmnt', '-no', 'FSTYPE', '--target', path], capture_output=True, text=True).stdout.split()
    comp = None
    if fs and fs[-1] == 'btrfs':
        r = subprocess.run(['lsattr', '-d', '--', path], capture_output=True, text=True)
        comp = 'c' in r.stdout.split(' ')[0] if r.returncode == 0 else None
    if '/usr/lib/paneless' not in sys.path:
        sys.path.append('/usr/lib/paneless')
    import efs
    return {'archive': bool(dos(path) & ARCHIVE), 'compress': comp, 'encrypt': efs.encrypted(path) if efs.disk_ok(path) else None}


def store(path, change):
    if change.get('archive') is not None:
        v = dos(path)
        os.setxattr(path, ns.DOS, b'0x%x' % (v | ARCHIVE if change['archive'] else v & ~ARCHIVE))
    if change.get('compress') is not None:
        r = subprocess.run(['chattr', '+c' if change['compress'] else '-c', '--', path], capture_output=True, text=True)
        if r.returncode:
            raise OSError(r.stderr.strip())


def advanced(parent, it, now):
    """the ticks the user chose, or None"""
    load()
    import w2kdlg
    d = w2kdlg.dialog(parent, 'shell32', '1055' if it.is_dir else '1054', title='Advanced Attributes')
    p = d.page
    if it.is_dir:
        p.text(13157, p.text(13157).replace('%s', 'this folder'))
    p.icon(13057, 'shell32-174-32')
    p.check(13077, now['archive'])
    p.check(13105, bool(now['compress']))
    p.check(13158, any(os.path.exists('/usr/bin/' + n) for n in ('plocate', 'locate')))
    p.sensitive(13158, False)                # the index takes every folder or none
    p.sensitive(13105, now['compress'] is not None)
    p.sensitive(13159, now.get('encrypt') is not None)
    p.check(13159, bool(now.get('encrypt')))
    for a, b in ((13105, 13159), (13159, 13105)):                        # never both: the other tick goes, as in the original
        p.w[a].connect('toggled', lambda c, b=b: c.get_active() and p.check(b, False))
    d.show_all()
    ok = d.run() == Gtk.ResponseType.OK
    new = {'archive': p.check(13077), 'compress': p.check(13105) if now['compress'] is not None else None,
           'encrypt': p.check(13159) if now.get('encrypt') is not None else None}
    d.destroy()
    return new if ok else None
