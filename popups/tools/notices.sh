#!/bin/bash
# notices.sh OUTDIR: send the real texts of snapd, the firmware updater, the printer applet, Thunar and xfpm, one picture each
O=$1; mkdir -p "$O"; cd "$(dirname "$0")"; i=0
say() { i=$((i+1)); [ -n "$ONLY" ] && [[ " $ONLY " != *" $i "* ]] && return; ./run.sh in "$(printf '%q ' notify-send -p -t 4000 -a "$1" "$2" "$3")" > "$O/id"; sleep 1.6; ./run.sh shot "$O/n$i.png"
        ./run.sh in "gdbus call --session -d org.freedesktop.Notifications -o /org/freedesktop/Notifications -m org.freedesktop.Notifications.CloseNotification $(grep -oE '[0-9]+' "$O/id" | tail -1)" >/dev/null; sleep .8; }
say 'snapd-desktop-integration' 'Update available for Firefox' 'Close the app to update now. It will force quit and update in 13 days.'
say 'snapd-desktop-integration' 'Firefox will quit and update in 15 minutes' 'Save your progress and quit now to prevent data loss.'
say 'snapd-desktop-integration' 'Firefox was updated' 'Ready to launch.'
say 'firmware-notifier' 'Firmware update available for UEFI Device Firmware' 'Version 2603 can be installed.'
say 'system-config-printer-applet' 'Printer added' "\`HP-LaserJet-1100' is ready for printing."
say 'system-config-printer-applet' 'Printer warning' "Printer 'HP-LaserJet-1100' is out of paper." 
say 'system-config-printer-applet' 'Document printed' "Document \`Letter.txt' has been sent to \`HP-LaserJet-1100' for printing."
say 'ubuntu-pro' 'Ubuntu Pro' 'Attach this machine to Ubuntu Pro to receive security updates for Ubuntu 26.04 LTS.'
