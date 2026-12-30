"""The image name of a process as Windows 2000 would show it: Task Manager, Performance and TLIST. The parts of the system get the name of
the program that has their job in Windows 2000 (services without one of their own run in svchost.exe there, too); a program gets its own
name with .exe. Only the shown name changes: process IDs, times and End Process are those of the real process."""
import os
import shlex

PROGRAMS = '/usr/share/paneless/startmenu/programs.txt'
SYSTEM = {'systemd-journald': 'services.exe', 'systemd-logind': 'lsass.exe', 'polkitd': 'lsass.exe', 'accounts-daemon': 'lsass.exe',
          'gnome-keyring-daemon': 'lsass.exe', 'xorg': 'csrss.exe', 'lightdm': 'winlogon.exe', 'lightdm-gtk-greeter': 'winlogon.exe', 'light-locker': 'winlogon.exe',
          'paneless-screensaver-lockd': 'winlogon.exe', 'xfce4-screensaver': 'winlogon.exe', 'cupsd': 'spoolsv.exe', 'cups-browsed': 'spoolsv.exe',
          'paneless-printwatch': 'spoolsv.exe', 'cron': 'mstask.exe', 'anacron': 'mstask.exe', 'udisksd': 'dmadmin.exe', 'snapd': 'msiexec.exe',
          'packagekitd': 'msiexec.exe', 'apt': 'msiexec.exe', 'apt-get': 'msiexec.exe', 'dpkg': 'msiexec.exe', 'unattended-upgrade': 'wuauclt.exe',
          'unattended-upgrade-shutdown': 'wuauclt.exe', 'paneless-windowsupdate': 'wupdmgr.exe', 'xfce4-session': 'userinit.exe',
          'marco': 'explorer.exe', 'xfwm4': 'explorer.exe', 'xfdesktop': 'explorer.exe', 'xfce4-panel': 'explorer.exe', 'wrapper-2.0': 'explorer.exe',
          'thunar': 'explorer.exe', 'tumblerd': 'explorer.exe', 'paneless-startmenu': 'explorer.exe', 'paneless-explorer': 'explorer.exe',
          'explorer.py': 'explorer.exe', 'paneless-tray': 'systray.exe', 'paneless-nettray': 'systray.exe', 'nm-applet': 'systray.exe',
          'blueman-applet': 'systray.exe', 'blueman-tray': 'systray.exe', 'ayatana-indicator-application-service': 'systray.exe',
          'xfce4-power-manager': 'systray.exe', 'xfce4-notifyd': 'systray.exe', 'paneless-console': 'cmd.exe', 'paneless-cmd': 'cmd.exe', 'cmd-shell': 'cmd.exe', 'cmdlang': 'cmd.exe', 'wincmd': 'cmd.exe', 'winnet': 'net.exe', 'wintools': 'cmd.exe',
          'xfce4-terminal': 'cmd.exe', 'paneless-polkit-agent': 'runas.exe', 'paneless-welcome': 'welcome.exe', 'firefox': 'iexplore.exe',
          'thunderbird': 'msimn.exe', 'wineserver': 'ntvdm.exe', 'winedevice.exe': 'services.exe', 'bwrap': 'dllhost.exe', 'glycin-image-rs': 'dllhost.exe',
          'glycin-svg': 'dllhost.exe', 'glycin-heif': 'dllhost.exe', 'glycin-jxl': 'dllhost.exe', 'glycin-thumbnailer': 'dllhost.exe', 'xterm': 'cmd.exe',
          'subiquity-server': 'setup.exe', 'ubuntu-desktop-bootstrap': 'setup.exe', 'speech-dispatcher': 'narrator.exe', 'orca': 'narrator.exe',
          'onboard': 'osk.exe', 'gvfsd-trash': 'explorer.exe', 'offlined.py': 'mobsync.exe', 'paneless-mobsync': 'mobsync.exe', 'offlinefs': 'explorer.exe', 'fcitx5': 'internat.exe', 'mozc_server': 'imejpmgr.exe', 'charon': 'lsass.exe', 'starter': 'lsass.exe', 'paneless-messenger': 'services.exe', 'paneless-audit-helper': 'lsass.exe'}
SERVICES = ('/usr/libexec/', '/usr/lib/systemd/', '/usr/sbin/', '/usr/lib/polkit-1/', '/usr/lib/x86_64-linux-gnu/xfce4/', '/snap/snapd-desktop-integration/',
            '/usr/lib/cups/', '/usr/lib/bluetooth/', '/usr/lib/paneless', '/usr/local/lib/paneless', '/usr/lib/NetworkManager/')
HOSTED = {'dbus-daemon', 'dbus-broker', 'dbus-broker-launch', 'pipewire', 'pipewire-pulse', 'wireplumber', 'mpris-proxy', 'xfsettingsd', 'xiccd', 'pactl',
          'gdbus', '(sd-pam)', 'fusermount3', 'avahi-daemon', 'networkd-dispatcher', 'paneless-session-sounds', 'keyd', 'spice-vdagent', 'pulseaudio', 'inotifywait',
          'gpg-agent', 'ssh-agent', 'udevadm', 'dbus-monitor', 'xprop', 'xev', 'zed', 'fluidsynth', 'paneless-rasd', 'xl2tpd'}
SHELLS = ('python', 'bash', 'sh', 'dash', 'perl', 'env', 'pyrun', 'sudo', 'sudo-rs', 'pkexec')
_prog, _seen = {}, {}


