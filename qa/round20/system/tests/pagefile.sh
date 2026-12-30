H=/usr/local/libexec/paneless-admintools-helper
s() { echo "   file: $(stat -c '%s bytes %b blocks mode %a' /swap.img 2>&1 | cut -c1-90) | $(grep swap.img /proc/swaps | tr -s '\t ' ' ') | fstab: $(grep -c ^/swap.img /etc/fstab) | holes: $([ -f /swap.img ] && [ $(( $(stat -c %b /swap.img)*512 )) -ge $(stat -c %s /swap.img) ] && echo no || echo '-')"; }
t() { echo "== $*"; "$@"; echo "   exit $?"; s; }
cp /etc/fstab /root/fstab.old; s
t $H paging-file 1024; t $H paging-file 4500; t $H paging-file 4500
t $H paging-file 99999; t $H paging-file 1; t $H paging-file 12a; t $H paging-file -5
t $H paging-file 0; diff /root/fstab.old /etc/fstab; t $H paging-file 0; t $H paging-file 2048; diff /root/fstab.old /etc/fstab
echo "== failure: mkswap refuses"; mount --bind /bin/false /usr/sbin/mkswap; t $H paging-file 3000; t $H paging-file 1000; umount /usr/sbin/mkswap
echo "== failure: swapon refuses the new one once"; printf '#!/bin/sh\n[ -e /run/once ] || { touch /run/once; exit 1; }\nexec /root/swapon "$@"\n' > /root/fake; chmod 755 /root/fake; cp /usr/sbin/swapon /root/swapon; mount --bind /root/fake /usr/sbin/swapon; t $H paging-file 3000; rm -f /run/once; t $H paging-file 1000; rm -f /run/once; umount /usr/sbin/swapon
echo "== link in its place"; $H paging-file 0; ln -s /etc/passwd /swap.img; t $H paging-file 100; rm /swap.img
echo "== left over by a power cut"; echo x > /swap.img.paneless-new; echo junk > /swap.img; t $H paging-file 3904; ls -la / | grep swap; diff /root/fstab.old /etc/fstab && echo fstab same as at first; systemctl is-system-running; systemctl status swap.img.swap --no-pager | head -n 4
