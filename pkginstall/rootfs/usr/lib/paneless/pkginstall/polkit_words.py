"""What an administrator prompt is for, in Windows' words (used by paneless-polkit-agent).

words(action_id, message, details) -> the sentence for the box.  Only the wording changes: which action it is, for which
program, service, user or device, stays in the sentence, and a message no rule knows is shown exactly as it came.
Every polkit action of the image was run through this file: qa/round7/scan-events/tools/polkit-all.py."""
import re

ADMIN = 'You must be an administrator to '

# action id (or its start, ending in a dot) -> what the user is about to do.  Only for actions with one fixed meaning.
FIXED = {
    'com.canonical.UbuntuAdvantage.attach': 'turn on extended security updates for this computer.',
    'com.canonical.UbuntuAdvantage.detach': 'turn off extended security updates for this computer.',
    'com.canonical.UbuntuAdvantage.enable-service': 'turn on a part of the extended security updates.',
    'com.canonical.UbuntuAdvantage.disable-service': 'turn off a part of the extended security updates.',
    'com.hp.hplip.installplugin': 'install the additional software for this HP printer.',
    'com.ubuntu.apport.root-info': 'let the problem report collect information about this computer.',
    'com.ubuntu.apport.apport-gtk-root': 'see the problem reports of system programs.',
    'com.ubuntu.languageselector.setsystemdefaultlanguage': 'change the default language of this computer.',
    'com.ubuntu.pkexec.lightdm-gtk-greeter-settings': 'change the settings of the logon screen.',
    'com.ubuntu.release-upgrader.release-upgrade': 'install a new version of the operating system.',
    'com.ubuntu.release-upgrader.partial-upgrade': 'install only a part of the updates.',
    'com.ubuntu.update-notifier.pkexec.cddistupgrader': 'install a new version of the operating system from this disc.',
    'com.ubuntu.softwareproperties.applychanges': 'change where Windows gets its programs and updates from.',
    'com.ubuntu.whoopsiepreferences.change': 'change the error reporting settings.',
    'io.snapcraft.snapd.login': 'sign in to the service that installs programs.',
    'io.snapcraft.snapd.manage': 'install, update or remove programs.',
    'io.snapcraft.snapd.manage-interfaces': 'change what an installed program may use on this computer.',
    'io.snapcraft.snapd.manage-configuration': 'see or change the settings of the service that installs programs.',
    'io.snapcraft.snapd.manage-fde': 'change the encryption of the hard disk.',
    'io.systemd.credentials.encrypt': 'let a program protect a password or key with this computer\'s own key.',
    'io.systemd.credentials.decrypt': 'let a program read a password or key that is protected with this computer\'s own key.',
    'org.blueman.network.setup': 'change the Bluetooth network settings.',
    'org.blueman.dhcp.client': 'get a network address over Bluetooth.',
    'org.blueman.pppd.pppconnect': 'make a dial-up connection over Bluetooth.',
    'org.blueman.rfkill.setstate': 'turn the Bluetooth radio on or off.',
    'org.debian.apt.change-config': 'change the settings of Windows Update.',
    'org.debian.apt.change-repository': 'change where Windows gets its programs and updates from.',
    'org.debian.apt.install-packages-from-new-repo': 'install programs from a new source.',
    'org.dpkg.pkexec.update-alternatives': 'change which program does a task for all users.',
    'org.freedesktop.ModemManager1.Control': 'control the modem.',
    'org.freedesktop.ModemManager1.Firmware': 'read or change the firmware of the modem.',
    'org.freedesktop.NetworkManager.reload': 'read the network settings again.',
    'org.freedesktop.NetworkManager.settings.modify.system': 'change the network connections of all users.',
    'org.freedesktop.NetworkManager.settings.modify.hostname': 'change the name of this computer.',
    'org.freedesktop.NetworkManager.settings.modify.global-dns': 'change the DNS settings of this computer.',
    'org.freedesktop.NetworkManager.checkpoint-rollback': 'save or restore the network settings.',
    'org.freedesktop.systemtoolsbackends.set': 'change the settings of this computer.',
    'org.freedesktop.udisks2.manage-swapspace': 'change the paging file.',
    'org.freedesktop.udisks2.modify-system-configuration': 'change which disks this computer uses when it starts.',
    'org.freedesktop.udisks2.read-system-configuration-secrets': 'read the saved passwords of encrypted disks.',
    'org.freedesktop.bolt.enroll': 'allow new Thunderbolt devices.',
    'org.freedesktop.fwupd.update-internal': 'update the firmware of this computer.',
    'org.freedesktop.fwupd.update-hotplug': 'update the firmware of a removable device.',
    'org.freedesktop.hostname1.set-hostname': 'change the name of this computer.',
    'org.freedesktop.hostname1.set-static-hostname': 'change the name of this computer.',
    'org.freedesktop.hostname1.set-machine-info': 'change the description of this computer.',
    'org.freedesktop.hostname1.get-product-uuid': 'read the identification number of this computer.',
    'org.freedesktop.hostname1.get-hardware-serial': 'read the serial number of this computer.',
    'org.freedesktop.hostname1.get-description': 'read the description of this computer.',
    'org.freedesktop.locale1.set-locale': 'change the regional settings of this computer.',
    'org.freedesktop.locale1.set-keyboard': 'change the keyboard settings of this computer.',
    'org.freedesktop.login1.set-user-linger': 'run programs for a user who is not logged on.',
    'org.freedesktop.login1.attach-device': 'assign a device to a screen and keyboard.',
    'org.freedesktop.login1.flush-devices': 'reset which devices belong to a screen and keyboard.',
    'org.freedesktop.login1.halt': 'stop the computer.',
    'org.freedesktop.login1.halt-multiple-sessions': 'stop the computer while other users are logged on.',
    'org.freedesktop.login1.power-off-ignore-inhibit': 'shut down the computer while a program asks to wait.',
    'org.freedesktop.login1.reboot-ignore-inhibit': 'restart the computer while a program asks to wait.',
    'org.freedesktop.login1.halt-ignore-inhibit': 'stop the computer while a program asks to wait.',
    'org.freedesktop.login1.suspend-ignore-inhibit': 'put the computer on standby while a program asks to wait.',
    'org.freedesktop.login1.hibernate-ignore-inhibit': 'hibernate the computer while a program asks to wait.',
    'org.freedesktop.login1.power-off-multiple-sessions': 'shut down the computer while other users are logged on.',
    'org.freedesktop.login1.reboot-multiple-sessions': 'restart the computer while other users are logged on.',
    'org.freedesktop.login1.suspend-multiple-sessions': 'put the computer on standby while other users are logged on.',
    'org.freedesktop.login1.hibernate-multiple-sessions': 'hibernate the computer while other users are logged on.',
    'org.freedesktop.login1.manage': 'manage the users who are logged on.',
    'org.freedesktop.login1.lock-sessions': 'lock or unlock the screen of a user who is logged on.',
    'org.freedesktop.login1.set-wall-message': 'send a message to all users.',
    'org.freedesktop.systemd1.reply-password': 'pass on the password you typed to the system.',
    'org.freedesktop.systemd1.set-environment': 'change the system variables.',
    'org.freedesktop.systemd1.reload-daemon': 'read the settings of the services again.',
    'org.freedesktop.systemd1.bypass-dump-ratelimit': 'read the state of the services.',
    'org.freedesktop.timedate1.set-time': 'change the date and time.',
    'org.freedesktop.timedate1.set-timezone': 'change the time zone.',
    'org.freedesktop.timedate1.set-local-rtc': 'change how the clock of this computer keeps the time.',
    'org.freedesktop.timedate1.set-ntp': 'turn the synchronization with an Internet time server on or off.',
    'org.freedesktop.timesync1.set-runtime-servers': 'change the Internet time servers.',
    'org.gtk.vfs.file-operations-helper': 'open files and folders that belong to the system.',
    'org.gtk.vfs.file-operations': 'change files and folders that belong to the system.',
    'org.xfce.thunar': 'open the file manager with administrator rights.',
    'org.xfce.mousepad': 'open Notepad with administrator rights.',
    'org.bleachbit': 'run BleachBit.',
    'com.ubuntu.pkexec.synaptic': 'run the Synaptic program list.',
    'com.ubuntu.pkexec.gdebi-gtk': 'install this program.',
    'org.freedesktop.packagekit.package-install-untrusted': 'install a program that is not signed by a source this computer trusts.',
    'org.freedesktop.packagekit.system-trust-signing-key': 'trust a new key for signing programs.',
    'org.freedesktop.packagekit.system-sources-configure': 'change where Windows gets its programs and updates from.',
    'org.freedesktop.packagekit.upgrade-system': 'install a new version of the operating system.',
    'org.opensuse.cupspkhelper.mechanism.all-edit': 'change the printer settings.',
}
DNS = {'set-ntp-servers': 'change the Internet time servers.', 'set-dns-servers': 'change the DNS servers.', 'set-domains': 'change the DNS search domains.',
       'set-default-route': 'change which connection DNS uses.', 'set-llmnr': 'change how computer names are looked up on the local network (LLMNR).',
       'set-mdns': 'change how computer names are looked up on the local network (multicast DNS).',
       'set-dns-over-tls': 'change whether DNS questions are encrypted.', 'set-dnssec': 'change whether DNS answers are checked (DNSSEC).',
       'set-dnssec-negative-trust-anchors': 'change for which domains DNS answers are not checked (DNSSEC).',
       'revert-ntp': 'reset the Internet time servers.', 'revert-dns': 'reset the DNS settings.', 'revert': 'reset the DNS settings.',
       'forcerenew': 'ask the other computers to renew their IP addresses.', 'renew': 'renew the IP address.', 'reload': 'read the network settings again.',
       'reconfigure': 'set up a network connection again.', 'set-persistent-storage': 'change whether the network service may save its state.',
       'register-service': 'announce a service on the local network.', 'unregister-service': 'stop announcing a service on the local network.',
       'subscribe-query-results': 'watch the DNS questions of this computer.', 'subscribe-dns-configuration': 'watch the DNS settings of this computer.',
       'dump-cache': 'read the DNS cache.', 'dump-server-state': 'read the state of the DNS servers.', 'dump-statistics': 'read the DNS statistics.',
       'reset-statistics': 'reset the DNS statistics.'}

