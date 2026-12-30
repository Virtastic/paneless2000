# Native programs: does each item really do it?

"Now" = with the patches of this folder. Verdicts: **exact** = same as Windows 2000 as far as compared; **small** = works, small difference;
**grey** = greyed, nothing behind it (or greyed in Windows too); **fixed** = was fake, dead, wrong or a modern window before.
Proof: H = done in the test harness (real Ubuntu 26.04 userland under Xvfb) and checked outside the program (file bytes, CUPS job, sound at a
null speaker, xfconf, another program); T = the test script in `tools/` that repeats it; V = done in a running system (trial2 ISO in a VM with the current modules and these patches copied in; see the last section); S = only looked at.
"-" in Before = was already right.

## Notepad
| Item | What it does | Before | Now | Proof |
|---|---|---|---|---|
| New, Open, Save, Save As, Exit | files in ANSI, Unicode, Unicode big endian, UTF-8; CRLF; names with spaces and accents | wrote straight over the file; no encoding choice for all types | fixed: encoding list in Save As, written beside the file and swapped in, mixed line ends kept | H, V, T test_notepad (36) |
| Unsaved changes | asks Yes / No / Cancel | buttons stood in the order Cancel, No, Yes | fixed | H, V, S 1x and 2x |
| Missing file on start | "Cannot find the ... file. Do you want to create a new file?" | no Cancel | fixed | H |
| Read-only, locked, no permission | Windows' messages, text stays in the window | error text of Linux | fixed | H, T |
| 28 MB file | opens in about 7 s, saves in 0.1 s | not measured | small (slower than Windows) | H |
| Overwrite question (name typed without ending) | default button No | default Yes | fixed | H, T |
| Page Setup | paper, orientation, margins, header, footer; honoured in print | GTK window, no header/footer | fixed: original dialog | H: printed PDF looked at |
| Print | Win2K Print dialog, job reaches CUPS | - | exact | H, V: job completed in CUPS |
| Undo, Cut, Copy, Paste, Delete, Select All, Time/Date | one-step undo like Windows | many-step undo | fixed | H, T |
| Find, Find Next, Replace, Go To | original dialogs; Match case, direction | GTK layout | fixed | H, T |
| Word Wrap, Font | kept between runs; Go To grey while wrapping | GTK font window | fixed: Win2K Font dialog | H, T |
| `.LOG` files | time and date added on opening | missing | fixed | H, T |
| Help Topics | opens Help at a Notepad topic (written by us) | no topic | small | S |
| Right-click menu, drag a file in, window position | | GTK menu; not kept | fixed; dragging tested in code, not with a mouse | H, T |

## WordPad
| Item | What it does | Before | Now | Proof |
|---|---|---|---|---|
| New (3 types), Open, Save, Save As | RTF, Text, MS-DOS text, Unicode text; .doc and .docx open through LibreOffice | failed save could damage the file; losses not mentioned | fixed: safe save; warns before tables or headers are lost | H, V (save .rtf), T test_wordpad (51), test_worddoc |
| Files in other programs | LibreOffice opens our .rtf and .doc and shows text, bullets, tabs, picture | pictures dropped | fixed | H, T test_office |
| Print, Print Preview, Page Setup | job reaches CUPS, margins honoured | GTK Page Setup | fixed | H: PDF looked at |
| Recent files | 4 names in File | missing | fixed | H, T |
| Undo, Cut, Copy, Paste, Paste Special, Clear, Select All | RTF and pictures both ways with Paint | text only | fixed | H, T |
| Find, Replace | original dialogs | - | exact | H, T |
| Links, Object Properties | | - | grey (nothing to link to) | S |
| Insert Object | bitmap or picture from a file; double click edits it in Paint | always an error message | small: other object kinds cannot be inserted | H, T |
| Date and Time, Font, Bullet Style, Paragraph, Tabs | original dialogs; tab stops on the ruler | **FAKE**: the Tabs box opened and did nothing | fixed; no superscript or subscript | H, T |
| View (bars, Options) | six Options pages, kept | **FAKE**: Options opened, nothing was used or kept | fixed | H, T |
| Help Topics | topic written by us | none | small | S |

