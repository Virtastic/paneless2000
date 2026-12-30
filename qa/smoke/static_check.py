#!/usr/bin/env python3
"""Static smoke test of a PANELESS ISO (no mount, no root, no boot). Run through static.sh.

Levels: FAIL = would break something or must not ship; WARN = look at it; INFO = context.
Exit code: 0 no FAIL, 1 at least one FAIL, 2 the test itself could not run.
"""
import argparse, ast, configparser, glob, hashlib, json, os, pwd, re, shlex, shutil, socket, subprocess, sys, time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import imagelib, payload  # noqa: E402

LAYER = "minimal.standard.paneless"
PATH_DIRS = ["/usr/local/sbin", "/usr/local/bin", "/usr/sbin", "/usr/bin", "/sbin", "/bin", "/usr/games", "/snap/bin"]
LIBDIRS = ["/usr/local/lib", "/usr/local/lib/x86_64-linux-gnu", "/usr/lib/x86_64-linux-gnu", "/usr/lib", "/usr/lib64"]


class Report:
    def __init__(self):
        self.checks, self.cur = [], None
        self.accepted = json.load(open(os.path.join(HERE, "accepted.json")))

    def start(self, cid, title):
        self.cur = {"id": cid, "title": title, "status": "PASS", "items": [], "note": "", "t": time.time()}
        self.checks.append(self.cur)

    def add(self, level, msg, fix=None):
        for a in self.accepted if level != "INFO" else ():
            if a["check"] in (self.cur["id"], "*") and re.search(a["match"], msg):
                level, msg, fix = "INFO", msg + "  [accepted: %s]" % a["why"], None
                break
        self.cur["items"].append({"level": level, "msg": msg, **({"fix": fix} if fix else {})})
        rank = {"PASS": 0, "INFO": 0, "WARN": 1, "FAIL": 2}
        if rank[level] > rank[self.cur["status"]]:
            self.cur["status"] = level

    def fail(self, msg, fix=None): self.add("FAIL", msg, fix)
    def warn(self, msg, fix=None): self.add("WARN", msg, fix)
    def info(self, msg, fix=None): self.add("INFO", msg, fix)
    def note(self, s): self.cur["note"] = s

    def end(self, maxitems):
        c = self.cur
        c["seconds"] = round(time.time() - c.pop("t"), 1)
        print("%-4s  %-14s %s%s" % (c["status"], c["id"], c["title"], ("  [" + c["note"] + "]") if c["note"] else ""))
        shown = Counter()
        for it in sorted(c["items"], key=lambda i: ["FAIL", "WARN", "INFO"].index(i["level"])):
            shown[it["level"]] += 1
            if shown[it["level"]] <= maxitems:
                print("        %s %s%s" % ({"FAIL": "!!", "WARN": " ?", "INFO": " -"}[it["level"]], it["msg"],
                                           ("   -> " + it["fix"]) if it.get("fix") else ""))
        for lv, n in shown.items():
            if n > maxitems:
                print("           ... %d more %s (see the JSON)" % (n - maxitems, lv))
        sys.stdout.flush()


R = Report()


def desktop_parse(text):
    """Tolerant key file parser -> {group: {key: value}} and a list of syntax problems."""
    g, cur, bad = {}, None, []
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("[") and s.endswith("]"):
            cur = s[1:-1]
            if cur in g:
                bad.append("line %d: group [%s] twice" % (n, cur))
            g.setdefault(cur, {})
        elif "=" in s and cur is not None:
            k, v = s.split("=", 1)
            g[cur].setdefault(k.strip(), v.strip())
        else:
            bad.append("line %d: %s" % (n, s[:50]))
    return g, bad


