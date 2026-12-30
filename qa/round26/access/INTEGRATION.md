# access: On-Screen Keyboard, names for screen readers, Narrator, Magnifier, Utility Manager, Enter in wizards

Files whole under `rootfs/` (some start from an older state of the tree), a patch each against today's tree in `patches/`. No new packages, no root part, no unit.

## Merge
1. `python3 -I qa/tools/merge-part.py qa/round26/access`, then `--write`. Merged three ways without a conflict on 2026-12-29: `programs.txt`, `timedate.py`, `explorer.py`, `paneless-console`, `search.py`
2. Prebuilt modules ship: `keys/.../a11y/libpaneless-a11y.so` (new) and `keys/.../keys/libpaneless-keys.so` (BINARY in the tool's list; if another folder changed the keys module too, merge the .c and build it again:
   `gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-keys.so paneless-keys-module.c $(pkg-config --libs gtk+-3.0)`; the a11y module the same with `-ldl` at the end)
3. `chroot-setup.sh`, beside the `narrator.htm` line, and the same for `/usr/local/bin/osk` being 755:
   `grep -q 'osk.htm' $f || sed -i 's/^\( *\)Magnifier, Narrator, and On-Screen Keyboard|accesstools.htm$/&\n\1Using On-Screen Keyboard|osk.htm/' $f`
4. `branding/tools/gen_desktop_overrides.py` line 60 makes `onboard.desktop`: give it `Exec=osk`, `Icon=paneless-osk`, `StartupWMClass=paneless-osk`, or the next run takes them out
5. Onboard stays installed (tablet part's settings name it) but nothing starts it any more

## What changed
- `appsnew/` `osk.py` + `share/paneless-accessories/osk`, `dlg/osk`, `help/topics/osk.htm`: the On-Screen Keyboard. It never takes the keyboard; because marco gives it to the topmost window when another one closes, the
  class `Heir` passes it on to the next one. Do not drop WM_TAKE_FOCUS from its window instead: marco then gives the keyboard to its frame at every click
- `keys/` `a11y/`, `dist-packages/paneless_a11y.py`, `Xsession.d/66paneless-a11y`: a drawn control says what it is with `a11y.control/items/live/text/decor/name/label` (docstrings). **Every new drawn control needs one of
  these**; `tests/names.py --all` lists what has none. A plain picture that nobody can press or focus is passed over by itself (`drawn_role()` in the module) and needs nothing. Password fields are named after their label, their text is never handed over
- Only names were added in: `snap_disk.py`, `winupdate/` `page.py` (`parts()` of every block) and `ieframe.py`, `display.py`, `faxcoved.py`, `faxwiz.py`, `eudcedit.py`, `ntbackup.py`, `bkwizard.py`, `paneless-powerpoint-startup`, `paneless-welcome`
- `narrator.py`: reads under the resting pointer, list lines, slider values in percent, whole notices. `magnify.py`: crash at the menu fixed; `cpl2/` `paneless_sysmenu.py`: entries in a window's own system menu
- `paneless-utilman`: On-Screen Keyboard in the list, template 103's layout
- Enter = the default button also from a slider and a closed drop-down list (`enter_is_ok()` in the keys module) and in every wizard from a list, a scale or with nothing in focus (`wizard97.py` `enter()`, `taskui.py`)
- `tray/` `ime.py`: the input-method menu's keyboard switch starts and ends `osk`

## Test after merging
- As the user: `python3 tests/names.py --all` (about 15 minutes), `python3 tests/names.py --now` for the shell; `python3 tests/ime-switch.py` with the keyboard open
- Keyboard open, Notepad behind it: type by click, close another window, type again: the letters must land in Notepad
- New Task Wizard: Enter on the first page; incoming connections, Allowed Users: Enter = Next, space ticks
- `qa/smoke/every.py` (411 programs: two faults of ours, both one drop-down list in Open/Save, mended), `arguments.py` (110 windows, 0 bad), `buttons.py`: drawn tool bar buttons have names now, so it presses them too (Explorer's Undo, Views, Go: silence is right)

## Updated machines
- The new module is loaded at the next logon; until then names are as before. Onboard's own settings are not taken over; a user who had it starts with the original's defaults
- Taking the update off brings Onboard back into the menu entry

## Owner's guide
- Start > Programs > Accessories > Accessibility > On-Screen Keyboard. It appears only when you start it, or when you tick it in Utility Manager (Windows key + U)
- Settings > Typing Mode: click, let the pointer rest on a key, or use one key to choose
- Narrator reads what the pointer rests on and what has the keyboard, never what you type in a password box

## Open
- "Run in secure mode" stays grey: it would put a program over the logon and lock screen
- Without a name, belonging to other makers' engines: font, size and name boxes of Word and Excel, one button in Internet Explorer, the message list and search field of Outlook Express
- The logon box itself was not walked with a reader; the lock screen's painted sentences are not read, only its fields and buttons
- `buttons.py` was stopped after 77 good windows (no BAD): telephony to Display in order, then Date/Time, Regional, Fax, Fonts, Accessibility, Keyboard
- Joystick as switch: written, no joystick to try it with. The keyboard's own menu cannot be opened without mouse or touch, because the window never takes the keyboard
- A click on its taskbar button leaves the button pressed until another window is chosen (the panel expects the window to become active)
