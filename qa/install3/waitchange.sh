#!/bin/bash
# waitchange.sh OUT.png MAXSEC : screendump until the image differs from OUT.png (or timeout)
Q=$(dirname "$0"); out=$1; max=${2:-60}; old=$(md5sum < "$out" 2>/dev/null)
for ((i=0;i<max;i+=3)); do sleep 3; $Q/q shot /var/tmp/paneless-qa-install2/w.png >/dev/null; n=$(md5sum < /var/tmp/paneless-qa-install2/w.png)
 [ "$n" != "$old" ] && { cp /var/tmp/paneless-qa-install2/w.png "$out"; echo changed after $i; exit 0; }; done; echo timeout
