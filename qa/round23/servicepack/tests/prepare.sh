#!/bin/bash
# prepare.sh PACKS: inside the test machine, as root. A certificate authority, server certificates and a signing key that exist only here; the pages of the test server.
set -e; K=/root/sp; W=/root/sp/www; PK=$1; umask 022; rm -rf /root/sp/www; mkdir -p $W; cd $K
if [ ! -f ca.pem ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.pem -days 30 -subj "/CN=Test authority of this machine" -addext "keyUsage=critical,keyCertSign,cRLSign" 2>/dev/null
  openssl req -newkey rsa:2048 -nodes -keyout srv.key -out srv.csr -subj "/CN=updates.test" 2>/dev/null
  openssl x509 -req -in srv.csr -CA ca.pem -CAkey ca.key -CAcreateserial -days 30 -out srv.pem -extfile <(printf "subjectAltName=DNS:updates.test,DNS:files.test,DNS:api.github.com\nauthorityKeyIdentifier=keyid\nbasicConstraints=CA:FALSE\n") 2>/dev/null
  openssl req -x509 -newkey rsa:2048 -nodes -keyout bad.key -out bad.pem -days 30 -subj "/CN=unknown.test" -addext "subjectAltName=DNS:unknown.test" 2>/dev/null
  cp ca.pem /usr/local/share/ca-certificates/sp-test.crt; update-ca-certificates >/dev/null 2>&1
  grep -q updates.test /etc/hosts || echo "127.0.0.1 updates.test files.test unknown.test plain.test" >> /etc/hosts
  ssh-keygen -q -t ed25519 -N '' -C throwaway -f key; ssh-keygen -q -t ed25519 -N '' -C stranger -f other
fi
echo "windows-2000 namespaces=\"windows2000-update\" $(cut -d' ' -f1,2 key.pub)" > signers
echo "windows-2000 $(cut -d' ' -f1,2 key.pub)" > anyuse
sign() { rm -f "$2.sig"; ssh-keygen -q -Y sign -n "${3:-windows2000-update}" -f "$1" "$2" 2>/dev/null; }
page() { # NAME RELEASE FILE [release named in latest.json]
  local d=$W/$1 n=${4:-$2}; mkdir -p $d; cp "$3" $d/Windows2000-Update-$n.deb; sign key $d/Windows2000-Update-$n.deb
  printf '{"release": %s, "file": "Windows2000-Update-%s.deb", "size": %s, "sha256": "%s", "changes": "Faster start.\\n\\nFixes for printing."}\n' $n $n $(stat -c %s "$3") $(sha256sum < "$3" | cut -d' ' -f1) > $d/latest.json; }
page newer 21 $PK/21.deb; page same 20 $PK/20.deb; page older 19 $PK/19.deb; page github 21 $PK/21.deb
for i in cut cutalways norange slow redirect tohttp longer slowjson wronghash changed stranger purpose nosig huge bigjson markup owner; do cp -a $W/newer $W/$i; done
sed -i 's/"sha256": "..../"sha256": "0000/' $W/wronghash/latest.json
printf 7 | dd of=$W/changed/Windows2000-Update-21.deb bs=1 seek=24 conv=notrunc 2>/dev/null; dpkg-deb -I $W/changed/Windows2000-Update-21.deb >/dev/null; ! cmp -s $W/newer/Windows2000-Update-21.deb $W/changed/Windows2000-Update-21.deb   # a date in the archive's head: still a good package
 sed -i "s/\"sha256\": \"[0-9a-f]*/\"sha256\": \"$(sha256sum < $W/changed/Windows2000-Update-21.deb | cut -d' ' -f1)/" $W/changed/latest.json
sign other $W/stranger/Windows2000-Update-21.deb; sign key $W/purpose/Windows2000-Update-21.deb file; rm -f /root/sp/www/nosig/Windows2000-Update-21.deb.sig
page replay 21 $PK/21.deb 22                   # 21 with its good signature, offered as 22
page note 21 $PK/21says22.deb                  # signed; package and note disagree
sed -i 's/"size": [0-9]*/"size": 9000000000/' $W/huge/latest.json
head -c 3000000 /dev/zero | tr '\0' ' ' >> $W/bigjson/latest.json
mkdir -p $W/path $W/option $W/types $W/list
sed 's|"file": "[^"]*"|"file": "../../../etc/passwd"|' $W/newer/latest.json > $W/path/latest.json
sed 's|"file": "[^"]*"|"file": "--reinstall"|' $W/newer/latest.json > $W/option/latest.json
echo '{"release": true, "file": ["x"], "size": "21", "sha256": null}' > $W/types/latest.json; echo '[[[' > $W/list/latest.json
python3 -I - $W/markup/latest.json <<'P'
import json, sys
j = json.load(open(sys.argv[1])); j['changes'] = '<span size="99999">BIG</span> & <a href="x">click</a>\n$(touch /tmp/owned) `id` \u202egnp.exe \x1b[31mred\x07 --force ../../etc'; j['name'] = '<b>Evil</b>'; j['title'] = 'Virtastic'; json.dump(j, open(sys.argv[1], 'w'))
P
sed -i 's/Faster start/Made by updates.test, see https:\/\/updates.test/' $W/owner/latest.json
python3 -I -c 'import json,sys; [json.load(open("/root/sp/www/%s/latest.json" % d)) for d in ("path", "option", "huge", "owner", "markup")]'; echo prepared
