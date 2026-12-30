#!/usr/bin/env python3
"""make-media.py: writes ie5/skin/media.css (film and sound on web pages with the controls of Windows Media Player 6.4) and the small pictures of
ie5/skin/ask (what a page asks for: microphone, camera ...). Button pictures: accessories2 mplayer2/*.png; slider, volume wedge and hand grips are the
ones accessories mplayer2.py draws (draw_seek, draw_ctrl). Everything is SVG inside the sheet, so a colour scheme recolours it (schemes/apply).
Run it after a change of those; the results go into both copies (oesweep/rootfs and rootfs)."""
import os, shutil
from PIL import Image
P = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ART = P + "/accessories2/rootfs/usr/share/paneless-accessories/mplayer2/"
FACE, HI, SH, BL = "#d4d0c8", "#ffffff", "#808080", "#000000"

def svg(px, w, h):
    """px: {(x, y): colour} -> url() with one path for each colour, in runs"""
    by = {}
    for y in range(h):
        x = 0
        while x < w:
            c = px.get((x, y)); n = 1
            while c and px.get((x + n, y)) == c and x + n < w: n += 1
            if c: by.setdefault(c, []).append(f"M{x} {y}h{n}v1h-{n}z")
            x += n
    body = "".join(f"<path fill='%23{c[1:]}' d='{''.join(d)}'/>" for c, d in by.items())
    return f"url(\"data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' shape-rendering='crispEdges'>{body}</svg>\")"
def cell(name, i):
    im = Image.open(ART + name).convert("RGBA").crop((20 * i, 0, 20 * i + 20, 20))
    return {(x, y): "#%02x%02x%02x" % im.getpixel((x, y))[:3] for x in range(20) for y in range(20) if im.getpixel((x, y))[3] > 127}
def rects(*r):
    px = {}
    for x, y, w, h, c in r:
        for i in range(w):
            for j in range(h): px[x + i, y + j] = c
    return px
def rows(x, y, *lines):
    return {(x + i, y + j): BL for j, l in enumerate(lines) for i, c in enumerate(l) if c == "#"}

seek = {}
for r in ((0, 0, 13, 15, FACE), (0, 0, 11, 1, HI), (0, 0, 1, 14, HI), (11, 1, 1, 13, SH), (0, 13, 12, 1, SH), (12, 0, 1, 15, BL), (0, 14, 13, 1, BL),
          (2, 3, 8, 1, SH), (2, 4, 8, 1, HI), (2, 10, 8, 1, HI), (2, 3, 1, 8, SH), (5, 5, 1, 5, SH), (6, 4, 1, 1, BL), (6, 10, 1, 1, BL)): seek.update(rects(r))
