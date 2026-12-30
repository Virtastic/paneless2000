R=$1; exec bwrap --ro-bind $R / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --tmpfs /var/cache/fontconfig --tmpfs /home --setenv HOME /home/u --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME --setenv LC_ALL C.UTF-8 --setenv PATH /usr/bin:/bin bash -c '
q() { fc-match -f "%{family} | %{style} | %{file} | %{pixelsize} %{antialias} %{hinting} %{hintstyle} %{embeddedbitmap} %{autohint} %{rgba}\n" "$1"; }
names=$(fc-list : family | tr "," "\n" | sort -u | sed "s/^/F:/"); IFS=$(printf "\n")
{ fc-list : family | tr "," "\n" | sort -u; printf "%s\n" Tahoma "MS Sans Serif" "MS Shell Dlg" "MS Shell Dlg 2" Verdana Arial "Courier New" "Lucida Console" "Terminal" Marlett System Fixedsys sans serif monospace "Segoe UI" Helvetica Ubuntu "Microsoft Sans Serif" "Times New Roman"; } | sort -u | while read -r f; do
 for s in 8 9 10 11 12 16 24; do for w in "" :bold; do echo "$f-$s$w => $(q "$f-$s$w")"; done; done; for z in 11 22 13 26; do echo "$f px$z => $(q "$f:pixelsize=$z")"; done; echo "$f sort: $(fc-match -s "$f" file | head -12 | tr "\n" " ")"; done
echo LIST; fc-list | sort
for l in ja zh-cn el ru ar he hi th; do echo "lang $l $(q "Tahoma-8:lang=$l")"; done'
