#!/bin/bash
# inside the sandbox only: put the stand-ins where printadmin.py looks for the real tools (/usr/sbin, /usr/bin of the private overlay)
[ -d /tmp/k/fakecups ] && [ -d /tmp/t/c ] || exit 1
for n in lpadmin lpinfo cupsctl cupsenable cupsdisable; do cp --remove-destination /tmp/k/fakecups/cupsfake /usr/sbin/$n; done
for n in lpstat lpoptions lp cancel pkexec; do cp --remove-destination /tmp/k/fakecups/cupsfake /usr/bin/$n; done
echo fakes installed
