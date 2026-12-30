#!/bin/bash
# preferred.sh: inside the session.  A player that asks for the second device; the setting on, off, on; a level meter stays where it is
where() { pactl list sink-inputs | awk '/^Sink Input/{n=$3} /^\tSink:/{s=$2} /application.name|media.name/{print n, "sink", s, $0}' | grep media.name; }
pactl list short sinks | cut -f1,2
[ "$(pactl list short sinks | grep -c other)" = 1 ] || pactl load-module module-null-sink sink_name=other >/dev/null; sleep 1
O=$(pactl list short sinks | awk '/other/{print $1}'); echo "second device: sink $O, preferred: $(pactl get-default-sink)"
head -c 40000000 /dev/zero | pacat -p -d other --stream-name=asks-for-other & sleep 2
parec -d other.monitor --stream-name=meter >/dev/null & sleep 1
echo "off:"; where
wpctl settings --save paneless.preferred-only true; sleep 2; echo "on:"; where; pactl list source-outputs | grep -E "Source:|media.name"
wpctl settings --save paneless.preferred-only false; sleep 2; echo "off again:"; where
kill %1 %2; pactl list short modules | awk '/sink_name=other/{print $1}' | xargs -r -n1 pactl unload-module
