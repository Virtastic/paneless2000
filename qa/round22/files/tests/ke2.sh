apt-cache search --names-only '^linux-image-7.*generic$' | sort -V | tail -n 5
K=$(apt-cache search --names-only '^linux-image-7.*generic$' | cut -d' ' -f1 | sort -V | grep -v "$(uname -r)" | tail -n 1); echo install $K
[ -n "$K" ] || K="--reinstall linux-image-$(uname -r)"
DEBIAN_FRONTEND=noninteractive apt-get install -y $K ${K/image/modules} 2>&1 | tail -n 5; update-initramfs -u -k all 2>&1 | tail -n 2; update-grub 2>&1 | tail -n 3; sync
ls -la /boot; grep -c menuentry /boot/grub/grub.cfg; grep "menuentry '" /boot/grub/grub.cfg | cut -c1-90
