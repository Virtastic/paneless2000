cd ~; mkdir -p t; cd t; echo hello > a.txt; python3 - <<'P'
import zipfile
z=zipfile.ZipFile('a.zip','w'); z.write('a.txt'); z.close()
P
tar czf a.tgz a.txt; soffice --headless --convert-to pdf a.txt >/dev/null 2>&1; ls /usr/share/backgrounds | head -3
f=$(find /usr/share -name '*.jpg' -size +30k | head -1); cp "$f" p.jpg; find /usr/share /usr/lib -name '*.wav' -o -name '*.ogg' | head -1 | xargs -I{} cp {} s.wav
which ffmpeg gst-launch-1.0; gst-launch-1.0 -q videotestsrc num-buffers=200 ! vp8enc ! webmmux ! filesink location=v.webm 2>&1 | tail -1
echo '<svg xmlns="http://www.w3.org/2000/svg" width="90" height="90"><rect width="50" height="50"/></svg>' > d.svg; echo '# hi' > r.md; echo '{}' > j.json; echo 'a=1' > c.conf; echo "BEGIN:VCALENDAR
END:VCALENDAR" > e.ics; printf 'x' > n.xyz; cp a.zip b.7z; truncate -s 1M i.iso; echo 'a' > k.epub; ls -la
for x in *; do m=$(gio info -a standard::content-type "$x" | tail -1 | sed 's/.*: //'); echo "$x $m $(xdg-mime query default $m)"; done
