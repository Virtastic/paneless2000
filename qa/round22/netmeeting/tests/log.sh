#!/bin/bash
grep -v "dbus-daemon\|fusermount\|discover_other\|libEGL\|MESA" /tmp/A.log /tmp/B.log /tmp/R.log 2>/dev/null
