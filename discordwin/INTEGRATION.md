# discordwin/: Discord as an installed program

Discord's own web app (https://discord.com/app) in a program window of its own. **The page is shown exactly as Discord serves it.**
Ours is only what is around it: window, menu bar, status bar, icon, Start > Programs > Discord, Add/Remove Programs entry, permission boxes, Options.
The Windows 2000 look for the page itself is not part of this version; it is kept on branch `win2k-look` of the git repository in this folder.

## Merge
From the top of the tree:
1. `patch -p1 < discordwin/patches/01-paneless-cfg-discord-branch.patch`: a branch at the top of `logon-browser/firefox/rootfs/usr/lib/firefox/paneless.cfg`. With
   `PANELESS_APP=discord` in the environment Firefox loads our window file instead of the Internet Explorer one. Without it nothing changes.
2. `patch -p1 < discordwin/patches/02-build-stage-discordwin.patch`: build.sh stages `discordwin/rootfs`, chroot-setup.sh copies it before the `futureapps:` block
   (so before `perf` and `updatesafe`).
3. Build. No package is added and nothing is downloaded.

If a patch no longer applies: `discordwin/tools/mkpatch.sh` makes both again from the current tree (before they are merged).

| Installed file | What |
|---|---|
| `/usr/local/bin/paneless-discord` | launcher; own profile in `~/.config/paneless/discord`, readable only by the user |
| `/usr/lib/paneless/discord/discord-window.js`, `chrome.manifest` | preferences, menus, status bar, permission questions, links, tray icon; runs in Firefox's window code, never in the page |
| `/usr/lib/paneless/discord/discord_dialogs.py` | the boxes: permissions, Options, About, "cannot connect", removal; the tray icon |
| `/usr/share/paneless/discord/` | `userChrome.css` (the frame only), 4 small pictures, `xulstore.json` (first window size) |
| `/usr/lib/paneless/arp.d/discord` | Add/Remove Programs |
| `/usr/share/applications/discord-win2k.desktop`, `paneless-discord` icons | Start menu, taskbar |

Uses what the image already has: Firefox, python3-gi, the PANELESS theme and Tahoma, tray's `trayconf.py`, pkginstall's `arp.d`.

Neighbours, no conflict found: `futureapps/` lists an icon `discord` (the official program), ours is `paneless-discord`; `inetcpl/` and `oexpress/` touch other parts or
files; perf's `finalize.py` turns the start line of `discord_dialogs.py` into `pyrun`, which is wanted (nothing to add to `KEEP`).

## How it behaves
- One window; a second start brings it to the front. Size and place are remembered. Closing ends the program, unless Tools > Options > "Keep running by the clock" is on (off by default).
- Microphone, camera, screen and notices: always asked in a Windows 2000 box that names the site (discord.com). Default answer No, never allowed silently. "Do not ask me again" is
  the user's choice and can be taken back in Tools > Options > Security.
- The status bar shows the lock and the host name. Links to other sites open in Internet Explorer.
- No connection: a Windows 2000 error box with Retry; the page also comes back by itself with the network.
- Tools > Options > Security > Delete removes the saved sign-in. Passwords are never offered to be saved.
- The picture cache is limited to 100 MB.

## Discord's terms
- https://discord.com/terms (in force since December 15, 2026) forbids modifying its "software or services" and "using unauthorized software designed to modify the services"; "services" includes the web site.
- https://discord.com/guidelines, rule 14: no self-bots or user-bots.
- The owner decided on 2026-12-22 not to change Discord's look. So no style sheet, colour, font, picture, script or blocked part of ours reaches the page. The frame's
  style sheet is attached to our window only, not to Firefox's list for all pages. Checked in the browser on the live sign-in page: only Firefox's built-in sheets and Discord's own are there.
- It is the official web app in a normal, current Firefox. There is no modified client, no use of tokens or the user API, and nothing is read from the page.
- Fonts are drawn as on the rest of the desktop (Windows 2000 without font smoothing). That is the system's setting, not a change to the page.

## Tested (harness, not signed in)
- **Live on discord.com:** start without a profile, sign-in page (`progress/17-plain-discord-page-signin-live.png`), list of style sheets, menus, Options.
- **On a local test page:** microphone and camera box answered No, notice box closed with Esc, no permission stored afterwards; links to another site go to the default browser; a pop-up of
  the page gets its own frame; dead address: error box, Retry, Cancel.
- **Tested before the look was taken out, not repeated since** (these parts were not changed, except that the launcher now starts the "bring back" question directly): answer Yes and being asked again, single copy, size and place, tray icon, downloads, Delete saved sign-in, Add/Remove Programs
  (remove and bring back), Start menu, notices, 2x at 2400x1600.

**Not tested**
- anything signed in: servers, messages, settings, calls
- a real microphone, camera, screen sharing, voice or sound
- a real notice from Discord
- the network going away while the program runs
- the plain version at 2x (the frame's style sheet is the same, but it is attached in another way now)
- after perf's `finalize.py`, in a built image, and on a Pixelbook

First check on the built image: open it, sign in on Discord's page, open a server, join a voice channel, share the screen.

## Compared with the official .deb
| | This program | Official .deb |
|---|---|---|
| Encrypted calls (required since March 2026) | yes: needs Firefox 142, the image has 162 | yes |
| Push to talk | only while the window is in front | everywhere |
| Screen sharing | without sound (known of Firefox, not tested) | with all of the computer's sound, or none |
| Notices | while the program runs | while the program runs |
| Updates | the page is always current; Firefox comes with Windows Update | updates itself in the home folder |
| On the image | 18 files, about 67 KB | not included and not downloaded; a small starter that fetches the program |

Sources: https://discord.com/blog/bringing-dave-to-all-discord-platforms, https://discord.com/blog/discord-linux-a-year-of-upgrades

## Tools
`tools/run.sh start` (`RES=2400x1600` for the Pixelbook's size) opens a private test desktop, `tools/d.sh start [URL]` the program in it, `tools/bh.sh` the local behaviour page, `tools/dlg.sh` one box,
`tools/run.sh stop` ends it. The paths in them point to one session's scratch folder: change them first.
