#!/bin/bash
# Runs as root in the test VM (installed final11): the traces of a machine that has been used. $1 = http address of the host's folder
set -x; H=$1; export DEBIAN_FRONTEND=noninteractive
useradd -m -s /bin/bash -c Anna anna; echo "anna:$(openssl rand -hex 8)" | chpasswd
# own configuration and own art
sed -i 's/^GRUB_TIMEOUT=.*/GRUB_TIMEOUT=7/' /etc/default/grub.d/90-paneless.cfg; grep -q TIMEOUT=7 /etc/default/grub.d/90-paneless.cfg || echo GRUB_TIMEOUT=7 >> /etc/default/grub.d/90-paneless.cfg
echo '# mine' >> /etc/sysctl.d/10-network-security.conf; echo 'own' > /etc/paneless-own.conf
printf 'secret-psk-test' > /etc/NetworkManager/system-connections/Home.nmconnection; chmod 600 /etc/NetworkManager/system-connections/Home.nmconnection
# programs of his own: one from the archive, one downloaded, and Ubuntu's updates
apt-get update; apt-get -y install tree; curl -fsS "$H/ownprog.deb" -o /home/test/ownprog.deb && dpkg -i /home/test/ownprog.deb
apt-get -y upgrade
# the account
U=$(id -u test); X="sudo -u test DISPLAY=:0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$U/bus"
echo 'my letter' > /home/test/Desktop/Letter.txt; chown test: /home/test/Desktop/Letter.txt
$X xfconf-query -c xfce4-panel -p /panels/panel-1/size -s 56; for p in $($X xfconf-query -c xfce4-desktop -l | grep last-image); do $X xfconf-query -c xfce4-desktop -p $p -s "$(ls /usr/share/backgrounds/*.* /usr/share/paneless/wallpapers/* 2>/dev/null | head -1)"; done
sync
