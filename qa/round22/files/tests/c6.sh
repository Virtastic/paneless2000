truncate -s 500M /root/w.img; mkfs.ext4 -q /root/w.img; mkdir -p /mnt/w; mount /root/w.img /mnt/w; chmod 777 /mnt/w
python3 - <<'P'
import subprocess
p='/usr/local/lib/paneless/cmd/wintools'; t=open(p).read().replace('keep = 256 << 20','keep = 16 << 20'); open('/usr/local/lib/paneless/cmd/wintools-t','w').write(t)
P
echo "SECRET-TEXT-1234" > /mnt/w/s; sync; rm /mnt/w/s; sync; echo 3 > /proc/sys/vm/drop_caches; grep -c SECRET-TEXT-1234 -a /root/w.img
cat /usr/local/bin/cipher 2>/dev/null | head -n 5; ls -l $(which cipher)
su test -c "cd /mnt/w; python3 /usr/local/lib/paneless/cmd/wintools-t cipher /w:/mnt/w"; ls -la /mnt/w; sync; grep -c SECRET-TEXT-1234 -a /root/w.img
rm /usr/local/lib/paneless/cmd/wintools-t; umount /mnt/w; rm /root/w.img
