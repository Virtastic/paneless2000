#!/bin/bash
# Regenerate installer2/patches/*.patch from installer2/work/{a,b} (a = copy of the current tree).
cd "$(dirname "$0")/../work" || exit 1
P=../patches; rm -f $P/*.patch
d() { diff -uN --label "a/$1" --label "b/$1" "a/$1" "b/$1"; }
R=installer/rootfs
{ d $R/usr/local/lib/paneless/installer/installer-strings
  d $R/etc/systemd/system/paneless-installer-strings.service
  d $R/usr/local/bin/subiquity.os-prober
  d $R/usr/share/paneless/installer/storage-windows.svg
  d chroot-setup.sh; } > $P/0001-installer-windows2000-names.patch
d build.sh > $P/0002-build-install-source-name.patch
d $R/usr/local/bin/paneless-setup > $P/0003-setup-launcher-no-maximize.patch
d $R/usr/local/lib/paneless/installer/setup-welcome.py > $P/0004-OPTIONAL-welcome-cancel-button.patch
wc -l $P/*.patch