## Paint
| Item | What it does | Before | Now | Proof |
|---|---|---|---|---|
| Open, Save, Save As | 1, 4, 8 and 24 bit .bmp, .gif, .jpg, .png; the type chosen decides the ending | always 24 bit; GIF was not a GIF; failed save changed the title | fixed; bytes and `file` checked | H, V (24 bit .bmp), T test_paint (28) |
| Print, Preview, Page Setup | | no preview | fixed; margin of 0.25 inch not checked against a real print | H |
| Send | new mail with the picture attached (`xdg-email`) | always grey | fixed; the mail program was not started in the test | H: command only |
| Set As Wallpaper (Tiled) | the desktop picture changes for every screen name in xfconf | - | exact | V: xfconf and screen. Centered: H only |
| Undo (3), Repeat, clipboard, Copy To, Paste From | pictures go to WordPad and back | clipboard empty after closing; Copy To changed the depth | fixed | H, T |
| 16 tools, Image and Colors menus, zoom, grid, thumbnail | | - | exact | H, T (part), S |
| Recent files | also names with "%" | "%" doubled or crashed | fixed | T |

## Calculator, Character Map
| Item | What it does | Before | Now | Proof |
|---|---|---|---|---|
| Standard, Scientific, %, 1/x, sqrt, memory, operator order, Inv, Hyp, bases, word sizes, statistics box | expected values worked out from the documented behaviour, no calc.exe at hand | n! of fractions few digits; F-E ignored a number being typed; "1,234.50" pasted wrongly; clicks on Inv, Hyp, Hex swallowed by the group box | fixed | H, T test_calc (76), test_groupbox |
| Hex FFFF (Word) to Dec | gives -1 | | not verified against real calc.exe | - |
| Greyed Maximize button | missing | | needs marco +paneless5 (known) | S |
| Character Map: font, grid, Select, Copy, Advanced view | copied text stays after closing | was lost | fixed | H, T test_small |

## Sound Recorder, Media Player
| Item | What it does | Before | Now | Proof |
|---|---|---|---|---|
| Record, Play, Stop, seek | records the default source (here a virtual microphone, 440 Hz found in the file) | never stopped at the end of a sound | fixed | H, T test_sound (21) |
| Save, Insert, Mix, effects, Properties | PCM .wav | replaced a read-only file | fixed: "Access is denied." | H, T |
| Media Player: wav, mp3, mp2, ogg, flac, m4a, aiff, au, wma, avi, mov, mp4, mkv, webm, wmv | sound measured at a null speaker | - | exact | H, T test_media |
| .asx .wax .wvx .m3u .pls | all clips, Skip Forward and Back | first clip or an error; opened in Parole (modern) | fixed, now the default program for them | H; default program: V |
| .mpg | | silent failure | **needs `ffmpeg`**; without it Windows' "cannot open" text. Tested with a stand-in for ffmpeg | H (part) |
| .mid | | Parole | **needs `fluidsynth` and a sound font**; without them "Unable to download an appropriate decompressor." Playing never tested | not tested |
| Options pages | | clicks on many boxes swallowed | fixed (`00-dialog-group-boxes`) | H, T test_groupbox |
| Preview, More Information | | - | grey | S |

## Games
| Item | Before | Now | Proof |
|---|---|---|---|
| Solitaire: draw 1/3, Standard, Vegas, None, cumulative score, timed, card backs | undone $5 stayed in the kept score; undo after winning | fixed | H, T test_games (42) |
| FreeCell: numbered deals (1, 617 checked), moves, statistics | closed without asking | fixed: "Do you want to resign this game?" | H, T |
| FreeCell games -1 and -2 | deal game 1 | open | - |
| Minesweeper: 3 levels, Custom, marks, colour, sound, best times | Custom below 9 refused; position lost; a name with "%" lost the best times | fixed | H, T |

## Magnifier, Utility Manager
| Item | What it does | Before | Now | Proof |
|---|---|---|---|---|
| Level, 3 x follow, Invert, Start Minimized, Show | | clicks partly swallowed | fixed | H |
| Use High Contrast | sets the same desktop setting as Accessibility Options (`/Net/ThemeName` = HighContrastInverse), back on Exit, Log Off and Stop | **FAKE**: only its own window | **STILL WITHOUT VISIBLE EFFECT**: the setting changes, programs do not (they get `GTK_THEME=PANELESS` from the session, and no Windows 2000 high contrast theme exists). Same in Accessibility Options. See INTEGRATION.md 4 | V: xfconf before, during, after; new Notepad looked the same |
| Notice, About, right-click menu, Help, height | from magnify.exe | own texts | fixed; docking at other edges missing | H, S |
| Utility Manager: Start, Stop | starts and ends Magnifier | - | exact | H; Stop also V: process list |
| both "Start automatically" boxes | autostart file, `utilman.json` | - | exact | H |
| Run in secure mode | | - | grey | S |
| Narrator row | same code, `orca` | - | not tested | - |

