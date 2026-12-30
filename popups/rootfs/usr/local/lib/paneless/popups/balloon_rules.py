"""What paneless-balloon does with the notices the system's own programs send (popups/).

rewrite(n) gets a notification dict {app_name, app_icon, summary, body, actions, hints, timeout} and returns
  the dict (perhaps reworded)       -> shown as a balloon
  None                              -> not shown (pure noise: Windows 2000 only changed its tray icon there)
  the dict with n['box'] = (title, text, icon) -> shown as a Windows 2000 message box instead of a balloon
Warnings that protect data or hardware are never dropped, only reworded.  A text no rule knows is left exactly as it
came (another language, a new program version), so nothing can get lost here.
"""
import os
import re
import subprocess
import sys

UPDATE_ICON = 'system-software-update'
LOW_BATTERY = 'You should change your battery or switch to outlet power immediately to keep from losing your work.'
PICTURES = ('image-path', 'image_path', 'image-data', 'image_data', 'icon_data')
RULES = []
STAMPS = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/tmp', 'paneless-popups')      # shared with traywatch


def rule(app, text):
    def deco(fn):
        RULES.append((re.compile(app, re.I), re.compile(text, re.I | re.S), fn))
        return fn
    return deco


def when(num, unit):
    return '%s %s%s' % (num, unit, '' if num == '1' else 's')


def program(name):
    name = name.strip().strip('"“”\'')
    return name[:1].upper() + name[1:] if name.islower() else name


# ---- power manager ----------------------------------------------------------------------
def tray_running():
    if '/usr/local/lib/paneless/tray' not in sys.path:
        sys.path.append('/usr/local/lib/paneless/tray')
    try:
        import alarms
        return alarms.running()
    except ImportError:
        return False


