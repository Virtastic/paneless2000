#!/bin/bash
# compare-all.sh: opens each dialog in the state of its reference picture and writes ../compare-<name>.png (harness must run: run.sh start 1)
cd "$(dirname "$0")"; PY=${PY:-python3}; export DISPLAY=$(cat /var/tmp/paneless-oedialogs/run-dlg/display); T=$(mktemp -d)
while read -r n ref label; do [ -n "$n" ] || continue; case "$n" in "#"*) continue;; esac; [ $# = 0 ] || [[ " $* " == *" $n "* ]] || continue
  g=$(./run.sh jsf t-cmp.js "$n" | tr -d '"\n'); IFS=, read -r x y w h t <<<"$g"; xdotool mousemove 1020 5 2>/dev/null; sleep 0.3; import -window root "$T/s.png"
  [[ $w =~ ^[0-9]+$ ]] || { echo "$n: $g"; continue; }; "$PY" compare.py "../compare-$n.png" "$T/s.png" "$((w+8))x$((h+26))+$((x-4))+$((y-22))" "../refs/$ref" full "$label"
done <<'L'
icw1 ntnu-oe-setup3.jpg Your Name
icw2 ntnu-oe-setup4.jpg Internet E-mail Address
icw3 ntnu-oe-setup5.jpg E-mail Server Names
icw4 ntnu-oe-setup6.jpg Internet Mail Logon
accounts flylib-oe5-27.jpg Internet Accounts
propsServers ntnu-oe-setup8.jpg account Properties, Servers
propsAdvanced ntnu-oe-setup9.jpg account Properties, Advanced
optGeneral freeemailtutorials-oeDefaultEmail3.gif Options, General (reference drawn smaller)
optSend vigay-options-send.gif Options, Send
subplainset vigay-plain-text-settings.gif Plain Text Settings
subadvsec flylib-oe5-35.jpg Advanced Security Settings
substore freeemailtutorials-oeStoreLocation2.gif Store Location
rulelist flylib-oe5-34.jpg Message Rules
ruleblank nettally-message-rules-new-mail-rule-blank.png New Mail Rule
rule1 nettally-message-rules-new-mail-rule-conditions-actions-description-name.png rule editor, filled in
rulepeople nettally-message-rules-select-people.png Select People
rulewords nettally-message-rules-type-specific-words.png Type Specific Words
ruleand nettally-message-rules-and-or.png And/Or
ruleblocked freeemailtutorials-oeBlockSender3.gif Blocked Senders (reference drawn smaller)
create nettally-create-folder.png Create Folder
move nettally-message-rules-move.png Move
layout flylib-oe5-29.jpg Window Layout Properties
book freeemailtutorials-oeAddrBkShot2.gif Address Book (reference drawn smaller)
contact freeemail-newcontact-name.gif New Contact (reference drawn smaller)
biz pitzer-properties.JPG contact, Business
people pitzer-find.JPG Find People (reference: OE 4)
pick pitzer-selectrecipients.JPG Select Recipients (reference: OE 4)
members pitzer-newgroup.JPG Select Group Members (reference: OE 4)
pick5 informit-oe5-selectrecipients.jpg Select Recipients (book, grey, smaller)
idmanage flylib-oe5-31.jpg Manage Identities
idnew wdn-identities-new2.gif New Identity (reference: OE 6 on XP, tiny)
L
rm -rf "$T"
