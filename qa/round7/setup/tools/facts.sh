#!/bin/bash
# Facts about an installed system, for comparing two installations. Runs as root in the test machine. usage: facts.sh SYSTEMDISK
export LC_ALL=C; d=$1
sec() { echo; echo "== $1"; }
sec partitions; sfdisk -d "$d" | sed -E 's/(uuid|label-id)[=:] *[^,]*//gI'; lsblk -n -o NAME,FSTYPE,MOUNTPOINTS "$d"
sec fstab; grep -v '^#' /etc/fstab | sed -E 's/[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}|[0-9A-F]{4}-[0-9A-F]{4}/ID/g'
sec crypt; cat /etc/crypttab 2>&1; dmsetup ls 2>&1
sec users; getent passwd | awk -F: '$3>=1000||$3==0'; id "$(getent passwd 1000 | cut -d: -f1)"; awk -F: '$2~/^\$/{print $1, substr($2,1,3), length($2)} $1=="root"{print $1,$2}' /etc/shadow
sec groups; getent group | sed -E 's/:x:[0-9]+:/:/' | sort
sec sudo; ls /etc/sudoers.d; grep -rhv '^#\|^$' /etc/sudoers /etc/sudoers.d
sec locale; cat /etc/default/locale /etc/locale.conf 2>/dev/null; locale -a
sec keyboard; cat /etc/default/keyboard
sec timezone; readlink -f /etc/localtime; cat /etc/timezone 2>/dev/null
sec hostname; cat /etc/hostname; cat /etc/hosts
sec casper; dpkg -l | grep -i 'casper\|ubiquity\|subiquity' ; ls -d /snap/ubuntu-desktop-bootstrap /usr/share/initramfs-tools/scripts/casper /cdrom 2>&1
sec snaps; ls /var/lib/snapd/snaps | sort
sec apt; cat /etc/apt/sources.list /etc/apt/sources.list.d/* 2>/dev/null | grep -v '^#\|^$'
sec units; systemctl list-unit-files --state=enabled --no-legend | awk '{print $1}' | sort
sec login; ls /etc/lightdm/lightdm.conf.d /etc/lightdm; grep -rhs autologin /etc/lightdm
sec grub; efibootmgr | grep -o 'Boot[0-9]*\* [A-Za-z0-9 ]*' | cut -d' ' -f2- | sort -u; grep -v '^#\|^$' /etc/default/grub; ls /boot/efi/EFI
sec manual; apt-mark showmanual | sort
sec packages; dpkg-query -W -f '${Package}:${Architecture} ${Version} ${db:Status-Abbrev}\n'