# commands of the system that our own windows start as an administrator, whole and exact: some of these programs can also start
# another one (ip netns exec, taskset MASK PROGRAM), and that must never hide behind a friendly sentence
W = r'[\w.:/%-]+'
PROGRAMS = (
    (r'/usr/bin/renice -n -?\d+ -p \d+', 'raise the priority of a program.'),
    (r'/usr/bin/taskset -a -c -p [\d,]+ \d+', 'choose the processors of a program.'),
    (r'/usr/sbin/locale-gen [\w.@-]+', 'install a language on this computer.'),
    (r'/usr/s?bin/ip neigh (replace|del|flush)( %s)+' % W, 'change the ARP table of this computer.'),
    (r'/usr/s?bin/ip (-4 )?route (add|replace|del|flush)( %s)+' % W, 'change the network routes of this computer.'),
    (r'/usr/s?bin/lpinfo .+', 'look for printers and printer drivers.'),
    (r'/usr/s?bin/(lpadmin|cupsctl|cupsaccept|cupsreject|cupsenable|cupsdisable) .+', 'change the printer settings.'),
)

# messages that are a statement, or empty
ASIS = {
    '': 'You must be an administrator to change this setting.',
    'System policy prevents Wi-Fi scans': ADMIN + 'search for wireless networks.',
    'System policy prevents control of network connections': ADMIN + 'connect or disconnect the network.',
    'System policy prevents modification of personal network settings': 'Please type your password to change your network connections.',
}

