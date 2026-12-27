#!/bin/bash
# today.sh (root, test machine with Ubuntu's baresip-core and baresip-ffmpeg): NetMeeting (A) with a SIP program of today: called by it, calling it, with sound and video
KEEP= ; bash two.sh stop; bash two.sh; sleep 6; pkill -f "drive.py [B]"; sleep 1; D=/tmp/bs; rm -rf $D; mkdir -p $D; M=/usr/lib/baresip/modules
cat > $D/config <<X
sip_listen 10.9.0.2:5060
audio_player aufile,$D/heard.wav
audio_source ausine,700
audio_alert aufile,/dev/null
video_source v4l2,/dev/video11
video_display fakevideo,nil
video_size 640x480
video_bitrate 300000
video_fps 15
module_path $M
module opus.so
module g711.so
module ausine.so
module aufile.so
module avcodec.so
module v4l2.so
module swscale.so
module fakevideo.so
module uuid.so
module_app account.so
module_app menu.so
module_app ctrl_tcp.so
module_app rtcpsummary.so
ctrl_tcp_listen 127.0.0.1:4444
X
[ -n "$V" ] && sed -i "s/^module opus.so/#/" $D/config
echo "<sip:bs@10.9.0.2;transport=${T:-udp}>;regint=0" > $D/accounts; touch $D/contacts

(sleep 60 | ip netns exec nmb baresip -4 -f $D -v > $D/log 2>&1) &
sleep 4
say() { ip netns exec nmb python3 - "$1" "$2" <<'X'
import json, socket, sys, time
s = socket.create_connection(("127.0.0.1", 4444)); m = json.dumps({"command": sys.argv[1], "params": sys.argv[2], "token": "x"}); s.sendall(("%d:%s," % (len(m), m)).encode()); time.sleep(.5); print(s.recv(4000)[:300])
X
}
st() { bash c.sh A "(a.phone.in_call(), [p['name'] for p in a.phone.people.values()], a.phone.av and (a.phone.av.audio, a.phone.av.video), a.media.their_level, bool(getattr(a, 'theirs', None)), a.win.mb.items['Chat'].is_sensitive())"; }
echo "== baresip calls NetMeeting"; say dial sip:10.9.0.1; sleep 2; bash c.sh A "[r.answer(True) for r in list(a.rings.values())]"; sleep 3; bash c.sh A "a.send_video(True)"; sleep 4; st; say callstat ""; say hangup ""; sleep 1; st
echo "== NetMeeting calls baresip"; bash c.sh A 'a.place("sip:bs@10.9.0.2")'; sleep 2; say accept ""; sleep 3; bash c.sh A "a.send_video(True)"; sleep 4; st; [ -n "$PIC" ] && sleep "$PIC"; bash c.sh A "a.phone.hangup()"; sleep 1; say quit ""; sleep 1; st
grep -v "^$" $D/log | grep -ai "established\|terminat\|video\|codec\|error\|packets\|warn" | tail -n 40; ls -la $D/*.wav
python3 - $D/heard.wav <<'X'
import struct, sys, wave
try:
    w = wave.open(sys.argv[1]); n = w.getnframes(); d = struct.unpack("<%dh" % (n * w.getnchannels()), w.readframes(n))[::w.getnchannels()]; m = d[len(d)//3:len(d)//3*2]
    print("heard by baresip:", n / w.getframerate(), "s, loudest", max(map(abs, m)), "Hz about", round(sum(a < 0 <= b for a, b in zip(m, m[1:])) * w.getframerate() / len(m)))
except Exception as e: print(e)
X
