#!/bin/bash
# Runs in the harness (no sound device, no network, private /run and /tmp): PipeWire with a null speaker and a virtual microphone
# that hears a 440 Hz tone. Nothing can reach the host's sound.
export PULSE_SERVER= PULSE_RUNTIME_PATH=/tmp/pulse; unset PULSE_SERVER
pipewire >/tmp/t/pw.log 2>&1 & sleep 1
wireplumber >/tmp/t/wp.log 2>&1 & sleep 1
pipewire-pulse >/tmp/t/pp.log 2>&1 & sleep 1.5
pw-cli create-node adapter '{ factory.name=support.null-audio-sink node.name=nullspk node.description="Null speaker" media.class=Audio/Sink object.linger=true audio.position=[FL FR] monitor.channel-volumes=true }'
pw-cli create-node adapter '{ factory.name=support.null-audio-sink node.name=vmic node.description="Virtual microphone" media.class=Audio/Source/Virtual object.linger=true audio.position=[FL FR] }'
sleep 1
gst-launch-1.0 -q audiotestsrc freq=440 volume=0.5 is-live=true ! audio/x-raw,rate=48000,channels=2 ! pulsesink client-name=tone device=nullspk &
echo $! > /tmp/t/tone.pid
sleep 1; pw-dump | python3 -c "
import json,sys
for o in json.load(sys.stdin):
    p=(o.get('info') or {}).get('props') or {}
    if p.get('media.class'): print(o['id'],p['media.class'],p.get('node.name'))"
pw-link nullspk:monitor_FL vmic:input_FL; pw-link nullspk:monitor_FR vmic:input_FR; pw-link -l