## Windows Explorer
| Item | What it does | Before | Now | Proof |
|---|---|---|---|---|
| All menus in a folder, My Computer, Recycle Bin, Control Panel | 1920 item states looked at by script: none clickable without an action | 3 dead: Work Offline, Explorer Bar > History, Auto Arrange | History works; the other two grey | H, T test_explorer |
| Favorites bar | opens the Favorites folder | nothing when the folder was missing | fixed | H |
| Map Network Drive | | opens Gigolo (modern) | **not fixed here**: `sweep/` is building it, and Disconnect, from the original templates; mine was from memory, so I took it out | - |
| Disconnect Network Drive | | grey always | not fixed here, see above | - |
| Typing a name to select a file | also names with a space | the space was ignored: "vm test" selected "vm picture" | fixed | V |
| Drive > Format | Disk Management | GNOME Disks (modern) | small: Windows has its own Format box | H: command |
| Copy To / Move To Folder | shared Browse for Folder box | own tree window | fixed; sentence in it is ours | H, T, V: box opens |
| Properties > Change | Win2K Open With, sets the default | GTK window (modern) | fixed | H: opens; choosing not tested |
| Double click: .txt .ini .log, .rtf .doc, .bmp, .wav .mp3 .avi, .png .jpg | Notepad, WordPad or Word, Paint, Media Player, Imaging | `xdg-mime` named AbiWord for .txt (no default written down) | fixed | H; .txt and .bmp also V |
| Choose Columns, Customize This Folder, Customize toolbar, Links, Radio, Tip of the Day, Synchronize, file attributes Advanced, drive Rename | | - | grey, the first three work in real Windows | S |

## Command Prompt, winver, Help, Imaging
| Item | What it does | Before | Now | Proof |
|---|---|---|---|---|
| dir, type, copy, ren, del, md, rd, tree, find, sort, attrib, xcopy, set /a, date, vol, chkdsk, `>`, `|`, `&`, %NAME% | Win2K output | - | exact or small | H |
| `if` (exist, not, /i, ==, equ...geq, defined, errorlevel, else) and `for` (files, words, /l) | | **syntax error of bash** | fixed; `for /f`, `/r`, `/d` missing | H; `if exist`, `for` also V |
| netstat, net, assoc, ftype, fc | | missing; `fc` prints nothing | open | H |
| xcopy to `name\` | | asks file or directory although the name ends in `\` | open | H |
| .bat files | run by Wine's cmd | - | not tested (no Wine in the harness) | - |
| winver | version, memory, owner | - | exact | V: looked at |
| Help | contents, index, search; Notepad and WordPad topics new | - | small (our own texts) | S |
| Imaging (Ristretto restyled) | opens and shows pictures | - | small: one toolbar row, no annotations; printing not tested | S |

Not checked item by item against the original resources: Help, Imaging, winver, Explorer's Properties pages.

## The run in the VM (2026-12-22, trial2 ISO at 1x, 1280x800)
All 12 programs started without an error message in their output. Measured with the real window frame against the
real screenshots: Media Player (294x429) and WordPad (600x411) have exactly the right size; **Calculator (258 instead of 260) and Sound Recorder
(274 instead of 276) are 2 pixels too narrow**, winver is 1 pixel too low. Not fixed. Letters differ because this ISO still has the older fonts. Used there: everything marked V above. Not used there: sound, video, games beyond opening, printing from
WordPad and Paint, 2x (2x only in the harness), a real printer, the Pixelbook itself.

Comparison pictures: Media Player, WordPad, Calculator, Sound Recorder and winver come from this VM; the others from the harness, whose older
window frame is 1 to 3 pixels bigger. No Windows 2000 screenshot was at hand for Solitaire, FreeCell, Minesweeper (Windows ME, German),
Character Map (a newer Windows) and Magnifier (Windows XP, Japanese). Imaging and Explorer have no comparison picture here.
