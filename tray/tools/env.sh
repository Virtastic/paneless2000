# shared by the tray/ harness scripts: private copy of the unpacked image (btrfs copy of hidpi2's test root)
B=/var/tmp/paneless-tray
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
R=$B/root
