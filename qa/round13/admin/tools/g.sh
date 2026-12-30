#!/bin/bash
# g.sh u 'CMD' | wins | anything of t.sh : drives the test machine r13-admin
cd "$(dirname "$0")/../../../.."; export W=/var/tmp/paneless-winapps; T="update/tests/vm/t.sh r13-admin"
case $1 in
 u) $T r "/tmp/n/asuser $(printf %q "$2")" ${3:-30};;
 bg) $T r "(/tmp/n/asuser $(printf %q "$2") >/tmp/n/log 2>&1 &)" 10;;
 wins) $T r /tmp/n/wins 20;;
 put) mkdir -p $W/serve13/admin; shift; for f in "$@"; do cp "$f" $W/serve13/admin/; $T r "cd /tmp/n && curl -sO http://10.0.2.2:8160/admin/$(basename $f)" 20; done;;
 *) $T "$@";;
esac
