# Sources: Windows 2000 sound files

All WAVs in `wav/` are the original Microsoft files, byte-for-byte. They were
expanded with `cabextract` from the compressed `*.WA_` files in the `I386` folder
of a Windows 2000 Professional CD (English, SP4 slipstream). Setup copies these files
to `C:\WINNT\Media`. Nothing was re-encoded, resampled or trimmed. The file
timestamps inside the cabinets (1993-1999) are the original RTM dates.

They are Microsoft copyrighted material, copied here for the image owner's personal
use and **not for redistribution**.

## Primary source: Windows 2000 Professional CD (archive.org)

- Item: https://archive.org/details/windows-2000-professional-sp4_20261115
  ("Windows 2000 Professional With Service Pack 4", `Windows 2000 Professional SP4.iso`, 398,589,952 bytes)
- Single files were fetched from inside the ISO, which archive.org can serve without downloading the whole image:
  `https://archive.org/download/windows-2000-professional-sp4_20261115/Windows%202000%20Professional%20SP4.iso/I386%2F<FILE>`

| File in `wav/` | Taken from (`I386/…`) | Setup name in LAYOUT.INF |
|---|---|---|
| `chimes.wav` | `CHIMES.WA_` | chimes.wav |
| `chord.wav` | `CHORD.WA_` | chord.wav |
| `ding.wav` | `DING.WA_` | ding.wav |
| `ir_begin.wav` | `IR_BEGIN.WA_` | ir_begin.wav |
| `ir_end.wav` | `IR_END.WA_` | ir_end.wav |
| `ir_inter.wav` | `IR_INTER.WA_` | ir_inter.wav |
| `notify.wav` | `NOTIFY.WA_` | notify.wav (MMOPT.INF "Sample Sounds") |
| `recycle.wav` | `RECYCLE.WA_` | recycle.wav (MMOPT.INF "Sample Sounds") |
| `ringin.wav` | `RINGIN.WA_` | ringin.wav |
| `ringout.wav` | `RINGOUT.WA_` | ringout.wav |
| `start.wav` | `START.WA_` | start.wav |
| `tada.wav` | `TADA.WA_` | tada.wav |
| `The Microsoft Sound.wav` | `MSSOUND.WA_` | mssound.wav → "The Microsoft Sound.wav" |
| `Windows Logon Sound.wav` | `LOGON.WA_` | logon.wav → "Windows Logon Sound.wav" |
| `Windows Logoff Sound.wav` | `LOGOFF.WA_` | logoff.wav → "Windows Logoff Sound.wav" |
| `utopia/Utopia Asterisk.wav` | `UTOPIAAS.WA_` | MMOPT.INF "Utopia Sound Scheme" |
| `utopia/Utopia Close.wav` | `UTOPIACL.WA_` | 〃 |
| `utopia/Utopia Critical Stop.wav` | `UTOPIACR.WA_` | 〃 |
| `utopia/Utopia Default.wav` | `UTOPIADE.WA_` | 〃 |
| `utopia/Utopia Error.wav` | `UTOPIAER.WA_` | 〃 |
| `utopia/Utopia Exclamation.wav` | `UTOPIAEX.WA_` | 〃 |
| `utopia/Utopia Maximize.wav` | `UTOPIAMA.WA_` | 〃 |
| `utopia/Utopia Menu Command.wav` | `UTOPIAME.WA_` | 〃 |
| `utopia/Utopia Minimize.wav` | `UTOPIAMI.WA_` | 〃 |
| `utopia/Utopia Open.wav` | `UTOPIAOP.WA_` | 〃 |
| `utopia/Utopia Question.wav` | `UTOPIAQU.WA_` | 〃 |
| `utopia/Utopia Recycle.wav` | `UTOPIARE.WA_` | 〃 |
| `utopia/Utopia Windows Start.wav` | `UTOPIAWI.WA_` | 〃 |