# services as Administrative Tools > Services calls them; others keep their own name
def _services():
    d = {}
    try:
        with open('/usr/share/paneless/services.tsv', encoding='utf-8') as f:
            for l in f:
                p = l.split('\t')
                if len(p) in (4, 5) and not l.startswith('#'):
                    d[p[0].lower()] = p[1]
    except OSError:
        pass
    return d


SERVICES = _services()

VERBS = {'start': 'start', 'stop': 'stop', 'restart': 'restart', 'reload': 'read the settings of', 'reload or restart': 'restart', 'enable': 'turn on',
         'disable': 'turn off', 'kill': 'end', 'send a UNIX signal to the processes of': 'end or signal', 'reset the "failed" state of': 'clear the error of',
         'set properties on': 'change'}

TERMS = ((r'\bthe super ?user\b|\broot\b', 'an administrator'), (r'\bdaemons?\b', 'service'), (r'\bhostname\b', 'computer name'),
         (r'\bfile ?system\b', 'file system'), (r'\bpassphrase\b', 'password'), (r'\bUbuntu Pro\b', 'extended security updates'),
         (r'\bX?[Uu]buntu( Linux)?\b|\b(GNU/)?Linux\b', 'Windows 2000'), (r'\brepositor(y|ies)\b', 'source'), (r'\bunmount\b', 'disconnect'),
         (r'\bmount/unmount\b', 'connect or disconnect'), (r'\bmount\b', 'open'), (r'\bmounted\b', 'opened'), (r'\ba loop device\b', 'a disc image'),
         (r'\blogged in\b', 'logged on'))