def _programs():
    if not _prog:
        try:
            with open(PROGRAMS, encoding='utf-8') as f:
                for l in f:
                    c = l.rstrip('\n').split('\t')
                    if len(c) > 1 and not l.startswith('#'):
                        w = shlex.split(c[1])
                        n = c[0].split()[0]
                        n = 'mmc.exe' if n.endswith('.msc') else 'rundll32.exe' if n.endswith('.cpl') or n in ('control', 'fonts', 'printers', 'netplwiz') \
                            else n if n.endswith('.exe') else n + '.exe'
                        if w[0] != 'cmd':
                            _prog.setdefault((os.path.basename(w[0]),) + tuple(w[1:2]), n)
        except (OSError, ValueError):
            pass
        _prog.setdefault(('',), '')
    return _prog


def _name(pid, comm):
    if pid == 1:
        return 'smss.exe'
    try:
        with open('/proc/%d/cmdline' % pid, 'rb') as f:
            argv = f.read(4096).decode('utf-8', 'replace').split('\0')[:-1]
    except OSError:
        argv = []
    return _named(argv, comm)


def _named(argv, comm):
    if len(argv) == 1:
        argv = argv[0].split(' ') if not argv[0].lower().endswith('.exe') else argv
    if any(a.lower().endswith('.exe') for a in argv[:2]) or comm.lower().endswith('.exe'):      # a Windows program
        a = next((a for a in argv[:2] if a.lower().endswith('.exe')), comm)
        n = a.replace('\\', '/').rsplit('/', 1)[-1]
        return SYSTEM.get(n.lower(), n)
    path, rest = (argv[0] if argv else comm).lstrip('@-').rstrip(':'), argv[1:]
    if path.endswith('/bash') or path == 'bash':
        if any('paneless/cmd/cmdrc' in a for a in rest) or not [a for a in rest if not a.startswith('-')]:
            return 'cmd.exe'
    while rest and os.path.basename(path).rstrip('.0123456789') in SHELLS:
        shell = os.path.basename(path).rstrip('.0123456789')
        if rest[0].startswith('-') and not rest[0].startswith('--') and rest[0].endswith('c' if shell != 'perl' else 'e') and shell in ('bash', 'sh', 'dash', 'python', 'perl'):
            return 'cmd.exe' if shell in ('bash', 'sh', 'dash') else shell + '.exe'       # the program is a text, not a file: never show it
        while rest and rest[0].startswith('-') and rest[0] != '-m':
            rest = rest[1:]
        if rest[:1] == ['-m']:
            rest = [a.replace('subiquity.cmd.server', 'subiquity-server') for a in rest[1:]]
        if not rest:
            break
        path, rest = rest[0], rest[1:]
    base = os.path.basename(path)
    if base in ('systemd', 'init'):
        return 'userinit.exe'
    if base == 'main.py' or base == 'console.py':
        return {'regedit': 'regedit.exe', 'regedt32': 'regedt32.exe'}.get(rest[0] if rest else '', 'mmc.exe')
    p = _programs()
    n = p.get((base,) + tuple(rest[:1])) or SYSTEM.get(base.lower()) or p.get((base,))
    if n:
        return n
    if base in ('paneless-cpl', 'paneless-cpl2'):
        return 'spoolsv.exe' if rest[:1] == ['printwatch'] else 'rundll32.exe'
    if 'libreoffice' in path or base in ('soffice.bin', 'oosplash', 'soffice'):
        a = ' '.join(rest).lower()
        return 'EXCEL.EXE' if '--calc' in a or '.xls' in a or '.ods' in a else 'POWERPNT.EXE' if '--impress' in a or '.ppt' in a else 'WINWORD.EXE'
    if '/firefox' in path:
        return 'iexplore.exe'
    if '/thunderbird' in path:
        return 'msimn.exe'
    if base in HOSTED or path.startswith(SERVICES) or comm.startswith(('systemd', 'gvfs', 'xdg-', 'at-spi', 'dconf', 'sd_', 'speech-disp')):
        return 'svchost.exe'
    if base.startswith('paneless-'):
        base = base[7:]
    base = base if '/' in path or argv else comm
    return base if base.lower().endswith('.exe') else base + '.exe'


FOLDERS = {'iexplore.exe': 'C:\\Program Files\\Internet Explorer\\', 'msimn.exe': 'C:\\Program Files\\Outlook Express\\',
           'WINWORD.EXE': 'C:\\Program Files\\Microsoft Office\\Office\\', 'EXCEL.EXE': 'C:\\Program Files\\Microsoft Office\\Office\\',
           'POWERPNT.EXE': 'C:\\Program Files\\Microsoft Office\\Office\\', 'explorer.exe': 'C:\\WINNT\\', 'regedit.exe': 'C:\\WINNT\\'}


def program(line, service=True):
    """A Linux command line as "Path to executable" of the Services window has it, with the name Task Manager shows for it:
    /usr/sbin/cupsd -l -> C:\\WINNT\\System32\\spoolsv.exe"""
    try:
        w = shlex.split(line)
    except ValueError:
        w = line.split()
    if not w:
        return ''
    w[0] = w[0].lstrip('-@:+!|')
    if w[0].endswith('.service') or '-c' in w[1:3] and os.path.basename(w[0]).rstrip('.0123456789') in SHELLS:
        n = 'svchost.exe'
    elif os.path.basename(w[0]) in ('systemd', 'init'):
        n = 'services.exe'
    else:
        n = _named(w, os.path.basename(w[0]))
        if service and n not in SYSTEM.values():
            n = 'svchost.exe'
    p = FOLDERS.get(n, 'C:\\WINNT\\System32\\') + n
    if n == 'svchost.exe' and service:
        p += ' -k netsvcs'
    return p


def image(pid, comm):
    """The shown name of process pid, whose kernel name is comm (it is kept: a new comm means a new program)"""
    k = (int(pid), comm)
    if k not in _seen:
        if len(_seen) > 4000:
            _seen.clear()
        _seen[k] = _name(*k)
    return _seen[k]
