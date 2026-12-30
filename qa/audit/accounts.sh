export PKEXEC_UID=1000; H=/usr/local/libexec/paneless-lusrmgr-helper
id u23 >/dev/null 2>&1 || { mkdir -p /home/u23; useradd -d /home/u23 -s /bin/bash u23; chown -R u23: /home/u23; }; echo secret > /home/u23/s.txt; chown u23: /home/u23/s.txt
echo '{"do":"user-delete","name":"u23"}' | $H; echo rc $?; stat -c '%U %a %n' /home/u23
curl -s http://10.0.2.2:8157/audit/fix.tgz | tar xz --no-same-owner -C /; PW=$(openssl rand -hex 8)Aa1
echo '{"do":"user-add","name":"u23","full":"U","desc":"","fixed":false,"disabled":false,"password":"'$PW'"}' | $H; echo rc $?; id u23; getent passwd u23; ls -ld /home/*; runuser -u u23 -- sh -c 'cd; pwd; touch ok && echo can write'
echo '{"do":"user-delete","name":"u23"}' | $H; ls -ld /home/*; ls /home/u23
