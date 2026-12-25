# test network with 802.1X: hostapd's own logon server on a simulated card
set -e
mkdir -p /root/eap; cd /root/eap
if [ ! -e ca.pem ]; then
openssl req -x509 -newkey rsa:2048 -nodes -keyout ca.key -out ca.pem -days 3000 -subj "/O=Example University/CN=Example University CA" 2>/dev/null
mk() { openssl req -newkey rsa:2048 -nodes -keyout $1.key -out $1.csr -subj "/O=Example University/CN=$2" 2>/dev/null; openssl x509 -req -in $1.csr -CA ca.pem -CAkey ca.key -CAcreateserial -out $1.pem -days 2000 -extfile <(echo "$3") 2>/dev/null; }
mk srv radius.example.com "subjectAltName=DNS:radius.example.com
extendedKeyUsage=serverAuth"
mk cli anna@example.com "subjectAltName=email:anna@example.com
extendedKeyUsage=clientAuth"
openssl pkcs12 -export -in cli.pem -inkey cli.key -certfile ca.pem -out cli.pfx -passout pass:abc
fi
cat > users <<'U'
"anna@example.com" TLS
"anna" PEAP,TTLS
"UNI\anna" PEAP,TTLS
"wired" MD5 "eapword"
"anna" MSCHAPV2,GTC,TTLS-PAP,TTLS-MSCHAPV2 "eapword" [2]
"UNI\anna" MSCHAPV2 "eapword" [2]
U
modprobe mac80211_hwsim radios=2; sleep 2
ip netns add ap 2>/dev/null || true
P=$(cat /sys/class/net/wlan1/phy80211/name 2>/dev/null || true)
[ -z "$P" ] || iw phy $P set netns name ap
ip netns exec ap sh -c 'ip link set lo up; ip addr add 10.77.0.1/24 dev wlan1; ip link set wlan1 up' 2>/dev/null || true
cat > ap.conf <<'U'
interface=wlan1
driver=nl80211
ssid=eduroam
hw_mode=g
channel=1
wpa=2
wpa_key_mgmt=WPA-EAP
rsn_pairwise=CCMP
ieee8021x=1
eap_server=1
eap_user_file=/root/eap/users
ca_cert=/root/eap/ca.pem
server_cert=/root/eap/srv.pem
private_key=/root/eap/srv.key
U
systemctl stop ap ds 2>/dev/null || true; systemctl reset-failed ap ds 2>/dev/null || true
systemd-run --unit ap ip netns exec ap hostapd /root/eap/ap.conf
systemd-run --unit ds ip netns exec ap dnsmasq -d --port=0 --interface=wlan1 --bind-interfaces --dhcp-range=10.77.0.10,10.77.0.50
install -o test -g test ca.pem /home/test/university.cer; install -o test -g test cli.pfx /home/test/anna.pfx
sleep 3; ip netns exec ap iw dev wlan1 info | grep ssid