class Checks:
    def __init__(self, a):
        self.a = a
        self.iso = imagelib.Iso(a.iso)
        self.tree = a.tree
        self.isotime = os.path.getmtime(a.iso)

    # ---------------------------------------------------------------------------------------------- ISO level
    def checksum(self):
        R.start("checksum", "Checksum file matches the ISO")
        f = self.a.iso + ".sha256"
        if not os.path.exists(f):
            return R.fail("no %s" % os.path.basename(f), "build.sh (last lines)")
        want, name = open(f).read().split(None, 1)
        name = name.strip().lstrip("*")
        if name != os.path.basename(self.a.iso):
            R.fail("checksum file names %r, the ISO is %r" % (name, os.path.basename(self.a.iso)))
        if self.a.skip_hash:
            return R.warn("hash not computed (--skip-hash)")
        got = subprocess.run(["sha256sum", self.a.iso], capture_output=True, text=True).stdout.split()[0].lstrip("\\")
        (R.note(got[:16] + "...") if got == want else R.fail("sha256 differs: file says %s, ISO is %s" % (want[:16], got[:16])))

    def layers(self):
        R.start("layers", "All layers present and consistent with install-sources.yaml, grub and .size files")
        F = self.iso.files
        self.live = None
        for cfg in ("/boot/grub/grub.cfg", "/boot/grub/loopback.cfg"):
            if cfg not in F:
                R.fail("missing %s" % cfg); continue
            t = self.iso.text(cfg)
            lines = re.findall(r"^\s*linux\s+(.*)$", t, re.M)
            if not lines:
                R.fail("%s has no linux line" % cfg)
            for l in lines:
                m = re.search(r"layerfs-path=(\S+)\.squashfs", l)
                if not m:
                    R.fail("%s: kernel line without layerfs-path: %s" % (cfg, l[:80]), "build.sh / grub/iso/apply-iso.py")
                elif self.live is None:
                    self.live = m[1]
                elif m[1] != self.live:
                    R.fail("%s: layerfs-path %s differs from %s" % (cfg, m[1], self.live))
                k = l.split()[0]
                if k not in F:
                    R.fail("%s: kernel %s is not on the ISO" % (cfg, k))
            for i in re.findall(r"^\s*initrd\s+(\S+)", t, re.M):
                if i not in F:
                    R.fail("%s: initrd %s is not on the ISO" % (cfg, i))
        self.live = self.live or LAYER + ".live"
        def chain(n):
            p = n.split(".")
            return [".".join(p[:i + 1]) for i in range(len(p))]
        self.chain = chain(self.live)
        for n in self.chain:
            for ext in (".squashfs", ".size"):
                if "/casper/" + n + ext not in F:
                    R.fail("layer file /casper/%s%s missing" % (n, ext), "build.sh xorriso -map/-move lines")
        used = set(self.chain)
        src = "/casper/install-sources.yaml"
        if src not in F:
            R.fail("missing " + src)
        else:
            y = self.iso.text(src)
            blocks = re.split(r"(?m)^- ", y.split("sources:", 1)[-1])[1:]
            defaults = 0
            for b in blocks:
                m = re.search(r"path:\s*(\S+)\.squashfs", b)
                if not m:
                    R.fail("install-sources.yaml: entry without a squashfs path"); continue
                defaults += bool(re.search(r"default:\s*true", b))
                for n in chain(m[1]):
                    used.add(n)
                    if "/casper/%s.squashfs" % n not in F:
                        R.fail("install-sources.yaml needs /casper/%s.squashfs, which is not on the ISO" % n)
                if m[1] + ".live" != self.live:
                    R.fail("installer source is %s but the live session runs %s: the installed system would differ" % (m[1], self.live))
                size = re.search(r"\bsize:\s*(\d+)", b)
                sf = "/casper/%s.size" % m[1]
                if size and sf in F and int(self.iso.text(sf)) != int(size[1]):
                    R.fail("size in install-sources.yaml (%s) is not the one in %s.size (%s)" % (size[1], m[1], self.iso.text(sf).strip()))
            if defaults != 1:
                R.fail("install-sources.yaml has %d default sources" % defaults)
        for n in sorted(F):
            m = re.fullmatch(r"/casper/(.+)\.squashfs", n)
            if m and m[1] not in used:
                R.warn("unused layer on the ISO: %s" % n)
            if m and self.iso.read(n, 4) != b"hsqs":
                R.fail("%s is not a squashfs image" % n)
        R.note(" + ".join(c.split(".")[-1] for c in self.chain))

    def load_image(self):
        R.start("read", "Every layer is readable")
        self.im = imagelib.Image(self.iso, [c for c in self.chain if "/casper/%s.squashfs" % c in self.iso.files], self.a.work)
        inst = [c for c in self.im.order if not c.endswith(".live")]
        self.liveim = self.im
        # the installed system = everything without the live layer
        self.im = im = imagelib.Image.__new__(imagelib.Image)
        im.iso, im.work, im.layers, im.order, im.whiteouts = self.iso, self.a.work, self.liveim.layers, inst, set()
        im.files = im._merge(inst)
        self.base = imagelib.Image.__new__(imagelib.Image)
        b = self.base
        b.iso, b.work, b.layers, b.order, b.whiteouts = self.iso, self.a.work, im.layers, inst[:-1], set()
        b.files = b._merge(inst[:-1])
        for n in self.liveim.order:
            if len(self.liveim.layers[n].entries) < 50:
                R.fail("layer %s has only %d entries" % (n, len(self.liveim.layers[n].entries)))
        im.extract_layer(LAYER)
        self.ours = {p: e for p, e in im.layers[LAYER].entries.items() if p in im.files and im.files[p] is e}
        # files that come from Debian packages in our layer (not our own work)
        self.dpkg = set()
        infos = [p for p in im.files if p.startswith("/var/lib/dpkg/info/") and p.endswith(".list")]
        im.fetch(infos)
        for p in infos:
            for l in (im.text(p) or "").splitlines():
                self.dpkg.add(l)
                for a, b2 in (("/bin/", "/usr/bin/"), ("/sbin/", "/usr/sbin/"), ("/lib/", "/usr/lib/")):
                    if l.startswith(a):
                        self.dpkg.add(b2 + l[len(a):])
        div = (im.text("/var/lib/dpkg/diversions") or "").splitlines()
        for frm, to, _ in zip(div[::3], div[1::3], div[2::3]):   # a diverted name is ours, the .thunar etc. copy is dpkg's
            self.dpkg.add(to)
            if frm in self.dpkg and im.files.get(frm) is not None and im.files[frm].layer == LAYER:
                self.dpkg.discard(frm)
        self.exp, unmapped = payload.expected(self.tree)
        self.missing_src = self.exp.pop("!missing-source", [])
        for p in self.exp:
            self.dpkg.discard(p)
        self.mine = {p: e for p, e in self.ours.items() if p not in self.dpkg
                     and not p.startswith(("/var/lib/", "/var/cache/"))}
        self.regular = [p for p, e in self.mine.items() if e.type == "R"]
        self.texts = {}
        for p in self.regular:
            if self.mine[p].size < 4_000_000:
                b = im.read(p)
                if b is not None and b"\0" not in b[:4096]:
                    self.texts[p] = b.decode("utf-8", "replace")
        R.note("%d files in our layer, %d of them ours, %d text" % (len(self.ours), len(self.regular), len(self.texts)))

    def initrd(self):
        R.start("initrd", "initrd carries the PANELESS boot splash; kernel matches the modules")
        if "/casper/initrd" not in self.iso.files:
            return R.fail("no /casper/initrd")
        off, size = self.iso.files["/casper/initrd"]
        with open(self.a.iso, "rb") as f:
            back = min(size, 60_000_000)
            f.seek(off + size - back)
            tail = f.read(back)
        i = tail.rfind(b"usr/share/plymouth/themes/paneless/paneless.script\0")
        if i < 0:
            R.fail("paneless Plymouth theme is not in the initrd", "build.sh 'live boot splash'")
        elif b"etc/plymouth/plymouthd.conf\0" not in tail:
            R.fail("plymouthd.conf is not in the initrd: boot would use the default splash", "build.sh")
        else:
            m = re.search(rb"\[Daemon\]\nTheme=(\S+)\n(DeviceScale=1\n)?", tail)
            if not m or m[1] != b"paneless":
                R.fail("plymouthd.conf in the initrd does not select paneless")
            elif not m[2]:
                R.warn("DeviceScale=1 missing in the initrd: blurry splash at 2x")
        k = self.iso.read("/casper/vmlinuz", 400_000)
        m = re.search(rb"(\d+\.\d+\.\d+-\d+-generic) \(", k)
        if m and not self.liveim.exists("/usr/lib/modules/" + m[1].decode()):
            R.fail("kernel %s has no /usr/lib/modules directory in the image" % m[1].decode())
        elif m:
            R.note(m[1].decode())

    def md5sums(self):
        R.start("md5sum.txt", "Files listed in md5sum.txt (checked at every live boot by casper-md5check)")
        if "/md5sum.txt" not in self.iso.files:
            return R.info("no md5sum.txt")
        bad, n = [], 0
        for l in self.iso.text("/md5sum.txt").splitlines():
            h, _, name = l.partition("  ")
            name = name.lstrip(".")
            n += 1
            if name not in self.iso.files:
                bad.append("%s: missing" % name)
            elif self.iso.files[name][1] < 200_000_000:
                if hashlib.md5(self.iso.read(name)).hexdigest() != h:
                    bad.append("%s: wrong sum" % name)
        on = self.liveim.exists("/etc/systemd/system/multi-user.target.wants/casper-md5check.service")
        for b in bad:
            (R.warn if on else R.info)(b, "build.sh: regenerate md5sum.txt, or drop casper-md5check")
        R.note("%d entries, %d stale" % (n, len(bad)))

    def grub(self):
        R.start("grub", "GRUB configs parse, themes are complete, no way to a GRUB shell")
        tools = self.grub_script_check()
        cfgs = {n: self.iso.text(n) for n in ("/boot/grub/grub.cfg", "/boot/grub/loopback.cfg") if n in self.iso.files}
        nt = {n: self.iso.text(n) for n in self.iso.files if n.startswith("/boot/grub/themes/") and n.endswith(".cfg")}
        for n, t in {**cfgs, **nt}.items():
            if tools:
                p = subprocess.run(tools, input=t, capture_output=True, text=True)
                if p.returncode:
                    R.fail("%s: %s" % (n, (p.stderr or "syntax error").strip().splitlines()[0]), "grub/iso/apply-iso.py")
            elif t.count("{") != t.count("}"):
                R.fail("%s: unbalanced braces" % n)
        if not tools:
            R.warn("grub-script-check could not run; only brace counting was done")
        for n, t in cfgs.items():
            code = re.sub(r"(?m)^\s*#.*$", "", t)
            su = re.search(r"set superusers=[\"']?([\w-]+)", code)
            if not su:
                R.fail("%s: no superusers: 'c' and 'e' open the GRUB shell / editor" % n, "grub/iso/apply-iso.py")
            else:
                if not re.search(r"export superusers", code):
                    R.fail("%s: superusers not exported: lost inside submenus" % n)
                if re.search(r"password(_pbkdf2)?\s+%s\b" % re.escape(su[1]), code):
                    R.warn("%s: a password is set for the locked superuser" % n)
                for m in re.finditer(r"^\s*(menuentry|submenu)\s+('[^']*'|\"[^\"]*\")(.*)$", code, re.M):
                    if "--unrestricted" not in m[3]:
                        R.fail("%s: %s %s asks for a user name (no --unrestricted)" % (n, m[1], m[2]))
            for w in ("normal", "rescue", "commandline"):
                if re.search(r"(?m)^\s*%s\b" % w, code):
                    R.fail("%s: command %r drops to a GRUB shell" % (n, w))
            for m in re.finditer(r"terminal_input|insmod\s+(gdb|serial)", code):
                R.warn("%s: %s" % (n, m[0]))
            ids = Counter(re.findall(r"--id[= ](\S+)", code))
            for i, c in ids.items():
                if c > 1:
                    R.fail("%s: menu id %s used %d times" % (n, i, c))
            for l in re.findall(r"(?m)^\s*linux\s+.*$", code):
                for w in ("init=/bin", "single", "rd.break", "break="):
                    if w in l:
                        R.fail("%s: %r on a kernel line" % (n, w))
        # themes: every file a theme.txt names must exist
        for n in [f for f in self.iso.files if re.match(r"/boot/grub/themes/.*/[^/]+\.txt$", f)]:
            t = self.iso.text(n)
            for m in re.finditer(r'^\s*(?:\+\s*)?(?:desktop-image|file|\w*pixmap\w*|icon)\s*[:=]\s*"([^"]+)"', t, re.M):
                p = os.path.normpath(m[1] if m[1].startswith("/") else os.path.dirname(n) + "/" + m[1])
                if "*" in p:
                    if not any(re.fullmatch(re.escape(p).replace(r"\*", ".*"), f) for f in self.iso.files):
                        R.fail("%s names %s, which is not on the ISO" % (n, m[1]))
                elif p not in self.iso.files:
                    R.fail("%s names %s, which is not on the ISO" % (n, m[1]), "grub/theme/ntldr")
        modes = set(re.findall(r"paneless_select (\w+)", cfgs.get("/boot/grub/grub.cfg", "")))
        dirs = {os.path.dirname(f) for f in self.iso.files if f.startswith("/boot/grub/themes/ntldr/") and f.endswith("/boot.txt")}
        for d in sorted(dirs):
            for m in sorted(modes):
                if "%s/boot-%s.txt" % (d, m) not in self.iso.files:
                    R.warn("%s: no boot-%s.txt (red footer missing after choosing that F8 mode)" % (os.path.basename(d), m))
        if not dirs:
            R.fail("no NTLDR theme on the ISO")
        # the installed system's grub.d scripts
        for p in sorted(self.im.files):
            if p.startswith("/etc/grub.d/") and p in self.mine and self.mine[p].type == "R" and not p.endswith("README"):
                if not self.im.is_exec(p):
                    R.fail("%s is not executable: update-grub skips it" % p, "chroot-setup.sh GRUB block")
        gd = "\n".join(self.texts.get(p, "") for p in self.texts if p.startswith("/etc/grub.d/") or p.startswith("/etc/default/grub"))
        if "superusers" not in gd:
            R.warn("installed system: /etc/grub.d sets no superusers, so 'c'/'e' open a GRUB shell there", "grubinst/ (not merged yet)")
        R.note("%d configs, %s" % (len(cfgs) + len(nt), "grub-script-check from the image" if tools else "no parser"))

    def grub_script_check(self):
        """Run the image's own grub-script-check with the image's own loader and libraries (read-only sandbox)."""
        exe = shutil.which("grub-script-check") or shutil.which("grub2-script-check")
        if exe:
            return [exe]
        p = "/usr/bin/grub-script-check"
        ld = self.im.resolve("/lib64/ld-linux-x86-64.so.2")
        if not self.im.exists(p) or not ld or not shutil.which("bwrap"):
            return None
        libs = self.closure(p)
        d = os.path.join(self.a.work, "gsc"); os.makedirs(d, exist_ok=True)
        for src, name in [(p, "gsc"), (ld, "ld.so")] + [(l, os.path.basename(s)) for s, l in libs.items()]:
            shutil.copyfile(self.im.local(src), os.path.join(d, name))
        for x in ("gsc", "ld.so"):
            os.chmod(os.path.join(d, x), 0o755)
        cmd = ["bwrap", "--unshare-all", "--die-with-parent", "--ro-bind", d, "/x", "--dev", "/dev", "/x/ld.so", "--library-path", "/x", "/x/gsc"]
        ok = subprocess.run(cmd, input="set a=b\n", capture_output=True, text=True).returncode == 0
        bad = subprocess.run(cmd, input="if [ a ; then\n", capture_output=True, text=True).returncode != 0
        return cmd if ok and bad else None

    # -------------------------------------------------------------------------------------------- ownership etc.
    def ownership(self):
        R.start("ownership", "System files belong to root, not to the first user (uid 1000)")
        bad = {p: e for p, e in self.im.layers[LAYER].entries.items() if e.uid >= 1000 or e.gid >= 1000}
        fix = "build.sh: chown -hR 0:0 \"$STAGE\" before the chroot step"
        if bad:
            R.fail("%d of %d files and directories in our layer have uid/gid >= 1000. The user made by the installer "
                   "gets uid 1000 and could change them without a password" % (len(bad), len(self.im.layers[LAYER].entries)), fix)
            for p in ("/", "/etc", "/usr", "/usr/lib", "/usr/bin", "/usr/sbin", "/usr/local/sbin", "/etc/systemd/system",
                      "/etc/grub.d", "/etc/udev/rules.d", "/usr/share/polkit-1/actions", "/usr/share/dbus-1"):
                if p in bad:
                    R.fail("%s is owned by %d:%d" % (p, bad[p].uid, bad[p].gid))
            ex = [p for p in bad if re.match(r"/(usr/local/(s?bin|libexec)|etc/systemd/system|usr/lib/udev|usr/libexec)/", p) and bad[p].type == "R"]
            R.fail("%d of them are programs or units that run as root or for every user, e.g. %s" % (len(ex), ", ".join(sorted(ex)[:4])))
        for n, l in (("/boot/grub", "ISO"),):
            pass
        for p, e in self.im.layers[LAYER].entries.items():
            b = self.base.files.get(p)
            if b is not None and b.type == e.type == "D" and (b.mode & 0o7777) != (e.mode & 0o7777):
                R.fail("mode of directory %s changed from %o to %o" % (p, b.mode, e.mode), "a rootfs/ folder in the tree carries this mode")

    def permissions(self):
        R.start("permissions", "Modes: readable by everyone, no new setuid, no world-writable files")
        ok = re.compile(r"^/(etc/(g?shadow-?|\.pwd\.lock|sudoers.*)|root(/|$)|var/(cache|lib|log|spool)/|usr/libexec/samba/smbspool_krb5_wrapper$)")    # the last one: closed by the package itself
        for p, e in sorted(self.ours.items()):
            if e.type in "SC" or ok.match(p):
                continue
            if e.type == "R" and not e.mode & 0o004:
                R.fail("%s has mode %o: other users and the logon screen can't read it" % (p, e.mode), self.src(p))
            if e.type == "D" and (e.mode & 0o005) != 0o005:
                R.fail("directory %s has mode %o" % (p, e.mode), self.src(p))
            if e.mode & 0o002 and not e.mode & 0o1000:
                R.fail("%s is world-writable (%o)" % (p, e.mode), self.src(p))
            if e.type == "R" and e.mode & 0o6000 and not (p in self.base.files and self.base.files[p].mode & 0o6000):
                (R.warn if p in self.dpkg else R.fail)("%s is new and setuid/setgid (%o)" % (p, e.mode))
        for p in self.regular:
            e = self.mine[p]
            if re.match(r"/usr/(local/)?(s?bin|libexec)/[^/]+$", p) and not e.mode & 0o111:
                R.fail("%s is not executable" % p, "chmod in chroot-setup.sh / mode in " + self.src(p))
            t = self.texts.get(p, "")
            if t.startswith("#!") and not e.mode & 0o111 and re.match(r"/(etc/(cron|network/if|NetworkManager/disp|kernel|init)|usr/lib/systemd/system-(sleep|shutdown))", p):
                R.fail("%s is a hook script but not executable" % p, self.src(p))

    def src(self, p):
        e = self.exp.get(p)
        return os.path.relpath(e[0], self.tree) if e else ("package" if p in self.dpkg else "made by chroot-setup.sh")

    # ----------------------------------------------------------------------------------------------- payload
    def payload(self):
        R.start("payload", "Every file of every merged workstream arrived, unchanged")
        # changed on purpose by a later build step; reason shown in the JSON
        allowed = json.load(open(os.path.join(HERE, "expected-changes.json")))
        per, miss, diff, newer = Counter(), defaultdict(list), defaultdict(list), []
        for m in self.missing_src:
            R.fail("chroot-setup.sh copies %s, which is not in the tree" % m)
        for p, (src, ws) in sorted(self.exp.items()):
            per[ws] += 1
            r = self.im.files.get(p)
            why = next((a["why"] for a in allowed if re.search(a["path"], p)), None)
            if r is None and p.startswith("/tmp/"):
                continue
            if r is None:
                rp = self.im.resolve(p)
                if rp is None and why is None:
                    miss[ws].append(p)
                continue
            if os.path.islink(src):
                if r.type != "S" or r.target != os.readlink(src):
                    if why is None:
                        diff[ws].append(p)
                continue
            if r.type != "R":
                if why is None:
                    diff[ws].append(p)
                continue
            if os.path.getsize(src) == r.size and self.sha(self.im.local(p)) == self.sha(src):
                continue
            if self.perf_same(src, self.im.local(p)):
                continue
            if why is None:
                (newer if os.path.getmtime(src) > self.isotime else diff[ws]).append(p)
        late = [f for f in ("build.sh", "chroot-setup.sh") if os.path.getmtime(os.path.join(self.tree, f)) > self.isotime]
        if late:
            R.warn("%s changed after this ISO was built: files missing below may only have been merged since. "
                   "Rebuild, then run the test before the next merge" % " and ".join(late))
        for ws in sorted(miss):
            (R.warn if late else R.fail)("%s: %d of %d files are not in the image: %s" % (ws, len(miss[ws]), per[ws], ", ".join(miss[ws][:5])),
                   "merged after the build?" if late else "rsync excludes in build.sh or a missing copy in chroot-setup.sh")
        for ws in sorted(diff):
            for p in diff[ws]:
                R.warn("%s: %s differs from the tree" % (ws, p), "changed by a later step? if on purpose, add it to expected-changes.json")
        if newer:
            R.warn("%d files in the tree are newer than this ISO (not in it yet): %s" % (len(newer), ", ".join(newer[:6])), "rebuild")
        R.note("%d files from %d folders" % (sum(per.values()), len(per)))

    @staticmethod
    def perf_same(src, img):
        """Changed only by perf/finalize.py, the last build step: started through pyrun, or a PNG without its
        colour profile chunk."""
        with open(src, "rb") as f, open(img, "rb") as g:
            a, b = f.read(), g.read()
        if a[:8] == b[:8] == b"\x89PNG\r\n\x1a\n":
            out, i = a[:8], 8
            while i + 12 <= len(a):
                n = 12 + int.from_bytes(a[i:i + 4], "big")
                if a[i + 4:i + 8] != b"iCCP":
                    out += a[i:i + n]
                i += n
            return out == b
        run = b"/usr/lib/paneless/pyrun"
        return a[:2] == b[:2] == b"#!" and run in b and \
            re.sub(rb"(/usr/bin/(env )?)?python3\b", b"@", a) == re.sub(rb"(/usr/bin/(env )?)?python3\b", b"@", b.replace(run, b"@"))

    @staticmethod
    def sha(p):
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        return h.hexdigest()

    def invariants(self):
        R.start("invariants", "Rules learned from earlier regressions still hold (invariants.json)")
        inv = json.load(open(os.path.join(HERE, "invariants.json")))
        for v in inv:
            im = self.liveim if v.get("live") else self.im
            t = im.text(v["path"]) if im.exists(v["path"]) else None
            fix = v.get("fix") or self.src(v["path"])
            if v.get("absent"):
                if t is not None:
                    R.fail("%s exists: %s" % (v["path"], v["why"]), fix)
                continue
            if t is None:
                if not v.get("optional"):
                    R.fail("%s is missing: %s" % (v["path"], v["why"]), fix)
                continue
            for r in v.get("must", []):
                if not re.search(r, t, re.M | re.S):
                    R.fail("%s has no /%s/: %s" % (v["path"], r, v["why"]), fix)
            for r in v.get("mustnot", []):
                m = re.search(r, t, re.M)
                if m:
                    R.fail("%s has %r: %s" % (v["path"], m[0][:60], v["why"]), fix)
        R.note("%d rules" % len(inv))

    def workstreams(self):
        R.start("workstreams", "Folders marked merged in the project table are really in the build; patches are applied")
        st = payload.workstreams(self.tree)
        late = any(os.path.getmtime(os.path.join(self.tree, f)) > self.isotime for f in ("build.sh", "chroot-setup.sh"))
        staged = {w for _, w in self.exp.values()} | {"plymouth"}
        top = {os.path.relpath(s, self.tree).split("/")[0] for s, _ in self.exp.values()}
        scripts = open(os.path.join(self.tree, "build.sh")).read() + open(os.path.join(self.tree, "chroot-setup.sh")).read()
        for ws, status in st.items():
            merged = status.startswith("merged")
            d = os.path.join(self.tree, ws)
            if not os.path.isdir(d):
                if merged:
                    R.warn("%s: marked merged but the folder does not exist" % ws)
                continue
            direct = ws in top or re.search(r"\$HERE/%s/" % re.escape(ws), scripts)
            if merged and not direct:
                # its files were moved into other folders: they must be in the image at the same path
                for rf in glob.glob(d + "/**/rootfs", recursive=True):
                    if "/work" in rf or "/stage" in rf:
                        continue
                    # an area may keep them by module: rootfs/<module>/rootfs/...; those inner folders have a turn of their own
                    gone = [os.path.relpath(os.path.join(r, f), rf) for r, _, fs in os.walk(rf) for f in fs
                            if "/rootfs/" not in os.path.join(os.path.relpath(r, rf), "") and os.path.exists("/" + os.path.relpath(r, rf).split("/")[0])
                            # (and its build tools, <module>/tools/..., never go to the image)
                            and self.im.resolve("/" + os.path.relpath(os.path.join(r, f), rf)) is None]
                    if gone:
                        (R.warn if late else R.fail)("%s: marked merged, but %d files from %s are not in the image: %s" %
                               (ws, len(gone), os.path.relpath(rf, self.tree), ", ".join(gone[:4])))
            for pf, hit, n, lost in payload.patch_state(self.tree, ws):
                if n == 0:
                    continue
                pct = 100 * hit // n
                if merged and pct < 70 and "OPTIONAL" not in pf:
                    R.warn("%s/patches/%s: only %d of %d added lines are in the tree (%s)" % (ws, pf, hit, n, "; ".join(lost[:3])),
                           "check that the merge kept it (later edits can explain it)")
                elif not merged and pct < 70 and "OPTIONAL" not in pf:
                    R.info("%s/patches/%s: not applied yet (%d/%d lines)" % (ws, pf, hit, n))
            if not merged and direct:
                R.info("%s is staged by the build but the project table says %r" % (ws, status))
        R.note("%d folders marked merged" % sum(s.startswith("merged") for s in st.values()))

    # ------------------------------------------------------------------------------------------------ scripts
    def interp(self, p):
        t = self.texts.get(p)
        if t is None:
            return None
        m = re.match(r"#!\s*(\S+)(?:\s+(.*))?", t)
        if m:
            i = os.path.basename(m[1])
            if i == "env":
                a = [x for x in (m[2] or "").split() if not x.startswith("-") and "=" not in x]
                i = os.path.basename(a[0]) if a else ""
            return "python3" if i == "pyrun" else i     # perf/: python3 with cached bytecode
        if p.endswith(".py"):
            return "python3"
        if p.endswith(".sh") or re.match(r"/etc/(X11/Xsession\.d|profile\.d)/", p):
            return "bash" if p.endswith(".bash") else "sh"
        return None

    def python(self):
        R.start("python", "Every shipped Python file compiles and its imports exist in the image")
        ver = next((e.target for p, e in self.im.files.items() if p == "/usr/bin/python3" and e.type == "S"), "python3")
        host = "python%d.%d" % sys.version_info[:2]
        if ver != host:
            R.warn("image has %s, this check runs with %s" % (ver, host))
        std = set(sys.stdlib_module_names) | {"__main__"}
        dist = set()
        for d in ("/usr/lib/python3/dist-packages", "/usr/local/lib/%s/dist-packages" % ver, "/usr/lib/%s/dist-packages" % ver):
            for f in self.im.listdir(d):
                dist.add(re.split(r"\.", f)[0])
        typelibs = {f[:-8] for f in self.im.listdir("/usr/lib/x86_64-linux-gnu/girepository-1.0") if f.endswith(".typelib")} | \
                   {f[:-8] for f in self.im.listdir("/usr/lib/girepository-1.0") if f.endswith(".typelib")}
        own = defaultdict(set)
        for p in self.regular:
            if p.endswith(".py"):
                own[os.path.basename(p)[:-3]].add(p)
                own[os.path.basename(os.path.dirname(p))].add(p)
        n = 0
        import warnings
        for p in sorted(self.texts):
            i = self.interp(p)
            if not i or not i.startswith("python"):
                continue
            n += 1
            try:
                with warnings.catch_warnings(record=True) as w:
                    warnings.simplefilter("always")
                    tree = ast.parse(self.im.read(p), p)
                    compile(tree, p, "exec")
                for x in w:
                    if issubclass(x.category, SyntaxWarning):
                        R.info("%s:%s %s" % (p, x.lineno, x.message), self.src(p))
            except (SyntaxError, ValueError) as e:
                R.fail("%s: %s" % (p, e), self.src(p)); continue
            soft = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Try):
                    for sub in node.body + [x for h in node.handlers for x in h.body]:
                        soft.update(id(y) for y in ast.walk(sub))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module]
                    if node.module == "gi.repository":
                        for a in node.names:
                            if a.name not in {t.rsplit("-", 1)[0] for t in typelibs} and a.name not in ("GLib", "GObject"):
                                (R.info if id(node) in soft else R.fail)("%s:%d gi.repository.%s has no typelib in the image" % (p, node.lineno, a.name), self.src(p))
                for nm in names:
                    top = nm.split(".")[0]
                    if top in std or top in dist or top in own:
                        continue
                    (R.info if id(node) in soft else R.fail)("%s:%d imports %s, which is not in the image" % (p, node.lineno, nm), self.src(p))
                if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "require_version" and len(node.args) == 2 \
                        and all(isinstance(a, ast.Constant) for a in node.args):
                    t = "%s-%s" % (node.args[0].value, node.args[1].value)
                    if t not in typelibs:
                        (R.info if id(node) in soft else R.fail)("%s:%d needs typelib %s, not in the image" % (p, node.lineno, t), self.src(p))
        R.note("%d files" % n)

    def shell(self):
        R.start("shell", "Every shell script passes bash -n; interpreters exist")
        n = 0
        for p in sorted(self.texts):
            i = self.interp(p)
            if not i:
                continue
            m = re.match(r"#!\s*(\S+)", self.texts[p])
            if m and m[1].startswith("/") and not self.im.exists(m[1]):
                R.fail("%s: interpreter %s does not exist" % (p, m[1]), self.src(p))
            if m and "\r" in self.texts[p].split("\n", 1)[0]:
                R.fail("%s: DOS line end after the #! line" % p, self.src(p))
            if m and os.path.basename(m[1]) == "env" and i and not self.which(i):
                R.fail("%s: interpreter %s does not exist" % (p, i), self.src(p))
            if i in ("sh", "bash", "dash"):
                n += 1
                cmd = ["bash", "-n"] if i == "bash" else (["dash", "-n"] if shutil.which("dash") else ["bash", "--posix", "-n"])
                r = subprocess.run(cmd + [self.im.local(p)], capture_output=True, text=True)
                if r.returncode:
                    R.fail("%s: %s" % (p, r.stderr.strip().replace(self.im.local(p), "").splitlines()[0] if r.stderr else "syntax error"), self.src(p))
        R.note("%d scripts" % n)

    def which(self, prog):
        if prog.startswith("/"):
            return prog if self.liveim.exists(prog) else None
        return next((d + "/" + prog for d in PATH_DIRS if self.liveim.exists(d + "/" + prog)), None)

    BUILTIN = {"cd", "test", "[", "exec", "true", "false", "if", "for", "while", "export", "set", "echo", "printf", "eval", ".", "source",
               "case", "then", "else", "fi", "do", "done", "!", "[[", "command", "type", "read", "exit", "unset", "trap", "shift", "wait", "kill", "umask", "local", ":", "{", "}"}

    def first_programs(self, exec_line, depth=0):
        """Programs an Exec= line starts, looking through env, sh -c, pkexec, etc."""
        try:
            a = shlex.split(exec_line.replace("%%", "%"))
        except ValueError:
            return None
        out = []
        while a:
            w = a.pop(0)
            if re.match(r"^\w+=", w):
                continue
            if w in self.BUILTIN and w != "exec" and depth:
                break
            if w == "exec":
                continue
            out.append(w)
            b = os.path.basename(w)
            if b == "env":
                while a and (a[0].startswith("-") or "=" in a[0]):
                    if a[0] in ("-u", "--unset", "-C") and len(a) > 1: a.pop(0)
                    a.pop(0)
                continue
            if b in ("pkexec", "sudo", "nice", "ionice", "setsid", "nohup", "systemd-inhibit", "timeout", "dbus-launch", "dbus-run-session", "catchsegv"):
                while a and (a[0].startswith("-") or re.fullmatch(r"[\d.]+[smh]?", a[0])):
                    o = a.pop(0)
                    if o in ("-n", "-c", "-u", "--user") and a and b in ("nice", "ionice", "sudo", "pkexec"): a.pop(0)
                continue
            if b in ("sh", "bash", "dash") and "-c" in a[:3]:
                body = a[a.index("-c") + 1] if a.index("-c") + 1 < len(a) else ""
                for seg in re.split(r"&&|\|\||[;|\n]|\bthen\b|\bdo\b|\belse\b", body):
                    seg = seg.strip().lstrip("({! ").rstrip("&) ")
                    if seg and not seg.startswith(("$", '"$', "#")):
                        sub = self.first_programs(seg, depth + 1)
                        out += [x for x in sub or [] if "$" not in x and x not in self.BUILTIN]
            break
        return out

    def desktop_files(self):
        """All .desktop-like files in the effective image that are ours, plus base ones we may have broken."""
        return sorted(p for p, e in self.im.files.items() if p.endswith(".desktop") and e.type == "R"
                      and (p in self.mine or p.startswith(("/usr/share/applications/", "/etc/xdg/autostart/", "/usr/local/share/applications/"))))

    def desktops(self):
        R.start("desktop-files", ".desktop files are valid and start programs that exist")
        ps = self.desktop_files()
        self.im.fetch(ps)
        self.dt = {}
        n = 0
        for p in ps:
            mine = p in self.mine
            bad_level = R.fail if mine else R.info
            t = self.im.text(p)
            if t is None:
                continue
            g, bad = desktop_parse(t)
            d = g.get("Desktop Entry")
            if d is None:
                if mine:
                    R.fail("%s has no [Desktop Entry]" % p, self.src(p))
                continue
            self.dt[p] = g
            n += 1
            if mine:
                for b in bad:
                    R.warn("%s: %s" % (p, b), self.src(p))
                for k in ("Type", "Name"):
                    if k not in d:
                        R.fail("%s has no %s=" % (p, k), self.src(p))
            if d.get("Hidden", "").lower() == "true":
                continue
            helper = d.get("Type") == "X-XFCE-Helper"
            tryx = d.get("TryExec")
            hiddenish = d.get("NoDisplay", "").lower() == "true" and not p.startswith(("/etc/xdg/autostart", "/etc/xdg/xdg-xubuntu/autostart"))
            if hiddenish and mine:
                bad_level = R.warn
            if tryx and not self.which(tryx):
                (R.warn if mine else R.info)("%s: TryExec=%s does not exist (entry is hidden)" % (p, tryx), self.src(p)); continue
            execs = [("Exec", d.get("Exec"))] if d.get("Exec") else []
            execs += [("Exec in [%s]" % s, v.get("Exec")) for s, v in g.items() if s.startswith("Desktop Action") and v.get("Exec")]
            if helper:
                cmds = d.get("X-XFCE-Commands", "").split(";")
                if not any(self.which(c.split()[0]) for c in cmds if c.strip()):
                    bad_level("%s: none of X-XFCE-Commands=%s exists" % (p, d.get("X-XFCE-Commands")), self.src(p))
                continue
            if d.get("Type") == "Application" and not execs and d.get("DBusActivatable") != "true":
                bad_level("%s: an application without Exec=" % p, self.src(p))
            if d.get("Type") == "Link" and not d.get("URL"):
                bad_level("%s: a link without URL=" % p, self.src(p))
            for what, x in execs:
                progs = self.first_programs(x)
                if progs is None:
                    bad_level("%s: %s has broken quoting: %s" % (p, what, x), self.src(p)); continue
                for w in progs:
                    f = self.which(w)
                    if f is None:
                        gone = not mine and any(self.base.exists(dd + "/" + w) for dd in PATH_DIRS + [""])
                        (bad_level if mine else R.fail if gone else R.info)("%s: %s starts %s, which does not exist%s" %
                                                             (p, what, w, " any more (removed by our layer)" if gone else ""), self.src(p))
                    elif not self.liveim.is_exec(f) and not f.startswith("/snap/"):
                        bad_level("%s: %s starts %s, which is not executable" % (p, what, f), self.src(p))
        for p in self.mine:       # desktop icons must be executable, or xfdesktop asks/refuses
            if p.startswith("/etc/skel/Desktop/") and p.endswith(".desktop") and not self.mine[p].mode & 0o111:
                R.fail("%s is not executable: the desktop icon is not trusted" % p, self.src(p))
        # default programs
        for f in ("/etc/xdg/mimeapps.list", "/etc/xdg/xfce-mimeapps.list", "/usr/share/applications/mimeapps.list", "/etc/xdg/xdg-xubuntu/mimeapps.list",
                  "/usr/share/xubuntu/applications/defaults.list", "/usr/share/applications/xfce-mimeapps.list"):
            t = self.im.text(f) if self.im.exists(f) else None
            if not t or f not in self.mine and f not in self.ours:
                continue
            for l in t.splitlines():
                m = re.match(r"^([\w.+-]+/[\w.+*-]+)=(.*)$", l)
                if m:
                    ids = [x for x in m[2].split(";") if x]
                    if ids and not any(self.im.exists(d + x) for x in ids for d in ("/usr/share/applications/", "/usr/local/share/applications/", "/var/lib/snapd/desktop/applications/")):
                        R.fail("%s: %s opens with %s, which does not exist" % (f, m[1], m[2]), self.src(f))
        for f in ("/etc/xdg/xfce4/helpers.rc", "/etc/xdg/xdg-xubuntu/xfce4/helpers.rc"):
            for l in (self.im.text(f) or "").splitlines() if self.im.exists(f) else []:
                m = re.match(r"^(\w+)=(\S+)$", l)
                if m and not any(self.im.exists("%s/xfce4/helpers/%s.desktop" % (d, m[2])) for d in ("/usr/share", "/usr/local/share")):
                    R.fail("%s: %s=%s has no helper file" % (f, m[1], m[2]), self.src(f))
        R.note("%d files" % n)

    def icons(self):
        R.start("icons", "Every icon name used by .desktop, .directory and menu files resolves")
        idx = defaultdict(set)
        for p in self.im.files:
            m = re.match(r"/usr/(?:local/)?share/icons/([^/]+)/.*?([^/]+)\.(?:png|svg|xpm)$", p)
            if m:
                idx[m[1]].add(m[2].removesuffix(".symbolic"))
            elif re.match(r"/usr/(local/)?share/pixmaps/[^/]+\.(png|svg|xpm)$", p):
                idx["pixmaps"].add(os.path.basename(p).rsplit(".", 1)[0])
        def inherits(t, seen):
            if t in seen:
                return
            seen.append(t)
            x = self.im.text("/usr/share/icons/%s/index.theme" % t) if self.im.exists("/usr/share/icons/%s/index.theme" % t) else None
            if x is None:
                return
            for c in re.search(r"(?m)^Inherits=(.*)$", x)[1].split(",") if re.search(r"(?m)^Inherits=(.*)$", x) else []:
                inherits(c.strip(), seen)
        theme = "Win2K"
        xs = self.im.text("/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml") or ""
        m = re.search(r'name="IconThemeName" type="string" value="([^"]*)"', xs)
        if m:
            theme = m[1]
        if "/usr/share/icons/%s/index.theme" % theme not in self.im.files:
            R.fail("icon theme %s is not in the image" % theme)
        seen = []
        inherits(theme, seen)
        if "hicolor" not in seen:
            seen.append("hicolor")
        names = set().union(*(idx[t] for t in seen)) | idx["pixmaps"]
        def ok(i):
            if i.startswith("/"):
                return self.im.exists(i)
            b = i.rsplit(".", 1)[0] if i.endswith((".png", ".svg", ".xpm")) else i
            if b in names:
                return True
            while "-" in b:                       # GTK's generic fallback: a-b-c -> a-b -> a
                b = b.rsplit("-", 1)[0]
                if b in names:
                    return "fallback"
            return False
        n = 0
        use = defaultdict(list)
        for p, g in self.dt.items():
            for s, v in g.items():
                if v.get("Icon") and g["Desktop Entry"].get("Hidden", "").lower() != "true":
                    use[v["Icon"]].append(p)
        for p, t in self.texts.items():
            if p.endswith((".directory", ".theme")) and "[Desktop Entry]" in t:
                g, _ = desktop_parse(t)
                if g["Desktop Entry"].get("Icon"):
                    use[g["Desktop Entry"]["Icon"]].append(p)
            elif self.interp(p) in ("python3", "bash", "sh") or p.endswith((".xml", ".menu")):
                for m in re.finditer(r"""(?:icon_name\(|from_icon_name\(|load_icon\(|icon-name=|--window-icon[= ]|set_icon_name\(|new_from_icon_name\()\s*["']([\w.+-]+)["']""", t):
                    if self.interp(p):
                        use["\0" + m[1]].append(p)
        for i, ps in sorted(use.items()):
            code = i.startswith("\0"); i = i.strip("\0")
            if i.startswith("/snap/"):
                R.info("icon %s is inside a snap: not checked (%s)" % (i, ps[0])); continue
            if code and all(re.search(r"has_icon\(.%s|lookup_icon\(.%s" % (re.escape(i), re.escape(i)), self.texts[p]) for p in ps):
                continue
            n += 1
            r = ok(i)
            if r is True:
                continue
            mine = [p for p in ps if p in self.mine]
            if r == "fallback":
                R.info("icon %s only through a generic fallback (%s)" % (i, ps[0])); continue
            if code:
                R.warn("icon %s used in code is not in %s (%s)" % (i, "/".join(seen[:2]), ", ".join(ps[:2])), self.src(ps[0]))
            else:
                nod = all(self.dt.get(p, {}).get("Desktop Entry", {}).get("NoDisplay", "").lower() == "true" for p in ps)
                (R.fail if mine and not nod else (R.warn if mine else R.info))("icon %s does not resolve (%s%s)" % (i, ", ".join(ps[:3]), ", NoDisplay" if nod else ""), self.src((mine or ps)[0]))
        dangling = [p for p, e in self.mine.items() if e.type == "S" and p.startswith("/usr/share/icons/") and self.im.resolve(p) is None]
        if dangling:
            R.warn("%d dangling icon links, e.g. %s" % (len(dangling), ", ".join(dangling[:3])))
        empty = [p for p, e in self.mine.items() if e.type == "R" and e.size == 0 and p.endswith((".png", ".svg", ".ico", ".xpm"))]
        if empty:
            R.fail("%d empty image files: %s" % (len(empty), ", ".join(empty[:5])))
        R.note("%d names, theme %s" % (n, " > ".join(seen[:4])))

    def units(self):
        R.start("units", "systemd units and D-Bus services point to existing programs")
        n = 0
        udirs = ("/etc/systemd/system", "/usr/lib/systemd/system", "/etc/systemd/user", "/usr/lib/systemd/user", "/usr/local/lib/systemd/system")
        def have_unit(u, user):
            u2 = re.sub(r"@[^.]*\.", "@.", u)
            return any(self.liveim.exists("%s/%s" % (d, x)) for x in (u, u2) for d in udirs if ("user" in d) == user) or \
                self.liveim.exists("/run/systemd/generator/" + u) or u.endswith((".mount", ".swap", ".slice", ".device", ".scope"))
        gens = {"casper.service", "cups.socket"}
        for p in sorted(self.mine):
            e = self.mine[p]
            if not re.match(r"/(etc|usr/lib|usr/local/lib)/systemd/(system|user)/", p):
                continue
            user = "/systemd/user/" in p
            if e.type == "S" and re.search(r"\.(wants|requires)/", p):
                if e.target != "/dev/null" and self.liveim.resolve(p) is None:
                    R.fail("%s points to %s, which does not exist" % (p, e.target), "systemctl enable in chroot-setup.sh")
                continue
            if e.type != "R" or not re.search(r"\.(service|timer|socket|path|target|mount|conf)$", p):
                continue
            n += 1
            t = re.sub(r"\\\n", " ", self.texts.get(p, ""))
            for m in re.finditer(r"(?m)^(Exec(?:Start|StartPre|StartPost|Stop|StopPost|Reload|Condition))=(.*)$", t):
                x = m[2].strip()
                if not x:
                    continue
                opt = x[0] in "-@:+!" and "-" in re.match(r"[-@:+!|]*", x)[0]
                x = re.sub(r"^[-@:+!|]+", "", x)
                progs = self.first_programs(x) or []
                for w in progs[:3]:
                    if "%" in w or "$" in w:
                        continue
                    if self.which(w) is None:
                        (R.warn if opt else R.fail)("%s: %s=%s does not exist" % (p, m[1], w), self.src(p))
                    elif not self.liveim.is_exec(self.which(w)):
                        R.fail("%s: %s is not executable" % (p, w), self.src(p))
                if progs and not progs[0].startswith("/") and self.which(progs[0]) is None:
                    pass
            for m in re.finditer(r"(?m)^(Wants|Requires|BindsTo|After|Before|Requisite|Unit|WantedBy|RequiredBy)=(.*)$", t):
                for u in m[2].split():
                    if "%" in u or have_unit(u, user) or u in gens:
                        continue
                    (R.fail if m[1] in ("Requires", "BindsTo", "Requisite", "Unit") else R.info)("%s: %s=%s is not in the image" % (p, m[1], u), self.src(p))
        # D-Bus activation
        owners = defaultdict(list)
        for d in ("/usr/local/share/dbus-1/services", "/usr/share/dbus-1/services", "/usr/share/dbus-1/system-services"):
            fs = [d + "/" + f for f in self.im.listdir(d) if f.endswith(".service")]
            self.im.fetch(fs)
            for p in fs:
                g, _ = desktop_parse(self.im.text(p) or "")
                s = g.get("D-BUS Service")
                mine = p in self.mine
                if not s or "Name" not in s:
                    (R.fail if mine else R.info)("%s is not a valid D-Bus service file" % p, self.src(p)); continue
                n += 1
                owners[(d.endswith("system-services"), s["Name"])].append(p)
                prog = (self.first_programs(s.get("Exec", "")) or [None])[0]
                if prog and prog not in ("/bin/false", "/usr/bin/false") and self.which(prog) is None:
                    if mine or self.base.exists(prog):
                        R.fail("%s: Exec=%s does not exist" % (p, prog), self.src(p))
                u = s.get("SystemdService")
                if u and not have_unit(u, not d.endswith("system-services")) and not u.startswith("dbus-"):
                    if mine:
                        R.fail("%s: SystemdService=%s is not in the image" % (p, u), self.src(p))
        for (sysb, name), ps in owners.items():
            if len(ps) > 1 and any(p in self.mine for p in ps):
                same = len({os.path.dirname(p) for p in ps}) < len(ps)
                (R.fail if same else R.info)("D-Bus name %s is claimed by %s" % (name, " and ".join(ps)),
                                             "divert the stock file" if same else "/usr/local wins")
        R.note("%d units and services" % n)

    # ------------------------------------------------------------------------------------------------ ELF files
    def readelf(self, paths):
        out = {}
        loc = {self.im.local(p): p for p in paths if self.im.local(p)}
        for f, p in loc.items():
            t = subprocess.run(["readelf", "-dVW", f], capture_output=True, text=True, errors="replace").stdout
            d = {"needed": re.findall(r"\(NEEDED\).*\[(.*?)\]", t), "rpath": [], "need": {}, "defs": set(), "class64": True}
            for x in re.findall(r"\((?:RUNPATH|RPATH)\).*\[(.*?)\]", t):
                d["rpath"] += x.split(":")
            sec = re.search(r"Version needs section.*?(?=\n\nVersion |\Z)", t, re.S)
            cur = None
            for l in (sec[0].splitlines() if sec else []):
                m = re.search(r"File: (\S+)", l)
                if m:
                    cur = m[1]; d["need"].setdefault(cur, set()); continue
                m = re.search(r"Name: (\S+)\s+Flags: (\S+)", l)
                if m and cur and "WEAK" not in l:
                    d["need"][cur].add(m[1])
            sec = re.search(r"Version definition section.*?(?=\n\nVersion |\Z)", t, re.S)
            d["defs"] = set(re.findall(r"Name: (\S+)", sec[0])) if sec else set()
            out[p] = d
        return out

    def findlib(self, so, frm, rpath):
        dirs = [r.replace("$ORIGIN", os.path.dirname(frm)).replace("${ORIGIN}", os.path.dirname(frm)) for r in rpath] + LIBDIRS
        if re.match(r"/(opt/|usr/lib/(firefox|thunderbird|libreoffice)/)", frm):      # these programs load their own copies
            dirs.insert(0, os.path.dirname(frm))
        for d in dirs:
            p = os.path.normpath(d + "/" + so)
            if self.liveim.exists(p):
                return p
        return None

    def closure(self, exe):
        """soname -> path for all libraries a program needs (from the image)."""
        libs, todo = {}, [exe]
        while todo:
            self.im.fetch(todo)
            nxt = []
            for p, d in self.readelf(todo).items():
                for so in d["needed"]:
                    if so not in libs and not so.startswith("ld-linux"):
                        f = self.findlib(so, p, d["rpath"])
                        if f:
                            libs[so] = f; nxt.append(f)
            todo = nxt
        return libs

    def elf(self):
        R.start("gtk-modules", "GTK modules exist; their libraries, GLIBC versions and symbols are in the image")
        mods = set()
        for p, t in self.texts.items():
            for m in re.finditer(r"(/[\w./@+-]+\.so)\b", t):
                if re.match(r"/(etc/(X11|profile|environment)|usr/local/bin|usr/bin|usr/local/lib/paneless)", p) and "MODULES" in t:
                    mods.add((m[1], p))
            if re.match(r"/etc/(X11/Xsession\.d|environment|profile\.d)", p):
                for m in re.finditer(r"GTK\d?_MODULES=[\"']?([^\"'\n]*)", t):
                    for x in re.split(r"[:$]", m[1]):
                        x = x.strip()
                        if x and not x.startswith(("{", "GTK", "/")) and "{" not in x and re.fullmatch(r"[\w.-]+", x):
                            ok = any(self.im.exists("/usr/lib/x86_64-linux-gnu/gtk-%s/modules/lib%s.so" % (v, x)) for v in ("3.0", "2.0"))
                            if not ok:
                                R.fail("%s loads GTK module %s, which is not in the image" % (p, x), self.src(p))
        for so, p in sorted(mods):
            if not self.im.exists(so) and "$" not in so:
                R.fail("%s names %s, which does not exist" % (p, so), self.src(p))
        elfs = [p for p in self.ours if self.ours[p].type == "R" and self.ours[p].size > 64 and
                re.match(r"/(usr|opt|etc)/", p) and not p.endswith((".png", ".wav", ".ttf", ".mo", ".gz", ".pyc", ".svg", ".html", ".xml", ".css"))
                and self.magic(p) == b"\x7fELF"]
        info = self.readelf(elfs)
        need = {}
        for p, d in info.items():
            for so in d["needed"]:
                f = self.findlib(so, p, d["rpath"]) or (os.path.dirname(p) + "/" + so if self.im.exists(os.path.dirname(p) + "/" + so) else None)
                if f is None:
                    if not re.match(r"/opt/|/usr/lib/firefox/", p):
                        (R.fail if p in self.mine else R.warn)("%s needs %s, which is not in the image" % (p, so), self.src(p))
                else:
                    need[(p, so)] = f
        self.liveim.fetch(set(need.values()))
        libs = self.readelf(set(need.values()))
        for (p, so), f in need.items():
            defs = libs.get(f, {}).get("defs", set())
            lacking = [v for v in info[p]["need"].get(so, ()) if defs and v not in defs]
            if lacking:
                R.fail("%s needs %s from %s, newer than the image has" % (p, ", ".join(sorted(lacking)), so), "build it in the chroot, not on the host: " + self.src(p))
        # undefined symbols of our own modules: they are loaded lazily, so a missing function only crashes when used
        own = [p for p in elfs if p in self.mine and p.endswith(".so") and re.match(r"/usr/(local/)?lib/(x86_64-linux-gnu/)?(paneless|gtk-)", p)]
        if own:
            host = {}
            for so in ("libgtk-3.so.0", "libgdk-3.so.0", "libglib-2.0.so.0", "libgobject-2.0.so.0", "libgio-2.0.so.0", "libgmodule-2.0.so.0", "libcairo.so.2",
                       "libpango-1.0.so.0", "libpangocairo-1.0.so.0", "libgdk_pixbuf-2.0.so.0", "libatk-1.0.so.0", "libc.so.6", "libm.so.6", "libX11.so.6"):
                f = self.findlib(so, "/", [])
                if f:
                    host[so] = f
            self.im.fetch(host.values())
            have = set()
            allibs = set(host.values()) | {need[k] for k in need if k[0] in own}
            for f in allibs:
                o = subprocess.run(["nm", "-D", "--defined-only", self.im.local(f)], capture_output=True, text=True).stdout
                have.update(l.split()[-1].split("@")[0] for l in o.splitlines() if l.strip())
            for p in own:
                o = subprocess.run(["nm", "-D", "--undefined-only", self.im.local(p)], capture_output=True, text=True).stdout
                un = [l.split() for l in o.splitlines() if l.strip()]
                bad = [u[-1].split("@")[0] for u in un if u[0] == "U" and u[-1].split("@")[0] not in have]
                if bad:
                    R.fail("%s uses undefined functions: %s" % (p, ", ".join(bad[:6])), self.src(p))
        R.note("%d module paths, %d ELF files, %d own modules" % (len(mods), len(elfs), len(own)))

    def magic(self, p):
        try:
            with open(self.im.layers[LAYER].dir + p, "rb") as f:
                return f.read(4)
        except OSError:
            return b""

    # ------------------------------------------------------------------------------------------------- security
    def policy(self):
        R.start("polkit-sudo", "polkit and sudoers files: root-owned, right mode, valid, targets exist")
        n = 0
        for p, e in sorted(self.im.files.items()):
            pk = re.match(r"/(usr/share|etc|usr/local/share)/polkit-1/(actions|rules\.d|localauthority)/", p)
            su = re.match(r"/etc/sudoers(\.d/.+)?$", p)
            if not (pk or su) or e.type != "R" or p not in self.ours:
                continue
            n += 1
            if e.uid or e.gid not in (0,) and not su:
                R.fail("%s is owned by %d:%d, must be root:root%s" % (p, e.uid, e.gid, " (sudo ignores it)" if su else ""), "build.sh: chown the stage")
            if su:
                if e.mode & 0o7777 not in (0o440, 0o400):
                    R.fail("%s has mode %o, must be 440" % (p, e.mode), self.src(p))
                if re.search(r"/sudoers\.d/.*[.~]", p) and not p.endswith("README"):
                    R.fail("%s: sudo skips names with '.' or '~'" % p)
                if shutil.which("visudo"):
                    c = os.path.join(self.a.work, "sudoers.tmp")
                    shutil.copyfile(self.im.local(p), c); os.chmod(c, 0o440)
                    r = subprocess.run(["visudo", "-cf", c], capture_output=True, text=True)
                    if r.returncode and "owned by" not in r.stdout + r.stderr:
                        R.fail("%s: %s" % (p, (r.stderr or r.stdout).strip().splitlines()[0]), self.src(p))
                    os.unlink(c)
                for x in re.findall(r"NOPASSWD:\s*(.*)", self.texts.get(p, "")):
                    for w in re.findall(r"(/\S+?)(?=[,\s]|$)", x):
                        if "*" not in w and self.which(w) is None:
                            R.fail("%s allows %s, which does not exist" % (p, w), self.src(p))
                continue
            if e.mode & 0o022 or not e.mode & 0o004:
                R.fail("%s has mode %o, must be 644" % (p, e.mode), self.src(p))
            if p.endswith(".policy"):
                try:
                    r = ET.fromstring(self.im.read(p))
                except ET.ParseError as x:
                    R.fail("%s: %s" % (p, x), self.src(p)); continue
                for a in r.iter("annotate"):
                    if a.get("key") == "org.freedesktop.policykit.exec.path" and self.which((a.text or "").strip()) is None:
                        R.fail("%s: exec.path %s does not exist" % (p, a.text), self.src(p))
                for a in r.iter("action"):
                    d = a.find("defaults")
                    for k in ("allow_any", "allow_inactive", "allow_active"):
                        if d is not None and d.find(k) is not None and (d.find(k).text or "").strip() == "yes" and p in self.mine:
                            R.warn("%s: %s is allowed without a password (%s)" % (p, a.get("id"), k), self.src(p))
        # users of pkexec: helper must have an action, else the generic prompt appears
        R.note("%d files" % n)

    def xml(self):
        R.start("config-files", "XML, JSON, CSS and schema files are well-formed; CSS imports exist")
        n = 0
        for p, t in sorted(self.texts.items()):
            if p.endswith((".xml", ".policy", ".menu", ".svg", ".ui", ".glade")) and "<" in t:
                n += 1
                try:
                    ET.fromstring(self.im.read(p))
                except ET.ParseError as e:
                    (R.warn if p.endswith(".svg") else R.fail)("%s: %s" % (p, e), self.src(p))
            elif p.endswith(".json"):
                n += 1
                try:
                    json.loads(t)
                except ValueError as e:
                    R.fail("%s: %s" % (p, e), self.src(p))
            elif p.endswith(".css") and "/themes/" in p:
                n += 1
                c = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
                for m in re.finditer(r"""@import\s+(?:url\()?\s*["']?([^"')\s;]+)""", c):
                    if not m[1].startswith(("resource:", "http")) and not self.im.exists(os.path.normpath(os.path.dirname(p) + "/" + m[1])):
                        R.fail("%s imports %s, which does not exist" % (p, m[1]), self.src(p))
                miss = sorted({m[1] for m in re.finditer(r"""url\(\s*["']?([^"')]+)["']?\s*\)""", c)
                               if not m[1].startswith(("resource:", "http", "data:")) and not self.im.exists(os.path.normpath(os.path.dirname(p) + "/" + m[1]))})
                if miss:
                    (R.warn if p in self.exp else R.info)("%s: %d images do not exist: %s%s" % (p, len(miss), ", ".join(miss[:4]), "" if p in self.exp else " (upstream theme)"), self.src(p))
                if c.count("{") != c.count("}"):
                    R.fail("%s: unbalanced braces" % p, self.src(p))
        gc = self.im.files.get("/usr/share/glib-2.0/schemas/gschemas.compiled")
        for p in self.mine:
            if p.startswith("/usr/share/glib-2.0/schemas/") and p.endswith((".xml", ".override")):
                if gc is None or gc.layer != LAYER:
                    R.fail("schemas were not compiled after adding %s" % p, "glib-compile-schemas in chroot-setup.sh"); break
        live = self.liveim.files.get("/usr/share/glib-2.0/schemas/gschemas.compiled")
        if live is not None and live.layer.endswith(".live"):
            R.fail("the live layer replaces gschemas.compiled: our defaults are lost in the live session")
        R.note("%d files" % n)

    def references(self):
        R.start("references", "Programs and files our own scripts name exist")
        pat = re.compile(r"""(?<![\w.$}/~-])(/usr/local/(?:s?bin|lib|libexec|share)/[\w@.+-]+(?:/[\w@.+-]+)*|/usr/lib(?:exec)?/paneless[\w-]*(?:/[\w@.+-]+)*|/usr/share/paneless[\w-]*(?:/[\w@.+-]+)*|/usr/share/pixelbook-kit(?:/[\w@.+-]+)*)""")
        word = re.compile(r"(?<![\w./$@:-])((?:paneless|pixelbook)-[a-z0-9][a-z0-9-]*)(?![\w./*-])")
        bins = {os.path.basename(p) for p in self.im.files if re.match(r"/usr/(local/)?(s?bin|libexec)/", p)}
        missing, seen = defaultdict(set), 0
        for p, t in self.texts.items():
            i = self.interp(p)
            if not i and not p.endswith((".desktop", ".service", ".rules", ".xml", ".json", ".conf", ".keyd")):
                continue
            code = "\n".join(l for l in t.splitlines() if not l.lstrip().startswith(("#", "//")))
            for m in pat.finditer(code):
                f = m[1].rstrip(".")
                seen += 1
                tail = re.match(r"((?: [A-Z][\w.-]*)+)((?:/[\w@.+ -]*[\w])?)", code[m.end():m.end() + 80])    # "Control Panel"
                if tail and self.liveim.exists(f + tail[1]):
                    continue
                after = code[m.end():m.end() + 1]
                if after in ("*", "$", "{", "%") or not self.im.exists(f) and self.im.exists(os.path.dirname(f)) and after in ("'", '"') and code[m.end():m.end() + 3].strip("'\" ").startswith("+"):
                    continue
                if not self.liveim.exists(f):
                    missing[f].add(p)
            if i or p.endswith((".desktop", ".service")):
                for m in re.finditer(r"""(?:["'\[(]|^\s*|Exec=|exec |&& |; |\| )((?:paneless|pixelbook)-[a-z0-9-]+)["'\s,)\]]""", code, re.M):
                    if m[1] in bins or self.which(m[1]):
                        continue
                    ctx = code[max(0, m.start() - 60):m.end() + 5]
                    if re.search(r"(Popen|spawn\w*|run|call|exec\w*|which|command -v|Exec=)\W{0,6}[\[(\"' ]*%s" % re.escape(m[1]), ctx) or re.search(r"(?m)^\s*%s(\s|$)" % re.escape(m[1]), ctx) and i in ("sh", "bash"):
                        missing[m[1]].add(p)
        for f, ps in sorted(missing.items()):
            guard = all(re.search(r"(exists|isfile|isdir|access|-[efxdr] |-s |which|command -v|\|\| true|2>/dev/null)[^\n]{0,80}%s" % re.escape(f), self.texts[p]) for p in ps)
            made = any(re.search(r"(ln -s\w*|install|cp|cat ?>|mkdir|makedirs|>)[^\n]*%s" % re.escape(f), self.texts[p]) for p in ps)
            guard = guard or made or f.startswith("/usr/share/") and "." not in os.path.basename(f)       # optional data folders
            (R.info if guard else R.warn)("%s is named by %s but does not exist%s" % (f, ", ".join(sorted(ps)[:3]), " (optional or made at run time)" if guard else ""), self.src(sorted(ps)[0]))
        R.note("%d references" % seen)

    # --------------------------------------------------------------------------------------------- leftovers
    def leftovers(self):
        R.start("leftovers", "No build leftovers, no Microsoft CD source files, no private data")
        pyc = defaultdict(list)
        for p, e in self.ours.items():
            if p.endswith(".pyc") and p not in self.dpkg:
                src = re.sub(r"/__pycache__/([^/]+?)\.?cpython-\d+(\.opt-\d)?\.pyc$", r"/\1.py", p)
                if src not in self.im.files and src[:-3] in self.im.files:
                    src = src[:-3]                      # programs without .py (perf/finalize.py); Python leaves out the dot before 'cpython' there
                if src not in self.im.files or e.uid >= 1000 or p in self.exp:
                    R.fail("leftover %s" % p, self.src(p))
                elif src in self.dpkg:
                    continue
                else:
                    b = self.im.read(p, 16)
                    s = self.im.files[src]
                    if len(b) == 16 and int.from_bytes(b[4:8], "little") == 0 and int.from_bytes(b[8:12], "little") != s.mtime & 0xffffffff:
                        R.warn("%s is older than its source (ignored by Python, wasted space)" % p)
                    pyc[os.path.dirname(os.path.dirname(p))].append(p)
        for d, l in sorted(pyc.items()):
            R.info("%d compiled files in %s/__pycache__ (made on purpose by compileall)" % (len(l), d))
        for p in self.ours:
            b = os.path.basename(p)
            if p in self.dpkg:
                continue
            if re.search(r"\.(orig|rej|bak|swp|swo|tmp|log|patch|diff)$|~$|^\.#|^core$|^nohup\.out$", b) and not p.startswith("/var/") or b in (".git", ".gitignore", "__MACOSX", ".DS_Store", "INTEGRATION.md", "node_modules"):
                R.fail("leftover %s" % p, self.src(p))
            if p.startswith(("/tmp/", "/run/", "/home/", "/build")) or p.startswith("/root/") and not p.startswith("/root/.gnupg") or p == "/usr/sbin/policy-rc.d":
                R.fail("leftover %s" % p)
            if re.search(r"/(screenshots|refs|patches|work)/", p) and p in self.mine:
                R.warn("development folder shipped: %s" % p, self.src(p))
        # Microsoft CD files (whatsthis/src and every other */src folder with CD material)
        cd = {}
        for s in glob.glob(self.tree + "/*/src"):
            for r, _, fs in os.walk(s):
                for f in fs:
                    q = os.path.join(r, f)
                    if not os.path.islink(q) and os.path.getsize(q) > 64:
                        cd.setdefault(os.path.getsize(q), []).append(q)
        sizes = defaultdict(list)
        for p in self.regular:
            if self.mine[p].size in cd:
                sizes[self.mine[p].size].append(p)
        n = 0
        for sz, ps in sizes.items():
            h = {self.sha(q): q for q in cd[sz]}
            for p in ps:
                q = h.get(self.sha(self.im.local(p)))
                if q:
                    n += 1
                    rel = os.path.relpath(q, self.tree)
                    (R.fail if rel.startswith("whatsthis/src/") else R.warn)("%s is identical to %s" % (p, rel), self.src(p))
        # private strings, also inside binaries
        me = pwd.getpwuid(os.getuid())
        user, host = me.pw_name, socket.gethostname().split(".")[0]
        pats = {"user name": user.encode(), "home folder": me.pw_dir.encode(), "build path": b"scratch-workspaces", "temp path": b"/tmp/claude-",
                "build folder": b"/var/tmp/paneless-build/", "stage path": b"/tmp/paneless-stage"}
        if len(host) >= 4 and host not in ("localhost", "linux", "ubuntu", "arch", "archlinux", "cachyos", "debian", "fedora"):
            pats["host name"] = host.encode()
        for g in (me.pw_gecos.split(",")[0].strip(),):
            if len(g) >= 5 and " " in g:
                pats["real name"] = g.encode()
        mail = subprocess.run(["git", "config", "--global", "user.email"], capture_output=True, text=True, cwd="/").stdout.strip() if shutil.which("git") else ""
        if mail:
            pats["owner e-mail"] = mail.encode()
        hits = defaultdict(list)
        email = re.compile(r"(?<![\w.%+-])([A-Za-z0-9][\w.%+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:com|org|net|de|io|dev|me|info|edu|gr|eu|uk|fr|ch|at|nl|us|co|ca|se|ru|jp))\b")
        mails = defaultdict(set)
        for p, e in self.ours.items():
            if e.type == "S":
                b = e.target.encode("utf-8", "surrogateescape")
            elif e.type == "R" and e.size < 80_000_000 and not (p in self.dpkg and e.size > 3_000_000):
                b = self.im.read(p) or b""
            else:
                continue
            for k, v in pats.items():
                if v in b:
                    hits[k].append(p)
            if p in self.texts and "@" in self.texts[p]:
                for m in email.findall(self.texts[p]):
                    mails[m].add(p)
        for k, ps in hits.items():
            R.fail("%s found in %d files: %s" % (k, len(ps), ", ".join(sorted(ps)[:6])), self.src(sorted(ps)[0]))
        known = re.compile(r"(?i)(license|licence|copying|credits|copyright|authors|readme|changelog|sources)[^/]*$|/usr/share/doc/|/licenses/|\.(po|pot|dtd|ucm|conf\.d)$|/ucm2?/")
        example = re.compile(r"(?i)@(cinnamon\.org|example|microsoft|msn|hotmail|yourdomain|domain|host|somewhere|contoso)(\.|$)|@\w*2x\.|\.(png|svg)$")
        for m, ps in sorted(mails.items()):
            own = [p for p in ps if not known.search(p) and p in self.mine]
            if own and not example.search(m):
                R.warn("e-mail address %s in %s" % (m, ", ".join(sorted(own)[:3])), self.src(sorted(own)[0]))
        R.note("%d CD-identical, %d private strings" % (n, sum(map(len, hits.values()))))

    # ----------------------------------------------------------------------------------------------- packages
    def packages(self):
        R.start("packages", "Package database is clean; snap seed, live layer and Pixelbook gating are consistent")
        st = self.im.text("/var/lib/dpkg/status") or ""
        n = 0
        cur = {}
        for blk in st.split("\n\n"):
            m = re.search(r"^Package: (\S+)", blk, re.M); s = re.search(r"^Status: (.*)", blk, re.M)
            if m and s:
                n += 1
                cur[m[1]] = s[1]
                if s[1].split()[-1] not in ("installed", "config-files", "not-installed"):
                    R.fail("package %s is %r" % (m[1], s[1]), "apt-get install in chroot-setup.sh failed half way")
        old = {m[1] for m in re.finditer(r"^Package: (\S+)\nStatus: \S+ \S+ installed", self.base.text("/var/lib/dpkg/status") or "", re.M)}
        gone = sorted(p for p in old if not cur.get(p, "").endswith(" installed"))
        if gone:
            R.info("%d packages of stock Xubuntu are removed: %s" % (len(gone), ", ".join(gone[:40])))
        if "/usr/sbin/policy-rc.d" in self.im.files:
            R.fail("/usr/sbin/policy-rc.d is still there: services never start on package installs")
        for name, im in (("installed system", self.im), ("live session", self.liveim)):
            y = im.text("/var/lib/snapd/seed/seed.yaml") or ""
            bad = [f for f in re.findall(r"file:\s*(\S+)", y) if not im.exists("/var/lib/snapd/seed/snaps/" + f)]
            if bad:
                R.warn("%s: snap seed.yaml lists files that were deleted: %s" % (name, ", ".join(bad)),
                       "logon-browser/firefox/setup-firefox.sh and apps2/outlook-express/setup-outlook-express.sh: the split pattern '  - name:' never matches, seed.yaml has '  -' and 'name:' on two lines")
        live = [c for c in self.liveim.order if c.endswith(".live")]
        if live:
            sh = [p for p in self.exp if (self.liveim.files.get(p) or self.im.files.get(p)) is not self.im.files.get(p)]
            for p in sorted(sh):
                R.info("the live layer replaces our %s (live session only)" % p, self.src(p))
        osr = self.im.files.get("/usr/lib/os-release")
        if osr is not None and osr.layer == LAYER or self.ours.get("/etc/os-release"):
            R.fail("/etc/os-release was changed (project rule: never)")
        for p in self.mine:       # eve-only units must be gated
            if re.match(r"/(etc|usr/lib)/systemd/system/pixelbook[^/]*\.service$", p):
                t = self.texts.get(p, "")
                ex = " ".join(re.findall(r"(?m)^ExecStart=\S*?(/\S+)", t))
                body = "".join(self.texts.get(self.im.resolve(x) or "", "") for x in ex.split())
                if not re.search(r"(?i)condition(firmware|pathexists).*(eve|smbios)", t) and not re.search(r"(?i)product_name", body):
                    R.fail("%s has no Pixelbook (eve) hardware check" % p, self.src(p))
        R.note("%d packages" % n)


