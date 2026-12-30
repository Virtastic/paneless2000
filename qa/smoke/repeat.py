#!/usr/bin/env python3
"""repeat.py ISO OUTDIR SLOT ROUNDS CPUS SMOKEDIR (PYTHON needs PIL): starts the image again and again and notes whether the taskbar is there; run several slots at once."""
import sys, os, time, tempfile, shutil
sys.path.insert(0, sys.argv[6]); import vm, screen
iso, out, slot, rounds, cpus = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
CMD = r'''H=$(getent passwd $(ps -o user= -C xfce4-session | head -1) | cut -d: -f6); echo "panel: $(pgrep -a xfce4-panel | tr '\n' ' ')"; echo "xfd: $(pgrep -a xfdesktop)"; cat $H/.config/xfce4/desktop/icons.screen* 2>/dev/null | grep '^\[\|^row\|^col' | tr '\n' ' '; echo; grep shellkeep $H/.xsession-errors; head -c 300 /run/paneless-crash/*; ls -la --time-style=full-iso $H/Desktop $H/.config/xfce4/desktop'''
DEEP = r'''H=$(getent passwd $(ps -o user= -C xfce4-session | head -1) | cut -d: -f6); cat $H/.xsession-errors; echo ======; ls -la $H/.cache $H/.cache/sessions $H/.config/paneless /var/crash 2>&1; echo =====; coredumpctl list --no-pager 2>&1 | tail; journalctl -b --no-pager -o short-precise | grep -i "panel\|segfault\|crash\|session\|xfconf" | tail -150; echo ====; ps axfo pid,ppid,lstart,args | cut -c1-200'''
for n in range(rounds):
    d = tempfile.mkdtemp(prefix="w2kr", dir="/var/tmp"); m = vm.Machine(iso, d, 70 + slot, 3072, (1280, 800), cpus=cpus); t0 = time.time()
    tag = "%d-%d" % (slot, n)
    try:
        m.start(2)
        time.sleep(8); m.key("ret")
        up = 0
        while time.time() - t0 < 300:
            time.sleep(2); im = m.screen().convert("RGB")
            if screen.is_desktop(im): break
            # icons at the left but no taskbar: give it 45 s more
            if im.size == (1280, 800) and im.getpixel((900, 700)) == (58, 110, 165) and len(im.crop((0, 0, 80, 300)).getcolors(99999) or []) > 20:
                up = up or time.time()
                if time.time() - up > 45: break
        t1 = time.time() - t0; time.sleep(15)
        im = m.screen(out + "/%s.png" % tag) or im
        from PIL import Image
        im = Image.open(out + "/%s.png" % tag).convert("RGB"); bar = im.getpixel((700, 790)) == (212, 208, 200)
        ok = m.guest.hello(30) 
        r = m.guest.run(CMD, user=False, timeout=30)[1] if ok else "no guest"
        if not bar and ok: open(out + "/%s.deep" % tag, "w").write(m.guest.run(DEEP, user=False, timeout=60)[1])
        open(out + "/%s.txt" % tag, "w").write(r); print(tag, "cpus", cpus, "desktop after %d s" % t1, "taskbar", bar, "agent", ok, "brought back" if "shellkeep: starting" in r else "", flush=True)
    except Exception as e: print(tag, "error", repr(e), flush=True)
    finally: m.stop(); shutil.rmtree(d, ignore_errors=True)
