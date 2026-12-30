# as root in the test machine
curl -s http://10.0.2.2:8157/audit/fix.tgz | tar xz --no-same-owner -C /; systemctl daemon-reload; DEBIAN_FRONTEND=noninteractive SYSTEMD_OFFLINE=1 apt-get install -y -qq pkg-config libgtk-3-dev >/root/apt2.log 2>&1; echo apt $?
mkdir -p /root/au; cd /root/au; for f in efs pkg desk; do curl -s http://10.0.2.2:8157/audit/$f.py > $f.py; done
gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o /tmp/dm.so /usr/local/lib/paneless/deskmenu/paneless-deskmenu-module.c $(pkg-config --libs gtk+-3.0) -ldl 2>&1 | grep -i "error\|warning" | head; ls -l /tmp/dm.so; find / -xdev -name '*deskmenu*.so' 2>/dev/null
for f in /usr/local/libexec/paneless-efs-helper /usr/lib/paneless/pkginstall/helper /usr/lib/paneless/pkginstall/pkginfo.py /usr/lib/paneless-explorer/explorer.py /usr/lib/paneless-explorer/shortcuts.py; do python3 -m py_compile $f || echo BAD $f; done
U=$(ls /home | grep -v lost | head -1); echo user $U; id $U; ls /home
# 2: icon link to a secret, asked by the normal user
cd /home/$U; printf 'x' > /tmp/a.AppImage; chown $U /tmp/a.AppImage; runuser -u $U -- mkdir -p /tmp/ic; runuser -u $U -- ln -sf /etc/shadow /tmp/ic/icon.png
export PKEXEC_UID=$(id -u $U); H=/usr/lib/paneless/pkginstall/helper
$H install-appimage /tmp/a.AppImage prog Prog 1 "" /tmp/ic/icon.png; echo rc $?; ls -l /opt/Prog
runuser -u $U -- ln -sfn /etc /tmp/ic2; $H install-appimage /tmp/a.AppImage prog Prog 1 "" /tmp/ic2/shadow; ls -l /opt/Prog
$H install-appimage /etc/shadow prog2 Prog2 1; echo "shadow as program: rc $?"; ls /opt/Prog2 2>&1
printf 'pic' > /tmp/ok.png; $H install-appimage /tmp/a.AppImage prog Prog 1 "" /tmp/ok.png sha256:$(sha256sum < /tmp/a.AppImage | cut -d' ' -f1); echo "good sum rc $?"; ls -l /opt/Prog
$H install-appimage /tmp/a.AppImage prog Prog 1 "" "" sha256:$(printf y | sha256sum | cut -d' ' -f1); echo "wrong sum rc $?"; ls /opt/Prog
$H remove-appimage prog; ls /opt
