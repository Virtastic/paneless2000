#!/bin/bash
# sig.sh DISK PAGE: the header of hiberfil.sys as it lies on the disk (host side)
d=/var/tmp/paneless-update/vm/$1.raw; s=$(sfdisk -d $d | awk -F'[=,]' '/raw2/{gsub(/ /,"",$2);print $2}'); o=$((s*512+$2*4096))
echo "$(dd if=$d bs=1 skip=$((o+4086)) count=10 2>/dev/null | tr -d '\0') | $(dd if=$d bs=1 skip=$o count=200 2>/dev/null | tr -d '\0')"