The long names come from the CD's own `LAYOUT.INF` (`LogonSound`, `LogoffSound`,
`MicrosoftSound` strings; all go to directory 26 = `%SystemRoot%\Media`) and from
`MMOPT.INF` (Utopia names).

The scheme mapping in `SCHEME.md` comes from setup INFs on the same CD. They were fetched
the same way, and the compressed ones were expanded with `cabextract`:
`HIVEDEF.INF` (md5 a6dec98bc1d23f94efb30d75e69cb243), `MMOPT.IN_` (fde22f47…),
`IEUINIT.IN_` (40d775b7…), `MSOE50.IN_` (fd64856c…), `MSNETMTG.IN_`, `LAYOUT.INF` (8257f8c9…),
`HIVEUSD.INF`, `SETUP16.INF`, `DOSNET.INF`.

## Cross-check: two independent archive.org uploads

These match byte-for-byte (identical MD5) for every file both have. That confirms the
files are untouched originals:

- https://archive.org/details/Microsoft_Windows-2000-System-Sounds ("Microsoft: Windows 2000 sounds (1999) winsounds.com")
  - ZIP: https://archive.org/download/Microsoft_Windows-2000-System-Sounds/Windows-2000-sound-effects/Windows2000_%5Bwinsounds.com%5D_1988.zip
    (md5 af651c7212e604621efee613001e03d2). It holds the same 15 non-Utopia files. **All 15 are identical to the CD extracts.**
- https://archive.org/details/win2000soundsaudio ("Windows 2000 Sounds"). Archive.org's published MD5s for its
  `*.wav` files (`logon.wav`, `logoff.wav`, `chord.wav`, …) are the same as above.

## Verification (ffprobe 7.x, plus a RIFF/WAVE header check)

All files start with `RIFF....WAVE` and decode without errors.

