# Lock page in blue, Hibernate without a password (round 22, `power2`)

**Merge.** `python3 -I qa/tools/merge-part.py qa/round22/power2 --write` (5 changed, 4 new, no conflict). No package, no unit, no order to keep, `updatesafe` last as now.
`libpaneless-lockcover.so` is built by `tools/build.sh` from the source beside it.
**Updated machine.** Same files. polkit reads the rule by itself; the lock page changes at the next log on. Rule and page go when the update is removed.

**Lock page.** light-locker's cover window (black, or "This session is locked") is painted #3A6EA5 by a GTK module that only light-locker loads (`/usr/local/bin/light-locker`).
Paint only: when it locks, its window, its grab and the unlocking are untouched. A missing or broken module gives the old page, still locked.
Not "Computer Locked" already there: that window ignores Ctrl+Alt+Del, and its last picture flashed up again after the right password.

**Hibernate.** `10-paneless-hibernate.rules` answers YES to `org.freedesktop.login1.hibernate` for the active local session, not for the logon screen. Nothing else.
Box not ticked: logind refuses everyone ("disabled by config"). Ticking it still asks for an administrator. `paneless-admintools-helper hibernate now` is gone.
This replaces "Decision for the owner" in `qa/round22/power/INTEGRATION.md`.

**Limit: another user logged on, too** (`dm-tool`, text console, remote; no window of ours offers it). Ubuntu forbids `hibernate-multiple-sessions` to all, while
standby is allowed then. Shut Down > Hibernate, the power button and the battery alarm go to standby. The LID set to Hibernate only locks: the laptop stays on.
Cure, not done because only one action was allowed: the same answer for `org.freedesktop.login1.hibernate-multiple-sessions`, which is what standby has.
