#!/bin/bash
# inside the sandbox: restart Explorer's single process with fake printers, network and drives
# usage: exp.sh [ENV=val ...] [-- paneless-explorer args]
export PATH=/tmp/k/fakecups:$PATH PANELESS_NET_MOCK=1
while [ $# -gt 0 ] && [ "$1" != -- ]; do export "$1"; shift; done; shift
pkill -f '/explorer[.]py'; sleep 0.5
paneless-explorer --daemon >>/tmp/t/exp.log 2>&1 & sleep 1.5
[ $# -gt 0 ] && paneless-explorer "$@" >>/tmp/t/exp.log 2>&1
