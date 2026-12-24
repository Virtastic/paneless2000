# shellcheck shell=bash
# Shared helpers for the MENT2K session sounds. Source, don't execute.
# Everything here is best-effort: no audio server, no sound card, muted
# event sounds -> return quickly and let the caller carry on.

MENT2K_SOUND_THEME_DIR=/usr/share/sounds/Windows2000/stereo

# The sound scheme chosen in Sounds and Multimedia Properties ("Windows2000" or one of the user's own).
ment2k_sound_theme() {
  local t=""
  command -v xfconf-query >/dev/null 2>&1 && t=$(timeout 2 xfconf-query -c xsettings -p /Net/SoundThemeName 2>/dev/null)
  case "$t" in ''|.*|*[!A-Za-z0-9._-]*) t=Windows2000 ;; esac
  printf '%s\n' "$t"
}

LOGON_SOUND=1
LOGOFF_SOUND=1
LOGOFF_MAX_SECONDS=5
RESPECT_EVENT_SOUNDS_SETTING=1
# shellcheck disable=SC1091
[ -r /etc/ment2k/sounds.conf ] && . /etc/ment2k/sounds.conf
# shellcheck disable=SC1091
[ -r "$HOME/.config/ment2k/sounds.conf" ] && . "$HOME/.config/ment2k/sounds.conf"

MENT2K_RUNDIR="${XDG_RUNTIME_DIR:-/tmp}"
MENT2K_LOGOFF_MARK="$MENT2K_RUNDIR/ment2k-logoff-sound-played"

ment2k_event_sounds_enabled() {
  [ "${RESPECT_EVENT_SOUNDS_SETTING:-1}" = 1 ] || return 0
  command -v xfconf-query >/dev/null 2>&1 || return 0
  local v
  v=$(timeout 2 xfconf-query -c xsettings -p /Net/EnableEventSounds 2>/dev/null) || return 0
  [ "$v" != "false" ]
}

# Is a sound server (PipeWire-Pulse / PulseAudio) answering? Waits up to $1 seconds.
ment2k_wait_audio() {
  local waited=0 max="${1:-0}"
  while :; do
    if command -v pactl >/dev/null 2>&1; then
      timeout 2 pactl info >/dev/null 2>&1 && return 0
    elif command -v wpctl >/dev/null 2>&1; then
      timeout 2 wpctl status >/dev/null 2>&1 && return 0
    else
      return 0   # no client tools to ask; just try to play
    fi
    [ "$waited" -ge "$max" ] && return 1
    sleep 1; waited=$((waited + 1))
  done
}

# ment2k_play <event-id> <max-seconds>
# Plays synchronously (returns when the sound has finished or max-seconds passed).
# Order: libcanberra (the chosen scheme, honours .disabled) -> pw-play -> paplay -> aplay.
ment2k_play() {
  local id="$1" max="${2:-6}" f err theme own
  theme=$(ment2k_sound_theme)
  own="${XDG_DATA_HOME:-$HOME/.local/share}/sounds/$theme/stereo/$id"
  [ -e "$own.disabled" ] && return 0              # "(None)" for this event
  f="$MENT2K_SOUND_THEME_DIR/$id.wav"
  [ -r "$own.wav" ] && f="$own.wav"
  if command -v canberra-gtk-play >/dev/null 2>&1; then
    err=$(timeout -k 1 "$max" canberra-gtk-play -i "$id" -d "Windows sounds" \
          --property=canberra.xdg-theme.name="$theme" 2>&1) && return 0
    [ $? -eq 124 ] && return 0                    # hit the time cap: done waiting
    case "$err" in *isabled*) return 0 ;; esac    # theme says this event is silent
  fi
  [ -r "$f" ] || return 1
  local p
  for p in pw-play paplay aplay; do
    command -v "$p" >/dev/null 2>&1 || continue
    case "$p" in aplay) set -- -q "$f" ;; *) set -- "$f" ;; esac
    timeout -k 1 "$max" "$p" "$@" >/dev/null 2>&1
    case $? in 0|124) return 0 ;; esac
  done
  return 1
}

# Play the "Exit Windows" sound once per session end; safe to call from several places.
ment2k_play_logoff() {
  [ -e "$MENT2K_LOGOFF_MARK" ] && return 0
  : >"$MENT2K_LOGOFF_MARK" 2>/dev/null
  [ "${LOGOFF_SOUND:-1}" = 1 ] || return 0
  ment2k_event_sounds_enabled || return 0
  ment2k_wait_audio 0 || return 0
  ment2k_play desktop-logout "${LOGOFF_MAX_SECONDS:-5}"
}
