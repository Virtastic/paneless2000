#!/bin/bash
# the password windows of nm-applet (Wi-Fi) and of the two VPN types, each opened directly: t-net.sh SCALE OUTDIR [wifi vpn pptp]
cd "$(dirname "$0")"; S=$1 O=$2; shift 2; ./cycle.sh $S balloon >/dev/null; ./run.sh bg "exec python3 /tmp/k/mock_nm.py" >/dev/null; sleep 1.5
for k in ${*:-wifi vpn pptp}; do
  case $k in
  wifi) a=$(./run.sh bg 'exec python3 /tmp/k/wifiask.py');;
  vpn) a=$(./run.sh bg 'printf "DATA_KEY=connection-type\nDATA_VAL=password\nDATA_KEY=password-flags\nDATA_VAL=2\nDATA_KEY=username\nDATA_VAL=User\nDONE\n\n" | /usr/libexec/nm-openvpn-auth-dialog -u 11111111-2222-3333-4444-555555555555 -n Office -s org.freedesktop.NetworkManager.openvpn -i');;
  pptp) a=$(./run.sh bg 'printf "DATA_KEY=gateway\nDATA_VAL=vpn.example.com\nDATA_KEY=user\nDATA_VAL=User\nDATA_KEY=password-flags\nDATA_VAL=2\nDONE\n\n" | /usr/libexec/nm-pptp-auth-dialog -u 11111111-2222-3333-4444-555555555555 -n Office -s org.freedesktop.NetworkManager.pptp -i');;
  esac
  sleep 4; ./run.sh shot $O/net-$k.png; grep -v "^$" $a | head -5
  ./run.sh in 'pkill -f wifiask.py; pkill -f "nm-.*-auth-dialog"; sleep 1'
done; ./run.sh stop
