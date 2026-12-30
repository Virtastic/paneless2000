#!/bin/bash
# after t2-unattended.sh on the protected image: LibreOffice fallback, start check, panel security update
export DEBIAN_FRONTEND=noninteractive
P=0; F=0; ok(){ if eval "$2"; then echo "PASS $1"; P=$((P+1)); else echo "FAIL $1"; F=$((F+1)); fi; }
R=/usr/local/sbin/paneless-reapply; L=/var/log/paneless-reapply.log; O=/usr/lib/libreoffice/share; M=$O/config/soffice.cfg/modules; B=/usr/share/paneless/reapply/files
starts(){ rm -rf /tmp/lo; mkdir /tmp/lo; echo a,b >/tmp/lo/t.csv; (cd /tmp/lo; HOME=/tmp/lo timeout 60 soffice -env:UserInstallation=file:///tmp/lo/p --headless --convert-to pdf t.csv >/dev/null 2>&1); [ -s /tmp/lo/t.pdf ]; }
echo "== after the LibreOffice update with a new menu format"
ok "all LibreOffice packages updated" "! dpkg-query -W -f '\${Version}\n' 'libreoffice-*' | grep -q 26.04.1$"
ok "sofficerc still ours, new one parked" "grep -q '^Logo=0' /etc/libreoffice/sofficerc && grep -q NewKey /etc/libreoffice/sofficerc.dpkg-dist"
ok "Calc menu bar: Ubuntu's (new format)" "[ \$(readlink $M/scalc/menubar/menubar.xml) = menubar.xml.distrib ]"
ok "Word status bar (diverted by chroot-setup): Ubuntu's" "[ \$(readlink $M/swriter/statusbar/statusbar.xml) = statusbar.xml.libreoffice ]"
for f in scalc/toolbar/standardbar.xml scalc/statusbar/statusbar.xml simpress/menubar/menubar.xml swriter/menubar/menubar.xml; do ok "$f: ours" "cmp -s $M/$f $B$M/$f"; done
ok "--check says so and exits 0" "$R --check | grep -c \"^Ubuntu's\" | grep -qx 2 && $R --check >/dev/null"
ok "LibreOffice starts" starts
echo "== an update brings the old format back"
sed -i 's#example.org/2030/menu#openoffice.org/2001/menu#; s#http://openoffice#http://openoffice#' $M/scalc/menubar/menubar.xml.distrib; $R --hook
ok "ours is back in use" "cmp -s $M/scalc/menubar/menubar.xml $B$M/scalc/menubar/menubar.xml && [ ! -L $M/scalc/menubar/menubar.xml ]"
echo "== switching by hand"
$R --ubuntu '*/simpress/*' | tail -1; ok "Impress: Ubuntu's menus" "[ -L $M/simpress/menubar/menubar.xml ]"; $R --hook; ok "stays so" "[ -L $M/simpress/menubar/menubar.xml ]"
$R --ours '*/simpress/*' | tail -1; ok "Impress: ours again" "cmp -s $M/simpress/menubar/menubar.xml $B$M/simpress/menubar/menubar.xml"
echo "== a setting the new version refuses"
X=$O/registry; cp $X/paneless-ppt.xcd /tmp/ppt.xcd
cat > $X/paneless-ppt.xcd <<'Z'
<?xml version="1.0"?><oor:data xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:oor="http://openoffice.org/2001/registry"><dependency file="main"/><oor:component-data oor:package="org.openoffice.Office" oor:name="Common"><node oor:name="Misc"><prop oor:name="FirstRun"><value>abc</value></prop></node></oor:component-data></oor:data>
Z
ok "LibreOffice is broken by it" "! starts"
$R --hook; ok "only that file is off" "[ -e $X/paneless-ppt.xcd.off ] && [ -e $X/paneless-excel.xcd ] && [ -e $X/paneless-word.xcd ] && [ -e $X/paneless-office.xcd ]"
ok "LibreOffice starts again" starts
cp /tmp/ppt.xcd $X/paneless-ppt.xcd.off; touch /var/lib/dpkg/info/libreoffice-core.list; $R --hook; ok "tried again after the next update, back on" "[ -e $X/paneless-ppt.xcd ] && [ ! -e $X/paneless-ppt.xcd.off ]"
echo "== security update of the panel"
sed -i 's#/mnt/repo2#/mnt/repo3#' /etc/apt/sources.list.d/t.list; apt-get update >/dev/null 2>&1; apt-cache policy xfce4-panel | sed -n 2,3p
unattended-upgrade >/tmp/uu3.log 2>&1; ok "unattended-upgrades installs it" "dpkg-query -W xfce4-panel libxfce4panel-2.0-4 | grep -c 1ubuntu0.1 | grep -qx 2"
$R --check | grep LOST; ok "dpkg is clean" "[ -z \"\$(dpkg --audit)\" ]"
echo "== speed"; for i in 1 2 3; do /usr/bin/time -f '%es %MKB hook, nothing to do' $R --hook; done
cat $L; echo "$P passed, $F failed"
