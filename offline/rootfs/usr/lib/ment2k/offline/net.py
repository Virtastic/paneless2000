"""The connection to the servers: is one there, GVfs mounts with nobody to ask, and ending the GVfs process of a dead one."""
import os
import re
import signal
import socket
import threading
import time
import gi
gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib

plain = getattr(Gio.File.new_for_uri, 'plain', Gio.File.new_for_uri)


def host_of(uri):
    m = re.match(r'(?i)^smb://(?:[^/@]*@)?(\[[^\]]+\]|[^/:]+)', uri)
    return m[1].strip('[]') if m else None


def answers(uri, wait=1.5, tries=2):
    """does the computer take a connection for shared files? (a plain folder in tests: is it there)"""
    h = host_of(uri)
    if h is None:
        return os.path.isdir(plain(uri).get_path() or '')
    got = []

    def ask():
        for _ in range(tries):
            for port in (445, 139):
                try:
                    socket.create_connection((h, port), wait).close()
                    got.append(1)
                    return
                except OSError:
                    pass
    t = threading.Thread(target=ask, daemon=True)                              # looking up a name may take longer than any time limit
    t.start()
    t.join(wait * tries + 1)
    return bool(got)


def mounted(uri):
    try:
        plain(uri).find_enclosing_mount(None)
        return True
    except GLib.Error:
        return host_of(uri) is None


def folder(uri):
    """GVfs' own path of the share"""
    return plain(uri).get_path()


def responds(uri, wait=5):
    got = []

    def ask():
        try:
            plain(uri).query_info('standard::type', 0, None)
            got.append(1)
        except GLib.Error:
            pass
    t = threading.Thread(target=ask, daemon=True)
    t.start()
    t.join(wait)
    return bool(got)


def mount(uri, guest=False, wait=20):
    """connect without a question: with what GVfs has in its keyring, or as a guest where the user was one. True, or False: a password is needed"""
    if mounted(uri):
        return True
    ctx, res = GLib.MainContext.new(), {}
    ctx.push_thread_default()
    try:
        loop, op, cancel = GLib.MainLoop.new(ctx, False), Gio.MountOperation(), Gio.Cancellable()

        def ask(o, _msg, user, _domain, flags):
            if guest and flags & Gio.AskPasswordFlags.ANONYMOUS_SUPPORTED and not res.get('asked'):
                res['asked'] = True
                o.set_anonymous(True)
                o.reply(Gio.MountOperationResult.HANDLED)
            else:
                o.reply(Gio.MountOperationResult.ABORTED)

        def done(f, r):
            try:
                f.mount_enclosing_volume_finish(r)
                res['ok'] = True
            except GLib.Error as e:
                res['ok'] = e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.ALREADY_MOUNTED)
            loop.quit()
        op.connect('ask-password', ask)
        op.connect('ask-question', lambda o, *_: o.reply(Gio.MountOperationResult.ABORTED))
        plain(uri).mount_enclosing_volume(Gio.MountMountFlags.NONE, op, cancel, done)
        t = GLib.timeout_source_new(int(wait * 1000))
        t.set_callback(lambda *_: (cancel.cancel(), loop.quit(), False)[2])
        t.attach(ctx)
        loop.run()
        t.destroy()
    finally:
        ctx.pop_thread_default()
    return bool(res.get('ok'))


def specs(uri):
    """GVfs' own notes about the mounts of this share: [(bus, owner on the bus, {type, server, share, user...})]"""
    h, m = host_of(uri), re.match(r'(?i)^smb://[^/]+/([^/]+)', uri)
    out = []
    if not h or not m:
        return out
    share = GLib.uri_unescape_string(m[1], None).lower()
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        got = bus.call_sync('org.gtk.vfs.Daemon', '/org/gtk/vfs/mounttracker', 'org.gtk.vfs.MountTracker', 'ListMounts', None, None, 0, 3000, None)
        for mnt in got.unpack()[0]:
            owner, spec = mnt[0], mnt[-2] if isinstance(mnt[-1], (str, list)) and isinstance(mnt[-2], tuple) else mnt[-1]
            items = next((x for x in (spec if isinstance(spec, tuple) else ()) if isinstance(x, dict)), {})
            val = {k: bytes(v).rstrip(b'\0').decode('utf-8', 'replace') if isinstance(v, (list, bytes)) else str(v) for k, v in items.items()}
            if val.get('type') != 'smb-share' or val.get('server', '').lower() != h.lower() or val.get('share', '').lower() != share:
                continue
            out.append((bus, owner, val))
    except (GLib.Error, IndexError, TypeError, ValueError) as e:
        import sys
        sys.stderr.write('offline files: mounts: %s\n' % e)
    return out


def user(uri):
    """the name the user gave this server, for the next time a password is asked; '' = let in without a name, None = not known.
    GVfs keeps it in the session's keyring, not in its list of mounts. Only the name is read here, never the password"""
    h, m = host_of(uri), re.match(r'(?i)^smb://[^/]+/([^/]+)', uri)
    share = GLib.uri_unescape_string(m[1], None).lower() if m else ''
    try:
        bus, name = Gio.bus_get_sync(Gio.BusType.SESSION, None), 'org.freedesktop.secrets'
        got = bus.call_sync(name, '/org/freedesktop/secrets', 'org.freedesktop.Secret.Service', 'SearchItems', GLib.Variant('(a{ss})', ({'protocol': 'smb'},)),
                            None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None).unpack()
        best = ''
        for path in got[0] + got[1]:
            a = bus.call_sync(name, path, 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', ('org.freedesktop.Secret.Item', 'Attributes')),
                              None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None).unpack()[0]
            if a.get('server', '').lower() == (h or '').lower() and a.get('user') and a.get('object', share).lower() == share:
                dom = a.get('domain', '')
                best = (dom + '\\' if dom and dom.upper() != 'WORKGROUP' else '') + a['user']
        return best
    except (GLib.Error, IndexError, TypeError, ValueError) as e:
        import sys
        sys.stderr.write('offline files: keyring: %s\n' % e)
        return None


def drop(uri):
    """the GVfs process of this share hangs on a server that is gone: end it, so that everything that waits for it returns"""
    try:
        for bus, owner, _val in specs(uri):
            pid = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'GetConnectionUnixProcessID',
                                GLib.Variant('(s)', (owner,)), None, 0, 2000, None).unpack()[0]
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    with open('/proc/%d/comm' % pid) as f:
                        if not f.read().startswith('gvfsd-smb') or os.stat('/proc/%d' % pid).st_uid != os.getuid():
                            break
                    os.kill(pid, sig)
                except OSError:
                    break
                time.sleep(.3)
    except (GLib.Error, IndexError, TypeError, ValueError) as e:
        import sys
        sys.stderr.write('offline files: mounts: %s\n' % e)
