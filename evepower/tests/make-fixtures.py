#!/usr/bin/python3 -I
"""Writes fake /sys + /proc + /etc trees for pixelbook-power-report into DIR:
  good, good-end    Pixelbook on battery with everything in place, before and after the measurement
  bad, bad-end      Pixelbook with old firmware, no Wi-Fi card, s2idle, no self refresh, shallow idle, busy program
  sleep, sleep-end  Pixelbook before and after 8 hours of S3
  desktop           a PC without battery that is no Pixelbook
File formats follow Linux 7.0 (drivers/gpu/drm/i915/display/intel_{psr,fbc,dmc}.c, intel/pmc/core.c, aspm.c)."""
import os
import shutil
import sys

OUT = sys.argv[1]


class Tree:
    def __init__(self, name):
        self.root = os.path.join(OUT, name)
        os.makedirs(self.root)

    def w(self, path, text):
        p = self.root + path
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(str(text) + "\n")

    def many(self, base, **kv):
        for k, v in kv.items():
            self.w(base + "/" + k, v)

    def drv(self, dev, bus, name):
        d = self.root + "/sys/bus/%s/drivers/%s" % (bus, name)
        os.makedirs(d, exist_ok=True)
        os.makedirs(self.root + dev, exist_ok=True)
        os.symlink(os.path.relpath(d, self.root + dev), self.root + dev + "/driver")

    def pci(self, addr, ven, dev, cls, driver=None, link=None, control="auto"):
        b = "/sys/bus/pci/devices/0000:" + addr
        self.many(b, vendor="0x" + ven, device="0x" + dev, **{"class": "0x" + cls, "power/control": control})
        for k, v in (link or {}).items():
            self.w(b + "/link/" + k, v)
        if driver:
            self.drv(b, "pci", driver)

    def usb(self, port, vid, pid, product, ifs, control="auto"):
        b = "/sys/bus/usb/devices/" + port
        self.many(b, idVendor=vid, idProduct=pid, product=product, **{"power/control": control})
        for i, (cls, driver) in enumerate(ifs):
            self.w("%s/%s:1.%d/bInterfaceClass" % (b, port, i), cls)
            if driver:
                self.drv("%s/%s:1.%d" % (b, port, i), "usb", driver)

    def proc(self, pid, comm, switches, ticks, fdinfo=None):
        b = "/proc/%d" % pid
        self.w(b + "/comm", comm)
        self.w(b + "/task/%d/status" % pid, "Name:\t%s\nvoluntary_ctxt_switches:\t%d\nnonvoluntary_ctxt_switches:\t3" % (comm, switches))
        self.w(b + "/stat", "%d (%s) S 1 1 1 0 -1 0 0 0 0 0 %d 0 0 0 20 0 1 0 100 0 0" % (pid, comm, ticks))
        if fdinfo:
            self.w(b + "/fdinfo/9", fdinfo)

    def idle(self, cpus, states):
        for c in range(cpus):
            for i, (n, t, u) in enumerate(states):
                self.many("/sys/devices/system/cpu/cpu%d/cpuidle/state%d" % (c, i), name=n, time=t, usage=u, disable=0)

    def pkgc(self, **kv):
        self.w("/sys/kernel/debug/pmc_core/package_cstate_show", "\n".join("Package %s : %d" % x for x in kv.items()))


L1SS = dict(clkpm=1, l1_aspm=1, l1_1_aspm=1, l1_2_aspm=1, l1_1_pcipm=1, l1_2_pcipm=1)


