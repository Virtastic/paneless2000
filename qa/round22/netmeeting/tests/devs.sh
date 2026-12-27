#!/bin/bash
# devs.sh (root, test machine): a camera and a microphone that do not exist. The camera shows a moving test picture, the microphone hears a tone
pkill -f "videotestsr[c]"; pkill -f "audiotestsr[c]"; sleep 1
rmmod v4l2loopback 2>/dev/null; modprobe v4l2loopback devices=2 video_nr=10,11 card_label="Test Camera","Second Camera" exclusive_caps=1,1 2>&1
U=$(id -u test); S="sudo -u test XDG_RUNTIME_DIR=/run/user/$U"
setfacl -m u:test:rw /dev/video10 /dev/video11
setsid $S gst-launch-1.0 -q videotestsrc pattern=ball is-live=true ! video/x-raw,format=YUY2,width=640,height=480,framerate=30/1 ! v4l2sink device=/dev/video10 >/tmp/cam.log 2>&1 &
setsid $S gst-launch-1.0 -q videotestsrc pattern=smpte is-live=true ! video/x-raw,format=YUY2,width=640,height=480,framerate=30/1 ! v4l2sink device=/dev/video11 >>/tmp/cam.log 2>&1 &
$S pactl list short sources | grep -q tonemic || { $S pactl load-module module-null-sink sink_name=tone sink_properties=device.description=Tone >/dev/null; $S pactl load-module module-remap-source source_name=tonemic master=tone.monitor source_properties=device.description=Test_Microphone >/dev/null; }
$S pactl set-default-source tonemic
sleep 1; setsid $S gst-launch-1.0 -q audiotestsrc is-live=true wave=sine freq=440 volume=0.3 ! audioconvert ! pulsesink device=tone >/tmp/mic.log 2>&1 &
sleep 2; cat /tmp/cam.log /tmp/mic.log; $S pactl list short sources; $S pactl get-default-sink
