#!/usr/bin/env python3
"""arguments.py [SECONDS]: the other half of every.py. Opens every window that needs something to work on (a connection, a printer, a task, a file, a drive ...)
on things it makes itself, and every kind of file by double-click (xdg-open). Reports Python tracebacks, our own programs falling back to a stock Linux one
("... could not be loaded, starting nm-connection-editor": how Properties of a VPN connection stayed broken from release 5 to 15), and windows of stock programs.
Run as root in a throw-away test machine with asowner; writes /tmp/arguments.txt."""
import os, re, shutil, subprocess, sys, time

SEC = float(sys.argv[1]) if len(sys.argv) > 1 else 6
HOME = subprocess.check_output(['bash', '-c', 'getent passwd 1000 | cut -d: -f6'], text=True).strip()
USER = os.path.basename(HOME)
D = HOME + '/argtest'
VPN, OVPN, PPPOE = ('11111111-0000-4000-8000-00000000000%d' % i for i in (1, 2, 3))
STOCK = re.compile(r'nm-connection-editor|nm-applet|system-config-printer|gcr-viewer|thunar|mousepad|xfce4-(settings|panel-pref|taskmanager|terminal|about)|xfdesktop-settings'
                   r'|engrampa|ristretto|atril|parole|pavucontrol|blueman|zenity|yad|gnome-|seahorse|xfburn|catfish|simple-scan|software-properties|update-manager|gdebi|mate-', re.I)
# programs that are meant to be a stock engine under our look
FINE = re.compile(r'mousepad|engrampa|ristretto|atril|parole|simple-scan|xfburn|thunderbird|firefox|soffice|wine|zenity|yad|mate-polkit', re.I)


