# grubinst: installed system's GRUB menu never reaches a `grub>` shell or the editor

Apply from the project root, in this order. Both patches pass `patch -p1 --dry-run` against the current
tree (02 is checked on top of 01):
```
patch -p1 < grubinst/patches/01-grub-installed-no-shell.patch        # required
patch -p1 < grubinst/patches/02-grub-cfg-english-only-no-gettext.patch   # recommended (F8 speed)
```
`patch` does not set the exec bit on the new file. The `chmod 755` line that patch 01 adds to
chroot-setup.sh does that in the image. If you want it in the tree too, run
`chmod 755 grub/rootfs/etc/grub.d/00_0paneless_toplevel`.
build.sh does not change. The ISO is not touched: its lock is gaps2 patch 03. Only files that
`update-grub` reads on the installed system change.

## Problem (reproduced on a real install of the current ISO)
Ubuntu's signed `grubx64.efi` reads `EFI/ubuntu/grub.cfg` (`search.fs_uuid …; set prefix=…; configfile
$prefix/grub.cfg`). Because of that `configfile`, our NTLDR menu is a *nested* menu. Esc leaves it, the stub's
menu is empty, and GRUB opens `grub>` (`shots/00-before-esc-hammer-grub-shell.png`, GNU GRUB 2.14 banner).
`c` and `e` also opened the shell and the editor.

## Approach (patch 01)
1. **`/etc/grub.d/00_0paneless_toplevel` (new; sorts before `00_header`, checked with the real grub-mkconfig).**
   It emits this as the first lines of grub.cfg:
   ```
   if [ -z "${paneless_toplevel}" ]; then
   	set paneless_toplevel=1
   	if [ -n "${config_file}" ]; then normal "${config_file}"; else normal "${prefix}/grub.cfg"; fi
   fi
   ```
   `normal` shows the menu at GRUB's top nesting level, where `run_menu()` ignores Esc. It does not open a new
   environment, so it fills the same, still empty menu. No entry appears twice, and next_entry and
   recordfail are processed once. The guard is **not exported**. Every `configfile` re-entry (the F8 choices
   and Return to OS Choices Menu) opens a fresh environment and is re-entered at top level too. If `normal`
   fails, the rest of the file runs exactly as before.
2. **Lock (in `09_paneless`, only on its success path):** `set superusers="paneless-locked"` + export. That
   user has no password, so `c`, `e` and GRUB's empty-menu fallback only reach `Enter username:` → `access
   denied` → back to the menu. `set menuentry_id_option="--unrestricted --id"` + export runs after
   00_header. With it, every Ubuntu-generated entry stays bootable without a login: 10_linux, 30_os-prober,
   30_uefi-firmware, 20_memtest86+ and 35_fwupd all write `$menuentry_id_option` (checked in the installed
   scripts). Our own entries carry `--unrestricted` explicitly.
3. **F8 menu at top level (`42_paneless_f8`):** the submenu body ends with
   `if [ -f "${ntldr_dir}/menu0.cfg" ]; then normal "${ntldr_dir}/menu0.cfg"; fi`. `09_paneless` writes that
   comment-only file. Why: in GRUB, leaving *any* nested menu while `superusers` is set runs
   `grub_auth_check_authentication()` (`grub_show_menu()`). With only steps 1 and 2, Esc in the F8 menu,
   or during the reload after an F8 choice, gave `Enter username:` (`shots/30-bug-…png`, found in the VM).
   If the file is missing, the old nested submenu is used.
4. `GRUB_DISABLE_SUBMENU=y` in 90-paneless.cfg, for the same reason: os-prober's "Advanced options for
   <other Linux>" submenu would otherwise be a nested menu.
5. `PANELESS_LOCK=true` in 90-paneless.cfg. Set it to `false` and run `sudo update-grub` to remove steps 1–3
   (stock behaviour).

Patch 02, `LANG=C` in 90-paneless.cfg: when `update-grub` runs under `LANG=en_US.UTF-8` (apt kernel
updates), it adds `insmod gettext` + `lang=en_US`. `/boot/grub/locale` has no catalog, so every F8 choice
showed a blank screen for about 10–13 s instead of about 4 s in QEMU. This also happens without patch 01
(measured on the stock cfg). It only affects grub.cfg generation. The menu is English-only anyway.

## Tested for real (QEMU/KVM q35, OVMF with private vars, 3 GB, VNC :17, own 40 G disk, now deleted)
The current ISO was installed with "Erase disk", no network, and autologin user `test`. Patched files were
copied into the installed system the way chroot-setup does it, then `update-grub` was run.
`grub-script-check` passed. The tools are in `tools/` (hammer.py, scenario.sh, f8time.py, sheet.py).

| Check | Result |
|---|---|
| Normal boot, no keys | hidden menu, kernel `quiet splash vt.handoff=7`, autologin desktop (`v2-a`) |
| Esc hammered 25–30 s from power-on (every 0.15 s) | NTLDR list stays (`v2-b1`); before: `grub>` |
| F8, then Esc hammered | F8 menu stays (`v2-b3`) |
| `c` in the list and in F8; `e` | `Enter username:` → Esc → denied → back to the same menu (`v2-b4..b6`, `v2-c2..c4`) |
| Safe Mode w/ Networking + Esc hammered during the reload | red-footer list (`v2-b7`); Enter booted `systemd.unit=multi-user.target nomodeset` |
| Return to OS Choices Menu | list without footer (`v2-b9`); Enter booted the normal command line |
| Last Known Good | red footer (`v2-d1`) → booted `vmlinuz-7.0.0-30-generic` (previous kernel) |
| Safe Mode (recovery) | `recovery nomodeset dis_ucode_ldr`; Ubuntu's friendly-recovery menu ran, "resume" continued booting |
| UEFI Firmware Settings | runs unrestricted, OVMF firmware UI (`v2-e1`) |
| recordfail | 30 s countdown shown, autoboots (`v3k-h0`) |
| Kernel update: `apt-get install --reinstall linux-image-7.0.0-56-generic` under en_US | zz-update-grub regenerated grub.cfg, byte-identical to before; reboot normal; whole scenario repeated, same results (`v3k-*`) |
| F8 round trip (Enter on an F8 item → red-footer list drawn) | stock 4.0 s; patch 01 without 02 ~13 s; 01+02 4.0–6.9 s |

Compares: `compare/compare-01…` (before `grub>` / after / NTLDR reference), `-02` (F8/c/e flows next to the
F8 reference), `-03` (after the kernel update), `-04` (the nested-menu auth bug found and fixed).
`refs/` are grub/'s NTLDR and F8 references (TechNet reconstructions; no real F8 screenshot exists).

## Risks / differences
- **Not Win2K:** `c`/`e` show GRUB's text `Enter username:` screen; Esc or Enter there returns after a short
  delay, and the delay doubles with each failure. Stock GRUB can't ignore those keys silently. The ISO
  (gaps2) behaves the same way.
- **Esc in the F8 menu is now ignored** instead of returning to the list. Use "Return to OS Choices Menu",
  which exists in real NTLDR for this purpose.
- A user's own `40_custom`/`41_custom` entries need `--unrestricted` or `$menuentry_id_option`. Otherwise
  they ask for a login and can't be booted (os-prober's rare Hurd/multiboot entry has the same problem).
  Fix: `PANELESS_LOCK=false`.
- Each F8 round trip adds one environment level. That costs a few KB and is otherwise harmless.
- Not tested: Secure Boot enabled (`normal` and `configfile` are built into Ubuntu's signed grubx64.efi
  and are not lockdown-restricted), legacy BIOS (grub.cfg is loaded at top level there, so the
  re-entry just adds one level), and a real dual-boot os-prober run (GRUB_DISABLE_OS_PROBER is
  Ubuntu's default).
- Fail-safe: if 09_paneless falls back to the stock menu (no kernel/theme), no lock is emitted. Esc is
  still ignored, and `c` gives the normal shell. Nothing in this patch can stop the default entry from
  booting. That entry is explicitly `--unrestricted` and was booted in every test.

## Found on the way (not fixed here, needs the main session)
- **The installed system's /etc, /etc/default, /etc/grub.d, /usr, /usr/local, /usr/share/paneless,
  /usr/share/themes, /opt/thunderbird, /boot/grub/themes/ntldr … are owned by `test:test`**, the first
  user (uid 1000). The chroot-setup `cp -a "$S/<x>/rootfs/." /` copies keep the build host's uid 1000
  and also re-own existing directories. The first account can therefore write /etc/grub.d, which
  update-grub runs as root. Suggested fix: `cp -a --no-preserve=ownership` (or `chown -R root:root` of
  the staged rootfs trees before copying) everywhere in chroot-setup.sh.
- gaps2's ISO lock (patch 03) most likely has the same nested-menu issue: Esc in the ISO's F8 menu, or
  during an F8 reload, will ask `Enter username:`. The `menu0.cfg`/`normal` trick from step 3 would fix it.
  Not tested on the ISO.
