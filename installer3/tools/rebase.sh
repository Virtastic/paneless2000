#!/bin/bash
# refresh work/a from the current tree and re-apply my edits (work/a -> work/b diff) on top
cd "$(dirname "${BASH_SOURCE[0]}")/../work" || exit 1
diff -ruN a b > /tmp/paneless-scratch/i3/my-edits.diff
rm -rf a b; mkdir -p a/installer
cp -a ../../installer/rootfs ../../installer/tools a/installer/; cp -a ../../chroot-setup.sh ../../build.sh a/
cp -a a b; cd b && patch -p1 < /tmp/paneless-scratch/i3/my-edits.diff
