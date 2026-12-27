D="/home/test/My Documents"
printf 'files-102\nfiles-102\n' | smbpasswd -a -s test
sed '/^\[/,$!d' /etc/samba/smb.conf | sed '/^\[global\]/,/^\[/!d' | sed '$d' > /tmp/smb.conf; printf '[global]\n' | cat - > /tmp/x; [ -s /tmp/smb.conf ] || cp /tmp/x /tmp/smb.conf
printf '\n[enc]\npath=%s\nread only=no\nvalid users=test\n' "$D/Empty" >> /tmp/smb.conf
smbd -s /tmp/smb.conf -p 4455 -D; sleep 3
echo 'username=test' > /root/c; echo 'password=files-102' >> /root/c; chmod 600 /root/c
cd /tmp; T(){ rm -f /tmp/n.txt; smbclient //localhost/enc -p 4455 -A /root/c -c 'ls; get new.txt /tmp/n.txt; put /etc/hostname h.txt' 2>&1 | tail -n 8; cat /tmp/n.txt; }
T; lsattr "$D/Empty"
echo "--- wine"
printf 'type "C:\\home\\test\\My Documents\\Empty\\new.txt"\r\necho wine> "C:\\home\\test\\My Documents\\Empty\\w.txt"\r\n' > /home/test/w.bat; ls -l /home/test/.wine/dosdevices
su test -c "cd ~; WINEDEBUG=-all timeout 100 wine cmd /c w.bat"; cat "$D/Empty/w.txt"; lsattr "$D/Empty/w.txt"
echo "--- logged off"; loginctl terminate-user test; sleep 8; ls "$D/Empty" | head -n 2; T
echo ---; pkill -x smbd; rm /root/c /home/test/w.bat
