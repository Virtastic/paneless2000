# Log off, Restart, Shut Down: questions, status box, no more waiting in the dark (final3, own VM, 1280x800 at 1x)

**Most important find: logging off threw unsaved work away.** On final3 an unsaved Notepad got no question at all: the X server went
away under it and the text was gone (run b2). Nothing in the session asks: xfce4-session only talks to its own clients.
Now every program is asked to close first, one after another, as Windows does.

## Merge
From the project folder: `patch -p1` for the four files in `patches/`, then copy `rootfs/` over the project's `rootfs/`.
| Patch | What |
|---|---|
| 01-ask-programs-then-status-box | `paneless-shutdown`, `shutdown-dialog.py` (sounds/): questions, box, sound no longer waited for at log off |
| 02-build | chroot-setup.sh: `chmod 755` for the two new programs |
| 03-logon-cover-earlier | Xsession.d/95paneless-logon-cover becomes 21: before im-config, whose search takes 1 to 3 s (CLAUDE.md names the old number) |
| 04-update-restart-asks-first | update notifier called `paneless-shutdown --restart`, which does not exist, so "Restart Now" did nothing. Now `--reboot`. Read in the code, NOT run |

New files: `usr/local/lib/paneless/end_session.py` (asks programs; `--box` = status box, drawn by the logon screen's code),
`usr/local/lib/paneless/x-first-paint` + `etc/lightdm/lightdm.conf.d/80-paneless-first-paint.conf` (blue and hourglass on every new X server).

## Where the time went (log off, nothing open, seconds after OK)
| | final3: 4 runs (b1-b4) | now: 3 last runs (Z1-Z3) | now, earlier runs (n7-n9) |
|---|---|---|---|
| status box appears | never | 0.1 / 0.2 / 0.1 | 0.25 / 0.27 / 0.25 |
| screen black from | 6.8 / 4.3 / 4.7 / 4.0 | 0.3 / 0.4 / 0.4 | 0.6 / 0.7 / 0.6 |
| black for | 10.3 / 3.7 / 5.0 / 3.2 | 0.85 / 0.7 / 0.8 | 1.0 / 1.2 / 0.8 |
| logon box | 17.1 / 8.0 / 9.7 / 7.2 | 2.2 / 2.5 / 2.3 | 3.5 / 4.0 / 3.4 |

The host was very busy (load 25 to 65), so compare the shape, not tenths. b1 was right after boot; b2 had Notepad open.
- 3.6 to 4.5 s: our script waited for the logoff sound. Ours, removed at log off: the sound now plays on while the session ends.
- about 0.5 s: xfce4-session. No client was slow, no time-out was hit.
- 0.5 to 1 s: old X server stops, new one starts (0.6 to 1.3 s to "ready"; 3 s once). **This stays black.** Closing it would mean
  a second X server and logon screen started before the old one ends; not done.
- 0.3 s: Num Lock script held up the logon box. Runs beside it now.
- 1.1 to 2 s: logon screen program starts. Was black, is now the plain blue.

Shut Down / Restart, seconds after OK (the sound is still waited for, behind the box: the power would cut it off):
| | final3 Shut Down | Restart P1 | Shut Down P2 | Shut Down P4 | Shut Down P5 | Shut Down P6 (final code, load 45+) |
|---|---|---|---|---|---|---|
| box appears | never | 0.1 | 0.4 | 0.55 | 0.1 | 0.2 |
| black for | 7.0 | 3.6 | 2.2 | 2.0 | 1.1 | 3.1 |
| "Windows is shutting down..." (boot screen program) | 12.1 | 8.3 | 7.6 | 8.0 | 5.5 | 9.6 |
| power off / reset | 23.5 | 19.5 | 15.9 | 15.9 | 13.3 | 20.4 |

Only one "before" run of Shut Down and none of Restart. A second Restart (P3) fell into a host stall: OK itself took 14 s to react, and
the box went 6 s before the X server did. Fixed afterwards (the box now outlives systemd's SIGTERM and keeps the background blue).

Logon (after OK in the logon box): final3 black with the X pointer from 0.6 s until the desktop was painted at 7.8 / 13.4 / 8.0 / 10.1 s.
Now no black frame in 7 logons (12 with part 2): blue with the hourglass, taskbar at 3.4 to 6.7 s (before 4.6 to 6.7 s). First logon: "Loading your
personal settings..." is up at 3.5 s (one run). The first-paint script took 0.13 s on the busy host.

## Tested in the VM
| Case | Result |
|---|---|
| Log off, nothing open, then log on again | 12 times fine; one more (n2) sat behind the box for 35 s: the X server hung in the kernel even after SIGKILL. Seen once, not explained; host stall suspected |
| Unsaved Notepad | question in front; Cancel: session stays, no box, nothing left running; No: logs off; Yes: Save As, file is there afterwards; Cancel in Save As: stays |
| Unsaved Word document | question in front; Cancel stays, No logs off. "Yes" not tried in Word |
| Log Off again while a question waits | the new one takes over, one question |
| Hung Notepad (stopped) | "End Program" after 6 s; Cancel stays, End Now logs off |
| Program that ignores closing | brought to front after 2 s, "End Program ... waiting for a response from you" after 20 s (winsrv.dll text); both buttons work |
| Calculator, My Computer, Internet Explorer open | closed, logged off |
| Window opens while the box is up | box steps aside, returns when it is closed (test signal, not a real late program) |
| Session manager reports "cancelled" | box goes, desktop and arrow back (signal sent by hand) |
| Helper broken / missing | logs off as before, without questions |
| Restart, Shut Down | see above; Shut Down with an unsaved Notepad: question, Cancel stays |
| Automatic logon after a restart of the logon service | fine |

Box against the real screenshot (`shots/compare-status-box.png`): same except the text line and where the moving stripe stands.

# Part 2: every other way to end the session (patches 05 to 11)

**Merge soon: patch 01 broke Log Off and Shut Down in the Ctrl+Alt+Del window.** The dialog printed an extra number that window did not
understand, so it just came back and nothing happened. Patches 05 + 06 repair it (together).

## Merge
`patch -p1` 05 to 10, then copy `rootfs/` (it also replaces `end_session.py`, same as patch 05). 11 belongs on top of the setup agent's
`setup-wizard.py`; its path `installer/rootfs/...` is a guess, change it if theirs is merged elsewhere.
| Patch | What |
|---|---|
| 05-ask-dialogs-first-and-full-path | a program's open dialog box is closed before its window (Outlook Express with a wizard open ended in "End Program"); `pick` mode; full path of xfce4-session-logout |
| 06-windows-security | Ctrl+Alt+Del: choose, window goes, then the programs ask on the desktop |
| 07-power-button | power button goes to `paneless-powerbutton`; while the computer is locked the button does nothing |
| 08-critical-battery | at 2 % the programs are asked at once; the battery service still powers off by itself |
| 09-cmd-shutdown | `shutdown`, `reboot`, `poweroff`, `halt` in cmd |
| 10-build | chmod, `systemctl enable paneless-quiet-end.service` |
| 11-setup-finish-asks | Setup's Finish asks the programs first |

New files: `paneless-powerbutton`, `xfce4-session-logout` (in /usr/local/bin, before the real one), `cmd/shutdown-cmd`, `paneless-quiet-end.service`.

## Each way
"Before" is read from the code, except the locked power button and Setup, which were seen or are the setup agent's current code.
| Way | Before | Now (tested in the VM unless noted) |
|---|---|---|
| Power button "Power Off" | off at once, text lost | asks; Cancel stays; nothing open: powers off |
| Power button "Ask" | XFCE's own dialog | Shut Down Windows; pressed twice = one dialog |
| Power button "Standby" / "No action" | sleeps, locks / nothing | same |
| Power button while locked | off at once, text lost | nothing; text is there after unlocking. Holding it still cuts the power (hardware, not tried) |
| Power button at the logon screen | off | unchanged, no programs are open (read, not run) |
| Lid, idle | Power Options offers no "Shut down" | nothing to change; a value 4 written by hand would still power off without asking |
| Ctrl+Alt+Del: Log Off, Shut Down | broken by patch 01 | asks; Cancel stays. Also at 2x |
| Critical battery (simulated) | off after 20 s, no question | asked within 4 s; left unanswered: powered off 20 to 26 s later all the same |
| Automatic Updates, Restart Now | did nothing (patch 04) | asks; Cancel stays |
| Setup, Finish | restarted at once | asks; Cancel returns to the page; No calls the restart. Page opened alone, restart replaced by a marker: no real installation |
| cmd: `shutdown /s /r /l /a /t:N`, `-s -t N`, `now`, `reboot`, `poweroff` | off at once | asks; `-a` stops a waiting one; `/?` prints a usage line |
| `systemctl poweroff`, `sudo shutdown` | off at once | unchanged: a system command, not asked |

## End of Shut Down and Restart
Before: "shutdown[1]: Could not detach loopback..." on black (`shots/end-text-before.png`). Now the picture stays, then black, no text.
Checked with the end stretched to 9 s: before 12 s of text, now none; also Restart. The lines came after the log was closed, so they were
never in the log; what the log had, it still has. F8 Enable Boot Logging and Debugging Mode start without "splash" and are meant to
show everything as before (read, not run). An installed system has the same service, but none was run.

## Programs (Log Off with unsaved work)
| Program | Result |
|---|---|
| Word | Cancel, No, Yes: file saved, then logged off |
| Excel, PowerPoint | Cancel, No |
| Wine's notepad | Cancel |
| PowerPoint No, Excel No, Word Yes in one go | logged off |
| Notepad with Save As open, Word with Format Character open | dialog closes, then the question |
| Outlook Express with the connection wizard open | logs off |
| Hung Notepad by power button | End Program; Cancel stays |

Fallback: `paneless-shutdown` missing: the button opens XFCE's dialog. `end_session.py` missing: Shut Down Windows, without questions.

## Timing again (same evening, host load 8 to 15, seconds after OK)
| Log off | final3 (X1-X3) | now (Y1-Y3) | now at 2x (2 runs) |
|---|---|---|---|
| status box | never | 0.33 / 0.36 / 0.12 | 0.22 / 0.20 |
| black for | 1.3 / 1.3 / 1.2 | 3.8 / 1.1 / 0.7 | 0.7 / 0.7 |
| logon box | 5.3 / 4.7 / 5.2 | 7.2 / 3.5 / 2.6 | not recorded, blue at 1.1 |

Y1: the X server took 3 s to start, slower than before; not explained.
| Logon | final3 | now |
|---|---|---|
| black | from 0.6 to about 4 s | none |
| desktop | 4.5 / 3.8 / 3.7 | 3.8 / 4.9 / 3.8 |

| | final3 Shut Down | Shut Down | Power button | Restart | Shut Down 2x | Restart 2x |
|---|---|---|---|---|---|---|
| status box | never | 0.12 | 0.6 | 0.29 | 0.21 | 0.18 |
| black for | 0.9 | 1.5 | 0.6 | 0.65 | 0.8 | 0.9 |
| off / reset | 11.1 | 18.8 | 11.5 | 10.6 | 10.9 | 11.5 |

One run each. So on a calmer host **Shut Down and Restart are not faster than before**, and the black gap at log off is not clearly shorter.
What is gained: the questions, the box, about 2 s at log off, and no black at logon.

## Not tested
Outlook Express with an unfinished message (needs a mail account, none may be made), an installed system, the Pixelbook, a real battery,
a real installation up to Finish, real speakers, two users logged on, Yes in Excel and PowerPoint.

## Open
- Profiles that already exist keep the old power button: the shortcut is copied at the first logon. Only new users get it.
- A program still saving 4 s after its question was answered counts as "Cancel": logging off stops, nothing is lost.
- 0.6 to 1 s of black between the old and the new X server stays (3 s once).
- CLAUDE.md still names 95 for the logon cover, it is 21.
