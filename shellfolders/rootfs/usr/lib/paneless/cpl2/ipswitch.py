"""The tick of Internet Protocol (TCP/IP) in a connection's Properties: IPv4 and IPv6 of its NetworkManager profile switched off or on.

Windows keeps the settings of a protocol that is not ticked. A profile without the protocol may not hold them, and netplan loses
NetworkManager's "user" setting (it cuts the key at the wrong dot): they are kept in ~/.config/paneless/tcpip-off.json, by profile. Somebody
else who ticks the protocol again gets automatic addresses. NetworkManager stores profiles through netplan, which adds Setup's own "dhcp4: true" again: what was stored is read
back, and a new profile takes the place of one that cannot be switched (as tcpip.py does)."""
import json
import os

import gi
gi.require_version('NM', '1.0')
from gi.repository import Gio, GLib, NM  # noqa: E402

KEEP = os.path.expanduser('~/.config/paneless/tcpip-off.json')
SECRETS = ('802-11-wireless-security', '802-1x')


def _call(start, finish):
    """An asynchronous call of NetworkManager's library, waited for while the window stays alive"""
    loop, got = GLib.MainLoop(), []

    def done(src, res, *_):
        try:
            got.append((finish(src, res), None))
        except GLib.Error as e:
            got.append((None, e))
        loop.quit()
    start(done)
    loop.run()
    if got[0][1] is not None:
        raise got[0][1]
    return got[0][0]


def _kept():
    try:
        with open(KEEP) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _keep(d):
    os.makedirs(os.path.dirname(KEEP), exist_ok=True)
    with open(KEEP + '.new', 'w') as f:
        json.dump(d, f, indent=1)
    os.replace(KEEP + '.new', KEEP)


def _off(con):
    s = con.get_setting_ip4_config()
    return s is not None and s.get_method() == 'disabled'


def is_on(uuid):
    """None: there is no such profile, or NetworkManager is not running"""
    try:
        con = NM.Client.new(None).get_connection_by_uuid(uuid) if uuid else None
    except GLib.Error:
        return None
    return None if con is None else not _off(con)


def _changed(con, old):
    """(a copy of the profile with the protocol switched, the settings it had); old: the settings to put back, None = switch off"""
    d = con.to_dbus(NM.ConnectionSerializationFlags.ALL)
    d = {k: dict(zip((v.get_child_value(j).get_child_value(0).get_string() for j in range(v.n_children())),
                     (v.get_child_value(j).get_child_value(1).get_variant() for j in range(v.n_children()))))
         for k, v in ((d.get_child_value(i).get_child_value(0).get_string(), d.get_child_value(i).get_child_value(1)) for i in range(d.n_children()))}
    had = {k: GLib.Variant('a{sv}', d[k]).print_(True) for k in ('ipv4', 'ipv6') if k in d}
    for k in ('ipv4', 'ipv6'):
        d[k] = {'method': GLib.Variant('s', 'disabled' if old is None else 'auto')}
        if old and k in old:
            d[k] = GLib.Variant.parse(GLib.VariantType('a{sv}'), old[k], None, None)
    b = GLib.VariantBuilder(GLib.VariantType('a{sa{sv}}'))
    for k, v in d.items():
        b.add_value(GLib.Variant.new_dict_entry(GLib.Variant('s', k), v if isinstance(v, GLib.Variant) else GLib.Variant('a{sv}', v)))
    return NM.SimpleConnection.new_from_dbus(b.end()), had


def switch(uuid, on):
    """-> the profile's uuid (a new one if it had to be replaced); GLib.Error when it did not work"""
    client = NM.Client.new(None)
    con = client.get_connection_by_uuid(uuid)
    if con is None or _off(con) != on:
        return uuid
    for name in SECRETS:                                    # they do not come with the profile, and a new one needs them
        if con.get_setting_by_name(name) is not None:
            try:
                con.update_secrets(name, _call(lambda cb: con.get_secrets_async(name, None, cb), lambda c, r: c.get_secrets_finish(r)))
            except GLib.Error:                              # kept by the user's own key ring, or none
                pass
    kept = _kept()
    new, had = _changed(con, kept.get(uuid, {}) if on else None)
    new.verify()
    if not on:
        kept[uuid] = had
        _keep(kept)
    dev = next((a.get_devices()[0] for a in client.get_active_connections() if a.get_uuid() == uuid and a.get_devices()), None)
    _call(lambda cb: con.update2(new.to_dbus(NM.ConnectionSerializationFlags.ALL), NM.SettingsUpdate2Flags.TO_DISK, None, None, cb),
          lambda c, r: c.update2_finish(r))
    client = NM.Client.new(None)
    now = client.get_connection_by_uuid(uuid)
    if now is None or _off(now) == on:                      # netplan has put Setup's own line back
        s = new.get_setting_connection()
        s.props.uuid = NM.utils_uuid_generate()
        if s.get_id().startswith('netplan-'):
            s.props.id = 'Local Area Connection'
        s.props.autoconnect_priority = max(1, s.get_autoconnect_priority() + 1)
        added = _call(lambda cb: client.add_connection_async(new, True, None, cb), lambda c, r: c.add_connection_finish(r))
        if now is not None:
            _call(lambda cb: now.delete_async(None, cb), lambda c, r: c.delete_finish(r))
        if uuid in kept:
            kept[added.get_uuid()] = kept.pop(uuid)
            _keep(kept)
        uuid, now = added.get_uuid(), added
    if on and kept.pop(uuid, None):
        _keep(kept)
    if dev is not None:                                     # it holds at once
        dev = client.get_device_by_iface(dev.get_iface())
        _call(lambda cb: client.activate_connection_async(now, dev, None, None, cb), lambda c, r: c.activate_connection_finish(r))
    return uuid
