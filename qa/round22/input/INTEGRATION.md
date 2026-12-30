# Input: languages, input methods, Input Locales

English only, no indicator, nothing started, until a user adds another input locale.

## Merge
1. Merge `rootfs/<part>/` three ways into the same parts (`patches/` holds the changed text files; new files, pictures, `libpaneless-keys.so` and the debs are only in `rootfs/`).
   Conflicts to expect: `winelook/.../apply-look` with `netmeeting` (keep both, one new `LOOK_VERSION`), `admintools/.../procnames.py` with `vpn` (one line, keep all names).
2. marco is `+paneless15` (patch 1017: title bars and taskbar show one-character and Chinese, Japanese, Korean titles). Change `+paneless14` to `+paneless15` in `build.sh` (line 100), and the comments in `chroot-setup.sh` (line 208) and CLAUDE.md.
3. The packages of `packages.txt` into `PKG22` in `chroot-setup.sh`, all with `--no-install-recommends`. Take `fcitx5-table-array30-large`, not `fcitx5-table-array30`.
4. `keys/`: the ready-made .so is included and ships; rebuild it only if another part changes the module too.
5. No new polkit action, unit or group. `Set default...` uses the question that "Your locale" already had (`locale-gen NAME`, every time).

## Parts
| Where | What |
|---|---|
| `tray/…/langicon.py`, `inputs.py` | indicator, its menu, locale of each window, key sequences; the user's list is `~/.config/paneless/inputlocales` |
| `tray/…/ime.py`, `imewin.py` | starts and stops Fcitx, is its panel: bars, composition and candidate windows, on-screen keyboard |
| `tray/…/Xsession.d/71paneless-input` | undoes im-config; sets the environment only if the user has an input method |
| `tray/…/applications`, `dbus-1/services` | hide Fcitx's five menu entries, forbid others to start it |
| `cpl2/…/intl.py`, `shell3/…/keyboard.py` | the pages; dialogs 108, 109, 111 to 115; `codepages.tsv` |
| `keys/` | Enter, Esc, F10 and arrows belong to the input method while something is being composed |
| `wine/paneless-wine`, `winelook/apply-look` | input method, system locale and Asian fonts for Windows programs |
| `tools/` | make the tables and pictures again from the CD (paths as arguments) |

## Test after merging
1. New user: no indicator, `pgrep fcitx5` prints nothing. Measured, 2560 MB machine, two logons each: without this 439 and 439 MB, tray 3.2 and 3.1 s after the session; with it 438 and 442 MB, 2.4 and 2.4 s. (The first figure without it is a machine's very first logon.)
   With an input method on: Fcitx about 82 MB with every engine, the Japanese server 27 MB more.
2. The steps below for Japanese, Korean and both Chinese; Notepad, Word, Internet Explorer, Run, Command Prompt, a Windows program. A password box on a web page stays plain.
3. Remove the locales: Fcitx is gone. Existing layouts and Left Alt+Shift as before. `qa/smoke/every.py`: NOT run here.

## Turning it on (owner's guide)
1. Control Panel > Regional Options > Input Locales > Add.
2. Input locale: Japanese (or Chinese, Korean). Keyboard layout/IME: leave what is offered. OK, OK.
3. EN appears beside the clock. Click it, or press Left Alt+Shift, to change the language of the window you are in.
4. Japanese: type nihongo, Space chooses, Enter takes. Chinese: type the sound, then a number. Korean: Right Alt changes between Korean and English.
5. Windows programs and some others that are already open learn of it at their next start; after the first input method log off and on once.
6. Old Windows programs that show wrong letters: General > Set default..., choose their language.
7. Back to English only: remove the other lines from the list.

## Updated instead of newly installed
The packages come with the update (about 74 MB to download, 120 MB on the disk) and stay idle. The list of layouts a user already has is kept. The look of `~/.wine` is applied once more at the next logon (new `LOOK_VERSION`). marco is replaced: active from the next logon. No debconf question, no service.

## Open
- Not offered, no counterpart: NeiMa, Alphanumeric, Big5 Code, DaYi, Unicode; Arabic (102), Belgian (Comma), Czech Programmers, German (IBM), Greek 220, 319, 220 Latin, 319 Latin, Latin; Thai non-ShiftLock (two), US English Table for IBM Arabic 238_L.
- Wine's File Manager shows "?" for such names in its own tree; its Open box and every other window are right.
- The system locale is kept for each user (in Windows for the computer); `Nls\Codepage\ACP` in the registry stays 1252, programs get the right one.
- Not tried: the Pixelbook itself, the update wizard with these packages, indicator switched off by its box, dialog 115 for the Chinese rows, the bar's on-screen keyboard button, Word at 2x.