| File | Bytes | Codec, rate, ch, bits | Duration (s) | MD5 |
|---|---|---|---|---|
| `chimes.wav` | 55776 | PCM s16le, 22050 Hz, 2, 16 | 0.631 | 0aef5d6721bc998b048d02b2474467d8 |
| `chord.wav` | 97016 | PCM s16le, 22050 Hz, 2, 16 | 1.099 | 0193cf80fb51ab167a59df8106e08e77 |
| `ding.wav` | 80856 | PCM s16le, 22050 Hz, 2, 16 | 0.916 | 18e639792d3767436ac6955eb60e4f54 |
| `ir_begin.wav` | 15906 | MS-ADPCM, 22050 Hz, 2, 4 | 0.707 | 43c8d6fdb0f86db7a6fdc33c36584cce |
| `ir_end.wav` | 42728 | PCM s16le, 22050 Hz, 2, 16 | 0.483 | f240ad40a3f27649ecca6073f5b5a520 |
| `ir_inter.wav` | 75508 | PCM s16le, 22050 Hz, 2, 16 | 0.855 | 6400e150ddf9d2306eb420a2da62d681 |
| `notify.wav` | 119384 | PCM s16le, 22050 Hz, 2, 16 | 1.353 | 108025b17f67e61946df5d7fbf713cdb |
| `recycle.wav` | 25434 | PCM s16le, 22050 Hz, 1, 16 | 0.575 | 774c029c9fed208f1d21f8f35ba323a9 |
| `ringin.wav` | 10026 | PCM u8, 11025 Hz, 1, 8 | 0.905 | 5549af0cbb0cc2f1ab1a1dd52ac3531e |
| `ringout.wav` | 5212 | PCM u8, 11025 Hz, 1, 8 | 0.469 | dd1a8be4ddf91f51bb49d7360eef532d |
| `start.wav` | 1192 | MS-ADPCM, 22050 Hz, 2, 4 | 0.046 | fb45431715e37c47a5cae5dc37e8039e |
| `tada.wav` | 171100 | PCM s16le, 22050 Hz, 2, 16 | 1.939 | 1f30373a52de55d0d07a4422299b2522 |
| `The Microsoft Sound.wav` | 135876 | PCM u8, 22050 Hz, 1, 8 | 6.123 | 24addf66afd6fd1911431123b5bdd8f2 |
| `Windows Logoff Sound.wav` | 344108 | PCM s16le, 22050 Hz, 2, 16 | 3.901 | 709756b9c6581576aa38c8c3a78fdb99 |
| `Windows Logon Sound.wav` | 486188 | PCM s16le, 22050 Hz, 2, 16 | 5.512 | 99f3071d1fcc58c212030735e0a11b06 |
| `utopia/Utopia Asterisk.wav` | 95708 | PCM s16le, 22050 Hz, 1, 16 | 2.123 | 46772b9836fd8f822f7709f283b607bf |
| `utopia/Utopia Close.wav` | 4616 | 〃 | 0.057 | 42774151fe80fc1e3d527149a1da87ba |
| `utopia/Utopia Critical Stop.wav` | 5824 | 〃 | 0.084 | a7bc1470bb4b375a669e508b3fd7ec2e |
| `utopia/Utopia Default.wav` | 9946 | 〃 | 0.178 | 2a6fc2f3a4ba3bdcad55d9882b87090b |
| `utopia/Utopia Error.wav` | 24596 | 〃 | 0.510 | 3c3f80e51763a14a045e1b8906fe89fe |
| `utopia/Utopia Exclamation.wav` | 13026 | 〃 | 0.248 | 7c0c97d8008fd550ed81f633fb7446aa |
| `utopia/Utopia Maximize.wav` | 14922 | 〃 | 0.291 | 435588d9982794f7bb3a6829b1cccf63 |
| `utopia/Utopia Menu Command.wav` | 3462 | 〃 | 0.031 | 063f9c6e176201883c18918c4a409e09 |
| `utopia/Utopia Minimize.wav` | 14990 | 〃 | 0.292 | 80564d7b8659685061e198edfe322df5 |
| `utopia/Utopia Open.wav` | 10760 | 〃 | 0.196 | 1db63731297afffa7474699f898ed417 |
| `utopia/Utopia Question.wav` | 13084 | 〃 | 0.249 | 2977af9fe6c4ad8d7af5183f10de5a4d |
| `utopia/Utopia Recycle.wav` | 98330 | 〃 | 2.182 | baa387112b158b6b4079c1482b9bbf4f |
| `utopia/Utopia Windows Start.wav` | 156760 | 〃 | 3.507 | 27637e4c28f3eb9b5eeb68918676da2f |

Every WAV used in the freedesktop theme is plain PCM, which libcanberra plays directly.
They were test-played with `canberra-gtk-play`. The two MS-ADPCM files (`start.wav`,
`ir_begin.wav`) are not used by the theme.

## Not found / do not exist in Windows 2000

- `Windows Error.wav`, `Windows Exclamation.wav`, `Windows Critical Stop.wav`, `Windows Ding.wav`,
  `Windows Default.wav`, `Windows Navigation Start.wav`, `Windows Minimize/Maximize/Restore.wav`,
  `Windows Menu Command.wav`, `Windows Hardware Insert/Remove.wav`: these are **Windows XP**
  file names. Windows 2000 has no such files. Its errors, warnings and info boxes all use `chord.wav`,
  its default beep is `ding.wav`, and its folder click is `start.wav`.
- The Utopia files `utopia~1..~4` (Windows Exit, Menu Popup, Restore Down, Restore Up) are listed in
  MMOPT.INF but are not on the Win2K CD (inherited from the Win95 INF). Only the 13 above exist.
- `blip.wav`/`testsnd.wav` (NetMeeting, installed under Program Files) and `sndrec.wav`
  (an empty 58-byte Sound Recorder template) were left out on purpose.

## Other references

- winhistory.de, "Windows start sounds": https://winhistory.de/more/winstart/winstart_en.htm
  It says that in Win2K the logoff sound file is present but not used in the default scheme. This matches HIVEDEF.INF.
