#!/bin/bash
# f8esc.sh OUTDIR : reset (recordfail menu must be armed), wait for the OS list, F8, Down, Enter
# (Safe Mode with Networking), then hammer Esc for 12 s during the configfile reload; shots each second.
G=$(dirname "$0"); py=/tmp/paneless-scratch/venv/bin/python
$G/q hmp system_reset >/dev/null
for i in $(seq 60); do sleep 0.5; $G/q shot /var/tmp/paneless-grubinst/w.png >/dev/null
  $py -c "from PIL import Image; im=Image.open('/var/tmp/paneless-grubinst/w.png').convert('RGB'); import sys; sys.exit(0 if im.size==(640,480) and im.getpixel((300,67))[0]>120 else 1)" && break; done
sleep 1; $G/q key f8 >/dev/null; sleep 1; $G/q key down >/dev/null; sleep 0.3; $G/q key ret >/dev/null
$py -I $G/hammer.py "$1" --secs ${SECS:-12} --every 0.15 --shot-every 1
