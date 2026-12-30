# read by mkpatches.py
STAGE = '''mkdir -p "$STAGE/tray" && cp -a "$HERE/tray/rootfs" "$STAGE/tray/"
'''
WU = '''log "winupdate: Windows Update web site over PackageKit, snaps, Flatpaks and firmware; Automatic Updates in Control Panel"
'''
SH3 = '''log "shell3: Run/cmd program table, cmd help, Mouse/Keyboard/System dialogs, Help books"
'''
EDITS = [
    ("01-build", [
        ("build.sh", [(STAGE, STAGE + '''mkdir -p "$STAGE/appsnew" && rsync -a --exclude __pycache__ "$HERE/appsnew/rootfs" "$STAGE/appsnew/"
''')]),
        ("chroot-setup.sh", [(WU, '''log "appsnew: Volume Control and the other Windows 2000 accessories that were still missing"
apt-get "${APT[@]}" install -y -qq --no-install-recommends speech-dispatcher speech-dispatcher-espeak-ng gir1.2-atspi-2.0 gir1.2-vte-2.91 >/dev/null || echo "  !! some appsnew packages missing"
cp -a "$S/appsnew/rootfs/." /            # after accessories2/ (same package), everyday/ (its launchers are replaced) and tray/
find "$S/appsnew/rootfs/usr/local/bin" -type f -printf '/usr/local/bin/%f\\n' | xargs -r chmod 755
f=/usr/share/paneless/help/contents.txt    # Windows Help > Contents: under Sound Recorder
grep -q 'sndvol32.htm' $f || sed -i 's/^\\( *\\)Sound Recorder|sndrec32.htm$/\\1CD Player|cdplayer.htm\\n\\1HyperTerminal|hypertrm.htm\\n&\\n\\1Volume Control|sndvol32.htm/' $f
grep -q 'narrator.htm' $f || sed -i 's/^\\( *\\)Magnifier, Narrator, and On-Screen Keyboard|accesstools.htm$/&\\n\\1Using Narrator|narrator.htm/' $f
python3 -m compileall -q /usr/lib/paneless-accessories/w2k
fc-cache -f >/dev/null 2>&1 || true
gtk-update-icon-cache -qf /usr/share/icons/Win2K || true

''' + WU)]),
    ]),
    ("02-tray-opens-sndvol32", [
        (TRAY, [('''    def show_mixer(self):
        if self.mixer:
''', '''    def show_mixer(self):
        if GLib.find_program_in_path("sndvol32"):           # appsnew/: the complete program; the window below is the fallback
            ctx = Gdk.Display.get_default().get_app_launch_context()
            ctx.set_timestamp(Gtk.get_current_event_time())
            try:
                Gio.AppInfo.create_from_commandline("sndvol32", "Volume Control",
                                                    Gio.AppInfoCreateFlags.SUPPORTS_STARTUP_NOTIFICATION).launch([], ctx)
                return
            except GLib.Error as e:
                print("paneless-tray: sndvol32: %s" % e, file=sys.stderr)
        if self.mixer:
'''), ('''            volume_keys(k)
            sys.exit(0)
''', '''            volume_keys(k)
            sys.exit(0)
    if "--mixer" in sys.argv and shutil.which("sndvol32"):
        os.execvp("sndvol32", ["sndvol32"])
''')])]),
    ("03-start-menu", [
        (MENU, [('"hyperterm": (["gtkterm.desktop"', '"hyperterm": (["paneless-hypertrm.desktop", "gtkterm.desktop"'),
                ('"cdplayer": (["org.gnome', '"cdplayer": (["paneless-cdplayer.desktop", "org.gnome'),
                ('"narrator": (["orca.desktop"], ["orca"])', '"narrator": (["paneless-narrator.desktop", "orca.desktop"], ["orca"])')]),
    ]),
    ("05-utility-manager-narrator", [
        (UTIL, [("'Narrator'), 'orca', ('orca',))", "'Narrator'), 'narrator', ('narrator', 'orca'))")]),
    ]),
    # DECIDE: gives the person at the screen access to USB serial adapters (else only root and the group dialout have it)
    ("04-OPTIONAL-serial-access", [
        ("chroot-setup.sh", [(SH3, '''log "appsnew: HyperTerminal may use USB serial adapters (person logged on at this computer only)"
printf '%s\\n' '# HyperTerminal: USB serial adapters belong to whoever is logged on at the screen; built-in ports stay with the group dialout' \\
  'SUBSYSTEM=="tty", KERNEL=="ttyUSB[0-9]*|ttyACM[0-9]*", SUBSYSTEMS=="usb", TAG+="uaccess"' > /usr/lib/udev/rules.d/72-paneless-serial.rules

''' + SH3)]),
    ]),
]
