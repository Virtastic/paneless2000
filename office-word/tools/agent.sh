#!/bin/bash
# guest side: run /mnt/s/cmd/*.sh as xubuntu, write output to /mnt/s/out/NAME.out
while true; do
  for f in /mnt/s/cmd/*.sh; do
    [ -e "$f" ] || continue
    n=$(basename "$f" .sh); mv "$f" /tmp/$n.sh
    ( cd /home/xubuntu; timeout 600 sudo -u xubuntu -H bash /tmp/$n.sh > /tmp/$n.out 2>&1; mv /tmp/$n.out /mnt/s/out/$n.out ) &
  done
  sleep 0.3
done
