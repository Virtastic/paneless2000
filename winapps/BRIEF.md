# Shared instructions for the winapps/ agents

Read first: `CLAUDE.md` (Objective, Rules, the rows wine/, winelook/, winapps/), `winapps/PLAN.md`, `wine/INTEGRATION.md`, `winelook/INTEGRATION.md`.

**Work only in `winapps/<your folder>/`.** Changes to the project go there as whole changed files under `rootfs/` (same path as in the image) or as patches
(`patch -p1 --dry-run` clean against the tree), with `INTEGRATION.md`. The main session merges. Never edit files outside your folder, never commit or push.
Before every write check that you are in the project folder: the shell's folder jumps back; use absolute paths.

**Machines.** `export W=/var/tmp/ment2k-winapps`, tools in `update/tests/vm/`:
`fork.sh base NAME` (copy of the clean installed release 8; `dev` instead of `base` has mingw-w64, nsis, wixl/msibuild, mcs, gcab) ·
`MEM=3072 t.sh NAME start DISPLAY` · `t.sh NAME up` · `t.sh NAME r 'command' SECONDS` (root console) · `t.sh NAME pic FILE` (picture in `$W/shots/NAME/`) ·
`t.sh NAME key ctrl alt x` / `type "text\n"` / `click X Y` / `dclick X Y` / `press`, `release`, `move` · `t.sh NAME off` or `kill`. `MODE=2x` before `start` = 2400x1600.
Log on: user `test`, password = first line of `/tmp/ment2k-scratch/testpw` (press shift, type it, Enter). Never write it into files or reports.
Programs run as the user from the console: `su test -c 'DISPLAY=:0 XAUTHORITY=... ment2k-wine open FILE'`, but judge by mouse and keyboard as a person would.
Never start or change the machines `base`, `base0`, `dev` themselves: fork them. Names start with your folder's name. Files into a machine: put them in
`$W/serve/<your folder>/`, fetch with `curl http://10.0.2.2:8160/<your folder>/...` (server is running). The approved installers are in `$W/dl/` (read only).
One machine at a time per agent (`MEM=3072`, building machine `MEM=2048`). **Until the file `$W/GO` exists the release tests need the memory: only the agent `real`
may start a full machine; others start at most one building machine with MEM=2048.** Disk is short: delete forks you no longer need (literal paths).
Never touch `/var/tmp/ment2k-build`, `/var/tmp/ment2k-update`, VNC :5, other agents' machines or anything of the user's.

**Safety.** No downloads of third-party programs (Ubuntu's archive inside a test machine is fine): ask for them in your report with name, source, size.
No accounts, no purchases, no sudo on this computer, no Microsoft files copied into deliverables except what the tree has already. Nothing in the image may
raise rights silently, add sudoers or password-free polkit rules, or weaken a protection. If an action is refused, leave it and report it.

**Quality.** Compare with real Windows 2000: pictures already in the tree (`*/refs/`), the CD's own files (`whatsthis/src`, read only, never copied out) or documented
behaviour with its source. Open every picture yourself. "Works" needs a proof. Say what you could not test. zsh aborts on unmatched globs: use `bash -c`.

**Deliver:** `TABLE.tsv` (what, expected, seen, state: works / fixed / open / impossible, proof), `INTEGRATION.md` (files, order, what to test after merging),
`REPORT.md` (at most 60 lines: what was wrong, what is fixed, what is open, ranked by how likely a user meets it).
Fix what you find when it is ours to fix; changes to Wine's own files go to `traces/` (write them to `winapps/<your folder>/FOR-TRACES.md`), except for `traces` itself.
Keep working until your part of the plan is done; end with a summary of at most 25 lines.
