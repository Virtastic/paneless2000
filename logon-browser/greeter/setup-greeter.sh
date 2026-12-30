#!/bin/bash
# PANELESS "Log On to Windows" greeter. Source/run INSIDE the chroot after the rootfs overlay
# (logon-browser/greeter/rootfs) has been copied to /. Needs the build-time APT array from
# chroot-setup.sh when sourced; standalone it uses plain apt-get.
set -euo pipefail
APT_OPTS=("${APT[@]:-}")
[ -n "${APT_OPTS[0]}" ] || APT_OPTS=()
apt-get "${APT_OPTS[@]}" install -y -qq --no-install-recommends \
  python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-lightdm-1 lightdm-gtk-greeter fonts-wine >/dev/null
chmod 755 /usr/sbin/paneless-greeter
python3 -m py_compile /usr/share/paneless-greeter/paneless-greeter.py
# lightdm-gtk-greeter stays installed as the automatic fallback (and keeps 99_paneless.conf)
