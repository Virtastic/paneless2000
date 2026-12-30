#!/bin/bash
# names-cmd.sh OUT: in the harness, types every name of programs.txt into one cmd session, with a stub in place of setsid that
# writes the command line instead of starting it, and compares it with the table.  Then the text programs and wrong names.
T=/usr/share/paneless/startmenu/programs.txt; W=$(mktemp -d); export W
printf '#!/bin/bash\nprintf "%%s\\n" "$(printf "%%q " "$@")" >> "$W/log"\n' > $W/setsid; chmod 755 $W/setsid
run() {  # line -> what cmd started
  : > $W/log; PANELESS_CMD_RUN="PATH=$W:\$PATH; $1" PANELESS_CMD_NOBANNER=1 PANELESS_CMD_KEEP=0 /usr/local/lib/paneless/cmd/cmd-shell > $W/out 2>&1 < /dev/null
  sleep .15; got=$(sed 's/ *$//' $W/log); }
n=0 bad=0 done_names= seen=
while IFS=$'\t' read -r name prog need; do
  [[ -z $name || $name == \#* || $prog == cmd || $prog == 'cmd '* ]] && continue
  [[ $done_names == *"|$name|"* ]] && continue           # several lines for one name: the first that is there
  if { [[ -n $need && ! -e $need ]] || ! type -P "${prog%% *}" >/dev/null; } && [[ $(grep -c "^$name"$'\t' $T) -gt 1 && $seen != "$name" ]]; then seen=$name; continue; fi
  done_names+="|$name|"
  eval "a=($prog)"; want=$(printf '%q ' "${a[@]}"); want=${want% }
  { [[ -n $need && ! -e $need ]] || ! type -P "${a[0]}" >/dev/null; } && want=
  for t in "$name" "${name^^}" "start $name" $([[ $name == *.* || $name == *' '* ]] || echo "$name.exe"); do
    [[ $t == *' '* && $t != "$name" && $t != "start $name" && $t != "${name^^}" ]] && continue
    run "$t"; n=$((n+1))
    if [[ $got == "$want" ]]; then r=ok; else r=WRONG; bad=$((bad+1)); fi
    printf '%s\t%s\t%s\t%s\n' "$r" "$t" "${got:-(not found)}" "$(tr '\r\n' '  ' < $W/out | cut -c1-90)"
  done
done < $T > "$1"
for t in 'notepad "C:\WINNT\win.ini"' 'control main.cpl,1' dialer mobsync secpol.msc 'start nosuchthing'; do run "$t"; printf '%s\t%s\t%s\t%s\n' - "$t" "${got:-(not found)}" "$(tr '\r\n' '  ' < $W/out | cut -c1-110)"; done >> "$1"
echo "END $n lines, $bad wrong" >> "$1"; rm -rf "$W"
