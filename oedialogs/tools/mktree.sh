#!/bin/bash
# test tree = the oexpress/ test tree layout plus this folder's rootfs, in our own directory (nothing of oexpress/ is changed)
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
EXTRA="$P/oedialogs/rootfs" bash "$P/oexpress/tools/mktree.sh" "${1:-/var/tmp/paneless-oedialogs/tree}"
