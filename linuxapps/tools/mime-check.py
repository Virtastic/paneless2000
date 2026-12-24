#!/usr/bin/python3
"""For each common file name: detected type and the program a double-click starts (GIO, as Explorer uses it)."""
import gi, os, tempfile
from gi.repository import Gio
D = os.path.expanduser("~/My Documents")
names = ("a.gif a.bmp a.ico a.cur a.svg a.webp a.png a.jpg a.tif a.tga a.pcx a.psd a.xcf a.heic a.avif a.jxl a.wmf a.emf a.avi a.mkv a.mp4 a.m4v a.mov a.mpg a.wmv a.asf a.flv a.webm a.ogv a.3gp "
 "a.ogg a.oga a.opus a.flac a.m4a a.aac a.mp3 a.wav a.wma a.mid a.aif a.m3u a.m3u8 a.pls a.asx a.xspf a.zip a.7z a.rar a.tar a.tar.gz a.tgz a.tar.xz a.gz a.bz2 a.cab a.iso a.img a.lzh a.jar "
 "a.html a.htm a.mht a.xml a.csv a.rtf a.txt a.log a.ini a.inf a.conf a.cfg a.sh a.py a.c a.js a.css a.json a.yaml a.md a.reg a.bat a.cmd a.vbs a.diff a.pdf a.ps a.eps a.epub a.djvu a.cbz a.xps "
 "a.doc a.docx a.xls a.ppt a.odt a.wri a.hlp a.chm a.ttf a.otf a.ttc a.fon a.torrent a.eml a.vcf a.ics a.deb a.rpm a.exe a.msi a.dll a.AppImage a.flatpakref a.snap a.lnk a.url a.desktop a.unknownext").split()
td = tempfile.mkdtemp()
for n in names:
    ct = Gio.content_type_guess(n, None)[0]
    a = Gio.AppInfo.get_default_for_type(ct, False)
    print("%-14s %-46s %s" % (n, ct, a.get_id() if a else "- (Open With dialog)"))
for t in ("x-content/audio-cdda", "x-content/video-dvd", "x-content/blank-cd", "x-content/blank-dvd", "x-content/image-dcf", "x-content/audio-player", "x-scheme-handler/irc", "x-scheme-handler/magnet"):
    a = Gio.AppInfo.get_default_for_type(t, False); print("%-61s %s" % (t, a.get_id() if a else "-"))
