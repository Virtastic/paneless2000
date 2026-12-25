cat > /root/eap/psk.conf <<'U'
interface=wlan1
driver=nl80211
ssid=Home
hw_mode=g
channel=1
wpa=2
wpa_key_mgmt=WPA-PSK
rsn_pairwise=CCMP
wpa_passphrase=KEY
U
sed -i "s/=KEY/=$1/" /root/eap/psk.conf
systemctl stop ap; systemctl reset-failed ap 2>/dev/null; systemd-run --unit ap ip netns exec ap hostapd /root/eap/psk.conf
