# consoles: Backup, Event Viewer, Device Manager, Scheduled Tasks, Performance, Dr. Watson, Services, System Information

Files whole under `rootfs/`, a patch each in `patches/`. Packages: `packages.txt` (about 14 MB, for Dr. Watson only).

## Merge
1. `python3 -I qa/tools/merge-part.py qa/round26/consoles` (dry run on 2026-12-29 13:10: no conflict), then `--write`. `snap_events.py`, `shellfolders.py` and `services.tsv` contain already what round 26's `explorer`, `boot` and `cmd` brought to the tree; `policy`, `print` and `access` change some of the same files (helper, `taskui.py`, `snap_devmgr.py`, `ntbackup.py`)
2. `patches/chroot-setup.sh.patch`: `gdb` off the UNUSED list, `systemd-coredump gdb` into PKG22. Without them everything works, Dr. Watson then writes the short log as before and its dump options are grey
3. 755 root:root: `/usr/libexec/paneless-backup-helper`, `/usr/local/libexec/paneless-admintools-helper`, `popups/crash-note`. New polkit action `org.paneless.backup.policy` (auth_admin, no keep)
4. Units: `paneless-devices-disabled.service` (link in `multi-user.target.wants` is shipped; does nothing without its list), `paneless-recovery@.service` (only by OnFailure=)

## How it works
- Backup: System State = what the user can read, then one password for the rest; .bkf 0600 and the report names those files. Cancelled: question, then "Completed with Skipped Files" with the list
- Event Viewer: `journalctl --all` read in pages; a log's own start time in `/etc/paneless/eventlog-cleared.json`, disk space is freed up to the oldest of the three. The question says so
- Device Manager: `/etc/paneless/devices-disabled.json` plus a generated udev rule; refused for the boot disk, the display, the only keyboard or pointer; nothing is disabled in Safe Mode
- Scheduled Tasks: tasks with an account go into the user's own crontab (own lines only, foreign lines stay), run by cron as that user; the password is checked with `unix_chkpwd` and never kept
- Performance: `NAME.on` and one crontab line per running log; `flock` keeps it single. Goes on in the same file
- Dr. Watson: kernel > `crash-note` > `systemd-coredump` (600 MB together, 512 MB a program, 1 GB stays free, two weeks) > `crashlog.py collect` > gdb with `crashstack.py` > `drwtsn32.log`, `user.dmp` (one file, 0600)
- Services: `RestartMode=direct` is needed: without it systemd 259 runs OnFailure= at EVERY failure, so "Reboot" would come at the first one. Two restarts in an hour for a service, then no more

## Turn it on (user)
1. Administrative Tools > Services > a service > Properties > Recovery: choose, OK, password
2. Scheduled Tasks > Add Scheduled Task: type the logon password on the account page. Empty: the task runs only while logged on
3. Scheduled Tasks > a task > Properties > Settings: "Wake the computer to run this task"; Advanced > Notify Me of Missed Tasks
4. Start > Run > `drwtsn32`: options, list, View. "Create Crash Dump File" is on, as in Windows

## Test after merging
- `tests/tasks.py`, `tests/perflogs.py`, `tests/events.py` as the user; `tests/backup.py`; `tests/recovery.sh` as root (test machine only)
- Disable the sound card, power cut, start: still disabled; Enable
- `kill -SEGV` Calculator: box, entry with Stack Back Trace; `ls -l /var/lib/systemd/coredump`, another user cannot read it
- System State backup with the password cancelled and given

## Updated machines
- Old tasks, logs and options are read as they are: an old task keeps running only while its user is logged on, until he uses Set Password. Nothing is disabled, scheduled or restarted by the update
- `systemd-coredump` raises the systemd packages with it (see `packages.txt`). `/proc/sys/kernel/core_pattern` changes at the next start
- Undo: left-over crontab lines and `90-paneless-recovery.conf` do nothing harmful (the old program refuses the unknown word; the missing unit is only noted in the log). A disabled device is enabled again
