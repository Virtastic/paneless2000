#!/bin/bash
# small icons + expanded lists (mock printers/connections)
FD="$(cd "$(dirname "$0")/.." && pwd)"; O=/tmp/paneless-scratch/sh3; . $FD/tools/lib.sh
$FD/tools/run.sh cmd 'cp /tmp/fd/work/startmenu/rootfs/usr/local/bin/paneless-startmenu /usr/local/bin/; cp /tmp/fd/rootfs/usr/local/lib/paneless/startmenu-connections /usr/local/lib/paneless/'; sleep .5
mkdir -p $O/t-s3/bin; printf '#!/bin/sh\necho HP_LaserJet_4000\necho Canon_BJC-6000\n' > $O/t-s3/bin/lpstat; chmod +x $O/t-s3/bin/lpstat
$FD/tools/run.sh cmd 'paneless-startmenu --quit; cp /tmp/t/bin/lpstat /usr/local/bin/lpstat'; sleep 1
{ echo '[menu]'; echo "small_icons=$1"; echo expand_printers=true; echo expand_network=true; echo show_logoff=true; } > $O/t-s3/home/.config/paneless/startmenu.conf
$FD/tools/run.sh cmd 'PANELESS_NET_MOCK=1 exec paneless-startmenu >/tmp/t/sm.log 2>&1'; sleep 3
