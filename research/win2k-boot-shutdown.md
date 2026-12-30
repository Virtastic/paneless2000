# Windows 2000 Professional: boot and shutdown screens (research for a Plymouth recreation and importer)

Researched 2026-12-21. Web research only: no Windows binaries or images were downloaded, and no screenshots were opened.
I could not look at any picture, so **none of the pixel coordinates below come from measuring a real screen**.
Where a value comes from my memory of the OS rather than from a source, it is marked **[UNVERIFIED]**.
The way around this: the importer (section 7) pulls the real bitmap and its palette from the user's own files, and a
calibration step measures the remaining positions from that bitmap. The spec only needs to fill gaps the bitmap does
not cover (the progress fill and the animation).

Confidence key: **[SRC]** = a source states it (URL given) · **[SRC-hobby]** = only forum or hobbyist sources say it ·
**[UNVERIFIED]** = my recollection or an inference, needs checking against the extracted bitmap or a reference capture.

Several key sites blocked automated fetching: BetaWiki and BetaArchive (Cloudflare/403), TechPowerUp (bot check),
neowin (403) and web.archive.org. I did not try to get around those blocks. Some findings from them come only from
search-engine snippets, and are marked as such.

---

## 1. Boot sequence (power-on to logon prompt)

### 1.1 Stage list

| # | Stage | What is on screen | Source |
|---|-------|-------------------|--------|
| 0 | BIOS POST | Vendor-specific; out of scope | – |
| 1 | NTLDR starts | Screen cleared; message `OS Loader V5.0` (usually flashes by too fast to see) | [SRC] MS TechNet "Bootstrap Loader Process" https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-2000-server/cc976737(v=technet.10) |
| 2 | Boot menu (only shown if boot.ini has more than one entry) | Text-mode menu `Please select the operating system to start:` with a countdown. **[UNVERIFIED]** exact strings; they live in NTLDR | flylib (Inside Windows 2000) https://flylib.com/books/en/3.169.1.38/1/ |
| 3 | NTDETECT, then the "Starting Windows" bar | Text mode, 80x25. `Starting Windows . . .` above a bar graph. The bar stays empty until boot drivers start loading. Below it: `For troubleshooting and advanced startup options for Windows 2000, press F8.` | [SRC] TechNet "Detecting Hardware" https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-2000-server/cc976731(v=technet.10) ; flylib (above) |
| 4 | Bar fill | "It assumes there are 80 boot device drivers—each successful load moves the progress bar by 1.25 percent." When the bar is solid, the screen switches to graphics mode | [SRC] flylib; TechNet cc976731 |
| 5 | Kernel splash (bootvid, 640x480, 16 colours) | Windows 2000 Professional boot screen: logo, product name, "Built on NT Technology", an animated (scrolling) gradient band, a "Starting Up..." progress bar, copyright line, Microsoft logo | [SRC] TechNet "Setup and Startup": "The kernel initiates the Windows 2000 Professional screen, and the Starting Up progress bar is displayed." https://learn.microsoft.com/en-us/previous-versions/windows/it-pro/windows-2000-server/cc977189(v=technet.10) |
| 6 | Progress steps | Kernel sets the bar to 5, 10, 20 and 25 %. The I/O manager adds 2 % per driver loaded (50 % of the bar in total, capped at 75 % if more than 25 drivers load). Then 75, 80, 85, 90 and finally 100 % | [SRC] flylib, Phase 1 steps 17–99 |
| 7 | Mode switch | At the end of the Smss step, the display leaves 640x480 VGA and switches to the configured desktop resolution | [SRC] flylib |
| 8 | Winlogon status box | Logon desktop (solid background colour) with a small dialog titled `Please wait...`. It has no buttons and one line of text: `Windows is starting up...`, then `Preparing network connections...`, `Applying computer settings...`, `Running startup scripts...` (most only flash briefly) | [SRC] MS blog "Winlogon, what do you have to say for yourself?" https://learn.microsoft.com/en-us/archive/blogs/richard_macdonald/winlogon-what-do-you-have-to-say-for-yourself |
| 9 | Welcome / Ctrl+Alt+Del | Dialog `Welcome to Windows`: msgina banner on top, keyboard icon, `Press Ctrl-Alt-Delete to begin.`, a short explanation, then `Log On to Windows`. Skipped if auto-logon or "no Ctrl+Alt+Del" is configured | **[UNVERIFIED]** exact wording. Toastytech notes Ctrl+Alt+Del can be made optional: http://toastytech.com/guis/w2k.html |

Logon desktop background colour: **[UNVERIFIED]** I believe the default Win2K desktop/logon colour is RGB(58,110,165) `#3A6EA5`.
The logon desktop uses `HKEY_USERS\.DEFAULT\Control Panel\Colors` and `...\Desktop\Wallpaper` ([SRC] virtualplastic, below).

