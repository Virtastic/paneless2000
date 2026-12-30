# slow.sh TOOL before|after MB : run the helper with TOOL held up, so that the plug can be pulled there
T=/usr/sbin/$1; cp $T /root/real-$1
if [ $2 = before ]; then echo -e "#!/bin/sh\necho reached > /dev/ttyS0; sleep 60; exec /root/real-$1 \"\$@\"" > /root/slow
else echo -e "#!/bin/sh\n/root/real-$1 \"\$@\"; echo reached > /dev/ttyS0; sleep 60" > /root/slow; fi
chmod 755 /root/slow; mount --bind /root/slow $T; setsid /usr/local/libexec/paneless-admintools-helper paging-file $3 >/dev/null 2>&1 & sleep 8; ls -ls /swap.img* | cut -c1-80
