# Round 22: the features that waited for the owner (instructions for the agents)

The user's words (2026-12-26): "my main concern is every windows app feature, control etc is mapped directly to xubuntu and or windows 2000 doesn't
just run like it, but is exactly like it but updated with Linux under the hood". So a row is done when the window is the original's, the letters and texts are the CD's, and the
real system changes.

Read first: `CLAUDE.md` (Objective, Rules, the rows of the parts you touch) and `qa/map/MAP.tsv` (today's map; its last column says what is missing).

**Work only in `qa/round22/<your folder>/`.** Changes go there as whole changed files under `rootfs/<part>/rootfs/...` (the same path as in the project, taken from the part that ships it: several
parts hold the same file, the one build.sh copies last wins, check with the machine), each with a patch against the tree (`patches/*.patch`, `patch -p1 --dry-run` clean). The main session merges. Never edit files
outside your folder, never commit or push. Use absolute paths; zsh aborts on unmatched globs, so use `bash -c`.

**Machines.** Tools in `update/tests/vm/`: `fork.sh base20 NAME` (copy of a clean installed release 20) · `MEM=3072 t.sh NAME start DISPLAY` · `t.sh NAME up` ·
`t.sh NAME r 'command' SECONDS` (root console) · `t.sh NAME pic FILE` (picture in `/var/tmp/ment2k-update/shots/NAME/`) · `t.sh NAME key alt f4` / `type "text"` / `click X Y` / `rclick` / `dclick` · `t.sh NAME off` or `kill`.
`echo 2 > /etc/ment2k/scale`, off, `MODE=2x` before `start` = 2400x1600. Log on: user `test`, press shift, type the first line of `/tmp/ment2k-scratch/testpw`, Enter, wait 45 s, Esc.
Never write that password into files, reports or pictures you hand over. As the user: `/usr/local/sbin/asowner "COMMAND"` in the root console if it is there, else `su test -c 'DISPLAY=:0 ...'`; judge by mouse and keyboard as a person would.
Files into a machine: `/var/tmp/ment2k-update/serve/r22/<your folder>/`, in the machine `curl http://10.0.2.2:8157/r22/<your folder>/...`. Never start or change `base20` itself or any machine that is not yours. One machine at a time;
Give your machine 3072 MB. names begin with your folder's name; delete your disks at the end (`/var/tmp/ment2k-update/vm/NAME.raw`, literal paths). `tail`/`head` there need `-n`.

**The original.** `whatsthis/src/iso/win2k-full.iso` and `whatsthis/src/cdfiles` (read only; unpack into your own folder under `/tmp/ment2k-scratch/`, never into the project).
`qa/round12/sheets/tools/mkdlg.py` turns dialog templates into our pages, `qa/tools/menus.py`, `letters.py`, `whatsthis/tools/pe.py`, `qa/round12/sheets/tools/mkstr.py` read menus, letters, strings. Real screenshots: look in the tree (`*/refs/`) and on the web;
downloaded pictures are for comparison only and stay in the scratch folder.

**Safety.** No sudo on this computer. No third-party downloads. No Microsoft program files in what you deliver (texts, layouts and pictures as the tree has them already are fine). Changes that need rights go through an existing helper with its own polkit action and ask for the
password every time (`auth_admin`, no keep): extend it with fixed words and checked numbers or names, never a shell command or a free path; no sudoers, no password-free rules, no password on a command line or in a log. Nothing may weaken a protection. Hardware changes only on the Pixelbook.
An action that is refused stays undone: report it.

**Quality.** Compare every window with a real picture or the CD's template and open every picture yourself. "Works" needs a proof from the system, before and after a restart where that matters, and what happens when the password question is cancelled. Nothing real behind it: leave it greyed and say why.
Keyboard: Tab order, underlined letters, Enter, Esc. 1x and 2x.

**Deliver:** `TABLE.tsv` (function name exactly as in `qa/map/MAP.tsv`, state in its words, proof), `INTEGRATION.md` (files, order, what to test after merging, at most 60 lines), side-by-side pictures `compare-*.png`. End with a summary of at most 25 lines: what works now, what stays open and why.

**Round 22: what is new.** On 2026-12-27 the owner decided about everything that had been marked "owner's decision": "All of them, spawn agents to build them and get everything possible done please. At the end I will install it on my pixelbook." So sentences in older files that
forbid fax, NetMeeting, Hibernate, Ctrl+Alt+Del before logon, password rules, lockout, EFS, VPN server, L2TP, domain join, quota, Briefcase, Offline Files, camera, input methods or UPS no longer hold. Everything else in CLAUDE.md does.
`base20` = release 20 (clean, `/usr/local/sbin/asowner` is there); the project is a little further (`docs/changelog.md`, Release 21). Do not touch `/var/tmp/ment2k-build`, VNC :5, or files in the scratchpad outside your own folder `/tmp/ment2k-scratch/r22-<your folder>/`.
A script that `pkill -f`s a name must not contain that name. Up to nine agents work at once: start machines with `MEM=2560` (another value only while a test needs it), never more than two at a time, turn them off when you only write code.

**Packages.** Ubuntu's own archive (main, universe) may be used now, inside your test machine, and nothing else: no PPA, no downloads from makers' sites, no Microsoft files. Deliver `packages.txt`: one package a line, why, installed size with new dependencies (`apt-get install -s`, `--no-install-recommends`),
and which services, menu entries, tray icons and user groups it brings. Services stay off (`systemctl disable`/mask) until the user turns the function on in the Windows 2000 window; hide every Linux window, menu entry and notification of the package. Prefer the smallest package that does the real work.
Installed machines get the same packages through our update file, where dpkg runs with `SYSTEMD_OFFLINE=1`: a package that asks a debconf question or must talk to a running service then needs a note.

**Defaults are Windows 2000 Professional's own**: whatever is off, zero or empty in a fresh Windows 2000 is so here. Nobody's machine behaves differently after the update until its owner changes a setting.

**Never lock anyone out, never lose data.** The owner installs this on their only Pixelbook.
- PAM: only through own profiles for `pam-auth-update` or a clearly marked file of ours, never by editing Ubuntu's files by hand; written to a new file, checked, then moved in place. Prove in the machine: logon, Unlock, Run As, sudo, password change, logon after a power cut in the middle of the change, and removal.
  A lockout must end by itself after the chosen time, never hold for the safe-mode/recovery way in, and an administrator must be able to unlock. A module that is missing or fails must not shut everybody out.
- fstab, boot loader, initramfs, file system features: a machine must still start when our change is wrong (`nofail`, drop-in files, a tested way back). Test with a cut of power (`t.sh NAME kill`) at the worst moment.
- Encryption: the window says plainly what is lost with a forgotten password; a recovery way exists before the first file is encrypted; test password change by the user, by an administrator, and copying, moving, deleting, backing up.
- Network services listen only after the user turned them on, only with a password, and the firewall opens only their ports. Nothing is recorded or sent (camera, microphone, calls) without a click of the user and a visible sign. No password in files readable by others, on command lines or in logs.
- What only hardware can prove (modem, UPS, suspend to disk on the Pixelbook, camera): test with a simulated device where one exists, and list it under "not verified".

**Windows shown** come from the CD's own templates, texts and help books, as in the rounds before. Where Windows 2000 Professional had a function at a certain place (tab, wizard page, menu, service name, event), ours is there too.

**Also deliver** in INTEGRATION.md: how to turn it on step by step (for the owner's guide, at most 10 lines), and what happens on a machine that was updated instead of newly installed.

**Memory.** Twelve agents share this computer. `t.sh NAME start` refuses when less than 4 GB would stay free: then turn off a machine you do not need, write code meanwhile and try again later. Never start a machine another way, and turn yours off whenever you are not testing.