def eve(name, firmware="MrChromebox-2609.3", wifi=True, end=False):
    t = Tree(name)
    t.many("/sys/class/dmi/id", product_name="Eve", sys_vendor="Google", bios_version=firmware, bios_date="10/27/2026")
    t.w("/proc/sys/kernel/osrelease", "7.0.0-30-generic")
    t.w("/proc/sys/kernel/random/boot_id", "11111111-2222")
    t.w("/proc/cpuinfo", "model name\t: Intel(R) Core(TM) i5-7Y57 CPU @ 1.20GHz")
    t.w("/proc/cmdline", "BOOT_IMAGE=/boot/vmlinuz quiet splash")
    t.w("/etc/tlp.d/91-pixelbook-eve.conf", "x")
    # devices
    t.pci("00:00.0", "8086", "590c", "060000", "skl_uncore")
    t.pci("00:02.0", "8086", "591e", "030000", "i915")
    t.pci("00:04.0", "8086", "1903", "118000", "proc_thermal")
    t.pci("00:1f.3", "8086", "9d71", "040100", "snd_soc_avs")
    t.pci("00:14.0", "8086", "9d2f", "0c0330", "xhci_hcd", control="on")
    if wifi:
        t.pci("01:00.0", "8086", "095a", "028000", "iwlwifi", dict(clkpm=0, l1_aspm=1))
        t.w("/sys/class/net/wlp1s0/phy80211/name", "phy0")
    t.usb("1-2", "8087", "0a2a", "", [("e0", "btusb"), ("e0", "btusb")])
    t.usb("1-6", "05c8", "03a1", "HD Camera", [("0e", "uvcvideo"), ("0e", "uvcvideo")])
    for hid, d in (("WCOM50C1:00", "i2c_hid_acpi"), ("ACPI0C50:00", "i2c_hid_acpi"), ("MX98927:00", "max98927"),
                   ("MX98927:01", "max98927"), ("10EC5663:00", "rt5663"), ("10EC5514:00", "rt5514")):
        t.drv("/sys/bus/i2c/devices/i2c-" + hid, "i2c", d)
    t.w("/proc/asound/cards", " 0 [avsmax98927    ]: avs_max98927 - avs_max98927\n                      Google-Eve-1.0\n"
        " 1 [avsrt5663      ]: avs_rt5663 - avs_rt5663\n                      Google-Eve-1.0")
    t.w("/proc/bus/input/devices", 'N: Name="Lid Switch"\nN: Name="Tablet Mode Switch"\nN: Name="WCOM50C1:00 2D1F:5143"')
    t.w("/sys/class/chromeos/cros_ec/version", "RO version:    eve_v1.1.6588\nRW version:    eve_v1.1.6664")
    t.w("/sys/class/typec/port0/data_role", "[host]")
    t.many("/sys/class/leds/chromeos::kbd_backlight", brightness=0, max_brightness=100)
    for i, (n, extra) in enumerate((("cros-ec-accel", {}), ("cros-ec-accel", {}), ("cros-ec-light", {"in_illuminance_input": 120}),
                                    ("cros-ec-lid-angle", {}))):
        t.many("/sys/bus/iio/devices/iio:device%d" % i, name=n, **extra)
    t.many("/sys/class/tpm/tpm0", tpm_version_major=2)
    t.drv("/sys/class/tpm/tpm0/device", "i2c", "cr50_i2c")
    t.w("/sys/bus/acpi/devices/INT3400:00/hid", "INT3400")
    for c, s in (("card1-eDP-1", "connected"), ("card1-DP-1", "disconnected"), ("card1-DP-2", "disconnected")):
        t.many("/sys/class/drm/" + c, status=s, dpms="On" if "eDP" in c else "Off")
    t.many("/sys/class/backlight/intel_backlight", brightness=400, max_brightness=1000)
    # power
    b = "/sys/class/power_supply/BAT0"
    t.many(b, type="Battery", status="Discharging", capacity=80, technology="Li-ion", voltage_now=7700000, voltage_min_design=7600000,
           current_now=400000, charge_now=4000000, charge_full=5000000, charge_full_design=5400000, cycle_count=210,
           charge_behaviour="[auto] inhibit-charge force-discharge")
    t.many("/sys/class/power_supply/CROS_USBPD_CHARGER0", type="USB", online=0)
    t.many("/sys/devices/system/cpu/cpu0/cpufreq", scaling_driver="intel_pstate", energy_performance_preference="balance_power")
    t.many("/sys/devices/system/cpu/intel_pstate", status="active", no_turbo=0)
    r = "/sys/class/powercap/intel-rapl:0"
    t.many(r, name="package-0", energy_uj=160000000 if end else 100000000, constraint_0_power_limit_uw=7000000, constraint_1_power_limit_uw=15000000)
    t.many("/sys/class/thermal/thermal_zone0", type="x86_pkg_temp", temp=41000)
    t.w("/sys/module/pcie_aspm/parameters/policy", "[default] performance powersave powersupersave")
    t.w("/sys/module/nvme_core/parameters/default_ps_max_latency_us", 100000)
    g = "/sys/kernel/debug/dri/0000:00:02.0"
    t.w(g + "/i915_edp_psr_status", "Sink support: PSR = yes [0x01], Panel Replay = no, Panel Replay Selective Update = no\n"
        "PSR mode: PSR1 enabled\nSource PSR/PanelReplay ctl: enabled [0x81f00626]\nSource PSR/PanelReplay status: SRDENT [0x40040001]")
    t.w(g + "/crtc-0/i915_fbc_status", "FBC enabled\nCompressing: yes")
    t.w(g + "/i915_dmc_info", "DMC initialized: yes\nfw loaded: yes\npath: i915/kbl_dmc_ver1_04.bin")
    t.w("/sys/power/mem_sleep", "s2idle [deep]")
    t.many("/sys/power/suspend_stats", success=3, fail=0)
    t.w("/proc/acpi/wakeup", "Device\tS-state\t  Status   Sysfs node\nLID0\t  S3\t*enabled   platform:PNP0C0D:00\nXHCI\t  S3\t*disabled  pci:0000:00:14.0")
    return t