def behind():
    """Is this session not the one at the screen (locked, another user in front)?"""
    try:
        now = subprocess.run(['loginctl', 'show-seat', 'seat0', '-p', 'ActiveSession', '--value'], capture_output=True, text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return False
    return bool(now) and now != os.environ.get('XDG_SESSION_ID', now)


@rule(r'power.?manager', r'running on low power|battery .*(low|critical)|low battery')
def low_battery(n, _m):
    if tray_running():                            # the alarms of Power Options say it, at the level set there
        return None
    n['box'] = ('Low Battery', LOW_BATTERY, 'warning')
    return n


@rule(r'power.?manager', r'(running on (battery|AC|\w+) power|battery is (charging|discharging|fully)|fully charged|plugged in'
      r'|\n(\S+ )?brightness: \d+ percent)')
def power_noise(n, _m):
    return n if int(n['hints'].get('urgency', 1)) >= 2 else None        # the tray icon already says it


@rule(r'power.?manager', r'failed to (?:suspend|hibernate|hybrid)|sleep verb|inhibited by|\nGDBus\.Error')
def standby_failed(n, m):
    if behind() or os.path.exists(os.path.join(STAMPS, 'lid')):       # logind, or lidwatch, puts the computer on standby then: nothing failed
        return None
    who = re.search(r'inhibited by "([^"]+)"', n['body'])
    n['box'] = ('System Standby Failed', 'The computer could not go on standby%s. Close all programs and try again.'
                % (' because "%s" is still busy' % program(who[1]) if who else ''), 'warning')
    return n


# ---- keyboard help for disabled users (xfsettingsd) ----------------------------------------
KEYS = {'sticky': ('StickyKeys', 1 << 3), 'slow': ('SlowKeys', 1 << 1), 'bounce': ('BounceKeys', 1 << 2)}    # XkbStickyKeysMask...


def _xkb_controls():
    """the controls that are really on, or None"""
    import ctypes as C
    try:
        x = C.CDLL('libX11.so.6')
        x.XOpenDisplay.restype = x.XkbGetMap.restype = C.c_void_p
        x.XOpenDisplay.argtypes = [C.c_char_p]
        x.XkbGetMap.argtypes = [C.c_void_p, C.c_uint, C.c_uint]
        x.XkbGetControls.argtypes = [C.c_void_p, C.c_ulong, C.c_void_p]
        x.XkbFreeKeyboard.argtypes = [C.c_void_p, C.c_uint, C.c_int]
        x.XCloseDisplay.argtypes = [C.c_void_p]
        d = x.XOpenDisplay(None)
        if not d:
            return None
        try:
            k = x.XkbGetMap(d, 0, 0x100)                               # XkbDescRec: Display*, 2 shorts, 2 KeyCodes, ctrls*
            if not k or x.XkbGetControls(d, 1 << 31, k):               # XkbControlsEnabledMask; 0 = Success
                return None
            ctrls = C.c_void_p.from_address(k + 16).value
            on = C.c_uint.from_address(ctrls + 12).value if ctrls else None
            x.XkbFreeKeyboard(k, 0, 1)
            return on
        finally:
            x.XCloseDisplay(d)
    except (OSError, AttributeError, ValueError):
        return None


@rule(r'', r'^(?:sticky|slow|bounce) keys\n(?P<k>sticky|slow|bounce) keys are (?P<s>enabled|disabled)')
def access_keys(n, m):
    if tray_running():                               # paneless-tray runs: it has the question and the taskbar icon for this
        return None
    name, bit = KEYS[m['k'].lower()]
    on = _xkb_controls()
    if on is not None and bool(on & bit) != (m['s'].lower() == 'enabled'):
        return None                                            # sent for the first key after logon although nothing changed
    n.update(summary=name, body='%s is turned %s. To change this, open Accessibility Options in Control Panel.'
             % (name, 'on' if m['s'].lower() == 'enabled' else 'off'))
    return _icon(n, 'preferences-desktop-accessibility')


# ---- updates (reworded, never hidden) ---------------------------------------------------
def _update(n, body):
    n.update(summary='Automatic Updates', body=body)
    return _icon(n, UPDATE_ICON)


@rule(r'', r'^(?:Update available for (?P<a>.+?)\.?|Pending update of (?P<b>.+?)(?: snap)?)\n(?P<rest>.*?(?:close|quit) the app.*)$')
def snap_pending(n, m):
    t = re.search(r'in (\d+) (minute|hour|day)', m['rest'])
    body = 'An update for %s is ready to install. To install it now, close the program.' % program(m['a'] or m['b'])
    if t:
        body += ' Otherwise it will be installed automatically in %s.' % when(t[1], t[2])
    return _update(n, body)


@rule(r'', r'^(?P<a>.+?) (?:will quit and update|is about to update) in (?P<n>\d+) (?P<u>minute|hour|day)')
def snap_deadline(n, m):
    return _update(n, '%s will be closed and updated in %s. Save your work in it before then.'
                   % (program(m['a']), when(m['n'], m['u'])))


@rule(r'', r'^(?:(?P<a>.+?) was updated\.?|(?P<b>.+?) snap (?:has been|is) (?:refreshed|refreshing).*?)\n(?:ready to launch|you can reopen it).*$')
def snap_done(n, m):
    return _update(n, '%s has been updated. You can start it again now.' % program(m['a'] or m['b']))


@rule(r'', r'^Some required (?:theme )?(?:snaps|themes) are missing')
def snap_themes(n, _m):                                    # cosmetic, and it would replace the Windows 2000 look
    return None


@rule(r'', r'^Firmware update available for (?P<a>[^\n]+)')
def firmware(n, m):
    click = ' Click here to install it.' if 'default' in n['actions'][0::2] else ''
    return _update(n, 'A firmware update is available for %s.%s' % (m['a'].strip().rstrip('.'), click))


# ---- printers ---------------------------------------------------------------------------
def _icon(n, icon):
    """Balloon tips know three icons (NIIF_INFO, NIIF_WARNING, NIIF_ERROR). The sender's urgency would make it an error."""
    n['app_icon'] = icon
    n['hints'] = {k: v for k, v in n['hints'].items() if k not in PICTURES}
    n['hints']['urgency'] = 1
    return n


def _printer(title, body, icon='dialog-information'):
    def fn(n, m):
        n['summary'], n['body'] = title, body % m.groupdict()
        return _icon(n, icon)
    return fn


Q = r"[`'‘\"“]?(?P<p>[^\n]+?)['’\"”]?"
PR = r'system.config.printer|print'
for text, fn in (
        (r'\n%s is ready for printing\.?$' % Q, _printer('Printer installed', 'The printer "%(p)s" is ready to use.')),
        (r"\n%s has been added, using the [`'‘](?P<d>.+?)['’] driver" % Q,
         _printer('Printer installed', 'The printer "%(p)s" was installed with the "%(d)s" driver. '
                                       'If it does not print correctly, choose another driver.')),
        (r'^Configuring new printer', _printer('Found New Hardware', 'Windows is installing the software for your new printer.')),
        (r'^(?:Missing|Install) printer driver\n(?:No (?:printer )?driver for (?P<p>[^\n]+?)\.?|%s requires driver.*)$'
         % Q.replace('<p>', '<q>'), None),
        (r"^Document printed\nDocument [`'‘\"](?P<d>.+?)['’\"] has been sent to [`'‘\"](?P<p>.+?)['’\"]",
         _printer('Printer', 'The document "%(d)s" was sent to %(p)s.')),
        (r"\nPrinter %s is out of paper" % Q, _printer('Printer', 'The printer "%(p)s" is out of paper.', 'dialog-warning')),
        (r"\nPrinter %s is low on (?P<w>paper|toner|ink)" % Q, _printer('Printer', 'The printer "%(p)s" is low on %(w)s.', 'dialog-warning')),
        (r"\nPrinter %s has no (?P<w>toner|ink) left" % Q, _printer('Printer', 'The printer "%(p)s" is out of %(w)s.', 'dialog-error')),
        (r"\nThe (?P<w>cover|door) is open on printer %s\.?$" % Q, _printer('Printer', 'The %(w)s of the printer "%(p)s" is open.', 'dialog-warning')),
        (r"\nPrinter %s (?:is currently off-?line|may not be connected)" % Q,
         _printer('Printer', 'The printer "%(p)s" is offline. Make sure that it is turned on and connected.', 'dialog-warning')),
        (r"\nThere is a (?:problem on|missing print filter for) printer %s\.?$" % Q,
         _printer('Printer', 'There was an error on the printer "%(p)s".', 'dialog-error'))):
    if fn:
        rule(PR, text)(fn)


@rule(PR, r'^(?:Missing|Install) printer driver\n(?P<r>.*)$')
def driver(n, m):
    name = re.search(r"^(?:No (?:printer )?driver for (.+?)\.?|[`'‘](.+?)['’] requires driver.*)$", m['r'])
    who = (name[1] or name[2]) if name else ''
    n['summary'] = 'Found New Hardware'
    n['body'] = ('No driver was found for the printer "%s".' % who) if who and who != 'this printer' \
        else 'No driver was found for this printer.'
    return _icon(n, 'dialog-warning')


# ---- drives (Thunar and its volume manager) ---------------------------------------------
@rule(r'thunar|volman|file manager', r'device "(?P<d>[^"]+)" (?:can now be|is now) safely removed|device "(?P<e>[^"]+)" (?:has been|was) ejected')
def drive_safe(n, m):
    n['box'] = ('Safe To Remove Hardware', "The '%s' device can now be safely removed from the system." % (m['d'] or m['e']), 'info')
    return n


@rule(r'thunar|volman', r'was mounted automatically|(CD|DVD|Volume|Blu-ray) mounted|(keyboard|mouse|tablet|printer|camera) (was |has been )?detected')
def drive_noise(n, _m):                                    # Windows 2000 opened the window (AutoPlay) without a notice
    return None


# ---- network and Bluetooth: device names and jargon ---------------------------------------
@rule(r'', r'\bVPN connection\b.*\bno valid VPN secrets')
def vpn_secrets(n, _m):
    n['body'] = re.sub(r'there were no valid VPN secrets', 'the user name or password was missing or is not correct', n['body'])
    return n


@rule(r'blueman|bluetooth', r'/dev/rfcomm\d+|\bon bnep\d+')
def bluetooth_names(n, _m):
    n['body'] = re.sub(r'now will be available via (<b>)?/dev/rfcomm\d+(</b>)?', 'is now available', n['body'])
    n['body'] = re.sub(r'(the IP|an IP) address on bnep\d+', r'\1 address from the Bluetooth network', n['body'])
    return n


# ---- system programs that name the distribution -----------------------------------------
@rule(r'^(ubuntu|update|software|fwupd|snapd?|gnome-disk|udisks|apport|system)', r'\b(X?ubuntu( Pro| Linux)?|Xfce|GNOME)\b')
def names(n, _m):
    for k in ('summary', 'body'):
        n[k] = re.sub(r'\bUbuntu Pro\b', 'Extended Support', n[k])
        n[k] = re.sub(r'\bX?ubuntu( Linux)?( \d\d\.\d\d(\.\d)?( LTS)?)?\b', 'Windows 2000', n[k], flags=re.I)
        n[k] = re.sub(r'\b(Xfce|GNOME) ', '', n[k])
    return n


def rewrite(n):
    text = '%s\n%s' % (n['summary'], n['body'])
    for app, rx, fn in RULES:
        if app.pattern and not app.search(n['app_name']):
            continue
        m = rx.search(text)
        if m:
            return fn(n, m)
    return n


_box = {}                     # title -> (dialog, notification id)


def open_boxes():                      # paneless-balloon leaves after a while without notices, but not under an open box
    return bool(_box)


def close_box(nid):
    for title, (d, i) in list(_box.items()):
        if i == nid:
            del _box[title]
            d.destroy()
            return True
    return False


def show_box(n, nid, closed):
    """The message box for n['box'].  One per title: a repeated warning brings its box back to the front."""
    import popdlg
    from gi.repository import GLib
    title, text, icon = n['box']
    old = _box.pop(title, None)
    if old:
        old[0].destroy()
    def answered(_w):
        _box.pop(title, None)
        closed()
    if title == 'Safe To Remove Hardware':
        d = popdlg.safe_to_remove(text, answered)
    else:
        d = popdlg.message(title, text, icon, on_answer=answered, above=icon != 'info')
    _box[title] = (d, nid)
    return d
