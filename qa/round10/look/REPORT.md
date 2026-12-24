# look, round 10: how close the screens are

Measured in final16 (release 5) and again with my patches, same window size and state as the reference where that was possible, every pixel compared, nothing masked.
`TABLE.tsv` has one row per window, `compare/<window>.png` shows ours, the real one and the difference. Reproduce: `bash tools/meas.sh PAIRS ours REGEX LINES`.

## Result: 82 windows and pages
| Verdict | Number |
|---|---|
| pixel-equal (0 px): Start menu, Date/Time > Time Zone, Regional > Numbers, Accessibility > Display and > Mouse, Display > Screen Saver | 6 |
| equal apart from contents or state (names, numbers, caret, slider, focus line; at most 4 single pixels beside that) | 20 |
| equal apart from a control that is greyed in only one of the two | 9 |
| something is still drawn differently (often a few pixels) | 31 |
| the reference cannot be compared 1:1 (German, Japanese, Windows Me, pre-release, scaled, another page or state) | 16 |

The verdicts "contents" were given after looking at every differing spot. Doing that at the end showed that some notes of mine were wrong (Hardware pages, Task Manager, a title in
two lines, a bold title): these were real faults and are fixed.

## Fixed (px different in release 5 -> now)
- Control Panel sheets: Mouse Buttons 8281 -> 190, Keyboard Speed 8550 -> 206, Numbers 5585 -> 0, Currency 4956 -> 57, Time 5173 -> 64, Time Zone 36336 -> 0,
  Date & Time 6174 -> 128 (new clock face and hands), Appearance 23470 -> 505, Screen Saver 12593 -> 0, Accessibility Display and Mouse 4287 and 4168 -> 0.
- Font of the dialogs (the "7" was wrong), check boxes, radio buttons, tabs, buttons, scroll buttons, sunken frames, titles 1 px off.
- Run 7268 -> 26, Open 17345 -> 229, Font 16935 -> 2414, Recycle Bin 13626 -> 42, My Computer 16149 -> 2261, Start menu 588 -> 0, Getting Started 18635 -> 1064,
  About Windows 12213 -> 886, Media Player 1936 -> 173, WordPad 7958 -> 1039 (ruler and its markers).
- Task Manager: Applications 12108 -> 4254, Processes 14922 -> 11129, Performance 32217 -> 6280; what is left is contents.
- Consoles: Services, System Information, Device Manager, Registry Editor about half or less, service Properties 188156 -> 27456.
- Default arrow and help pointer: the 12x21 arrow of Windows 2000, ours was the one of Windows 95.

## The ten largest differences left (without contents)
1. Help start page: three photographs missing, texts 1 to 2 px off, tab letters not underlined.
2. Local Area Connection Properties: 14 px less high than the original, rows 20 instead of 17 px.
3. System Information: seven toolbar buttons (area consoles builds them), rows 2 px off.
4. Color: the steps of the colour field lie in other columns.
5. Add Printer Wizard: another picture at the left.
6. Mouse > Pointers: moving pointers instead of still ones (a decision).
7. Calculator and Sound Recorder: Maximize must be greyed (marco).
8. Regional Options > General: language list with 20 px rows and grey ticked boxes instead of 17 px and black ones.
9. Services: black sort arrow, a scroll bar at the bottom that the original does not need; Registry Editor: column widths.
10. Search: results heading 1 px lower, icons; Power > UPS: picture is a button in the original.

## No real picture
- None found: Alt+Tab box, Quick Launch tooltip, taskbar right-click menu, Scanners and Cameras, Narrator, Display > Background.
- Only a foreign, scaled, pre-release or Windows Me one: Event Viewer (Japanese), Disk Defragmenter, Paint and the open Shut Down list (German), Performance (pre-release),
  Add/Remove Programs (scaled), Minesweeper, Solitaire, FreeCell (Windows Me). Word and Excel: real, but in other sizes and with other toolbars.
- The Resource Kit's pictures use the Windows Classic colours; I changed those exact colours to Windows Standard (`tools/regrey.py`), so colours there prove nothing.

## Not done, not checked
- Internet Explorer and TCP/IP Properties have a real picture but were not captured. Device properties, Network Connection Wizard pages, printer Properties, Customize Folder: not measured.
- 1x: every changed window. 2x: 31 windows earlier, the later changes in `screenshots/2x-late-fixes*.png`. All five areas merged together ran at 2x once, before my last corrections;
  since then only: patches apply, files parse.
- The very last change (spaces in the bold Search title, 1 px each) was worked out from measured columns, not captured again; `compare/search.png` shows the state before it.
- Checks: all 11 patches apply on the current tree and give exactly `rootfs/`; `patches-after-others/` applies after consoles, programs, shell and system without a failed hunk.
- The font list shows C059, D050000L and BigBlue TerminalPlus, which Windows 2000 does not have: to be filtered in `accessories2`.
