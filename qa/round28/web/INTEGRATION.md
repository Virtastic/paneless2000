# Round 28, part "web": Internet Explorer and Outlook Express

All files are in the source folders already; both copies are the same (`diff -r` checked).

## Files
- Internet Explorer, `rootfs/` and `oesweep/rootfs/`, `usr/share/paneless/ie5/`: new `dates.sys.mjs`, `skin/calendar.css`, `skin/cal-*.svg`, `l10n/en-US/browser/aboutTabCrashed.ftl`; changed `ie5.sys.mjs`, `boxes.sys.mjs`, `skin/{forms,window,lists,scrollbars,sliders,errors}.css`. New `usr/lib/paneless/iecolor` (executable).
- Tools and test page: `oesweep/tools/{make-dates.py,make-boxes.py}`, `oesweep/tests/dates.html`.
- Outlook Express, `rootfs/` and `oesweep/rootfs/`, `usr/share/paneless/oe/`: new `modules/84-remind.sys.mjs`, `skin/remind.css`, `skin/art/remind.png`, `remind@2.png`, `dialogs/art/csv.png` (picture 4101 of wab32res.dll).
- Outlook Express, `rootfs/` and their second copy (`oedialogs/`, `oexpress/`): `dialogs/{port,addr,accounts}.mjs`, `dialogs/open.sys.mjs`, `modules/72-messages.sys.mjs`, `oe.sys.mjs`, `version` (now `oe-4`).
- Start guard: `apps2/rootfs/usr/share/paneless/oe/install/paneless.cfg`; `oexpress/INTEGRATION.md`; `oexpress/tools/guard-tests.sh`. `oesweep/work` holds an old working copy of paneless.cfg that does not ship; not changed.

## The update must do
1. Copy `install/paneless.cfg` to `/opt/thunderbird/paneless.cfg` as well (setup-outlook-express.sh does it in the image). The pattern in `update/rules.json` lets this file through (its name contains "paneless"), but no update was run here: check it in the update test. Without that the old guard stays and stuck accounts stay stuck.
2. Keep `usr/lib/paneless/iecolor` executable.

## A fault in another part, not changed here
`popups/rootfs/usr/local/lib/paneless/popups/crashwatch.py`, `name()`: when only a web page's process crashes, the box "iexplore.exe has generated errors and will be closed by Windows" appears, which is wrong: Internet Explorer stays open and shows its own page. The check for `-contentproc` exists, but those processes have their whole command line in one string. One line, tried in r28-web (box gone):

    -    if any(a in ('-contentproc', '-parentBuildID') or a.startswith('--type_') or a.startswith('--type=') for a in args[1:]):
    +    if any(a in ('-contentproc', '-parentBuildID') or a.startswith('--type_') or a.startswith('--type=') for a in ' '.join(args).split()[1:]):

## Sources of the look
- Date field and calendar: pictures of the real comctl32.dll control (`win2k-datetime.png`).
- CSV Import: layouts 1110 to 1112, picture and words of wab32res.dll. The heading of the crash page: dnserror.htm of shdoclc.dll; IE 5 had no such page, the rest of the words is ours.
- Reminder window: no picture of Outlook 2000's was found and no Office file holds it here. The layout is ours. No "Open Item": Outlook Express has no appointment window.
- Import pages "Select Source" and "Select What to Import": frame of the real wizard, contents ours.
