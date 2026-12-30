#!/bin/bash
# In a test machine, as root: every driver the running system needs is refused, in the helper itself.
H=/usr/local/libexec/paneless-admintools-helper; bad=0
for n in $(cut -d' ' -f1 /proc/modules) ext4 '../x' 'a b' '-f' '' nosuchdriver; do
    out=$(python3 -I - "$n" <<'P'
import importlib.machinery, importlib.util, sys
l = importlib.machinery.SourceFileLoader('h', '/usr/local/libexec/paneless-admintools-helper')
h = importlib.util.module_from_spec(importlib.util.spec_from_loader('h', l)); l.exec_module(h)
n = sys.argv[1]
print('free' if n in h.loaded_drivers() and not h.driver_busy(n) else 'refused')
P
)
    if [ "$out" = refused ]; then
        $H driver-stop "$n" 2>/dev/null && { echo "STOPPED $n"; bad=1; }
        case $n in dmi_sysfs|mac_hid|msr|lp|ppdev|parport*) ;; *) $H driver-startup "$n" disabled 2>/dev/null && { echo "DISABLED $n"; bad=1; };; esac
    else echo "may be stopped: $n"; fi
done
[ $bad = 0 ] && echo "all others refused"
