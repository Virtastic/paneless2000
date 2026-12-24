#!/usr/bin/python3
# Stand-in for NetworkManager on a private "system" bus (test only; started by fakenm/start.sh in the sandbox). Profiles are checked by
# the real libnm (NM.SimpleConnection.new_from_dbus + verify). Connecting works with the password "Right-Pw-1". /tmp/t/nm.deny: changes
# of connections for all users are refused. The log says who asked what, never a password.
import json, os, sys, time
import gi
gi.require_version('NM', '1.0')
from gi.repository import Gio, GLib, NM
V = GLib.Variant; I = 'org.freedesktop.NetworkManager'; R = '/org/freedesktop/NetworkManager'; GOOD = 'Right-Pw-1'
XML = '''<node>
<interface name="%(I)s"><method name="GetDevices"><arg type="ao" direction="out"/></method>
<method name="ActivateConnection"><arg type="o" direction="in"/><arg type="o" direction="in"/><arg type="o" direction="in"/><arg type="o" direction="out"/></method>
<method name="DeactivateConnection"><arg type="o" direction="in"/></method><property name="Version" type="s" access="read"/><property name="ActiveConnections" type="ao" access="read"/></interface>
<interface name="%(I)s.Settings"><method name="ListConnections"><arg type="ao" direction="out"/></method>
<method name="AddConnection"><arg type="a{sa{sv}}" direction="in"/><arg type="o" direction="out"/></method><signal name="NewConnection"><arg type="o"/></signal><signal name="ConnectionRemoved"><arg type="o"/></signal></interface>
<interface name="%(I)s.Settings.Connection"><method name="GetSettings"><arg type="a{sa{sv}}" direction="out"/></method><method name="Update"><arg type="a{sa{sv}}" direction="in"/></method>
<method name="Delete"/><signal name="Updated"/><signal name="Removed"/></interface>
<interface name="%(I)s.Connection.Active"><property name="Uuid" type="s" access="read"/><property name="State" type="u" access="read"/><signal name="StateChanged"><arg type="u"/><arg type="u"/></signal></interface>
<interface name="%(I)s.Device"><property name="DeviceType" type="u" access="read"/><property name="Managed" type="b" access="read"/><property name="Interface" type="s" access="read"/></interface>
<interface name="%(I)s.AgentManager"><method name="Register"><arg type="s" direction="in"/></method><method name="Unregister"/></interface></node>''' % {'I': I}
IF = {i.name: i for i in Gio.DBusNodeInfo.new_for_xml(XML).interfaces}
bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
cons, acts, agents, n = {}, {}, [], [0]
def log(*a): open('/tmp/t/nm.log', 'a').write(' '.join(map(str, a)) + '\n')
def emit(p, i, s, a=None): bus.emit_signal(None, p, i, s, a)
def check(v):
    c = NM.SimpleConnection.new_from_dbus(v); c.verify(); return c
def strip(c, what): return c.to_dbus(what)
def secret(v):
    d = v.unpack(); return d.get('vpn', {}).get('secrets', {}).get('password') or d.get('pppoe', {}).get('password')
def flags(v):
    d = v.unpack(); return int(d['vpn']['data'].get('password-flags', 0)) if 'vpn' in d else d.get('pppoe', {}).get('password-flags', 0)
class Con:
    def __init__(s, v):
        n[0] += 1; s.path = R + '/Settings/%d' % n[0]; s.set(v, None); s.reg = bus.register_object(s.path, IF[I + '.Settings.Connection'], s.call, None, None); cons[s.path] = s
    def set(s, v, old):
        c = check(v); s.pw = secret(v) or (old if flags(v) == 0 else None); s.v = c.to_dbus(NM.ConnectionSerializationFlags.NO_SECRETS); s.uuid = c.get_uuid(); s.id = c.get_id(); s.all = not v.unpack()['connection'].get('permissions')
    def call(s, b, snd, p, i, m, a, inv):
        if m != 'GetSettings': log(m, s.id)
        if m != 'GetSettings' and s.all and os.path.exists('/tmp/t/nm.deny'): inv.return_dbus_error(I + '.Settings.PermissionDenied', 'Insufficient privileges'); return
        if m == 'GetSettings': inv.return_value(V.new_tuple(s.v)); return
        if m == 'Update':
            try: s.set(a.get_child_value(0), s.pw)
            except GLib.Error as e: log('INVALID', e.message); inv.return_dbus_error(I + '.Settings.InvalidConnection', e.message); return
            log('  stored:', 'password kept by NetworkManager' if s.pw else 'no password', 'flags', flags(s.v)); emit(p, i, 'Updated')
        if m == 'Delete':
            cons.pop(p); bus.unregister_object(s.reg); emit(p, i, 'Removed'); emit(R + '/Settings', I + '.Settings', 'ConnectionRemoved', V('(o)', (p,)))
        inv.return_value(None)