def nvme(t):
    t.w("/sys/class/nvme/nvme0/model", "SAMSUNG MZVLW512HMJP-00000")
    t.pci("02:00.0", "144d", "a804", "010802", "nvme", L1SS)


S = 240         # seconds between "before" and "after"
for name in ("good", "good-end"):
    end = name.endswith("end")
    t = eve(name, end=end)
    nvme(t)
    if end:                                                         # the screen has dimmed by then
        t.w("/sys/class/backlight/intel_backlight/brightness", 200)
        t.w("/sys/class/power_supply/BAT0/current_now", 300000)
    k = S * 1000000 if end else 0
    t.idle(4, [("POLL", 0, 0), ("C1", int(.02 * k), 200), ("C8", int(.1 * k), 200), ("C10", int(.85 * k), 12000 if end else 0)])
    t.pkgc(C2=int(.05 * k), C3=int(.03 * k), C6=0, C7=int(.02 * k), C8=int(.80 * k), C9=0, C10=0)
    t.w("/proc/interrupts", "           CPU0       CPU1\n 120:   %d   0   IR-PCI-MSI-0000:00:02.0    0-edge      i915\n LOC:   %d   %d   Local timer interrupts"
        % (2400 if end else 0, 4800 if end else 0, 4800 if end else 0))
    t.proc(900, "Xorg", 2400 if end else 0, 24 if end else 0)
    t.proc(901, "firefox", 1200 if end else 0, 100 if end else 0,
           "drm-driver:\ti915\ndrm-client-id:\t7\ndrm-engine-render:\t%d ns\ndrm-engine-capacity-video:\t1\ndrm-engine-video:\t%d ns"
           % (.05 * S * 1e9 if end else 0, .20 * S * 1e9 if end else 0))
    t.many("/sys/class/wakeup/wakeup3", name="ACPI0C0A:00", active_count=9 if end else 1)
for name in ("bad", "bad-end"):
    end = name.endswith("end")
    t = eve(name, firmware="MrChromebox-2512.1", wifi=False, end=end)
    t.w("/sys/power/mem_sleep", "[s2idle] deep")
    t.w("/sys/block/mmcblk0/device/type", "MMC")
    t.w("/sys/block/mmcblk0/device/name", "DA4064")
    t.drv("/sys/block/mmcblk0/device", "mmc", "mmcblk")
    t.w("/sys/kernel/debug/mmc0/ios", "clock:\t200000000 Hz\ntiming spec:\t10 (mmc HS400)")
    t.w("/proc/cmdline", "quiet splash pcie_aspm=off i915.enable_psr=0")
    shutil.rmtree(t.root + "/sys/module/pcie_aspm")
    t.w("/sys/kernel/debug/dri/0000:00:02.0/i915_edp_psr_status", "Sink support: PSR = yes [0x01], Panel Replay = no\nPSR mode: disabled\n  PSR disabled by flag")
    t.w("/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference", "performance")
    t.many("/sys/power/suspend_stats", success=1, fail=2, last_failed_dev="0000:00:1f.3")
    t.w("/sys/class/leds/chromeos::kbd_backlight/brightness", 40)
    os.unlink(t.root + "/sys/bus/i2c/devices/i2c-MX98927:01/driver")
    k = S * 1000000 if end else 0
    t.idle(4, [("C1", int(.5 * k), 0), ("C10", int(.1 * k), 480000 if end else 0)])
    t.pkgc(C2=int(.6 * k), C3=int(.1 * k), C6=0, C7=0, C8=int(.05 * k), C9=0, C10=0)
    t.proc(700, "spin", 240 if end else 0, S * 100 // 2 if end else 0)
for name in ("sleep", "sleep-end"):
    t = eve(name)
    if name.endswith("end"):                                        # 100 mAh * 7.6 V = 0.76 Wh in 8 h = 95 mW
        t.many("/sys/class/power_supply/BAT0", charge_now=3900000, capacity=78)

t = Tree("desktop")
t.many("/sys/class/dmi/id", product_name="Standard PC (Q35 + ICH9, 2009)", sys_vendor="QEMU", bios_version="1.17", bios_date="04/01/2014")
t.w("/proc/cpuinfo", "model name\t: QEMU Virtual CPU")
t.pci("00:01.0", "1234", "1111", "030000", "bochs-drm")
t.pci("00:02.0", "8086", "10d3", "020000", "e1000e")
t.w("/sys/power/mem_sleep", "[deep]")
t.w("/sys/block/sda/size", "100")
t.proc(5, "init", 0, 0)