def sh(cmd):
    return subprocess.run(['bash', '-c', cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace').stdout


def prepare():
    os.makedirs(D + '/folder', exist_ok=True)
    for u, name, args in ((VPN, 'argvpn', 'type vpn vpn-type pptp vpn.data "gateway=10.99.0.1, require-mppe=yes, user=nobody, password-flags=2"'),
                          (OVPN, 'argovpn', 'type vpn vpn-type openvpn vpn.data "remote=10.99.0.1, connection-type=password, username=nobody, password-flags=2, ca=/etc/ssl/certs/ca-certificates.crt"'),
                          (PPPOE, 'argpppoe', 'type pppoe ifname nothing0 username nobody')):
        print(sh('nmcli con add %s con-name %s connection.uuid %s connection.autoconnect no' % (args, name, u)).strip())
    print(sh('lpadmin -p ArgPrinter -E -v file:///dev/null -m drv:///sample.drv/generic.ppd').strip())
    w = lambda n, t: open(os.path.join(D, n), 'wb').write(t if isinstance(t, bytes) else t.encode())
    for n in ('a.txt', 'a.log', 'a.ini', 'a.inf', 'a.py', 'a.sh', 'a.xml', 'a.json', 'a.md', 'a.unknown', 'a.dll', 'a.sys', 'a.crl'):
        w(n, 'hello\n')
    w('a.csv', 'a,b\n1,2\n'); w('a.html', '<p>hello</p>'); w('a.url', '[InternetShortcut]\r\nURL=file:///etc/hostname\r\n'); w('a.reg', 'REGEDIT4\r\n\r\n[HKEY_CURRENT_USER\\Test]\r\n"a"="b"\r\n')
    w('a.rtf', r'{\rtf1 hello}'); w('a.bat', '@echo hello\r\n@pause\r\n'); w('a.vbs', 'WScript.Echo "hello"\r\n'); w('a.svg', '<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9"/>')
    w('a.eml', 'From: a@example.com\nSubject: x\n\nhello\n'); w('a.ics', 'BEGIN:VCALENDAR\nVERSION:2.0\nEND:VCALENDAR\n'); w('a.vcf', 'BEGIN:VCARD\nVERSION:3.0\nFN:A B\nN:B;A;;;\nEND:VCARD\n')
    w('a.mid', b'MThd\0\0\0\6\0\0\0\1\0\x60MTrk\0\0\0\4\0\xff\x2f\0'); w('a.torrent', b'd4:infod4:name1:aee'); w('a.desktop', '[Desktop Entry]\nType=Application\nName=a\nExec=xclock\n')
    sh('cd %s; tar czf a.tar.gz a.txt; python3 -c "import zipfile; zipfile.ZipFile(\'a.zip\',\'w\').write(\'a.txt\')"; gzip -k a.log; cp /usr/share/paneless/cpl2/img/*.png . 2>/dev/null' % D)
    sh('cd %s; mv $(ls *.png | head -1) b.png; rm -f [!b]*.png; ffmpeg -loglevel quiet -y -i b.png b.jpg; ffmpeg -loglevel quiet -y -i b.png b.bmp; ffmpeg -loglevel quiet -y -i b.png b.gif; ffmpeg -loglevel quiet -y -i b.png b.tiff' % D)
    sh('cd %s; ffmpeg -loglevel quiet -y -f lavfi -i sine=d=1 a.wav; ffmpeg -loglevel quiet -y -i a.wav a.mp3; ffmpeg -loglevel quiet -y -i a.wav a.ogg; ffmpeg -loglevel quiet -y -f lavfi -i testsrc=d=1 a.avi; ffmpeg -loglevel quiet -y -f lavfi -i testsrc=d=1 a.mp4' % D)
    sh('cd %s; for t in ttf crt; do cp "$(find /usr/share/fonts /usr/share/ca-certificates -name "*.$t" | head -1)" a.$t; done; openssl req -x509 -newkey rsa:2048 -nodes -subj /CN=argtest -keyout k.pem -out c.pem -days 9 2>/dev/null; openssl pkcs12 -export -in c.pem -inkey k.pem -passout pass: -out a.pfx; rm k.pem c.pem; truncate -s 3M a.iso; mkfs.vfat a.iso >/dev/null 2>&1' % D)
    sh('chown -R 1000:1000 ' + D)
    sh('/usr/local/sbin/asowner "cd %s; soffice --headless --convert-to doc a.txt; soffice --headless --convert-to docx a.txt; soffice --headless --convert-to pdf a.txt; soffice --headless --convert-to odt a.txt; soffice --headless --convert-to xls a.csv; soffice --headless --convert-to xlsx a.csv"' % D)


def windows():
    got = {}
    for line in sh('/usr/local/sbin/asowner "wmctrl -lpx"').splitlines():
        f = line.split(None, 5)
        if len(f) > 4 and f[0].startswith('0x'):
            got[f[0]] = (f[2], f[3], f[5] if len(f) > 5 else '')
    return got


def program(pid):
    try:
        return open('/proc/%s/cmdline' % pid, 'rb').read().replace(b'\0', b' ').decode('utf-8', 'replace').strip()[:150]
    except OSError:
        return ''


def commands():
    cpl2 = 'paneless-cpl2 '
    dev = sh("nmcli -t -f DEVICE,TYPE dev | grep ':ethernet' | cut -d: -f1 | head -1").strip()
    uuid = sh('nmcli -g GENERAL.CON-UUID dev show ' + dev).strip()
    for c in ('connection %s "Local Area Connection" Card ethernet %s' % (dev, uuid), 'connection %s "Local Area Connection" Card ethernet ""' % dev, 'tcpip ' + uuid, 'tcpip ' + VPN, 'tcpip ' + PPPOE,
              'certificate %s/a.crt' % D, 'fontview %s/a.ttf' % D, 'printerprops ArgPrinter', 'printerprops ArgPrinter 1', 'printerprops ArgPrinter 2', 'printerprefs ArgPrinter', 'printqueue ArgPrinter',
              'printserver', 'printserver 1', 'netconnect ' + VPN, 'netconnect ' + OVPN, 'netconnect ' + PPPOE, 'netprops ' + VPN, 'netprops ' + OVPN, 'netprops ' + PPPOE,
              'sysdlg performance', 'sysdlg startup', 'sysdlg signing', 'envvars', 'mapdrive http://10.99.0.1/x', 'disconnectdrive', 'addplace', 'format A', 'runas ' + D + '/a.desktop', 'runas -- xclock',
              'driveprops /', 'driveprops / 1', 'driveprops / 2', 'driveprops / 3', 'sharing %s/folder' % D, 'customize %s/folder' % D, 'recyclebin', 'addfavorite file://%s/folder folder' % D, 'organizefavorites',
              'sync', 'appwiz components', 'appwiz 1', 'appwiz 2', 'taskwizard', 'addprinter', 'netwizard', 'addfonts'):
        yield cpl2 + c, cpl2 + c
    for unit in sh('/usr/local/sbin/asowner "systemctl --user list-timers --all --no-legend"; systemctl list-timers --all --no-legend').split():
        if unit.endswith('.timer'):
            yield 'taskprops ' + unit, cpl2 + 'taskprops system ' + unit
            break
    for c in ('paneless-netstatus ' + dev, 'paneless-netstatus conn:' + VPN, 'paneless-openwith %s/a.unknown' % D, 'paneless-search %s' % D, 'paneless-folderoptions', 'paneless-taskbar-props',
              'paneless-explorer "shell:My Computer"', 'paneless-explorer shell:network', 'paneless-explorer shell:printers', 'paneless-explorer shell:recycle', 'paneless-explorer ' + D):
        yield c, c
    for n in sorted(os.listdir(D)):
        yield 'open ' + n, 'xdg-open "%s/%s"' % (D, n)


prepare()
bad, count = 0, 0
out = open('/tmp/arguments.txt', 'w')
only = re.compile(os.environ.get('ONLY', '.'))
before0 = windows()
for name, cmd in commands():
    if not only.search(name):
        continue
    count += 1
    since = '%.3f' % time.time()
    p = subprocess.Popen(['/usr/local/sbin/asowner', cmd], stdin=subprocess.DEVNULL, stdout=open('/tmp/arg.out', 'wb'), stderr=subprocess.STDOUT, start_new_session=True)
    time.sleep(SEC)
    new = {k: v for k, v in windows().items() if k not in before0}
    text = open('/tmp/arg.out', 'rb').read().decode('utf-8', 'replace') + sh('journalctl -q -o cat _UID=1000 --since=@' + since)
    lines = ['%s [%s] %s' % (t, c, program(pid)) for pid, c, t in new.values()]
    stock = [x for x in lines if STOCK.search(x) and not FINE.search(x)]
    fault = 'Traceback' in text or 'could not be loaded' in text or stock
    odd = not new
    bad += bool(fault)
    print(('BAD   ' if fault else 'NONE  ' if odd else 'ok    ') + name, '|', '; '.join(lines) or '-', file=out, flush=True)
    if fault or odd:
        print('\n'.join('      ' + x for x in text.strip().splitlines()[-10:]), file=out, flush=True)
    for _ in range(2):
        for k in new:
            sh('/usr/local/sbin/asowner "wmctrl -ic %s"' % k)
        time.sleep(0.6)
    pids = {v[0] for v in new.values()} - {v[0] for v in before0.values()} - {'0'}
    for pid in pids:
        sh('kill %s 2>/dev/null' % pid)
    if p.poll() is None:
        try:
            os.killpg(p.pid, 15)
        except ProcessLookupError:
            pass
    time.sleep(0.3)
print('%d windows, %d bad' % (count, bad), file=out, flush=True)
