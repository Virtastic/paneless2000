#!/bin/bash
# copy changed oedialogs files into the running test tree (picked up when a dialog is opened again; modules need a restart)
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; cp -a "$P/rootfs/." /var/tmp/paneless-oedialogs/tree/