### 1.2 NTLDR text-mode screen (stage 3–4)

- Wording [SRC]: `Starting Windows . . .` (TechNet prints it with spaced dots) and
  `For troubleshooting and advanced startup options for Windows 2000, press F8.` (flylib).
- Colours: the Tom's Hardware thread calls it a "white, text mode progress indicator"
  (https://forums.tomshardware.com/threads/change-boot-progress-bar-text.1063368/) [SRC-hobby].
  Spec: grey text (VGA attr 0x07, RGB 170,170,170) on black; the bar is drawn in white **[UNVERIFIED]**.
- Bar geometry **[UNVERIFIED]**: as I recall it, the text sits near the bottom of the 80x25 screen, row ~22, column 0.
  The bar is a single row of `█` (CP437 0xDB) blocks, roughly 80 columns wide, on the row just below the text.
  The F8 hint sits a few rows lower.
  These strings and positions can be checked straight from NTLDR: the strings are plain ASCII inside the user's own
  `NTLDR` file. Run `strings -a NTLDR | grep -n "Starting Windows\|F8"`.
- Fill behaviour [SRC]: fills left to right, 1.25 % per boot driver (80 drivers assumed). It usually fills in under a
  couple of seconds and visibly jumps.

### 1.3 Kernel boot splash (stage 5–6)

What is confirmed:
- 640x480, 16 colours (4 bpp), stored RLE4-compressed as BITMAP resource 1 in ntoskrnl.exe (Pro) [SRC-hobby: virtualplastic, plus the TechPowerUp, neowin and overclockers posts as quoted by search engines].
- "Background/border color is defined by the first entry in the palette." In other words, palette index 0 is the
  VGA overscan or border colour, and the colour of the screen area outside the image [SRC-hobby: virtualplastic].
- "Progress bar color: defined by the second entry in the palette." On some SP2 kernels it "seems to be defined by the
  upper-right pixel of the screen" [SRC-hobby: virtualplastic https://virtualplastic.net/html/logo_scr.html].
- "Animation is not done with a palette tweak here, the whole area just scrolls." The coloured gradient band is
  scrolled horizontally, as a rotating strip [SRC-hobby: virtualplastic]. BetaWiki's page on build 1796 notes "the
  gradient bar in the boot screen graphic does not rotate in this build", which implies it does rotate in RTM
  (search snippet only).
- The Win2K design used a light background, which XP later replaced with black (BetaWiki "Boot screen", search snippet only: https://betawiki.net/wiki/Boot_screen).
- The final boot screen first appeared in Beta 3 (build 1983 according to Wikipedia; another source says 1994).
- The kernel stores the bar geometry as 32-bit constants. A BetaArchive project ("Windows 2000 beta3 bootscreen on RTM",
  https://www.betaarchive.com/forum/viewtopic.php?t=42768, search snippet only) patched four values: progress-bar Y,
  rotation-bar Y, bar width and bar height (X left unchanged). A "UserXP" note says moving the bar means changing
  5 longs (top, and top+height). The drawing code was in `ntos\init` (bootvid). [SRC-hobby]
- `/NOGUIBOOT` in boot.ini suppresses the splash [SRC: flylib and virtualplastic].

What I recall but could not confirm **[UNVERIFIED]**. Check every item against the extracted bitmap or toastytech's 640x480 PNG:
- The upper area is white or very light grey. It holds the Windows flag logo, with the text "Microsoft Windows 2000
  Professional" on two lines to its right and "Built on NT Technology" under it, all centred horizontally in roughly the
  upper-middle of the screen.
- Below that, a full-width horizontal gradient band (blues), a few pixels to ~10 px high. This is the "rotation bar"
  that scrolls sideways continuously while the kernel boots.
- Below the band, the label "Starting Up..." and a thin, wide progress bar under it. The bar fills left to right with
  palette colour 1. As far as I recall, the label and the empty bar frame are part of bitmap 1, and the kernel only
  paints the filled part.
- At the bottom: "Copyright © 1985-1999 Microsoft Corporation" at the bottom-left, and the "Microsoft" wordmark at the
  bottom-right, both small and grey.
- Server or Advanced Server kernels show the "Server Family" or "Advanced Server" artwork instead, picked by product
  type (bitmap 4 or 12; see section 3).

### 1.4 Timing reference
- The progress values are discrete (5, 10, 20, 25, +2 per driver, 75, 80, 85, 90, 100), so the bar moves in jumps, not
  smoothly [SRC flylib].
- Rotation-bar speed **[UNVERIFIED]**: ReactOS's re-implementation of the NT rotating bar waits 60 ms between steps in
  progress-bar mode and 80 ms in "square cells" mode (https://doxygen.reactos.org/dd/d88/bootanim_8c_source.html).
  ReactOS mirrors XP, not 2000, but 60–80 ms per step, 1 px or a few px per step, is a sensible starting point.
  Calibrate against a video (section 8).
- On period hardware the whole splash lasts roughly 10–40 s. In a Plymouth recreation, drive the bar from Plymouth's
  boot progress callback, quantised to the steps above.

---

## 2. Shutdown sequence

### 2.1 What the user sees
1. Start > Shut Down opens the **Shut Down Windows** dialog: banner at the top, a computer icon, the prompt "What do you
   want the computer to do?", a drop-down (Log off <user> / Shut down / Restart / Stand by / Hibernate) with a
   description line, and OK / Cancel / Help. [SRC: a GUIdebook screenshot of this dialog exists (417x269), see section 8.
   The wording is **[UNVERIFIED]**.]
   - **Unlike XP, Win2K does not fade or desaturate the desktop to grey behind this dialog. [UNVERIFIED, high confidence]**
2. After OK, the user's desktop goes away and the logon-desktop background colour returns, with the **`Please wait...`
   status box** (same box as at boot: msgina banner, animated strip, one line of text). Messages in order [SRC: MS Winlogon blog]:
   - Logoff part: `Running logoff scripts...` (if any) → `Closing network connections...` → `Logging off...` → `Saving your settings...`
   - Shutdown part: `Running shutdown scripts...` (if any) → **`Windows is shutting down...`** ("Unsaved data is transferred to disk.")
   - Verbose-only extras (KB316243): `Stopping Windows File Protection...`, `Waiting for machine group policies to finish...`, and so on.
3. Restart: the same sequence. The machine then resets and goes to POST.
4. **Shutdown complete, without ACPI or APM power-off:** Win2K does have a final screen. GUIdebook has a 640x480
   capture titled "Shutdown complete in Windows 2000 Pro"
   (https://guidebookgallery.org/screenshots/shutdowncomplete). The Scary Logos fan wiki, as quoted in search results,
   describes the Win2K version as having an "empty header devoid of any text or button", and says the Restart button
   existed only on NT 3.1–4.0. My recollection **[UNVERIFIED]**: a box on the plain logon-desktop background with the
   msgina banner on top and the text `It is now safe to turn off your computer.` (a TechRepublic user remembers the same
   wording). Unlike Win9x/XP it is not orange text on black. XP's version is ntoskrnl BITMAP 3 (orange text on black);
   do not copy that for 2000. **Before implementing, open the GUIdebook capture to confirm the layout.**
5. With ACPI or APM power-off, the machine simply turns off after "Windows is shutting down..."

### 2.2 Status box layout **[UNVERIFIED]**
- Width = banner width: 413 px wide in the Pro dialogs, according to the tek-tips list of msgina bitmaps in section 3.
- Banner at the top, then the thin animated colour strip under it. The strip scrolls horizontally while the box is up.
- One line of text in MS Sans Serif 8 pt, left-aligned, on dialog grey RGB(212,208,200) `#D4D0C8` (the Win2K 3D-face
  colour). Title bar `Please wait...` in the Win2K active caption gradient: RGB(10,36,106) `#0A246A` → RGB(166,202,240) `#A6CAF0`.
- No buttons. The box is centred on the screen.

---

## 3. Where the bitmaps live

### 3.1 ntoskrnl.exe (and its variants)

Installed kernel: `%SystemRoot%\system32\ntoskrnl.exe` (usually `C:\WINNT\system32\ntoskrnl.exe`) [SRC TechNet cc976742].
On multiprocessor or PAE systems, Setup copies `ntkrnlmp.exe`, `ntkrnlpa.exe` or `ntkrpamp.exe`, and the active one is
installed as ntoskrnl.exe (the PAE kernel sits next to it as ntkrnlpa.exe) **[UNVERIFIED but standard]**.
A pristine copy usually sits in `%SystemRoot%\system32\dllcache\`.

BITMAP resources (type 2, language 1033 on US builds) **[SRC-hobby; consistent across virtualplastic, TechPowerUp, neowin and overclockers posts via search snippets]**:

| ID | Content | Notes |
|----|---------|-------|
| **1** | **Windows 2000 Professional boot screen**, 640x480, 4 bpp, RLE4 | "the normally used one" |
| 4 | Server-family boot screen, 640x480 | "#4 for server family" (virtualplastic) |
| 9 | "Windows Powered" boot screen (?), 640x480 | used by Server Appliance Kit builds; the label has a "?" in the source |
| 12 | Another server variant, 640x480 (probably Advanced Server or Datacenter) | |
| others (2, 3, 5–8, 10, 11, 13+) | small strips/overlays: probably rotation-bar strips per edition, and a 640x120 "Windows Powered" animated band (French forum snippet) | **[UNVERIFIED]**: list them with `wrestool -l` and look |

- How the kernel picks: by product type (`ProductType` WinNT vs ServerNT/LanmanNT) and suite (Advanced Server, Datacenter, Appliance). **[UNVERIFIED]**
- Do **not** use the XP resource map (ReactOS `ntoskrnl/include/resource.h`: 1 = boot screen, 2 = hibernate bar,
  3 = "safe to turn off" message, 4 = default bar, 8 = Pro bar, 10 = "Professional" text...). That map is for XP/2003
  (https://raw.githubusercontent.com/reactos/reactos/master/ntoskrnl/include/resource.h). In Win2K, IDs 4/9/12 are full screens.
- How boot-screen changers find them: Resource Hacker → `Bitmap` → `1` → `1033`, replaced with a 640x480 16-colour BMP (3dnews, virtualplastic, AnandTech batch-file thread
  https://forums.anandtech.com/threads/how-to-randomly-change-your-win2k-boot-logo-on-every-boot.734462 uses `ResHacker -modify ntoschk.exe, ntoschk.exe, X.bmp, bitmap, 1,`
  and `/kernel=ntoschk.exe` in boot.ini). BootXP (Win2K/XP) does the same.
- Progress-bar and rotation-bar geometry is **code constants, not resources** [SRC-hobby: BetaArchive, UserXP]. The importer cannot "extract" it. Measure it instead (section 7, step 6).

### 3.2 msgina.dll (logon, status and shutdown dialogs)
Location: `%SystemRoot%\system32\msgina.dll` (plus `dllcache\msgina.dll`). "These, including the animated bar, are contained in Msgina.dll" [SRC-hobby virtualplastic].

BITMAP IDs [SRC-hobby: tek-tips FAQ 6248 via search snippet https://www.tek-tips.com/faqs.cfm?fid=6248; ITPro/Windows IT Pro "Change the Windows Logon Screen"]:

| ID | Size | Depth | Meaning |
|----|------|-------|---------|
| **101** | 413x72 (one guide says 413x79) | 8 bpp (256 colours) | **Win2K Professional banner** (logon, status, shutdown dialogs). "Only Win2K Pro systems use this bitmap." |
| 107 | 413x88 | 8 bpp | another banner variant (probably a server edition or the larger "Welcome" banner) **[UNVERIFIED]** |
| 111 | 413x88 | 4 bpp | 16-colour fallback of 107 |
| 113 | 413x72 | 4 bpp | 16-colour fallback of 101 (for 16-colour displays) |
| 102–114 range | – | – | Server/Advanced Server banners ("for Server editions go to bitmaps 101–114"); one tek-tips user says **112** is the Win2K Server logon banner |
| ? (one of 102–106) | 413 x ~5 | – | **animated colour strip** under the banner **[UNVERIFIED ID]**: look for the very short, wide bitmap |

- The "Built on NT Technology" text: virtualplastic says it "is not part of bitmaps, but in string table 507". That
  page section covers XP's msgina, so for Win2K check whether the text is painted into bitmap 101. **[UNVERIFIED for 2000]**
- Status text strings ("Windows is shutting down..." and so on) are STRINGTABLE resources in msgina.dll/winlogon.exe.
  wrestool cannot decode string tables. Use `7z x msgina.dll .rsrc/string.txt`: 7-Zip writes string tables out as text.

### 3.3 NTLDR
Plain-text ASCII strings ("Starting Windows", F8 hint, boot menu text) are inside `C:\NTLDR` (hidden/system, root of the boot drive) and in `I386\NTLDR` on the CD (stored uncompressed) [SRC-hobby: Tom's Hardware thread; the "hex editor, stuck with text length" remark].

### 3.4 CD layout (compressed files)
- `I386\NTOSKRNL.EX_`, `NTKRNLMP.EX_`, `NTKRNLPA.EX_`, `NTKRPAMP.EX_`, `MSGINA.DL_`: single-file Microsoft CAB (`MSCF` magic) compressed files. `cabextract FILE.EX_` or `7z x FILE.EX_` unpacks them. **[UNVERIFIED that every file uses MSCF rather than SZDD]**. Check the first 4 bytes: `MSCF` means cabextract or 7z works. `SZDD` means use `msexpand` (from mscompress) or 7z.
- Some files may sit inside `I386\DRIVER.CAB` or an SP cab (`SP4.CAB` on slipstreamed media). Look there if they are missing.
- SP4 standalone installer `W2KSP4_EN.EXE` is a self-extractor. `7z x` or `cabextract` usually opens it; the payload is in `i386\new\` and `i386\update\`. **[UNVERIFIED]**
- NTLDR on the CD: `I386\NTLDR` (uncompressed).

### 3.5 Linux extraction tools (verified from source code)
- **icoutils `wrestool`**: `wrestool -l ntoskrnl.exe` lists resources. `wrestool -x -t 2 -n 1 -o boot1.bmp ntoskrnl.exe` extracts BITMAP 1.
  For type 2 without `--raw`, wrestool **prepends the 14-byte BITMAPFILEHEADER** itself. It computes the pixel offset as 14 + biSize + palette (`clr_used*4`, or 64 bytes for 4 bpp, 1024 bytes for 8 bpp) (icoutils 0.32.3 `wrestool/extract.c` `extract_bitmap_resource`, https://sources.debian.org/src/icoutils/0.32.3-4/wrestool/extract.c/).
  `-R/--raw` gives the bare DIB with no file header. Options: `-t/--type`, `-n/--name`, `-L/--language`, `-o/--output`, `-x`, `-l` (https://manpages.debian.org/testing/icoutils/wrestool.1.en.html).
- **7-Zip** (`7z x ntoskrnl.exe -oout .rsrc/BITMAP/*`): its PE handler also adds a BITMAPFILEHEADER. Caveat: it sets `bfOffBits = 14 + resource size − biSizeImage`, which is wrong if the resource has padding after the pixels. wrestool computes it more robustly (p7zip `CPP/7zip/Archive/PeHandler.cpp` `SetBitmapHeader`, https://sources.debian.org/src/p7zip/16.02%2Bdfsg-6/CPP/7zip/Archive/PeHandler.cpp/).
- **Header facts:** a bitmap resource is a BMP file without its 14-byte BITMAPFILEHEADER (Raymond Chen, "The format of bitmap resources", https://devblogs.microsoft.com/oldnewthing/20091211-00/?p=15693).
- **Python `pefile`:** walk `DIRECTORY_ENTRY_RESOURCE` → type 2 → id → lang, then build the header yourself. Safest option, no external binaries needed.
- **RLE4 decoding:** ImageMagick reads BI_RLE4/BI_RLE8 BMPs. Pillow reads RLE8 and gained **RLE4** in PR #6674, merged 2022-10-24, so probably Pillow ≥ 9.3.0 (https://github.com/python-pillow/Pillow/pull/6674). Require a recent Pillow or fall back to `magick`.

---

## 4. Existing open-source recreations
- **No Win2K Plymouth, GRUB or CSS boot/shutdown recreation found.** The GitHub API searched "windows 2000 plymouth", "win2k plymouth", "windows 2000 boot screen" and "windows 2000 grub theme"; GNOME-Look/KDE Store was searched too.
- Closest structural references:
  - grassmunk **Chicago95** includes `Plymouth/Chicago95/` (Win95-style script theme: `Chicago95.plymouth`, `.script`, `progress_bar.png`, `progress_box.png`, `box.png`, `entry.png`, `lock.png`, boot frames) https://github.com/grassmunk/Chicago95. Good template for a script-plugin theme with a password box.
  - nestoris **plymouth-theme-se98** (Win98 SE animation) https://github.com/nestoris/plymouth-theme-se98 (via https://store.kde.org/p/1876409).
  - WindozeXP Plymouth (XP loading screen) https://store.kde.org/p/1528591.
  - et0ndyy **Win2k** "Windows 2000 Professional XFCE Total Conversion" (GPL-3.0) https://github.com/et0ndyy/Win2k. The repo itself contains no Plymouth theme; its "toolkit" is an archive.org download (contents not checked, and it may contain Microsoft artwork).
  - ReactOS `ntoskrnl/inbv/bootanim.c`: a GPL reimplementation of NT's bootvid logic (fade-in, rotation bar, progress fill), XP-flavoured https://doxygen.reactos.org/dd/d88/bootanim_8c_source.html. Useful for the algorithm (palette fade 12 steps × 15 ms; fill = width × percent / 100).
- Avoid: the GitHub repos titled "Windows 2000 source code" are leaked Microsoft source. Do not use them as a reference (licensing and taint).

---

## 5. Implementation spec (Plymouth)

Legend as above. Coordinates are in the **640x480 source space**. Scale to the panel with integer nearest-neighbour
scaling and centre the result.

### 5.1 Global
- Target display: Pixelbook 2400x1600 (3:2). Scale ×3 → 1920x1440, centred with offset (240, 80). Fill the
  surrounding area with **palette[0] of bitmap 1** (the authentic border colour, see section 1.3). Use nearest-neighbour
  scaling only, no smoothing.
- Use the 16 colours **from the extracted palette**; never hard-code them. Fallback palette, if no import: standard
  VGA 16 colours **[UNVERIFIED for Win2K's custom palette]**.

### 5.2 Stage A: NTLDR text mode (optional; shown in Plymouth before the splash, ~1.5 s)
- 80x25 grid, 8x16 VGA font (8x16 cells → 640x400, shown at 640x480 with 9x16 or letterboxing; either is fine).
- Black background, text RGB(170,170,170).
- Row 22 **[UNVERIFIED]**: `Starting Windows . . .` (TechNet spelling; the real screen may show `Starting Windows...`. Take the exact string from the user's NTLDR if it is imported.)
- Row 23 **[UNVERIFIED]**: bar of CP437 0xDB blocks, filled left to right in 80 steps of 1.25 %. White RGB(255,255,255) **[UNVERIFIED]**.
- Row 24 **[UNVERIFIED]**: `For troubleshooting and advanced startup options for Windows 2000, press F8.` [wording SRC flylib]
- When full: clear to black, ~200 ms of black (the mode switch), then Stage B.

### 5.3 Stage B: kernel splash
- Draw `boot1.png` (imported BITMAP 1) full-frame.
- **Rotation band:** rows `[ROT_Y0, ROT_Y1)` of the bitmap (auto-detected, see 7.6, step 6) are scrolled horizontally
  with wrap-around, by **1 px every 60–80 ms [UNVERIFIED speed; ReactOS uses 60/80 ms]**, direction **left to right
  [UNVERIFIED]**. Implement it by cropping the band into `band.png` and drawing it twice at `x = offset` and
  `x = offset − 640`.
- **Progress fill:** rectangle at `(BAR_X, BAR_Y, BAR_W, BAR_H)` (auto-detected from the empty frame in bitmap 1, or
  set by hand). Fill colour = **palette[1]** [SRC-hobby virtualplastic]. Fill width = `BAR_W × p / 100`, left-aligned.
  `p` advances only through the quantised steps 0 → 5 → 10 → 20 → 25 → (2 % steps up to 75) → 80 → 85 → 90 → 100,
  driven by Plymouth's `boot_progress` mapped onto these steps.
- If calibration fails, placeholders **[UNVERIFIED guesses]**: band ≈ y 300–310, full width; bar ≈ x 170, y 370, w 300, h 10. Replace these with measured values.
- End: hold at 100 % for ~300 ms, then cut to Stage C.

### 5.4 Stage C: "Please wait..." status box (late boot; Plymouth message display)
- Background: solid `#3A6EA5` **[UNVERIFIED]** at native resolution.
- Box, centred: title bar 18 px, caption gradient `#0A246A → #A6CAF0`, caption text `Please wait...` in white bold Tahoma/MS Sans Serif 8 pt (Win2K uses Tahoma for captions **[UNVERIFIED]**).
- Body: `banner101.png` (413x72) at the top, then the animated strip (imported; 413 x ~5) scrolling, then one text line on `#D4D0C8`, black text, left padding ~11 px **[UNVERIFIED]**.
- Strings, boot: `Windows is starting up...` → `Preparing network connections...` → `Applying computer settings...` [SRC MS blog].

### 5.5 Shutdown (Plymouth shutdown/reboot mode)
- Same box as Stage C; strings in order: `Logging off...` → `Saving your settings...` → `Windows is shutting down...` [SRC MS blog].
- Optional final screen if the machine stays on: the box with `It is now safe to turn off your computer.` and no
  buttons **[layout UNVERIFIED; check the GUIdebook "shutdowncomplete/win2000pro.png" capture]**.
- No grey fade (that is XP behaviour).

### 5.6 Strings (exact where sourced)
| String | Status |
|--------|--------|
| `OS Loader V5.0` | [SRC TechNet] |
| `Starting Windows . . .` | [SRC TechNet] (spacing may differ on screen) |
| `For troubleshooting and advanced startup options for Windows 2000, press F8.` | [SRC flylib] |
| `Please wait...` (caption) | [SRC MS blog] |
| `Windows is starting up...`, `Preparing network connections...`, `Applying computer settings...`, `Running startup scripts...` | [SRC MS blog] |
| `Loading your personal settings...`, `Applying your personal settings...`, `Running logon scripts...` | [SRC MS blog] |
| `Running logoff scripts...`, `Closing network connections...`, `Logging off...`, `Saving your settings...` | [SRC MS blog] |
| `Running shutdown scripts...`, `Windows is shutting down...` | [SRC MS blog] |
| `Preparing to Standby...`, `Preparing to Hibernate...` | [SRC MS blog] |
| `It is now safe to turn off your computer.` | [SRC-hobby; TechRepublic recollection] |
| `Welcome to Windows`, `Press Ctrl-Alt-Delete to begin.` | **[UNVERIFIED]** |

---

## 6. Copyright note
Bitmaps, the logo, the wordmark and the strings' visual presentation are Microsoft artwork. The plan (an importer that
reads the user's own licensed files at install time, with nothing redistributed) is the right one. The theme package
should ship only original placeholder art (or a neutral fallback) plus the importer.

---

## 7. Importer recipe (input: user's Win2K ISO/CD or a `C:\WINNT` tree → output: PNGs + calibration JSON)

Dependencies: `cabextract` and/or `p7zip` (7z), `icoutils` (wrestool) **or** Python `pefile`, and Pillow ≥ 9.3 or ImageMagick 7.

1. **Locate the source**
   - ISO: `7z x -o"$W" win2k.iso I386/NTOSKRNL.EX_ I386/NTKRNLPA.EX_ I386/MSGINA.DL_ I386/NTLDR I386/DRIVER.CAB I386/SP*.CAB`.
     You can also loop-mount it (`mount -o loop,ro`), which needs root.
   - Installed tree: look for `WINNT/system32/ntoskrnl.exe`, `WINNT/system32/msgina.dll`,
     `WINNT/system32/dllcache/*` and `NTLDR` at the root, matching names case-insensitively (FAT/NTFS mounted on Linux
     may keep upper or lower case).
2. **Decompress `*.EX_` / `*.DL_`**: read 4 magic bytes. `MSCF` → `cabextract -d "$W/x" FILE` (or `7z x`). `SZDD` →
   `7z x` or `msexpand`. If not found in I386, search `DRIVER.CAB` and `SP*.CAB` with `cabextract -l`.
3. **Identify the edition and version (optional):** check the PE version resource (`7z l`, or `pefile` `FileInfo`) for
   `5.0.2195.xxxx`. SP4 = 5.0.2195.6717 or later **[UNVERIFIED build number for the SP4 kernel]**. Record it in the output JSON.
4. **Extract the bitmaps**
   ```sh
   wrestool -l -t 2 ntoskrnl.exe                       # inventory: list all BITMAP ids/sizes
   wrestool -x -t 2 -n 1 -o boot_pro.bmp ntoskrnl.exe   # Pro splash (also 4, 9, 12 if wanted)
   wrestool -l -t 2 msgina.dll
   wrestool -x -t 2 -n 101 -o banner_pro.bmp msgina.dll # Pro banner 413x72
   wrestool -x -t 2 -o msgina_bmp/ msgina.dll           # dump all, then pick the strip by shape (width 413, height <= 8)
   ```
   wrestool adds the BMP file header itself. If you use `--raw` or pefile, prepend
   `b'BM' + u32(14+len) + u32(0) + u32(14 + biSize + 4*ncolors)`, with ncolors = biClrUsed, or 2^bpp if that is 0 and bpp ≤ 8.
   Pick the language: prefer 1033, else take the first available.
5. **Convert to PNG, preserving the palette:**
   `magick boot_pro.bmp -define png:preserve-colormap=true boot_pro.png` or, in Pillow (≥ 9.3 for RLE4):
   `Image.open(p).save(out)`. That keeps mode "P" and the 16-entry palette. Also dump `palette.json` (16 RGB triples) for
   the theme to read palette[0] (border) and palette[1] (bar fill).
6. **Calibrate geometry from the bitmap** (since the coordinates are kernel constants):
   - *Rotation band:* find the run of consecutive full-width rows with high horizontal colour variance or many distinct
     palette indices compared with the rows around them (the gradient). Output ROT_Y0/ROT_Y1. Crop to `band.png`.
   - *Progress bar frame:* in the bottom third, look for an axis-aligned rectangle outline (a horizontal run ≥ 100 px of
     one index, with matching vertical edges). Output BAR_X/BAR_Y/BAR_W/BAR_H as the inner area.
   - If either detection fails, write `"calibrated": false` and let the user enter values with a preview tool. Compare
     against a reference capture (section 8).
7. **NTLDR strings (optional):** `strings -a NTLDR | grep -E "Starting Windows|press F8|Please select"`. Save the
   exact strings to `strings.json`.
8. **msgina strings (optional):** `7z x msgina.dll -o"$W/m" '.rsrc/string.txt'`, then grep for `shutting down`,
   `Please wait`, `safe to turn off`, `Ctrl-Alt-Delete`. Save them (they are localised, which is a nice bonus for non-English installs).
9. **Output layout:** `~/.local/share/paneless/win2k-assets/{boot_pro.png, band.png, banner_pro.png, strip.png, palette.json, geometry.json, strings.json, source.json}`. Then generate the Plymouth theme directory from templates and run `plymouth-set-default-theme -R <theme>` (root).
10. **Safety:** open the files read-only, extract into a fresh temp dir, never run anything from the ISO, and validate
    the PE and BMP headers before decoding (dimension limits: 640x480 for the splash, ≤ 1024 px wide for banners).

---

## 8. Lossless asset sources (reference only; listed, not downloaded)

These are third-party screenshots of Microsoft artwork. Use them only for local calibration or visual comparison, not
for redistribution. Dimensions come from each page's HTML attributes, and no file was opened.

| What | Page URL | Direct file URL | Size / format | Raw extract or screenshot? |
|------|----------|-----------------|---------------|---------------------------|
| Boot splash (Pro), possibly mid-boot | http://toastytech.com/guis/w2k.html ("Windows 2000 booting up.") | http://toastytech.com/guis/w2kboot.png | 640x480 PNG, 17,778 bytes (HTTP HEAD) | Screenshot, but full-resolution and lossless. The small file size fits a 16-colour image. May show a partly filled bar. **Best calibration reference found** |
| Welcome splash (Pro) | https://guidebookgallery.org/screenshots/splash | https://guidebookgallery.org/pics/gui/startupshutdown/splash/win2000pro.png | 640x480 PNG | Screenshot. Probably the kernel boot splash; confirm. GUIdebook says the capture "has an extra border", which its page removes with JS (check whether the PNG itself has the border) |
| Logon (Pro) | https://guidebookgallery.org/screenshots/login | https://guidebookgallery.org/pics/gui/startupshutdown/login/win2000pro.png | 800x600 PNG | Screenshot (logon dialog with banner 101) |
| Logon (Pro), Toastytech | http://toastytech.com/guis/w2k.html | http://toastytech.com/guis/w2klogon.png | 640x480 PNG | Screenshot |
| Log Off dialog (Pro) | https://guidebookgallery.org/screenshots/logout | https://guidebookgallery.org/pics/gui/startupshutdown/logout/win2000pro.png | 288x123 PNG | Window capture |
| Shut Down Windows dialog (Pro) | https://guidebookgallery.org/screenshots/shutdownwindow | https://guidebookgallery.org/pics/gui/startupshutdown/shutdownwindow/win2000pro.png | 417x269 PNG | Window capture (contains banner 101 at 1:1) |
| "Shutting down" status (Pro) | https://guidebookgallery.org/screenshots/shuttingdown | https://guidebookgallery.org/pics/gui/startupshutdown/shuttingdown/win2000pro.png | 800x600 PNG | Full-screen capture: the "Please wait... / Windows is shutting down..." box with banner and strip on the logon background |
| Shutdown complete (Pro) | https://guidebookgallery.org/screenshots/shutdowncomplete | https://guidebookgallery.org/pics/gui/startupshutdown/shutdowncomplete/win2000pro.png | 640x480 PNG | Full-screen capture of the "safe to turn off" screen. **Use it to settle section 2.1 item 4** |
| Advanced Server equivalents | same GUIdebook pages | `.../win2000advserv.png` (splash, shuttingdown, shutdowncomplete, shutdownwindow); login `.../login/win2000advserv-1-1.png` | same sizes | Screenshots |
| NTLDR "Starting Windows" | – | **none found as a lossless capture** | – | Recreate from text (section 5.2) |
| Raw ntoskrnl BITMAP 1 / bar / msgina strip extracts | – | **none found hosted**; the forum threads that might attach them (TechPowerUp, neowin, BetaArchive) blocked automated access | – | Use the importer on the user's own files |

Reference videos. I could not watch them, so these are titles and durations from a YouTube search listing only, and
**no timestamps are verified**:
- "Windows 2000 Startup and Shutdown with screen": https://www.youtube.com/watch?v=Tda2zEweqUI
- "windows 2000 startup and shutdown": https://www.youtube.com/watch?v=ynlUfnQcELM
- "Windows 2000 Booting Up" (3:15): https://www.youtube.com/watch?v=rrXG0NR6sLU
- "Windows 2000 Bootup" (1:23): https://www.youtube.com/watch?v=2vijK7MK1Wg
- "windows 2000 boot screen" (0:36): https://www.youtube.com/watch?v=Nm3WA0O7ikU
- "Booting Windows 2000 off a WDC 36400" (2:20, real hardware): https://www.youtube.com/watch?v=_O3O8I1ShH8
- "I Booted Up Windows 2000 on my REAL PC From 2000" (9:45): https://www.youtube.com/watch?v=SypPGvEqJLQ
- "How do you replace the boot screen in every (old) version of Windows?" (1:12:31; likely covers ntoskrnl resource editing for 2000): https://www.youtube.com/watch?v=8RzeRnnz8Og
- Avoid "New Windows 2000 Boot Screen" (fRYE6OlRXuM): it is a custom screen.

To get timing: step through a real-hardware video frame by frame and note (a) how long the NTLDR bar takes, (b) the
rotation band speed in px/s at 640 width, (c) when the progress bar jumps.

---

## 9. Open items to verify (in priority order)
1. Rotation-band rows, scroll direction and speed; progress-bar rectangle. Measure from the imported bitmap 1 plus `w2kboot.png` or a video.
2. The shutdown-complete screen's layout (GUIdebook capture).
3. Which msgina bitmap ID is the animated strip, and whether "Built on NT Technology" is inside bitmap 101 on Win2K.
4. NTLDR exact strings and rows (take them from the user's NTLDR).
5. Which ntoskrnl ID (4/9/12) maps to Server, Advanced Server and Datacenter (only needed if server variants are supported).
6. Logon desktop colour and the `Welcome to Windows` dialog wording.