vol = rects((0, 0, 10, 21, FACE), (0, 0, 8, 1, HI), (0, 0, 1, 19, HI), (8, 1, 1, 19, SH), (0, 19, 9, 1, SH), (9, 0, 1, 21, BL), (0, 20, 10, 1, BL))
wedge = rects((0, 17, 49, 1, HI), (48, 4, 1, 14, HI), (1, 17, 1, 1, SH))
for i in range(47): wedge[2 + i, 16 - int((i + .3) * .293)] = SH
# not in Media Player 6.4's row of buttons: the title bar's Maximize and Restore pictures for full screen, "cc" for the captions
full = rows(5, 5, "#########", "#########", *["#       #"] * 6, "#########")
back = rows(5, 5, "  ######", "  ######", "  #    #", "######  #"[:8], "###### #", "#    ###", "#    #", "#    #", "######")
cc = rows(3, 5, "##############", "#            #", "#  ##   ##   #", "# #  # #  #  #", "# #    #     #", "# #    #     #", "# #  # #  #  #", "#  ##   ##   #", "#            #", "##############")
check = rows(5, 5, "      #", "     ##", "#   ###", "## ### ", "#####  ", " ###   ", "  #    ")
I = dict(play=cell("buttons.png", 0), pause=cell("buttons.png", 1), on=cell("speaker.png", 0), off=cell("speaker.png", 1), none=cell("speaker.png", 2), full=full, back=back, cc=cc)
im = Image.open(P + "/rootfs/usr/share/paneless/oe/skin/art/mb-error.png").convert("RGBA")
ERR = {(x, y): "#%02x%02x%02x" % im.getpixel((x, y))[:3] for x in range(32) for y in range(32) if im.getpixel((x, y))[3] > 127}
U = {k: svg(v, 20, 20) for k, v in I.items()}
C = ".videocontrols[localedir] > #controlsContainer"      # Firefox's own controls: a page cannot be meant by accident
B = C + " #controlBar"
FONT = 'font: 11px "PANELESS Tahoma 11", Tahoma, sans-serif !important; font-size-adjust: none !important;'
RAISED = f"border-color: {HI} {SH} {SH} {HI} !important;"; SUNKEN = f"border-color: {SH} {HI} {HI} {SH} !important;"
css = f'''/* PANELESS: film and sound on web pages with the controls of Windows Media Player 6.4, the one of Windows 2000 (made by oesweep/tools/make-media.py).
 * A user sheet, the only kind that reaches Firefox's own controls. Buttons, keys, captions, errors and full screen stay Firefox's: this is only
 * how they look. The bar is 40px high because videocontrols.js counts with that: the slider above, the buttons below, as in Media Player. */
@namespace url("http://www.w3.org/1999/xhtml");
{C} {{ color: {BL} !important; --control-focus-outline: 1px dotted {BL} !important; --control-focus-outline-offset: -3px !important; }}
/* how much room each part needs, read by videocontrols.js */
{B} {{ --playButton-width: 24px !important; --muteButton-width: 24px !important; --closedCaptionButton-width: 24px !important; --fullscreenButton-width: 24px !important; --scrubberStack-width: 24px !important; --volumeStack-width: 56px !important; --positionDurationBox-width: 40px !important; --durationSpan-width: 36px !important; --positionDurationBox-width-long: 58px !important; --durationSpan-width-long: 52px !important; }}
{B}:not([size="hidden"]) {{ display: flex !important; flex-flow: row wrap !important; align-content: center !important; align-items: center !important; justify-content: flex-start !important; gap: 0 !important; padding: 0 4px !important; background: {FACE} !important; {FONT} }}
{B} > #scrubberStack:not([hidden]) {{ order: -1 !important; flex: 0 0 100% !important; min-width: 0 !important; height: 16px !important; margin: 0 !important; }}
{B} > #controlBarSpacer {{ display: block !important; order: 3 !important; flex: 1 1 0 !important; }}
{B} > #playButton {{ order: 1 !important; }} {B} > #positionDurationBox {{ order: 2 !important; }} {B} > #muteButton {{ order: 4 !important; }} {B} > #volumeStack {{ order: 5 !important; }} {B} > #closedCaptionButton {{ order: 6 !important; }} {B} > #fullscreenButton {{ order: 7 !important; }}
/* a sound with less height than Firefox's 40px, and a bar of the play button alone: one row */
{B}[style*="height"]:not([style*="height: 40px"]) {{ flex-wrap: nowrap !important; }} {B}[style*="height"]:not([style*="height: 40px"]) > #scrubberStack:not([hidden]) {{ order: 2 !important; flex: 1 1 24px !important; margin: 0 4px !important; }}
{B}[style*="height"]:not([style*="height: 40px"]) > #controlBarSpacer {{ display: none !important; }} {B}[style*="height"]:not([style*="height: 40px"]):has(> #scrubberStack[hidden]) > #controlBarSpacer {{ display: block !important; }}
/* buttons: flat, raised under the pointer, pushed in when held */
{B} > .button {{ appearance: none !important; box-sizing: border-box !important; flex: none !important; width: 22px !important; height: 22px !important; min-width: 22px !important; min-height: 22px !important; margin: 0 1px !important; padding: 0 !important; border: 1px solid transparent !important; border-image: none !important; border-radius: 0 !important; background: none center / 20px 20px no-repeat !important; box-shadow: none !important; }}
{B} > .button[hidden] {{ display: none !important; }}
{B} > .button:enabled:hover {{ {RAISED} }} {B} > .button:enabled:hover:active {{ {SUNKEN} background-position: 1px 1px !important; }}
{B} > #playButton {{ background-image: {U["pause"]} !important; }} {B} > #playButton[paused] {{ background-image: {U["play"]} !important; }}
{B} > #muteButton {{ background-image: {U["on"]} !important; }} {B} > #muteButton[muted] {{ background-image: {U["off"]} !important; }} {B} > #muteButton[noAudio] {{ background-image: {U["none"]} !important; border-color: transparent !important; }}
{B} > #closedCaptionButton {{ background-image: {U["cc"]} !important; }} {B} > #closedCaptionButton[enabled] {{ {SUNKEN} background-color: rgb(255 255 255 / .5) !important; }}
{B} > #fullscreenButton {{ background-image: {U["full"]} !important; }} {B} > #fullscreenButton[fullscreened] {{ background-image: {U["back"]} !important; }}
/* the slider: a sunken channel; what has been loaded already is lighter */
{B} .progressStack {{ box-sizing: border-box !important; height: 7px !important; border: 1px solid !important; {SUNKEN} background: {FACE} !important; }}
{B} #bufferBar {{ appearance: none !important; border: 0 !important; border-radius: 0 !important; background: none !important; }} {B} #bufferBar::-moz-progress-bar {{ border-radius: 0 !important; background: rgb(255 255 255 / .5) !important; }}
{B} #progressBar {{ display: none !important; }}
{B} :is(#scrubber, #volumeControl) {{ appearance: none !important; box-sizing: border-box !important; border-radius: 0 !important; background: none !important; margin: 0 !important; padding: 0 !important; }}
{B} :is(#scrubber, #volumeControl)::-moz-range-track, {B} :is(#scrubber, #volumeControl)::-moz-range-progress {{ height: 0 !important; border: 0 !important; background: none !important; }}
{B} #scrubber::-moz-range-thumb {{ box-sizing: border-box !important; width: 13px !important; height: 15px !important; border: 0 !important; border-radius: 0 !important; filter: none !important; background: {svg(seek, 13, 15)} center / 13px 15px no-repeat !important; }}
{B} > #volumeStack {{ flex: none !important; width: 49px !important; min-width: 49px !important; max-width: 49px !important; height: 22px !important; margin: 0 3px !important; background: {svg(wedge, 49, 18)} 0 2px / 49px 18px no-repeat !important; }}
{B} > :is(#volumeStack[hidden], #muteButton[noAudio] + #volumeStack) {{ display: none !important; }}
{B} #volumeControl::-moz-range-thumb {{ box-sizing: border-box !important; width: 10px !important; height: 21px !important; border: 0 !important; border-radius: 0 !important; filter: none !important; background: {svg(vol, 10, 21)} center / 10px 21px no-repeat !important; }}
/* the time, white on black as in Media Player's status line */
{B} > #positionDurationBox:not([hidden]) {{ box-sizing: border-box !important; height: 17px !important; margin: 0 3px !important; padding: 0 4px !important; border: 1px solid !important; {SUNKEN} background: #000 !important; color: #fff !important; line-height: 15px !important; {FONT} }} {B} #durationSpan {{ color: #fff !important; font: inherit !important; }}
/* the captions: a Windows 2000 menu */
{C} #textTrackListContainer {{ bottom: 40px !important; inset-inline-end: 4px !important; }}
{C} #textTrackList {{ padding: 1px !important; border: 1px solid !important; border-color: {FACE} #404040 #404040 {FACE} !important; border-radius: 0 !important; background: {FACE} !important; box-shadow: inset 1px 1px 0 {HI}, inset -1px -1px 0 {SH} !important; opacity: 1 !important; scrollbar-width: auto !important; }}
{C} #textTrackList > .textTrackItem {{ appearance: none !important; box-sizing: border-box !important; height: 17px !important; min-height: 17px !important; margin: 0 !important; padding: 0 18px 0 20px !important; border: 0 !important; border-image: none !important; border-radius: 0 !important; background: none 2px center / 16px 16px no-repeat !important; color: {BL} !important; line-height: 17px !important; outline: none !important; {FONT} }}
{C} #textTrackList > .textTrackItem[aria-checked="true"] {{ background-image: {svg(check, 17, 17)} !important; }}
{C} #textTrackList > .textTrackItem:is(:hover, :focus-visible) {{ background-color: #0a246a !important; color: #ffffff !important; }}
{C} #textTrackList > .textTrackItem[aria-checked="true"]:is(:hover, :focus-visible) {{ background-image: {svg({k: HI for k in check}, 17, 17)} !important; }}
/* Media Player has no button in the picture; a click on the picture starts and stops it (videocontrols.js). Only a film too small for the bar keeps one. */
{C} #clickToPlay {{ appearance: none !important; box-sizing: border-box !important; top: 0 !important; min-width: 26px !important; min-height: 26px !important; width: 26px !important; height: 26px !important; border: 1px solid !important; border-color: {FACE} #404040 #404040 {FACE} !important; border-image: none !important; border-radius: 0 !important; background: {FACE} {U["play"]} center / 20px 20px no-repeat !important; box-shadow: inset 1px 1px 0 {HI}, inset -1px -1px 0 {SH} !important; }}
{C} .controlsSpacerStack:has(~ #controlBar:not([size="hidden"])) > #clickToPlay {{ display: none !important; }}
/* the button "Pop out this video" that Firefox lays over every film; the command stays in the film's right-click menu */
{C} .controlsOverlay > #pictureInPictureToggle {{ display: none !important; }}
/* loading and errors: white words on black */
{C} #statusOverlay:not([hidden]) {{ background: #000 !important; color: #fff !important; }} {C} #statusOverlay:has(> #statusIcon[type="throbber"]):not([hidden]) {{ background: none !important; }}
{C} #statusOverlay > #statusIcon {{ width: auto !important; min-width: 0 !important; height: auto !important; min-height: 0 !important; margin: 0 0 6px !important; background: none !important; }}
{C} #statusOverlay > #statusIcon[type="throbber"]::before {{ content: "Buffering..."; display: block; padding: 1px 6px; background: #000; color: #fff; {FONT} }}
{C} #statusOverlay > #statusIcon[type="error"] {{ width: 32px !important; height: 32px !important; background: {svg(ERR, 32, 32)} center / 32px 32px no-repeat !important; }}
{C} .statusLabel {{ {FONT} line-height: 13px !important; }}
'''
# what a page asks for: 16px pictures of Windows 2000 for the Address bar and the lists of devices
ICO = P + "/icons/theme/Win2K/"
ASK = dict(microphone="devices/audio-input-microphone", camera="devices/camera-web", screen="devices/../apps/video-display", speaker="devices/audio-speakers", sound="devices/audio-card",
           disk="devices/drive-harddisk", modem="devices/modem", network="devices/network-wired", world="apps/preferences-desktop-locale", key="actions/system-lock-screen", program="apps/system-software-install", question="status/dialog-question", info="status/dialog-information")
for r in ("/oesweep/rootfs", "/rootfs"):
    d = P + r + "/usr/share/paneless/ie5/skin/"; os.makedirs(d + "ask", exist_ok=True)
    open(d + "media.css", "w").write(css)
    for n, f in ASK.items():
        for s, t in (("16x16", ".png"), ("16x16@2", "@2.png")): shutil.copyfile(ICO + s + "/" + os.path.normpath(f) + ".png", d + "ask/" + n + t)
