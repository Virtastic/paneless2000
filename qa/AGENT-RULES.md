# Rules for agents working in this tree

MENT2K is a personal remaster of Xubuntu 26.04.1 (XFCE 4.20, marco, MENT2K GTK3/GTK4 theme) that must look and behave
like Windows 2000 Professional, for a Google Pixelbook 2017 (2400x1600 at integer 2x; VMs run at 1x). Read `CLAUDE.md`
first. Its QA rule applies: compare with real Windows 2000 screenshots saved in `<folder>/refs/`, and produce
side-by-side `compare-*.png` images.

## Where to work
- Write only inside your own folder. Everything else in the tree is read-only for you.
- Deliver patches in `<folder>/patches/` as unified diffs against the current tree, each `patch -p1 --dry-run` clean on
  its own and in sequence. Do NOT apply them: the main session merges. New files go in `<folder>/rootfs/`.
- Diff from a private copy of the files you change, so your patch holds only your change. Other agents' work is merged
  during the day, so re-run the dry-run just before you report.
- Write `INTEGRATION.md`: merge steps, what was tested and how, what was not, known gaps. Save work as you go.

## Limits
- No VM. Host RAM is exhausted and the machine is swapping. Never touch other agents' VMs, VNC :5, or
  `/var/tmp/ment2k-build/`.
- Run one Xvfb harness at a time and stop it when you are not using it. Stop only processes you started, by PID.
- No sudo, no `build.sh`, no writing to any device.
- No third-party program downloads. Web pages and reference screenshots are fine. Microsoft files come only from what is
  already in the tree; never ship anything from `whatsthis/src/`.
- Hardware changes must be gated on the eve DMI check and respect the speaker amplifier limits.
- Branding is presentation only: never change `/etc/os-release` or real system paths.
- If an action is refused, do not work around it. Skip it and say so in your report.

## Testing without a VM
- `deskmenu/tools/run.sh` and `combos/tools/run.sh` run the real Ubuntu 26.04 userland (extracted, read-only, at
  `/tmp/ment2k-scratch/tf/full`) in bwrap under Xvfb with marco and the MENT2K theme. Copy a
  script into your folder and use your own `NAME=`.
- Never play sound on the host.

## Reporting
State what you ran and saw. Separate "tested", "tested only in the harness" and "not tested". Aim to report by 11:30, with
partial results if you are not finished: a small finished patch is worth more than a large unfinished one.
