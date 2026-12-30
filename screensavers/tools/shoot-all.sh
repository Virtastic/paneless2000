#!/bin/bash
# Render every saver at the Pixelbook's native 2400x1600 (and as a 152x112 Display-tab preview)
# into screenshots/ours-<id>.png / ours-preview-<id>.png. Fixed seed + fixed timestep.
D=$(dirname "$0")
declare -A FR=([logon]=3 [starfield]=90 [mystify]=150 [marquee]=70 [beziers]=200 [pipes]=1300 [text3d]=75 [flyingobjects]=60 [maze]=22 [flowerbox]=95 [blank]=2)
declare -A SEED=([logon]=11 [pipes]=4 [text3d]=2 [mystify]=3 [beziers]=5)
for id in ${@:-logon starfield mystify marquee beziers pipes text3d flyingobjects maze flowerbox blank}; do
  $D/ub.sh -r 2400x1600 paneless-ssaver $id --window 2400x1600 --snapshot /mnt/work/screenshots/ours-$id.png --frames ${FR[$id]} --seed ${SEED[$id]:-1} || echo "FAIL $id"
  pf=${FR[$id]}; [ $id = pipes ] && pf=1500
  $D/ub.sh -r 2400x1600 paneless-ssaver $id --window 152x112 --snapshot /mnt/work/screenshots/ours-preview-$id.png --frames $pf --seed ${SEED[$id]:-1} || echo "FAIL preview $id"
  echo "shot $id"
done