ORDER = ["checksum", "layers", "load_image", "initrd", "md5sums", "grub", "ownership", "permissions", "payload", "invariants", "workstreams", "python", "shell",
         "desktops", "icons", "units", "elf", "policy", "xml", "references", "leftovers", "packages"]


def main():
    ap = argparse.ArgumentParser(prog="static.sh", description="Static smoke test of a PANELESS ISO.")
    ap.add_argument("iso")
    ap.add_argument("--tree", default=os.path.dirname(os.path.dirname(HERE)), help="project tree to compare with")
    ap.add_argument("--work", required=True, help=argparse.SUPPRESS)
    ap.add_argument("--json", help="machine-readable result (default: in the work folder)")
    ap.add_argument("--max", type=int, default=12, help="items shown per check and level")
    ap.add_argument("--skip-hash", action="store_true", help="do not compute the SHA-256 of the ISO")
    ap.add_argument("--only", help="comma list of checks (function names: %s)" % ",".join(ORDER))
    a = ap.parse_args()
    t0 = time.time()
    c = Checks(a)
    only = set(a.only.split(",")) | {"layers", "load_image", "desktops"} if a.only else set(ORDER)
    crashed = 0
    for name in ORDER:
        if name not in only:
            continue
        try:
            getattr(c, name)()
        except Exception as e:                       # one broken check must not hide the others
            import traceback
            tb = traceback.extract_tb(e.__traceback__)[-1]
            if R.cur is None or "t" not in R.cur:
                R.start(name, name)
            R.fail("the check itself crashed: %s: %s (%s:%d)" % (type(e).__name__, e, os.path.basename(tb.filename), tb.lineno))
            crashed += 1
            if name in ("layers", "load_image"):
                R.end(a.max)
                break
        R.end(a.max)
    n = Counter(x["status"] for x in R.checks)
    res = {"test": "static", "iso": os.path.abspath(a.iso), "iso_mtime": int(c.isotime), "when": time.strftime("%Y-%m-%d %H:%M:%S"),
           "seconds": round(time.time() - t0, 1), "result": "FAIL" if n["FAIL"] else "PASS", "counts": dict(n), "checks": R.checks}
    j = a.json or os.path.join(a.work, "static-result.json")
    with open(j, "w") as f:
        json.dump(res, f, indent=1)
    print("\n%s: %d checks passed, %d with warnings, %d failed (%.0f s)\nJSON: %s" %
          (res["result"], n["PASS"], n["WARN"], n["FAIL"], res["seconds"], j))
    return 2 if crashed and len(R.checks) < 4 else (1 if n["FAIL"] else 0)


if __name__ == "__main__":
    sys.exit(main())
