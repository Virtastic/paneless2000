A=$(ls -d /var/lib/paneless/efs/work/1000/key-*); L=$(python3 -c "import json;print(json.load(open('/var/lib/paneless/efs/users/1000.json'))['login'])")
chk() { fscrypt lock "$A" --all-users --quiet 2>&1 | tail -n 1; ls "$A" | head -n 1; printf '%s\n' "$1" | su test -c "fscrypt unlock '$A' --unlock-with=/:$L --quiet"; echo "unlock with $1: $?"; cat "/home/test/My Documents/Work/a.txt"; }
chk files-102
printf 'files-102\nfiles-103x\nfiles-103x\n' | su test -c passwd; echo passwd=$?
chk files-103x
printf 'files-103x\nfiles-102\nfiles-102\n' | su test -c passwd; echo passwd=$?
chk files-102
