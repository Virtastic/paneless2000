# Round 7: the last windows that do not look or behave like Windows 2000

Read `../../CLAUDE.md` first (objective, rules, workstream table), then the `INTEGRATION.md` of the folders you touch.

## Rules
- Work only in your own folder `qa/round7/<name>/`: `patches/NN-*.patch` (unified, `patch -p1` from the project folder, tested with --dry-run),
  new files as `rootfs/...`, `refs/`, `shots/`, `REPORT.md`. Do not edit any other folder. The main session merges.
- Compare with REAL Windows 2000 screenshots or the CD's own dialog resources, never from memory. `whatsthis/src` and other extracted CD
  files are read only and must never be put into rootfs/, only art or strings extracted for a control.
- Nothing fake: every control drives the real system, or is greyed. No weaker security: no new sudoers entry, group membership or polkit rule
  without a password prompt; no password on a command line or in a log; certificate, permission and download warnings stay the program's own.
- Never show the names MENT2K, Paneless, Linux or Ubuntu on screen. No Office 2000 artwork may be downloaded: use what is in the tree or redraw.
- No program downloads. No accounts, no sign-ins. Send nothing about the user or this machine to any web site.
- No sudo. Never touch /var/tmp/ment2k-build except reading `vm/final3.iso`; not VNC :5, not ports 8812, 8099, 8097, 5900; stop only processes
  you started. No deletes with shell variables.
- Test in your own VM: `mkdir -p DIR/dbg; env DBG=DIR/dbg /tmp/ment2k-scratch/venv/bin/python qa/smoke/interactive.py
  /var/tmp/ment2k-build/vm/final3.iso --slow 1.5 --vnc NN` (read its header; use the VNC number given to you; keep DIR in your own folder under
  /tmp/ment2k-scratch/r7-<name>/). PIL is only in that venv. The machine is busy: one VM at a time, stop it when done.
- Small and safe beats complete. A change that could lose data, block logging off or stop a program from starting must have a fallback to
  today's behaviour, and you must have tested the fallback.
- Finish within about 90 minutes. Report: what is fixed and TESTED, what is not tested, what stays open. Say plainly what failed.
