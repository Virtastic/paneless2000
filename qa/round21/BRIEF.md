# Round 21: closing more of the gaps of the feature map (instructions for the agents)

The user's words (2026-12-26): "my main concern is every windows app feature, control etc is mapped directly to xubuntu and or windows 2000 doesn't
just run like it, but is exactly like it but updated with Linux under the hood". So a row is done when the window is the original's, the letters and texts are the CD's, and the
real system changes.

Read first: `CLAUDE.md` (Objective, Rules, the rows of the parts you touch) and `qa/map/MAP.tsv` (today's map; its last column says what is missing).

**Work only in `qa/round21/<your folder>/`.** Changes go there as whole changed files under `rootfs/<part>/rootfs/...` (the same path as in the project, taken from the part that ships it: several
parts hold the same file, the one build.sh copies last wins, check with the machine), each with a patch against the tree (`patches/*.patch`, `patch -p1 --dry-run` clean). The main session merges. Never edit files
outside your folder, never commit or push. Use absolute paths; zsh aborts on unmatched globs, so use `bash -c`.

**Machines.** Tools in `update/tests/vm/`: `fork.sh base20 NAME` (copy of a clean installed release 20) · `MEM=3072 t.sh NAME start DISPLAY` · `t.sh NAME up` ·
`t.sh NAME r 'command' SECONDS` (root console) · `t.sh NAME pic FILE` (picture in `/var/tmp/ment2k-update/shots/NAME/`) · `t.sh NAME key alt f4` / `type "text"` / `click X Y` / `rclick` / `dclick` · `t.sh NAME off` or `kill`.
`echo 2 > /etc/ment2k/scale`, off, `MODE=2x` before `start` = 2400x1600. Log on: user `test`, press shift, type the first line of `/tmp/ment2k-scratch/testpw`, Enter, wait 45 s, Esc.
Never write that password into files, reports or pictures you hand over. As the user: `/usr/local/sbin/asowner "COMMAND"` in the root console if it is there, else `su test -c 'DISPLAY=:0 ...'`; judge by mouse and keyboard as a person would.
Files into a machine: `/var/tmp/ment2k-update/serve/r21/<your folder>/`, in the machine `curl http://10.0.2.2:8157/r21/<your folder>/...`. Never start or change `base20` itself or any machine that is not yours. One machine at a time;
Give your machine 3072 MB. names begin with your folder's name; delete your disks at the end (`/var/tmp/ment2k-update/vm/NAME.raw`, literal paths). `tail`/`head` there need `-n`.

**The original.** `whatsthis/src/iso/win2k-full.iso` and `whatsthis/src/cdfiles` (read only; unpack into your own folder under `/tmp/ment2k-scratch/`, never into the project).
`qa/round12/sheets/tools/mkdlg.py` turns dialog templates into our pages, `qa/tools/menus.py`, `letters.py`, `whatsthis/tools/pe.py`, `qa/round12/sheets/tools/mkstr.py` read menus, letters, strings. Real screenshots: look in the tree (`*/refs/`) and on the web;
downloaded pictures are for comparison only and stay in the scratch folder.

**Safety.** No sudo on this computer. No third-party downloads. No Microsoft program files in what you deliver (texts, layouts and pictures as the tree has them already are fine). Changes that need rights go through an existing helper with its own polkit action and ask for the
password every time (`auth_admin`, no keep): extend it with fixed words and checked numbers or names, never a shell command or a free path; no sudoers, no password-free rules, no password on a command line or in a log. Nothing may weaken a protection. Hardware changes only on the Pixelbook.
An action that is refused stays undone: report it. Owner's decisions, do not build: Fax, Phone Dialer, NetMeeting, Hibernate, Ctrl+Alt+Del before logon, password rules, account lockout, EFS, L2TP, VPN server, domain join, quota, Briefcase, Offline Files, new Ubuntu packages.

**Quality.** Compare every window with a real picture or the CD's template and open every picture yourself. "Works" needs a proof from the system, before and after a restart where that matters, and what happens when the password question is cancelled. Nothing real behind it: leave it greyed and say why.
Keyboard: Tab order, underlined letters, Enter, Esc. 1x and 2x.

**Deliver:** `TABLE.tsv` (function name exactly as in `qa/map/MAP.tsv`, state in its words, proof), `INTEGRATION.md` (files, order, what to test after merging, at most 60 lines), side-by-side pictures `compare-*.png`. End with a summary of at most 25 lines: what works now, what stays open and why.

**Round 21, in addition.** `base20` is release 20; the project is a little further (`docs/changelog.md`, Release 21). `/usr/local/sbin/asowner` is there. Not to build either: UPS, logon message, camera program, input methods. Do not touch `/var/tmp/ment2k-build`, VNC :5, or files under
`/tmp/ment2k-scratch` that are not in your own folder there. A shell script that `pkill -f`s a name must not contain that name itself. Three agents work at once: `cmdline` (display 94), `consoles` (display 95), `office` (display 96).
