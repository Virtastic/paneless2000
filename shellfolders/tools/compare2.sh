#!/bin/bash
# second round: ours above, real Windows 2000 below, at 1x and 2x (the real picture doubled), into shellfolders/compare/
# the shots come from tools/shots2.sh and are kept in shots/after2/{1x,2x}
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1; mkdir -p compare; F=$(fc-match -f '%{file}' 'DejaVu Sans'); r=refs
# g NAME  shot real label  shot real label ...   ('-' = no real picture found)
g() { local n=$1 z s a b t; shift; for z in 1 2; do s=shots/after2/${z}x; a=(); b=(); set -- "$@"; local v=("$@") i; for ((i=0; i<${#v[@]}; i+=3)); do
    a+=(-label "ours ${z}x: ${v[i+2]}" "$s/${v[i]}.png"); [ "${v[i+1]}" = - ] || b+=(-label "real Windows 2000: ${v[i+1]%%.*}" \( "$r/${v[i+1]}[0]" -filter point -resize $((z*100))% \)); done
  t=$(mktemp -d /tmp/paneless-scratch/sf/cmp-XXXXXX); M=(magick montage -font "$F" -pointsize $((12*z)) -tile x1 -geometry "+$((6*z))+$((6*z))" -gravity north -background '#f4f4f4')
  "${M[@]}" "${a[@]}" "$t/a.png" < /dev/null; if [ ${#b[@]} -gt 0 ]; then "${M[@]}" "${b[@]}" "$t/b.png" < /dev/null; magick "$t/a.png" "$t/b.png" -append "compare/compare-$n-${z}x.png"; else cp "$t/a.png" "compare/compare-$n-${z}x.png"; fi
  echo "compare/compare-$n-${z}x.png $(identify -format '%wx%h' "compare/compare-$n-${z}x.png")"; done; }
g addprinter-a ap-welcome digi-addprinter-1-welcome.jpg welcome ap-where digi-addprinter-2-local.jpg 'local or network' ap-port digi-addprinter-3-port.jpg port ap-driver digi-addprinter-5-driver.jpg driver
g addprinter-b ap-name digi-addprinter-6-name.jpg name ap-sharing digi-addprinter-7-sharing.jpg sharing ap-test digi-addprinter-8-testpage.jpg 'test page' tcp-add reskit-tcpip-port-wizard.gif 'TCP/IP port'
g printer-properties pp-General digi-addprinter-9-properties.jpg General pp-Sharing epson-prop-sharing.gif Sharing pp-Ports epson-prop-ports.gif Ports
g network-wizard nc-type reskit-network-connection-wizard.gif 'connection type' nc-dest snapgear-ncw-destination.png destination nc-finish snapgear-ncw-finish.png finish
g no-reference-printer ap-locate - locate ap-browse - browse ap-finish - finish pp-Advanced - Advanced pp-Device - 'Device Settings' pf-layout - Preferences pf-advanced - 'Advanced Options'
g no-reference-network nc-welcome - welcome nc-isp - 'broadband account' nc-avail - availability nc-connect - Connect nc-error - 'wrong password' nc-folder - folder ad-list - 'Address list'
