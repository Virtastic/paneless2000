#!/bin/bash
# Regenerates sounds/theme/Windows2000 (freedesktop sound theme) from sounds/wav/.
# The mapping follows SCHEME.md (the Win2K "Windows Default" scheme as written by
# the Win2K Pro setup INFs). Original WAVs are copied byte-for-byte, never re-encoded.
#
# How libcanberra looks sounds up matters here: for an ID like "message-new-email"
# it tries message-new-email -> message-new -> message, and for each name it checks
# this theme and then the "freedesktop" fallback theme. So every event Win2K left
# silent needs an explicit <id>.disabled file, including the shortened base names,
# or the freedesktop theme's sound would play instead.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
W="$here/wav"
T="$here/theme/Windows2000"
D="$T/stereo"
rm -rf "$T"
install -d "$D"

cat >"$T/index.theme" <<'EOF'
[Sound Theme]
Name=Windows 2000
Comment=Windows 2000 Professional "Windows Default" sound scheme (C:\WINNT\Media)
Directories=stereo

[stereo]
OutputProfile=stereo
EOF

# Canonical file -> real copy, all other IDs that use the same WAV -> relative symlink.
put() {  # put <source wav> <id> [more ids...]
  local src="$1"; shift
  local first="$1"; shift
  install -m644 "$W/$src" "$D/$first.wav"
  for id in "$@"; do ln -s "$first.wav" "$D/$id.wav"; done
}

# Default Beep (SystemDefault / ".Default") = ding.wav
#   also: PowerCfg Low/Critical Battery Alarm = ding.wav,
#   and the Win2K tray volume slider plays the Default Beep when you let go of it.
put ding.wav  bell  bell-window-system bell-terminal battery-low battery-caution audio-volume-change
# Asterisk / Exclamation / Critical Stop / Question = chord.wav
put chord.wav dialog-error  dialog-warning dialog-information dialog-question
# Start Windows (SystemStart) = Windows Logon Sound.wav
put "Windows Logon Sound.wav"  desktop-login
# Exit Windows: file present in C:\WINNT\Media, slot empty on a clean install (see SCHEME.md).
# Mapped here so the PANELESS logoff hook can play it; the hook decides whether to.
put "Windows Logoff Sound.wav" desktop-logout
# Windows Explorer > Empty Recycle Bin = recycle.wav
put recycle.wav trash-empty
# New Mail Notification (MailBeep) = notify.wav
put notify.wav  message-new-email
# NetMeeting "Receive Call" = ringin.wav; Phone Dialer outgoing ring = ringout.wav
put ringin.wav  phone-incoming-call
put ringout.wav phone-outgoing-calling

# Everything else is silent in Win2K. Leave audio-channel-*/audio-test-signal alone so the
# speaker test in pavucontrol/xfce4-pulseaudio-plugin keeps working (freedesktop fallback).
silent=(
  alarm-clock-elapsed alarm-clock alarm
  battery-full battery
  button-pressed button-released button-toggle-off button-toggle-on button
  camera-focus camera-shutter camera
  complete complete-copy complete-download complete-media-burn complete-media-burn-test
  complete-media-format complete-media-rip complete-scan complete-media
  completion-fail completion-partial completion-rotation completion-sucess completion-success completion
  count-down count
  desktop-screen-lock desktop-switch-left desktop-switch-right desktop-switch desktop
  device-added device-added-audio device-added-media device-removed device-removed-audio
  device-removed-media device
  dialog-cancel dialog-ok dialog
  drag-accept drag-fail drag-start drag
  expander-toggle-off expander-toggle-on expander-toggle expander
  file-trash file item-deleted item-selected item
  lid-close lid-open lid
  link-pressed link-released link
  menu-click menu-popdown menu-popup menu-replace menu
  message message-new message-new-instant message-sent-email message-sent-instant message-sent
  network-connectivity-error network-connectivity-established network-connectivity-lost
  network-connectivity network
  notebook-tab-changed notebook-tab notebook
  phone-failure phone-hangup phone-outgoing-busy phone-outgoing phone-incoming phone
  power-plug power-unplug power-unplug-battery-low power
  screen-capture screen
  scroll-down scroll-down-end scroll-left scroll-left-end scroll-right scroll-right-end
  scroll-up scroll-up-end scroll
  search-results search-results-empty search
  service-login service-logout service
  software-update-available software-update-urgent software-update software
  suspend-error suspend-resume suspend-start suspend
  system-bootup system-ready system-shutdown system-shutdown-reboot system
  theme-demo theme
  tooltip-popdown tooltip-popup tooltip
  trash
  window-attention window-attention-active window-attention-inactive window-close
  window-inactive-click window-maximized window-minimized window-move-end window-move-start
  window-new window-question window-resize-end window-resize-start window-slide-in
  window-slide-out window-switch window-unmaximized window-unminimized
  window-attention window-move window-resize window-slide window-inactive window
)
for id in "${silent[@]}"; do
  [ -e "$D/$id.wav" ] || [ -L "$D/$id.wav" ] || : >"$D/$id.disabled"
done
echo "built $T: $(ls "$D" | grep -c '\.wav$') sounds, $(ls "$D" | grep -c '\.disabled$') disabled"
