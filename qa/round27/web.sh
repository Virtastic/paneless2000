mkdir -p ~/w; cd ~/w; cp ../t/v.webm ../t/a.pdf ../t/a.zip .
echo '<title>Alert</title><body>page<script>setTimeout(()=>alert("Hello from the page"),500)</script>' > alert.html
echo '<title>Loc</title><body>page<script>navigator.geolocation.getCurrentPosition(()=>0);</script>' > geo.html
echo '<title>Cam</title><body>page<script>navigator.mediaDevices.getUserMedia({audio:true})</script>' > cam.html
echo '<title>Note</title><body><button onclick="Notification.requestPermission()" autofocus>Ask</button>' > note.html
echo '<title>Video</title><body><video src=v.webm controls autoplay width=500></video><br><audio controls src=v.webm></audio>' > video.html
echo '<title>Form</title><body><form action=note.html>Name <input name=u> <input type=password name=p autofocus><input type=date value=2026-12-30><input type=time value=10:20><input type=color><input type=number value=4><input type=range><input type=file><select><option>One<option>Two</select><input type=checkbox checked><input type=radio checked><textarea>x</textarea><progress value=.4></progress><meter value=.5></meter><button>Go</button><br><input required id=r></form>' > form.html
(setsid python3 -m http.server 8000 >/dev/null 2>&1 &)
