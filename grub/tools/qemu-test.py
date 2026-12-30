#!/usr/bin/env python3
"""Boot the ISO's own (signed, Secure-Boot-ready) grubx64.efi in QEMU/OVMF with
the NTLDR theme + generated grub.cfg, drive it over QMP and save screenshots.

No grub-mkrescue/sudo needed: the ESP is a QEMU vvfat directory holding
EFI/boot/bootx64.efi (= ISO's grubx64.efi), .disk/info (so its embedded
config finds $prefix=/boot/grub), the ISO's modules/fonts and our theme.

    qemu-test.py --iso ISO --out grub/screenshots [--product Eve] [--res 2560x1600]

Uses VNC :7 and a private QMP socket (never touches other VMs).
"""
import argparse, json, os, shutil, socket, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
GRUBDIR = os.path.dirname(HERE)


class QMP:
    def __init__(self, path):
        for _ in range(100):
            try:
                self.s = socket.socket(socket.AF_UNIX)
                self.s.connect(path)
                break
            except OSError:
                time.sleep(0.1)
        self.f = self.s.makefile("rw")
        self.f.readline()
        self.cmd("qmp_capabilities")

    def cmd(self, name, **args):
        self.f.write(json.dumps({"execute": name, "arguments": args}) + "\n")
        self.f.flush()
        while True:
            r = json.loads(self.f.readline())
            if "return" in r or "error" in r:
                return r

    def key(self, *keys):
        for k in keys:
            self.cmd("send-key", keys=[{"type": "qcode", "data": k}])
            time.sleep(0.4)

    def shot(self, path):
        tmp = path + ".ppm"
        self.cmd("screendump", filename=tmp)
        time.sleep(0.5)
        try:
            from PIL import Image
            Image.open(tmp).save(path)
            os.remove(tmp)
        except ImportError:
            os.rename(tmp, path.replace(".png", ".ppm"))
        print("shot", path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--iso", required=True)
    ap.add_argument("--out", default=os.path.join(GRUBDIR, "screenshots"))
    ap.add_argument("--product", default="Standard PC")
    ap.add_argument("--res", default="", help="force $ntldr_res (test only)")
    ap.add_argument("--tag", default="")
    ap.add_argument("--panel", default="2560x1600", help="QEMU VGA xres x yres (EDID preferred mode)")
    ap.add_argument("--kernel", action="store_true",
                    help="also copy /casper/vmlinuz + a dummy initrd and boot it at the end "
                         "(kernel prints its command line, then panics: no rootfs)")
    ap.add_argument("--cfg", help="use this prebuilt grub.cfg (installed-system test) instead of apply-iso.py")
    ap.add_argument("--extra", help="directory copied into the ESP root (e.g. fake /boot with kernels)")
    ap.add_argument("--lkg", action="store_true",
                    help="installed scenario: F8 -> Last Known Good -> Enter, print kernel cmdline")
    ap.add_argument("--ovmf", default="/usr/share/edk2/x64/OVMF_CODE.4m.fd")
    ap.add_argument("--vars", default="/usr/share/edk2/x64/OVMF_VARS.4m.fd")
    a = ap.parse_args()

    work = tempfile.mkdtemp(prefix="ntldr-qemu-", dir=os.environ.get("TMPDIR"))
    esp = os.path.join(work, "esp")
    os.makedirs(os.path.join(esp, "EFI", "boot"))
    ext = os.path.join(work, "iso")
    os.makedirs(ext)
    subprocess.run(["xorriso", "-osirrox", "on", "-indev", a.iso,
                    "-extract", "/boot/grub", ext + "/grub",
                    "-extract", "/EFI/boot/grubx64.efi", ext + "/grubx64.efi"],
                   check=True, capture_output=True)
    if a.kernel:
        os.makedirs(os.path.join(esp, "casper"))
        subprocess.run(["xorriso", "-osirrox", "on", "-indev", a.iso, "-extract",
                        "/casper/vmlinuz", os.path.join(esp, "casper", "vmlinuz")],
                       check=True, capture_output=True)
        open(os.path.join(esp, "casper", "initrd"), "wb").write(
            b"070701" + b"0" * 96 + b"0000000B" + b"0" * 8 + b"TRAILER!!!\0" + b"\0" * 3)
    subprocess.run(["chmod", "-R", "u+w", ext], check=True)
    shutil.copy(ext + "/grubx64.efi", os.path.join(esp, "EFI", "boot", "bootx64.efi"))
    os.makedirs(os.path.join(esp, ".disk"))
    open(os.path.join(esp, ".disk", "info"), "w").write("PANELESS NTLDR theme test\n")
    g = os.path.join(esp, "boot", "grub")
    os.makedirs(g)
    shutil.copytree(ext + "/grub/x86_64-efi", g + "/x86_64-efi")
    shutil.copytree(ext + "/grub/fonts", g + "/fonts")
    shutil.copytree(os.path.join(GRUBDIR, "theme", "ntldr"), g + "/themes/ntldr")
    if a.extra:
        shutil.copytree(a.extra, esp, dirs_exist_ok=True)
    if a.cfg:
        shutil.copy(a.cfg, g + "/grub.cfg")
    else:
        subprocess.run([sys.executable, "-I", os.path.join(GRUBDIR, "iso", "apply-iso.py"), "grub",
                        ext + "/grub/grub.cfg", g + "/grub.cfg"], check=True)
    if a.kernel:  # test copy only: mirror the kernel log to serial so we can read /proc/cmdline
        cfg = open(g + "/grub.cfg").read()
        open(g + "/grub.cfg", "w").write(cfg.replace("$paneless_args ---", "$paneless_args console=ttyS0 ---"))
    if a.res:
        cfg = open(g + "/grub.cfg").read()
        open(g + "/grub.cfg", "w").write("set ntldr_res=%s\n" % a.res + cfg)
    shutil.copy(a.vars, os.path.join(work, "vars.fd"))

    qmp_path = os.path.join(work, "qmp.sock")
    qemu = subprocess.Popen([
        "qemu-system-x86_64", "-machine", "q35", "-m", "1024", "-accel", "kvm",
        "-drive", "if=pflash,format=raw,readonly=on,file=" + a.ovmf,
        "-drive", "if=pflash,format=raw,file=" + os.path.join(work, "vars.fd"),
        "-drive", "file=fat:rw:%s,format=raw,if=ide" % esp,
        "-smbios", "type=1,manufacturer=Google,product=%s" % a.product,
        "-device", "VGA,xres=%s,yres=%s,vgamem_mb=64" % tuple(a.panel.split("x")),
        "-vnc", "127.0.0.1:7", "-qmp", "unix:%s,server,nowait" % qmp_path,
        "-serial", "file:" + os.path.join(a.out, "qemu-%s-serial.log" % (a.tag or "run")),
        "-net", "none", "-no-reboot"])
    try:
        q = QMP(qmp_path)
        os.makedirs(a.out, exist_ok=True)
        t = a.tag or (a.res or a.product.replace(" ", "_"))
        time.sleep(9)
        q.shot(os.path.join(a.out, "qemu-%s-1-os-choices.png" % t))
        if a.lkg:
            q.key("f8")
            time.sleep(1.5)
            q.key(*["down"] * 6)
            time.sleep(0.5)
            q.shot(os.path.join(a.out, "qemu-%s-2-advanced-lkg.png" % t))
            q.key("ret")
            time.sleep(4)
            q.shot(os.path.join(a.out, "qemu-%s-3-os-choices-lkg.png" % t))
            q.key("ret")
            time.sleep(8)
            log = open(os.path.join(a.out, "qemu-%s-serial.log" % (a.tag or "run")), errors="replace").read()
            for line in log.splitlines():
                if "Command line:" in line:
                    print("KERNEL", line.strip())
            return
        q.key("f8")
        time.sleep(1.5)
        q.shot(os.path.join(a.out, "qemu-%s-2-advanced-options.png" % t))
        q.key("down")
        time.sleep(0.8)
        q.shot(os.path.join(a.out, "qemu-%s-3-advanced-moved.png" % t))
        q.key("ret")
        time.sleep(4.0)
        q.shot(os.path.join(a.out, "qemu-%s-4-os-choices-safe-networking.png" % t))
        q.key("down")
        time.sleep(0.8)
        q.shot(os.path.join(a.out, "qemu-%s-5-os-choices-second.png" % t))
        if a.kernel:
            q.key("up", "ret")
            time.sleep(7)
            log = open(os.path.join(a.out, "qemu-%s-serial.log" % (a.tag or "run")), errors="replace").read()
            for line in log.splitlines():
                if "Command line:" in line:
                    print("KERNEL", line.strip())
    finally:
        qemu.kill()
        qemu.wait()
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
