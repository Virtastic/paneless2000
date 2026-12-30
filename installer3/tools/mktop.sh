#!/bin/bash
# top overlay layer for the harness: the patched installer/ files + this folder's new files
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; TOP=/tmp/paneless-scratch/i3/top
rm -rf $TOP; mkdir -p $TOP; cp -a $FD/work/b/installer/rootfs/. $TOP/; cp -a $FD/rootfs/. $TOP/
# the live session's bind mounts, done by hand: whitelabel folder
mkdir -p $TOP/usr/share/desktop-provision; cp -a $TOP/usr/share/paneless/desktop-provision/. $TOP/usr/share/desktop-provision/