def _terms(s):
    for rx, new in TERMS:
        s = re.sub(rx, new, s)
    return s


def _service(name):
    base = re.sub(r'\.(service|socket|timer)$', '', name)
    return SERVICES.get(base.lower(), base)


def words(action, message, details=None):
    details = details or {}
    m = ' '.join(message.split())
    r = re.match(r"^Authentication is required to (.+?) ['‘“](\S+\.(?:service|socket|timer))['’”]\.?$", m)
    if r and action.startswith('org.freedesktop.systemd1.') and r[1] in VERBS:
        return '%s%s the "%s" service.' % (ADMIN, VERBS[r[1]], _service(r[2]))
    if action == 'org.freedesktop.policykit.exec':
        user = details.get('user', 'root')
        who = 'as an administrator' if user == 'root' else 'as the user "%s"' % user
        r = re.match(r"^Authentication is needed to run [`'‘](.+)['’] as (?:the super user|user .+)$", m)
        for rx, what in PROGRAMS:
            if r and user == 'root' and re.fullmatch(rx, r[1]):
                return ADMIN + what
        return 'A program wants to run %s:\n%s' % (who, r[1]) if r else 'A program wants to run %s.' % who
    if m in ASIS:
        return ASIS[m]
    fixed = FIXED.get(action)
    if fixed is None and action.startswith(('org.freedesktop.network1.', 'org.freedesktop.resolve1.')):
        fixed = DNS.get(action.rsplit('.', 1)[1])
    if fixed and message_is_general(m):
        return ADMIN + fixed
    for rx in (r'^(?:Authentication|Authorization|Password) is (?:required|needed) to (?P<w>.+?)\.?$',
               r'^Privileges are required to (?P<w>.+?)\.?(?: This should only be needed.*)?$',
               r'^You need to authenticate to (?P<w>.+?)\.?$', r'^To (?P<w>.+?), you need to authenticate\.?$',
               r'^To (?P<w>.+?) you need to authenticate\.?$'):
        r = re.match(rx, m)
        if r:
            return ADMIN + _terms(r['w']) + '.'
    return _terms(m) if re.search(r'^(Authentication|System policy|Please enter)|[Uu]buntu|Linux', m) else m


def message_is_general(m):
    """A program may send its own message with a name in it (udisks: which drive, snapd: which program): that one is kept."""
    return not re.search(r'["“‘`]|\(|/dev/|\'[^\'s]', m)
