# qa/smoke: smoke test for a new ISO

Nothing here goes into the ISO. Run both parts after every build, before the next merge.

    qa/smoke/static.sh ISO            about 1 minute, no boot, no sudo
    qa/smoke/boot.py ISO              boots its own QEMU/KVM machine, 1280x800
    qa/smoke/boot.py ISO --hidpi      the same at 2400x1600, desktop forced to 2x

Last line PASS or FAIL. Exit code 0 pass (warnings allowed), 1 fail, 2 could not run.

- `static.sh`: `--only CHECKS`, `--max N` lines per check, `--skip-hash`, `--json FILE`, `--clean`.
  Work folder `/var/tmp/paneless-smoke/static-*` (about 1.5 GB, replaced for the next ISO).
- `boot.py`: `--vnc N`, `--memory MB` (3072), `--res WxH`, `--slow 2` on a busy host, `--only`/`--skip STEPS`, `--dry-run`.
  Results in `/var/tmp/paneless-smoke/boot-*`: `index.html`, `result.json`, `shots/`, `logs/`.
  It refuses to start with less than memory + 1 GB available, and stops only its own QEMU process.

Files to maintain:
- `invariants.json`: one rule for each regression that was ever found.
- `accepted.json`, `accepted-boot.json`: known findings, each with the reason.
- `expected-changes.json`: files that a later build step changes on purpose.
- `boot.py`, tables `ICONS` and `RUN`: desktop icons, Run commands and the window titles they must open.

How boot.py talks to the guest: a small agent is passed to the guest's systemd as a boot credential (SMBIOS) and answers
over a virtio-serial port. If that fails, boot.py types a starter at the text console; if that fails too, it compares pictures
only and the run counts as FAIL.

Tested: static.sh on the ISO of 2026-12-22 07:52 and on a deliberately damaged copy of its files. boot.py only against a
simulated machine with saved screenshots; it has not booted an ISO yet.