class Act:
    def __init__(s, con):
        n[0] += 1; s.path = R + '/ActiveConnection/%d' % n[0]; s.con, s.state = con, 1; acts[s.path] = s
        s.reg = bus.register_object(s.path, IF[I + '.Connection.Active'], None, s.prop, None); GLib.timeout_add(700, s.go)
    def prop(s, b, snd, p, i, k): return V('s', s.con.uuid) if k == 'Uuid' else V('u', s.state)
    def to(s, st, why):
        s.state = st; log('state', s.con.id, st, 'reason', why); emit(s.path, I + '.Connection.Active', 'StateChanged', V('(uu)', (st, why)))
        if st == 4: acts.pop(s.path, None); bus.unregister_object(s.reg)
        return False
    def go(s):
        d = s.con.v.unpack(); kind = 'vpn' if 'vpn' in d else 'pppoe' if 'pppoe' in d else ''
        if 'unreachable' in str(d.get('vpn', {}).get('data', {}).get('gateway')): return s.to(4, 6)
        if not kind: return s.to(2, 0)
        if s.con.pw: return s.to(2, 0) if s.con.pw == GOOD else s.to(4, 10)
        if not agents: return s.to(4, 9)
        def got(b, r):
            try: pw = secret(b.call_finish(r).get_child_value(0))
            except GLib.Error as e: log('agent error', e.message); s.to(4, 9); return
            log('agent', agents[-1][1], 'gave a password of', len(pw or ''), 'characters'); GLib.timeout_add(600, lambda: s.to(2, 0) if pw == GOOD else s.to(4, 10))
        bus.call(agents[-1][0], R + '/SecretAgent', I + '.SecretAgent', 'GetSecrets', V.new_tuple(s.con.v, V('o', s.con.path), V('s', kind), V('as', []), V('u', 5)), None, 0, 20000, None, got)
        return False
def root(b, snd, p, i, m, a, inv):
    log(m)
    if m == 'GetDevices': inv.return_value(V('(ao)', ([R + '/Devices/1', R + '/Devices/2'],)))
    elif m == 'ActivateConnection': x = Act(cons[a.unpack()[0]]); inv.return_value(V('(o)', (x.path,)))
    else: acts[a.unpack()[0]].to(4, 2); inv.return_value(None)
def rprop(b, snd, p, i, k): return V('s', '1.54.3') if k == 'Version' else V('ao', list(acts))
def settings(b, snd, p, i, m, a, inv):
    if m == 'ListConnections': inv.return_value(V('(ao)', (list(cons),))); return
    v = a.get_child_value(0); log('AddConnection', v.unpack()['connection'], 'secret in it:', bool(secret(v)))
    if os.path.exists('/tmp/t/nm.deny') and not v.unpack()['connection'].get('permissions'): inv.return_dbus_error(I + '.Settings.PermissionDenied', 'Insufficient privileges'); return
    try: c = Con(v)
    except GLib.Error as e: log('INVALID', e.message); inv.return_dbus_error(I + '.Settings.InvalidConnection', e.message); return
    log('  valid for libnm:', json.dumps({k: x for k, x in c.v.unpack().items() if k != 'connection'})); emit(R + '/Settings', I + '.Settings', 'NewConnection', V('(o)', (c.path,))); inv.return_value(V('(o)', (c.path,)))
def agent(b, snd, p, i, m, a, inv):
    log(m, *(a.unpack() if m == 'Register' else ())); agents[:] = [x for x in agents if x[0] != snd]
    if m == 'Register': agents.append((snd, a.unpack()[0]))
    inv.return_value(None)
def dev(k):
    f = lambda b, snd, p, i, m: {'DeviceType': V('u', 1 if k == 1 else 2), 'Managed': V('b', True), 'Interface': V('s', 'enx00e04c680001' if k == 1 else 'wlan0')}[m]
    bus.register_object(R + '/Devices/%d' % k, IF[I + '.Device'], None, f, None)
bus.register_object(R, IF[I], root, rprop, None); bus.register_object(R + '/Settings', IF[I + '.Settings'], settings, None, None); bus.register_object(R + '/AgentManager', IF[I + '.AgentManager'], agent, None, None); dev(1); dev(2)
r = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'RequestName', V('(su)', (I, 4)), None, 0, 3000, None); log('--- fake NetworkManager', r.unpack())
GLib.MainLoop().run()
