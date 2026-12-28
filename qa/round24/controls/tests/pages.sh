#!/bin/bash
# pages.sh (inside the machine, as root): the page number after a .cpl, first what it means, then real windows from the Command Prompt, rundll32 and Start > Run
while read -r want text; do got=$(ment2k-control --print $text); [ "${got// /_}" = "$want" ] && echo "ok   $text -> $got" || echo "BAD  $text -> $got, not ${want//_/ }"; done <<'T'
ment2k-cpl2_display_Settings desk.cpl,,3
ment2k-cpl2_display_0 desk.cpl,,0
ment2k-cpl2_display_1 desk.cpl,,1
ment2k-cpl2_display_2 desk.cpl, ,2
ment2k-cpl2_display_Web desk.cpl,,@Web
ment2k-cpl2_display desk.cpl,,9
ment2k-cpl2_display desk.cpl,,
ment2k-cpl_keyboard main.cpl @1
ment2k-cpl_keyboard_1 main.cpl,@1,1
ment2k-cpl2_mouse_1 main.cpl,,1
ment2k-cpl2_mouse_2 C:\WINNT\system32\main.cpl,,2
ment2k-cpl_system_1 sysdm.cpl,,1
ment2k-cpl_hdwwiz sysdm.cpl "Add New Hardware"
ment2k-cpl2_intl_5 intl.cpl,,5
ment2k-cpl_sounds_1 mmsys.cpl,,1
ment2k-cpl2_access_0 access.cpl,,1
ment2k-cpl2_access_3 access.cpl,,4
ment2k-cpl2_timedate_1 timedate.cpl,,1
ment2k-inetcpl_5 inetcpl.cpl,,5
ment2k-cpl2_appwiz_add appwiz.cpl,,1
ment2k-cpl2_appwiz_defaults appwiz.cpl @0,3
T
