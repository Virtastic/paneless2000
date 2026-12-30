#!/bin/bash
# cam.sh [arguments]: the camera window alone, in the session of the user
pkill -f "bin/paneless-camer[a]"; bash x.sh "setsid paneless-camera $* >/tmp/cam.log 2>&1 </dev/null & sleep 6"; ps -u test -o pid,args | grep -i camer; cat /tmp/cam.log; bash x.sh "xprop -root _NET_CLIENT_LIST; fuser -v /dev/video0 2>&1 | tail -1"
