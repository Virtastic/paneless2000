# Round 26, browser: Internet Explorer, Internet Options, Content Advisor, Outlook Express

## Files
Whole files under `rootfs/`, a patch for each text file under `patches/` (`patch -p1` in the project folder; clean against the tree of 29 December). Pictures have no patch: copy them.
- `logon-browser/firefox/rootfs/usr/lib/firefox/paneless.cfg`
- `rootfs/usr/share/paneless/ie5/` and the identical copy in `oesweep/rootfs/...`: new `more`, `zones`, `errors` (.sys.mjs, .xhtml, .js), `skin/zone-*.png`; changed `ie5`, `iebar`, `skin/window.css`, `l10n/.../netError.ftl`
- `inetcpl/rootfs/`: new `inetcpl/zones.py`, `inetcpl/advisor.py`, `usr/lib/paneless/ie-shortcut`, `usr/local/libexec/paneless-advisor-helper` and its polkit file; changed `ui`, `store`, `tabs`, `dialogs`
- `rootfs/usr/share/paneless/oe/`: new `modules/74-news`, `76-log`; changed `15-commands`, `25-message`, `52-folders`, `dialogs/options.mjs`, `skin/message.css`. Copies: 15, 25, 74, 76, message.css in `oexpress/`; 52, options.mjs in `oedialogs/`. build.sh stops if a copy differs.
- `apps2/rootfs/`: `usr/share/applications/paneless-outlook-express.desktop` (news, nntp, snews), `usr/share/paneless/oe/install/paneless.cfg` (newsgroup names in full)

## Order
1. Copy `rootfs/` over the project, or apply the patches and copy the pictures.
2. `chroot-setup.sh`, after `cp -a "$S/inetcpl/rootfs/." /`:
   `chown root:root /usr/local/libexec/paneless-advisor-helper /usr/share/polkit-1/actions/org.paneless.advisor.policy; chmod 755 /usr/local/libexec/paneless-advisor-helper /usr/lib/paneless/ie-shortcut`
3. `update-desktop-database` runs in `setup-outlook-express.sh` already. That script also copies `install/paneless.cfg` to `/opt/thunderbird`.
No new packages. No file is shared with the round 26 folders that had delivered by 12:30 on 29 December (access, boot, cmd, consoles, dosbox, explorer, policy).

## Test after merging
- Text Size Largest, F5, a link, restart: stays. Title keeps the page name during Refresh.
- File > Send > Page By E-mail and Shortcut to Desktop.
- Internet Options > Security > Restricted sites: add a site; its page runs no script, sets no cookie, downloads nothing.
- Content Advisor: Enable, block a site, open it, Disable. Cancel the administrator question once: nothing is written.
- Outlook Express: Options > General says "is the default"; right-click a newsgroup; accept an invitation.
- `qa/smoke/every.py`, `buttons.py` (not run here).

## Guide text
- Internet Options > Security > Restricted sites: listed sites get no scripts, cookies, downloads or plug-in content. Trusted sites lift your own restrictions only, never the browser's protection.
- Internet Options > Content > Enable turns on Content Advisor: a list of sites that can always or never be opened in Internet Explorer. It asks for an administrator, then for a new supervisor password. It does not cover other programs.
- Forgotten supervisor password: an administrator types `pkexec /usr/local/libexec/paneless-advisor-helper reset`.
- Meeting invitations have Accept, Tentative and Decline. The answer is sent only when you click.
- Outlook Express > Tools > Options > Maintenance records Pop3.log, Smtp.log, InetNews.log and Imap4.log in the mail folder.

## Updated machines
- Settings stay. Content Advisor is off and `/etc/paneless/content-advisor.*` does not exist until somebody turns it on.
- Zone site lists saved by older releases had no effect; they take effect at the next OK or Apply in Internet Options.
- Newsgroup names are shown in full at once. This needs `/opt/thunderbird/paneless.cfg` and `mimeinfo.cache` in the update; read in `rules.json`, not tried with a real update.
- The first answer to an invitation switches on Thunderbird's local calendar; reminders then come from it.

## Left out or grey
- Grey: Install On Demand, offline synchronizing, page transitions, Personalized Favorites, UTF-8, Java, dithering, Profile Assistant, search choices without a counterpart, dial choices, FTP box, rating systems.
- Content Advisor: no page ratings and no Advanced page. "Supervisor can type a password" is grey.
- My Profile opens the Address Book, as before.

## Open
- If sending an answer fails, Thunderbird shows its error, but the event is already marked accepted, the answer is not kept, and the line still says "is being sent".
- Details of an answered invitation opens Thunderbird's own event window; its notice bar is not in the Windows 2000 look.
- Not tried: encrypted invitations, the Local intranet dialog, Change Password through its window (the helper was tested), Send Page with Outlook Express closed.
