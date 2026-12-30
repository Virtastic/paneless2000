"""Paint - a replica of Windows 2000 mspaint.exe in GTK3.

Tool box with the 16 tools in two columns and the tool-options box, colour box
with mspaint's 28 default colours, grey work area with resize handles, status
bar with cursor/selection size, and the File/Edit/View/Image/Colors/Help menus.
Images are opened/saved through GdkPixbuf (BMP, PNG, JPEG, GIF, TIFF...).
"""
import json
import math
import os
import random
import struct
import sys

import cairo

from .common import (Gtk, Gdk, GLib, MenuBuilder, about, help_topics, app_window, message, load_ini, save_ini, FACE,
                     WHITE, BLACK, TEXT, SHADOW, DKSHADOW, HILIGHT, fill, raised, sunken, thin_sunken, pushed, draw_text, rgb,
                     edge)
import paneless_a11y as a11y
from .res import surface, blit, dialog, w2kdlg, SHARE
from . import filetools

gi_pixbuf = None
try:
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf as gi_pixbuf  # noqa: F811
except Exception:  # pragma: no cover
    pass

ICON = "org.xfce.ristretto"   # Win2K theme: image-viewer / ristretto = mspaint.exe 2 (Paint)
APPNAME = "Paint"

PALETTE = [
    "000000", "808080", "800000", "808000", "008000", "008080", "000080", "800080", "808040", "004040",
    "0080FF", "004080", "4000FF", "804000",
    "FFFFFF", "C0C0C0", "FF0000", "FFFF00", "00FF00", "00FFFF", "0000FF", "FF00FF", "FFFF80", "00FF80",
    "80FFFF", "8080FF", "FF0080", "FF8040",
]
TOOLS = ["freesel", "select", "eraser", "fill", "pick", "zoom", "pencil", "brush", "airbrush", "text",
         "line", "curve", "rect", "polygon", "ellipse", "roundrect"]
TIPS = {"freesel": "Free-Form Select", "select": "Select", "eraser": "Eraser/Color Eraser",
        "fill": "Fill With Color", "pick": "Pick Color", "zoom": "Magnifier", "pencil": "Pencil",
        "brush": "Brush", "airbrush": "Airbrush", "text": "Text", "line": "Line", "curve": "Curve",
        "rect": "Rectangle", "polygon": "Polygon", "ellipse": "Ellipse", "roundrect": "Rounded Rectangle"}
STATUS_HELP = "For Help, click Help Topics on the Help Menu."
NAVY = (0, 0, 0.5)
SEL_BG = (10 / 255, 36 / 255, 106 / 255)      # COLOR_HIGHLIGHT
# menu command -> string table entry shown in the status bar while the item is highlighted
HELP = {"New": 57600, "Open...": 57601, "Save": 57603, "Save As...": 57604, "Print Preview": 57609,
        "Page Setup...": 57605, "Print...": 57607, "Send...": 37662, "Set As Wallpaper (Tiled)": 57677,
        "Set As Wallpaper (Centered)": 57675, "Exit": 57665, "Undo": 57643, "Repeat": 57644, "Cut": 57635, "Copy": 57634,
        "Paste": 57637, "Clear Selection": 57632, "Select All": 57642, "Copy To...": 37663, "Paste From...": 37664,
        "Tool Box": 59415, "Color Box": 59416, "Status Bar": 59393, "Text Toolbar": 37678, "Normal Size": 37670,
        "Large Size": 37671, "Custom...": 37672, "Show Grid": 37677, "Show Thumbnail": 37676, "View Bitmap": 37673,
        "Flip/Rotate...": 37680, "Stretch/Skew...": 37681, "Invert Colors": 37682, "Attributes...": 37683,
        "Clear Image": 37684, "Draw Opaque": 6868, "Edit Colors...": 6869, "Help Topics": 57670, "About Paint": 57664}
CURSOR = {"freesel": "cross", "select": "cross", "fill": "fill", "pick": "pick", "zoom": "zoom", "pencil": "pencil",
          "brush": "cross", "airbrush": "airbrush", "text": "cross", "line": "cross", "curve": "cross", "rect": "cross",
          "polygon": "cross", "ellipse": "cross", "roundrect": "cross"}

# 16x16 tool glyphs ('#' black, 'g' grey, 'w' white, 'r' red, 'b' blue, 'y' yellow)
G = {
    "freesel": ["", "  # # # #", " #       #", "#         #", "           #", "#         #", "         #",
                " #     #", "    # #", "   #", "    #", "   #", "    #"],
    "select": ["", "", " # # # # # # #", "", " #           #", "", " #           #", "", " #           #", "",
               " #           #", "", " # # # # # # #"],
    "eraser": ["", "", "", "      ########", "     #wwwwww##", "    #wwwwww#y#", "   #wwwwww#yy#",
               "  ########yyy#", "  #wwwwww#yy#", "  #wwwwww#y#", "  #wwwwww##", "  ########"],
    "fill": ["", "      #", "     #w#", "    #www#", "   #wwwww#", "  #wwwwwww#b", "   #wwwww#bbb",
             "    #www# bbb", "     #w#  bbb", "      #    b", "", ""],
    "pick": ["", "            ##", "           ####", "          #####", "         ####", "        ###",
             "       #w#", "      #w#", "     #w#", "    #w#", "   #w#", "   ##", "  #"],
    "zoom": ["", "     ####", "    #wwww#", "   #ww  ww#", "   #w    w#", "   #w    w#", "   #ww  ww#",
             "    #wwww#", "     ####", "        ##", "         ##", "          ##", "           ##"],
    "pencil": ["", "            #", "           #y#", "          #yy#", "         #yy#", "        #yy#",
               "       #yy#", "      #yy#", "     #yy#", "    #yy#", "    ##y#", "    ###", "    #"],
    "brush": ["", "           ##", "          ###", "         ###", "        ###", "       ###", "      ##",
              "     g#", "    ggg", "   gggg", "   ggg", "  ##", ""],
    "airbrush": ["", "    #", "   ###", "   #w#  b b", "   #w#   b b", "  #####  b", "  #ggg# b b",
                 "  #ggg#  b", "  #ggg#", "  #ggg#", "  #ggg#", "  #####"],
    "text": ["", "", "", "      ##", "      ##", "     ####", "     # ##", "    #  ##", "    #####",
             "   #    ##", "   #    ##", "  ###  ####"],
    "line": ["", "", "  #", "   #", "    #", "     #", "      #", "       #", "        #", "         #",
             "          #", "           #", "            #"],
    "curve": ["", "", "", "  ##", "    #", "     #", "      #", "      #", "       #", "        #",
              "         #", "          ##", ""],
    "rect": ["", "", "", "  ############", "  #          #", "  #          #", "  #          #",
             "  #          #", "  #          #", "  #          #", "  ############"],
    "polygon": ["", "", "", "     ####", "    #    ###", "   #       #", "  #       #", "  #        #",
                "   #        #", "   #####    #", "        #####"],
    "ellipse": ["", "", "", "     ######", "   ##      ##", "  #          #", "  #          #",
                "  #          #", "   ##      ##", "     ######"],
    "roundrect": ["", "", "", "   ##########", "  #          #", "  #          #", "  #          #",
                  "  #          #", "  #          #", "  #          #", "   ##########"],
}
GCOL = {"#": (0, 0, 0), "g": (0.5, 0.5, 0.5), "w": (1, 1, 1), "r": (1, 0, 0), "b": (0, 0, 1), "y": (1, 1, 0)}


def glyph(cr, x, y, rows):
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch in GCOL:
                cr.set_source_rgb(*GCOL[ch])
                cr.rectangle(x + c, y + r, 1, 1)
                cr.fill()


class Paint:
    def __init__(self, path=None):
        self.fg = rgb("000000")
        self.bg = rgb("FFFFFF")
        self.palette = [rgb(c) for c in PALETTE]
        self.tool = "pencil"
        self.prev_tool = "pencil"
        self.zoom = 1
        self.opaque = True
        self.line_w = 1
        self.brush = ("round", 3)
        self.air = 9
        self.erase_sz = 8
        self.fillmode = 0           # 0 outline, 1 outline+fill, 2 fill
        self.sel = None             # (x, y, w, h)
        self.float = None           # floating selection surface
        self.drag = None
        self.poly = []
        self.curve = None
        self.undo_stack = []
        self.redo_stack = []
        self.path = None
        self.dirty = False
        self.cursor = None
        self.lasso = None           # outline of a free-form selection
        self.mono = False
        self.textbox = None         # text being typed
        self.fontbar = None
        self.fontbar_on = True
        self.thumb = None
        self.ini = load_ini("mspaint")
        self.font = ["Arial", 12, False, False, False]

        self.win = app_window("untitled - Paint", ICON, resizable=True)
        filetools.restore_place(self.win, self.ini["mspaint"], 640, 480)
        self.win.connect("delete-event", self.on_close)
        self.win.connect("key-press-event", self.on_key)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.win.add(vb)
        self.vb = vb
        filetools.accept_files(self.win, lambda p: self.confirm_save() and self.load(p))
        mb = MenuBuilder(self.win)
        self.mb = mb
        bar = mb.build([
            ("_File", [("_New", "<Control>n", self.new), ("_Open...", "<Control>o", self.open),
                       ("_Save", "<Control>s", self.save), ("Save _As...", None, self.save_as), "-",
                       ("Print Pre_view", None, self.print_preview), ("Page Set_up...", None, self.page_setup),
                       ("_Print...", "<Control>p", self.print_), "-", ("S_end...", None, self.send), "-",
                       ("Set As _Wallpaper (Tiled)", None, lambda: self.wallpaper("tiled")),
                       ("Set As Wa_llpaper (Centered)", None, lambda: self.wallpaper("centered")), "-",
                       ("Recent File", None, None), "-", ("E_xit", "<Alt>F4", self.quit)]),
            ("_Edit", [("_Undo", "<Control>z", self.undo), ("_Repeat", "<Control>y", self.redo), "-",
                       ("Cu_t", "<Control>x", self.cut), ("_Copy", "<Control>c", self.copy),
                       ("_Paste", "<Control>v", self.paste), ("C_lear Selection", "Delete", self.clear_sel),
                       ("Select _All", "<Control>a", self.select_all), "-",
                       ("C_opy To...", None, self.copy_to), ("Paste _From...", None, self.paste_from)]),
            ("_View", [("check", "_Tool Box", "<Control>t", self.toggle_tools, True),
                       ("check", "_Color Box", "<Control>l", self.toggle_colors, True),
                       ("check", "_Status Bar", None, self.toggle_status, True),
                       ("check", "T_ext Toolbar", None, self.toggle_fontbar, True), "-",
                       ("sub", "_Zoom", [("_Normal Size", "<Control>Page_Up", lambda: self.set_zoom(1)),
                                         ("_Large Size", "<Control>Page_Down", lambda: self.set_zoom(4)),
                                         ("C_ustom...", None, self.zoom_custom), "-",
                                         ("check", "Show _Grid", "<Control>g", self.set_grid, False),
                                         ("check", "Show T_humbnail", None, self.show_thumb, False)]),
                       ("_View Bitmap", "<Control>f", self.view_bitmap)]),
            ("_Image", [("_Flip/Rotate...", "<Control>r", self.flip_rotate),
                        ("_Stretch/Skew...", "<Control>w", self.stretch), ("_Invert Colors", "<Control>i", self.invert),
                        ("_Attributes...", "<Control>e", self.attributes), ("_Clear Image", "<Control><Shift>n", self.clear_image),
                        ("check", "_Draw Opaque", None, self.set_opaque, True)]),
            ("_Colors", [("_Edit Colors...", None, lambda: self.edit_colors())]),
            ("_Help", [("_Help Topics", None, lambda: help_topics(self.win, "mspaint")), "-",
                       ("_About Paint", None, lambda: about(self.win, "Paint", ICON))]),
        ])
        self.grid = False
        for name, sid in HELP.items():
            mb.items[name].connect("select", lambda w, sid=sid: self.menu_help(sid))
            mb.items[name].connect("deselect", lambda w: self.menu_help(None))
        for top in ("File", "Edit", "View", "Image"):
            mb.items[top].connect("select", lambda w: self.update_menus())
        vb.pack_start(bar, False, False, 0)
        hb = Gtk.Box()
        hb.set_margin_top(1)
        vb.pack_start(hb, True, True, 0)
        # tool box
        self.toolbox = Gtk.DrawingArea()
        self.toolbox.set_size_request(57, -1)
        self.toolbox.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.toolbox.connect("draw", self.draw_toolbox)
        self.toolbox.connect("button-press-event", self.toolbox_press)
        self.toolbox.set_has_tooltip(True)
        self.toolbox.connect("query-tooltip", self.toolbox_tip)
        hb.pack_start(self.toolbox, False, False, 0)
        a11y.items(self.toolbox, self.tool_names, self.tool_pressed, "tool bar", "Tools")
        # work area
        self.sw = Gtk.ScrolledWindow()
        self.sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.canvas = Gtk.DrawingArea()
        self.canvas.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                               Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.canvas.connect("draw", self.draw_canvas)
        self.canvas.connect("button-press-event", self.on_press)
        self.canvas.connect("button-release-event", self.on_release)
        self.canvas.connect("motion-notify-event", self.on_motion)
        self.canvas.connect("leave-notify-event", self.on_leave)
        self.over = Gtk.Overlay()            # the text box is typed into on top of the picture
        self.over.add(self.canvas)
        self.sw.add(self.over)
        # sunken client edge around the work area
        frame = Gtk.EventBox()
        self.sw.set_border_width(2)
        frame.connect("draw", lambda w, cr: sunken(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), SHADOW))
        frame.add(self.sw)
        hb.pack_start(frame, True, True, 0)
        # colour box
        self.colorbox = Gtk.DrawingArea()
        self.colorbox.set_size_request(-1, 47)         # its top edge runs under the work area: the tool box draws it
        self.colorbox.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.colorbox.connect("draw", self.draw_colorbox)
        self.colorbox.connect("button-press-event", self.colorbox_press)
        vb.pack_start(self.colorbox, False, False, 0)
        a11y.items(self.colorbox, self.color_names, self.color_pressed, "tool bar", "Colors")
        a11y.live(self.canvas, lambda: ("canvas", "Picture", ""))
        # status bar
        self.status = Gtk.DrawingArea()
        self.status.set_size_request(-1, 25)
        self.status.connect("draw", self.draw_status)
        vb.pack_start(self.status, False, False, 0)
        a11y.text(self.status, lambda: " ".join(t for t in (self.help_text or self.status_text, self.pos_text, self.size_text) if t))
        self.status_text = STATUS_HELP
        self.pos_text = ""
        self.size_text = ""

        self.recent_items = []
        self.can_paste = False
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).connect("owner-change", lambda *_: self.update_menus())
        self.new_image(*self.default_size())
        if path:
            self.load(path)
        self.update_menus()
        self.win.show_all()
        self.set_cursor()

    # ------------------------------------------------------------ image
    @staticmethod
    def half_screen():
        """What mspaint.exe starts with: GetSystemMetrics(SM_CXSCREEN) / 2 by SM_CYSCREEN / 2."""
        disp = Gdk.Display.get_default()
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        g = mon.get_geometry()
        return max(1, g.width // 2), max(1, g.height // 2)

    def default_size(self):
        """The size last set with the handles or Attributes (registry: Paint\\View\\BMPWidth, BMPHeight), or half the screen."""
        if os.environ.get("PANELESS_PAINT_W"):
            return int(os.environ["PANELESS_PAINT_W"]), int(os.environ.get("PANELESS_PAINT_H", "300"))
        try:
            w, h = (int(self.ini["mspaint"].get(k, "0")) for k in ("BMPWidth", "BMPHeight"))
        except ValueError:
            w = h = 0
        return (w, h) if w > 0 and h > 0 else self.half_screen()

    def remember_size(self):
        self.ini["mspaint"]["BMPWidth"], self.ini["mspaint"]["BMPHeight"] = map(str, (self.img.get_width(), self.img.get_height()))
        self.save_settings()

    def save_settings(self):
        try:
            save_ini("mspaint", self.ini)
        except OSError:
            pass

    def new_image(self, w, h):
        self.img = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
        cr = cairo.Context(self.img)
        cr.set_source_rgb(*WHITE)
        cr.paint()
        self.sel = None
        self.float = None
        self.lasso = None
        self.mono = False
        self.undo_stack = []
        self.redo_stack = []
        self.dirty = False
        self.resize_canvas()

    def redraw(self):
        self.canvas.queue_draw()
        self.changed()

    def resize_canvas(self):
        w, h = self.img.get_width() * self.zoom, self.img.get_height() * self.zoom
        self.canvas.set_size_request(w + 3 + 8, h + 3 + 8)
        self.redraw()
        if self.thumb:
            self.thumb.queue_draw()

    def title(self):
        name = os.path.basename(self.path) if self.path else "untitled"
        self.win.set_title("%s - Paint" % name)

    def push_undo(self):
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, self.img.get_width(), self.img.get_height())
        cr = cairo.Context(s)
        cr.set_source_surface(self.img, 0, 0)
        cr.paint()
        self.undo_stack.append(s)
        del self.undo_stack[:-3]           # mspaint keeps three levels of undo
        self.redo_stack = []
        self.dirty = True

    def undo(self):
        self.commit_float()
        if self.undo_stack:
            self.redo_stack.append(self.img)
            self.img = self.undo_stack.pop()
            self.resize_canvas()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.img)
            self.img = self.redo_stack.pop()
            self.resize_canvas()

    # ------------------------------------------------------------ tool box
    def tool_rect(self, i):
        col, row = i % 2, i // 2
        return 4 + col * 25, row * 25, 25, 25

    def tool_glyph(self, cr, i, x, y, t):
        """mspaint.exe's own 16x16 tool pictures (bitmap 859), or the drawn fallback."""
        strip = surface("mspaint/tools.png") or surface("mspaint-tools.png")
        if strip is None:
            glyph(cr, x, y, G[t])
        else:
            blit(cr, strip, x, y, i * 16, 0, 16, 16)

    def draw_toolbox(self, w, cr):
        H = w.get_allocated_height()
        fill(cr, 0, 0, 57, H, FACE)
        for i, t in enumerate(TOOLS):
            x, y, bw, bh = self.tool_rect(i)
            if t == self.tool:
                # selected tool: sunken with dithered face
                pushed(cr, x, y, bw, bh, face=False)
                fill(cr, x + 2, y + 2, bw - 3, bh - 3, WHITE)
                cr.set_source_rgb(*FACE)
                for yy in range(y + 2, y + bh - 1):
                    for xx in range(x + 2 + (yy % 2), x + bw - 1, 2):
                        cr.rectangle(xx, yy, 1, 1)
                cr.fill()
                edge(cr, x, y, bw, bh, DKSHADOW, HILIGHT)
                edge(cr, x + 1, y + 1, bw - 2, bh - 2, SHADOW, FACE)
                self.tool_glyph(cr, i, x + 5, y + 5, t)
            else:
                raised(cr, x, y, bw, bh)
                self.tool_glyph(cr, i, x + 4, y + 4, t)
        fill(cr, 0, 0, 57, 1, SHADOW)
        if self.colorbox.get_visible():
            fill(cr, 0, H - 2, 57, 1, SHADOW)
            fill(cr, 0, H - 1, 57, 1, HILIGHT)
        self.draw_options(cr, 8, 203)
        return True

    def draw_options(self, cr, x, y):
        w, h = 41, 66
        thin_sunken(cr, x, y, w, h)
        t = self.tool
        self.opt_hits = []
        if t in ("select", "freesel", "text"):
            for k, op in enumerate((True, False)):
                yy = y + 2 + k * 31
                if self.opaque == op:
                    fill(cr, x + 1, yy, w - 2, 31, SEL_BG)
                blit(cr, surface("mspaint/opaque.png"), x + 3, yy + 4, 36 * k, 0, 36, 23)
                self.opt_hits.append(((x, yy, w, 31), ("opaque", op)))
        elif t in ("line", "curve"):
            for k, lw in enumerate((1, 2, 3, 4, 5)):
                yy = y + 6 + k * 12
                if self.line_w == lw:
                    fill(cr, x + 3, yy - 3, w - 6, 10, SEL_BG)
                fill(cr, x + 7, yy + 2 - lw // 2, w - 14, lw, WHITE if self.line_w == lw else BLACK)
                self.opt_hits.append(((x, yy - 3, w, 12), ("lw", lw)))
        elif t in ("rect", "polygon", "ellipse", "roundrect"):
            for k in range(3):
                yy = y + 5 + k * 20
                if self.fillmode == k:
                    fill(cr, x + 3, yy - 2, w - 6, 18, SEL_BG)
                if k < 2:
                    edge(cr, x + 8, yy + 1, 26, 12, BLACK, BLACK)
                if k > 0:
                    fill(cr, x + 9, yy + 2, 24, 10, SHADOW)
                self.opt_hits.append(((x, yy - 2, w, 18), ("fill", k)))
        elif t == "eraser":
            for k, sz in enumerate((4, 6, 8, 10)):
                yy = y + 6 + k * 15
                if self.erase_sz == sz:
                    fill(cr, x + 10, yy - 2, 22, 14, SEL_BG)
                fill(cr, x + 21 - sz // 2, yy + 5 - sz // 2, sz, sz, WHITE if self.erase_sz == sz else BLACK)
                self.opt_hits.append(((x, yy - 2, w, 14), ("erase", sz)))
        elif t == "brush":
            shapes = [("round", 7), ("round", 4), ("round", 1), ("square", 8), ("square", 5), ("square", 2),
                      ("slash", 8), ("slash", 5), ("slash", 2), ("bslash", 8), ("bslash", 5), ("bslash", 2)]
            for k, sh in enumerate(shapes):
                cx = x + 8 + (k % 3) * 13
                cy = y + 8 + (k // 3) * 15
                if self.brush == sh:
                    fill(cr, cx - 5, cy - 5, 12, 12, SEL_BG)
                col = WHITE if self.brush == sh else BLACK
                kind, sz = sh
                cr.set_source_rgb(*col)
                if kind == "round":
                    cr.arc(cx + 0.5, cy + 0.5, max(0.6, sz / 2), 0, 2 * math.pi)
                    cr.fill()
                elif kind == "square":
                    fill(cr, cx - sz // 2, cy - sz // 2, sz, sz, col)
                else:
                    for i in range(sz):
                        d = i - sz // 2
                        fill(cr, cx + (d if kind == "slash" else -d), cy - d, 1, 1, col)
                self.opt_hits.append(((cx - 6, cy - 6, 13, 13), ("brush", sh)))
        elif t == "airbrush":
            for k, sz in enumerate((9, 16, 24)):
                cx, cy = x + (12 if k < 2 else 26), y + (14 if k == 0 else 44 if k == 1 else 30)
                if self.air == sz:
                    fill(cr, cx - 10, cy - 10, 20, 20, SEL_BG)
                blit(cr, surface("mspaint/air%s.png" % ("-sel" if self.air == sz else "")), cx - 12, cy - 12, 24 * k, 0, 24, 24)
                self.opt_hits.append(((cx - 10, cy - 10, 20, 20), ("air", sz)))
        elif t == "zoom":
            for k, z in enumerate((1, 2, 6, 8)):
                yy = y + 5 + k * 15
                if self.zoom == z:
                    fill(cr, x + 3, yy - 1, w - 6, 14, SEL_BG)
                blit(cr, surface("mspaint/zoom%s.png" % ("-sel" if self.zoom == z else "")), x + 9, yy + 1, 23 * k, 0, 23, 9)
                self.opt_hits.append(((x, yy - 1, w, 14), ("zoom", z)))

    def toolbox_press(self, w, ev):
        for i, t in enumerate(TOOLS):
            x, y, bw, bh = self.tool_rect(i)
            if x <= ev.x < x + bw and y <= ev.y < y + bh:
                self.set_tool(t)
                return True
        for (x, y, ww, hh), (k, v) in getattr(self, "opt_hits", []):
            if x <= ev.x < x + ww and y <= ev.y < y + hh:
                if k == "opaque":
                    self.mb.items["Draw Opaque"].set_active(v)
                elif k == "lw":
                    self.line_w = v
                elif k == "fill":
                    self.fillmode = v
                elif k == "erase":
                    self.erase_sz = v
                elif k == "brush":
                    self.brush = v
                elif k == "air":
                    self.air = v
                elif k == "zoom":
                    self.set_zoom(v)
                    self.set_tool(self.prev_tool)
                self.toolbox.queue_draw()
                return True
        return True

    def tool_names(self):
        out = [a11y.item("t%d" % i, "radio button", TIPS[t], *self.tool_rect(i), "pc" + ("C" if t == self.tool else "")) for i, t in enumerate(TOOLS)]
        now = {"opaque": self.opaque, "lw": self.line_w, "fill": self.fillmode, "erase": self.erase_sz, "brush": self.brush, "air": self.air, "zoom": self.zoom}
        words = {"opaque": ("Opaque", "Transparent"), "fill": ("Outline", "Outline and fill", "Fill")}
        for n, (r, (k, v)) in enumerate(getattr(self, "opt_hits", [])):
            name = words[k][n] if k in words else {"lw": "Line width %s", "erase": "Eraser size %s", "zoom": "%sx"}.get(k, "") % v if k in ("lw", "erase", "zoom") else \
                "%s %d" % ({"brush": "Brush", "air": "Spray size"}[k], n + 1)
            out.append(a11y.item("o%d" % n, "radio button", name, *r, "pc" + ("C" if now.get(k) == v else "")))
        return out

    def tool_pressed(self, key):
        n = int(key[1:])
        x, y, w, h = self.tool_rect(n) if key[0] == "t" else self.opt_hits[n][0]
        e = Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
        e.x, e.y = x + w // 2, y + h // 2
        self.toolbox_press(self.toolbox, e)

    def color_names(self):
        rgb = lambda c: "red %d, green %d, blue %d" % tuple(round(v * 255) for v in c[:3])
        return [a11y.item("fg", "label", "Foreground color: " + rgb(self.fg), 4, 12, 15, 15), a11y.item("bg", "label", "Background color: " + rgb(self.bg), 11, 19, 15, 15)] + [
            a11y.item(i, "push button", "Color: " + rgb(c), *self.swatch_xy(i), 16, 16, "p") for i, c in enumerate(self.palette)]

    def color_pressed(self, key):
        if key.isdecimal():
            self.fg = self.palette[int(key)]
            self.style_text()
            self.colorbox.queue_draw()

    def toolbox_tip(self, w, x, y, kb, tip):
        for i, t in enumerate(TOOLS):
            tx, ty, bw, bh = self.tool_rect(i)
            if tx <= x < tx + bw and ty <= y < ty + bh:
                tip.set_text(TIPS[t])
                return True
        return False

    def set_tool(self, t):
        self.commit_text()
        self.commit_float()
        self.finish_shape()
        if t != "zoom" and t != "pick":
            self.prev_tool = t
        elif self.tool not in ("zoom", "pick"):
            self.prev_tool = self.tool
        self.tool = t
        self.status_text = {"freesel": "Selects a free-form part of the picture to move, copy, or edit.",
                            "select": "Selects a rectangular part of the picture to move, copy, or edit.",
                            "eraser": "Erases a portion of the picture, using the selected eraser shape.",
                            "fill": "Fills an area with the current drawing color.",
                            "pick": "Picks up a color from the picture for drawing.",
                            "zoom": "Changes the magnification.",
                            "pencil": "Draws a free-form line one pixel wide.",
                            "brush": "Draws using a brush with the selected shape and size.",
                            "airbrush": "Draws using an airbrush of the selected size.",
                            "text": "Inserts text into the picture.",
                            "line": "Draws a straight line with the selected line width.",
                            "curve": "Draws a curved line with the selected line width.",
                            "rect": "Draws a rectangle with the selected fill style.",
                            "polygon": "Draws a polygon with the selected fill style.",
                            "ellipse": "Draws an ellipse with the selected fill style.",
                            "roundrect": "Draws a rounded rectangle with the selected fill style."}[t]
        self.set_cursor()
        self.toolbox.queue_draw()
        self.status.queue_draw()

    # ------------------------------------------------------------ colour box
    def draw_colorbox(self, w, cr):
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, 47, FACE)
        # current colours: sunken 31x32 with dithered background, foreground over background
        sunken(cr, 0, 7, 31, 32, WHITE)
        cr.set_source_rgb(*FACE)
        for yy in range(9, 37):
            for xx in range(2 + yy % 2, 29, 2):
                cr.rectangle(xx, yy, 1, 1)
        cr.fill()
        for x, y, c in ((11, 19, self.bg), (4, 12, self.fg)):
            fill(cr, x, y, 15, 15, FACE)
            edge(cr, x, y, 15, 15, HILIGHT, SHADOW)
            fill(cr, x + 2, y + 2, 11, 11, c)
            edge(cr, x + 1, y + 1, 13, 13, SHADOW, HILIGHT)
        for i, c in enumerate(self.palette):
            x, y = self.swatch_xy(i)
            sunken(cr, x, y, 16, 16, c)
        return True

    def swatch_xy(self, i):
        return 31 + (i % 14) * 16, 7 + (i // 14) * 16

    def colorbox_press(self, w, ev):
        for i, c in enumerate(self.palette):
            x, y = self.swatch_xy(i)
            if x <= ev.x < x + 16 and y <= ev.y < y + 16:
                if ev.type == Gdk.EventType._2BUTTON_PRESS:
                    self.edit_colors(i)
                elif ev.button == 1:
                    self.fg = c
                elif ev.button == 3:
                    self.bg = c
                self.style_text()
                self.colorbox.queue_draw()
                return True
        return True

    # ------------------------------------------------------------ status bar
    def draw_status(self, w, cr):
        W = w.get_allocated_width()
        fill(cr, 0, 0, W, 26, FACE)
        fill(cr, 0, 0, W, 1, SHADOW)
        fill(cr, 0, 1, W, 1, HILIGHT)
        for x, pw, t in ((0, W - 244, self.help_text or self.status_text), (W - 242, 117, self.pos_text),
                         (W - 123, 117, self.size_text)):
            thin_sunken(cr, x, 4, pw, 21)
            cr.save()
            cr.rectangle(x + 1, 5, pw - 2, 19)
            cr.clip()
            draw_text(cr, w, t, x + 2, 7, TEXT)
            cr.restore()
        for k in range(3):                                      # size grip
            for i in range(12 - 4 * k):
                x, y = W - 12 + 4 * k + i, 24 - i
                fill(cr, x, y - 1, 1, 1, SHADOW)
                fill(cr, x + 1, y - 1, 1, 1, SHADOW)
                fill(cr, x - 1, y - 1, 1, 1, HILIGHT)
        return True

    help_text = None

    def menu_help(self, sid):
        self.help_text = w2kdlg().S("mspaint", sid).split("\n")[0] if sid else None
        self.status.queue_draw()

    # ------------------------------------------------------------ canvas drawing
    ORG = 3

    def to_img(self, x, y):
        return int((x - self.ORG) // self.zoom), int((y - self.ORG) // self.zoom)

    def draw_canvas(self, w, cr):
        a = w.get_allocation()
        fill(cr, 0, 0, a.width, a.height, SHADOW)
        z = self.zoom
        iw, ih = self.img.get_width(), self.img.get_height()
        cr.save()
        cr.translate(self.ORG, self.ORG)
        cr.scale(z, z)
        cr.set_source_surface(self.img, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.rectangle(0, 0, iw, ih)
        cr.fill()
        if self.float is not None:
            fs, fx, fy = self.float
            cr.set_source_surface(fs, fx, fy)
            cr.get_source().set_filter(cairo.FILTER_NEAREST)
            cr.paint()
        if self.drag and self.drag.get("preview"):
            self.drag["preview"](cr)
        cr.restore()
        if z >= 4 and self.grid:
            cr.set_source_rgb(0.5, 0.5, 0.5)
            for i in range(iw + 1):
                cr.rectangle(self.ORG + i * z, self.ORG, 1, ih * z)
            for j in range(ih + 1):
                cr.rectangle(self.ORG, self.ORG + j * z, iw * z, 1)
            cr.fill()
        # resize handles (navy squares) on the right/bottom edges like mspaint
        ex, ey = self.ORG + iw * z, self.ORG + ih * z
        for hx, hy in ((ex, self.ORG + ih * z // 2), (self.ORG + iw * z // 2, ey), (ex, ey)):
            fill(cr, hx, hy, 3, 3, SEL_BG)
        if self.drag and self.drag["mode"] == "resize":
            self.dots(cr, self.ORG, self.ORG, self.drag["w"] * z, self.drag["h"] * z)
        for hx, hy in ((0, 0), (self.ORG + iw * z // 2 - 1, 0), (0, self.ORG + ih * z // 2 - 1), (ex, 0), (0, ey)):
            fill(cr, hx, hy, 3, 3, SEL_BG)
            fill(cr, hx + 1, hy + 1, 2, 2, WHITE)
        if self.textbox:
            t = self.textbox
            self.dots(cr, self.ORG + t["x"] - 1, self.ORG + t["y"] - 1, t["w"] + 2, t["h"] + 2)
        if self.sel:
            sx, sy, sw, sh = self.sel
            if self.float is not None:
                _, fx, fy = self.float
                sx, sy = fx, fy
            if self.lasso and self.drag and self.drag["mode"] == "sel":
                cr.set_source_rgb(0, 0, 0)
                for px, py in self.lasso:
                    cr.rectangle(self.ORG + px * z, self.ORG + py * z, 1, 1)
                cr.fill()
            else:
                self.dots(cr, self.ORG + sx * z - 1, self.ORG + sy * z - 1, sw * z + 2, sh * z + 2)
        return True

    @staticmethod
    def dots(cr, x, y, w, h):
        """Dashed frame, black on white."""
        cr.save()
        cr.set_line_width(1)
        for off, c in ((0, BLACK), (4, WHITE)):
            cr.set_source_rgb(*c)
            cr.set_dash([4, 4], off)
            cr.rectangle(x + 0.5, y + 0.5, max(1, w - 1), max(1, h - 1))
            cr.stroke()
        cr.restore()

    # -- resizing the picture with the three active handles
    def handle_at(self, x, y):
        z = self.zoom
        ex, ey = self.ORG + self.img.get_width() * z, self.ORG + self.img.get_height() * z
        mx, my = self.ORG + self.img.get_width() * z // 2, self.ORG + self.img.get_height() * z // 2
        for hx, hy, k in ((ex, ey, "nwse"), (ex, my, "we"), (mx, ey, "ns")):
            if hx - 2 <= x < hx + 6 and hy - 2 <= y < hy + 6 and (x >= ex or y >= ey):
                return k
        return None

    _cursors = {}

    def get_cursor(self, name):
        if name not in self._cursors:
            c = None
            try:
                with open(os.path.join(SHARE, "mspaint", "cursors.json")) as f:
                    hx, hy = json.load(f)[name]
                pb = gi_pixbuf.Pixbuf.new_from_file(os.path.join(SHARE, "mspaint", "cur-%s.png" % name))
                k = self.win.get_scale_factor()
                if k > 1:
                    pb = pb.scale_simple(32 * k, 32 * k, gi_pixbuf.InterpType.NEAREST)
                s = Gdk.cairo_surface_create_from_pixbuf(pb, k, self.win.get_window())
                c = Gdk.Cursor.new_from_surface(Gdk.Display.get_default(), s, hx, hy)
            except Exception:
                pass
            self._cursors[name] = c
        return self._cursors[name]

    def set_cursor(self, name=None):
        w = self.canvas.get_window()
        if w is None:
            return
        name = name or CURSOR.get(self.tool)
        if name:
            w.set_cursor(self.get_cursor(name))
        else:                                                   # eraser: a square of its size
            n = max(3, self.erase_sz * self.zoom)
            s = cairo.ImageSurface(cairo.FORMAT_ARGB32, n + 2, n + 2)
            cr = cairo.Context(s)
            fill(cr, 0, 0, n + 2, n + 2, BLACK)
            fill(cr, 1, 1, n, n, self.bg)
            w.set_cursor(Gdk.Cursor.new_from_surface(Gdk.Display.get_default(), s, n // 2 + 1, n // 2 + 1))

    # ------------------------------------------------------------ painting helpers
    def ctx(self):
        cr = cairo.Context(self.img)
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        return cr

    def tone(self, c):
        """A black and white picture only takes black and white."""
        return (WHITE if 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] >= 0.5 else BLACK) if self.mono else c

    def color_for(self, button):
        return self.tone(self.fg if button == 1 else self.bg)

    def other(self, button):
        return self.tone(self.bg if button == 1 else self.fg)

    def stamp_brush(self, cr, x, y, col):
        kind, sz = self.brush
        cr.set_source_rgb(*col)
        if kind == "round":
            if sz <= 1:
                cr.rectangle(x, y, 1, 1)
            else:
                cr.arc(x + 0.5, y + 0.5, sz / 2, 0, 2 * math.pi)
        elif kind == "square":
            cr.rectangle(x - sz // 2, y - sz // 2, sz, sz)
        else:
            for i in range(sz):
                d = i - sz // 2
                cr.rectangle(x + (d if kind == "slash" else -d), y - d, 1, 1)
        cr.fill()

    def line_points(self, x0, y0, x1, y1):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
        err = dx + dy
        while True:
            yield x0, y0
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def stroke_line(self, cr, x0, y0, x1, y1, col, width):
        for x, y in self.line_points(x0, y0, x1, y1):
            if width <= 1:
                fill(cr, x, y, 1, 1, col)
            else:
                fill(cr, x - width // 2, y - width // 2, width, width, col)

    def shape(self, cr, kind, x0, y0, x1, y1, button):
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        w, h = x1 - x0 + 1, y1 - y0 + 1
        line, inner = self.color_for(button), self.other(button)
        if self.fillmode == 2:
            inner = line

        def path():
            if kind == "rect":
                cr.rectangle(x0 + 0.5, y0 + 0.5, w - 1, h - 1)
            elif kind == "ellipse":
                cr.save()
                cr.translate(x0 + w / 2, y0 + h / 2)
                cr.scale(max(w - 1, 1) / 2, max(h - 1, 1) / 2)
                cr.arc(0, 0, 1, 0, 2 * math.pi)
                cr.restore()
            elif kind == "roundrect":
                r = min(8, w / 2, h / 2)
                cr.new_sub_path()
                cr.arc(x1 - r + 0.5, y0 + r + 0.5, r, -math.pi / 2, 0)
                cr.arc(x1 - r + 0.5, y1 - r + 0.5, r, 0, math.pi / 2)
                cr.arc(x0 + r + 0.5, y1 - r + 0.5, r, math.pi / 2, math.pi)
                cr.arc(x0 + r + 0.5, y0 + r + 0.5, r, math.pi, 3 * math.pi / 2)
                cr.close_path()
        if self.fillmode > 0:
            path()
            cr.set_source_rgb(*inner)
            cr.fill()
        if self.fillmode < 2:
            path()
            cr.set_source_rgb(*line)
            cr.set_line_width(self.line_w)
            cr.stroke()

    def flood(self, x, y, col):
        w, h = self.img.get_width(), self.img.get_height()
        if not (0 <= x < w and 0 <= y < h):
            return
        self.img.flush()
        data = self.img.get_data()
        stride = self.img.get_stride()
        mv = memoryview(data).cast("I")
        sp = stride // 4
        target = mv[y * sp + x] & 0xFFFFFF
        rep = (int(col[0] * 255) << 16) | (int(col[1] * 255) << 8) | int(col[2] * 255)
        if target == rep:
            return
        stack = [(x, y)]
        while stack:
            cx, cy = stack.pop()
            row = cy * sp
            lx = cx
            while lx >= 0 and mv[row + lx] & 0xFFFFFF == target:
                lx -= 1
            lx += 1
            rx = cx
            while rx < w and mv[row + rx] & 0xFFFFFF == target:
                rx += 1
            for i in range(lx, rx):
                mv[row + i] = rep
            for ny in (cy - 1, cy + 1):
                if 0 <= ny < h:
                    nrow = ny * sp
                    i = lx
                    while i < rx:
                        if mv[nrow + i] & 0xFFFFFF == target:
                            stack.append((i, ny))
                            while i < rx and mv[nrow + i] & 0xFFFFFF == target:
                                i += 1
                        i += 1
        self.img.mark_dirty()

    def pixel(self, x, y):
        self.img.flush()
        if not (0 <= x < self.img.get_width() and 0 <= y < self.img.get_height()):
            return None
        mv = memoryview(self.img.get_data()).cast("I")
        v = mv[y * (self.img.get_stride() // 4) + x]
        return ((v >> 16) & 255) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255

    # ------------------------------------------------------------ mouse
    def on_press(self, w, ev):
        if ev.type != Gdk.EventType.BUTTON_PRESS:
            if ev.type == Gdk.EventType._2BUTTON_PRESS and self.tool == "polygon" and self.poly:
                self.finish_shape(close=True)
            return True
        if self.textbox:                             # a click outside places the text
            self.commit_text()
            return True
        x, y = self.to_img(ev.x, ev.y)
        b = ev.button if ev.button in (1, 3) else 1
        t = self.tool
        h = self.handle_at(ev.x, ev.y)
        if h and b == 1:
            self.commit_float()
            self.finish_shape()
            self.sel = None
            self.drag = {"mode": "resize", "h_": h, "w": self.img.get_width(), "h": self.img.get_height()}
            return True
        if t in ("select", "freesel"):
            if self.sel and self.float is not None:
                fs, fx, fy = self.float
                if fx <= x < fx + fs.get_width() and fy <= y < fy + fs.get_height():
                    self.drag = {"mode": "move", "ox": x - fx, "oy": y - fy}
                    return True
            if self.sel and self.float is None:
                sx, sy, sw, sh = self.sel
                if sx <= x < sx + sw and sy <= y < sy + sh:
                    self.lift_selection()
                    fs, fx, fy = self.float
                    self.drag = {"mode": "move", "ox": x - fx, "oy": y - fy}
                    return True
            self.commit_float()
            self.drag = {"mode": "sel", "x0": x, "y0": y, "x1": x, "y1": y}
            self.sel = None
            self.lasso = [(x, y)] if t == "freesel" else None
            return True
        if t == "pick":
            c = self.pixel(x, y)
            if c:
                if b == 1:
                    self.fg = c
                else:
                    self.bg = c
                self.colorbox.queue_draw()
            self.set_tool(self.prev_tool)
            return True
        if t == "zoom":
            self.set_zoom(1 if self.zoom > 1 else 4)
            self.set_tool(self.prev_tool)
            return True
        if t == "fill":
            self.push_undo()
            self.flood(x, y, self.color_for(b))
            self.redraw()
            return True
        if t == "text":
            if self.zoom > 1:                        # text can only be entered at normal size
                Gdk.beep()
            else:
                self.drag = {"mode": "text", "x0": x, "y0": y}
                self.sel = None
                self.lasso = None
            return True
        if t == "polygon":
            if not self.poly:
                self.push_undo()
                self.poly = [(x, y)]
                self.poly_btn = b
            self.drag = {"mode": "poly", "x1": x, "y1": y, "b": b}
            self.set_preview()
            return True
        if t == "curve":
            if self.curve is None:
                self.push_undo()
                self.curve = {"p": [(x, y), (x, y)], "c": [], "b": b}
                self.drag = {"mode": "curve0", "b": b}
            else:
                self.drag = {"mode": "curvec", "b": b}
                self.curve["c"].append((x, y))
            self.set_preview()
            return True
        self.push_undo()
        self.drag = {"mode": "paint", "b": b, "x0": x, "y0": y, "x1": x, "y1": y, "lx": x, "ly": y}
        if t in ("pencil", "brush", "eraser", "airbrush"):
            self.paint_seg(x, y, x, y, b)
            if t == "airbrush":
                self.drag["timer"] = GLib.timeout_add(30, self.air_tick)
        else:
            self.set_preview()
        self.redraw()
        return True

    def air_tick(self):
        d = self.drag
        if not d or d.get("mode") != "paint":
            return False
        self.paint_seg(d["lx"], d["ly"], d["lx"], d["ly"], d["b"])
        self.redraw()
        return True

    def paint_seg(self, x0, y0, x1, y1, b):
        cr = self.ctx()
        t = self.tool
        col = self.color_for(b)
        if t == "pencil":
            self.stroke_line(cr, x0, y0, x1, y1, col, 1)
        elif t == "brush":
            for x, y in self.line_points(x0, y0, x1, y1):
                self.stamp_brush(cr, x, y, col)
        elif t == "eraser":
            sz = self.erase_sz
            for x, y in self.line_points(x0, y0, x1, y1):
                if b == 1:
                    fill(cr, x - sz // 2, y - sz // 2, sz, sz, self.bg)
                else:
                    # colour eraser: replace foreground colour with background colour inside the square
                    for yy in range(y - sz // 2, y - sz // 2 + sz):
                        for xx in range(x - sz // 2, x - sz // 2 + sz):
                            p = self.pixel(xx, yy)
                            if p and all(abs(p[i] - self.fg[i]) < 1 / 255 for i in range(3)):
                                fill(cr, xx, yy, 1, 1, self.bg)
        elif t == "airbrush":
            r = self.air / 2
            for _ in range(self.air):
                a = random.random() * 2 * math.pi
                d = random.random() * r
                fill(cr, int(x1 + d * math.cos(a)), int(y1 + d * math.sin(a)), 1, 1, col)

    def set_preview(self):
        d = self.drag
        t = self.tool

        def pv(cr):
            cr.set_antialias(cairo.ANTIALIAS_NONE)
            if t == "line" and d.get("mode") == "paint":
                self.stroke_line(cr, d["x0"], d["y0"], d["x1"], d["y1"], self.color_for(d["b"]), self.line_w)
            elif t in ("rect", "ellipse", "roundrect") and d.get("mode") == "paint":
                self.shape(cr, t, d["x0"], d["y0"], d["x1"], d["y1"], d["b"])
            elif t == "polygon" and self.poly:
                pts = self.poly + [(d["x1"], d["y1"])]
                for (a, b2), (c, e) in zip(pts, pts[1:]):
                    self.stroke_line(cr, a, b2, c, e, self.color_for(self.poly_btn), self.line_w)
            elif t == "curve" and self.curve:
                self.draw_curve(cr)
            elif d.get("mode") == "sel":
                pass
        d["preview"] = pv

    def draw_curve(self, cr):
        cv = self.curve
        (x0, y0), (x1, y1) = cv["p"]
        c = cv["c"]
        c1 = c[0] if c else (x0, y0)
        c2 = c[1] if len(c) > 1 else (c1 if c else (x1, y1))
        cr.set_source_rgb(*self.color_for(cv["b"]))
        cr.set_line_width(self.line_w)
        cr.move_to(x0 + 0.5, y0 + 0.5)
        cr.curve_to(c1[0] + 0.5, c1[1] + 0.5, c2[0] + 0.5, c2[1] + 0.5, x1 + 0.5, y1 + 0.5)
        cr.stroke()

    def on_motion(self, w, ev):
        x, y = self.to_img(ev.x, ev.y)
        iw, ih = self.img.get_width(), self.img.get_height()
        self.pos_text = "%d,%d" % (x, y) if 0 <= x < iw and 0 <= y < ih else ""
        d = self.drag
        if not d:
            self.set_cursor(self.handle_at(ev.x, ev.y) or ("move" if self.over_sel(x, y) else None))
        if d:
            m = d["mode"]
            if m == "resize":
                if d["h_"] != "ns":
                    d["w"] = max(1, x)
                if d["h_"] != "we":
                    d["h"] = max(1, y)
                self.size_text = "%dx%d" % (d["w"], d["h"])
            elif m == "text":
                x0, y0 = min(d["x0"], x), min(d["y0"], y)
                self.sel = (x0, y0, abs(x - d["x0"]) + 1, abs(y - d["y0"]) + 1)
                self.size_text = "%dx%d" % self.sel[2:]
            elif m == "sel" and self.lasso is not None:
                x, y = min(iw - 1, max(0, x)), min(ih - 1, max(0, y))
                self.lasso += list(self.line_points(*self.lasso[-1], x, y))[1:]
                xs, ys = [q[0] for q in self.lasso], [q[1] for q in self.lasso]
                self.sel = (min(xs), min(ys), max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
                self.size_text = "%dx%d" % self.sel[2:]
            elif m == "paint":
                if self.tool in ("pencil", "brush", "eraser"):
                    self.paint_seg(d["lx"], d["ly"], x, y, d["b"])
                d["lx"], d["ly"] = x, y
                d["x1"], d["y1"] = x, y
                if self.tool in ("rect", "ellipse", "roundrect", "line"):
                    self.size_text = "%dx%d" % (abs(x - d["x0"]) + 1, abs(y - d["y0"]) + 1)
            elif m == "sel":
                d["x1"], d["y1"] = x, y
                x0, y0 = min(d["x0"], x), min(d["y0"], y)
                self.sel = (x0, y0, abs(x - d["x0"]) + 1, abs(y - d["y0"]) + 1)
                self.size_text = "%dx%d" % (self.sel[2], self.sel[3])
            elif m == "move":
                fs, fx, fy = self.float
                self.float = (fs, x - d["ox"], y - d["oy"])
            elif m == "poly":
                d["x1"], d["y1"] = x, y
            elif m == "curve0":
                self.curve["p"][1] = (x, y)
            elif m == "curvec":
                self.curve["c"][-1] = (x, y)
            self.redraw()
        self.status.queue_draw()
        return True

    def over_sel(self, x, y):
        if self.tool not in ("select", "freesel") or not self.sel:
            return False
        sx, sy, sw, sh = self.sel
        if self.float is not None:
            sx, sy = self.float[1:]
        return sx <= x < sx + sw and sy <= y < sy + sh

    def on_release(self, w, ev):
        d = self.drag
        if not d:
            return True
        x, y = self.to_img(ev.x, ev.y)
        m = d["mode"]
        if m == "resize":
            self.drag = None
            self.size_text = ""
            if (d["w"], d["h"]) != (self.img.get_width(), self.img.get_height()):
                self.push_undo()
                self.enlarge(d["w"], d["h"])
                self.remember_size()
            self.redraw()
            self.status.queue_draw()
            return True
        if m == "text":
            box, self.sel, self.drag, self.size_text = self.sel, None, None, ""
            self.open_text(*(box or (x, y, 0, 0)))
            self.redraw()
            return True
        if m == "sel":
            self.size_text = ""
            if self.sel:                             # a selection never reaches outside the picture
                sx, sy, sw, sh = self.sel
                x0, y0 = max(0, sx), max(0, sy)
                x1, y1 = min(self.img.get_width(), sx + sw), min(self.img.get_height(), sy + sh)
                self.sel = (x0, y0, x1 - x0, y1 - y0) if x1 > x0 and y1 > y0 else None
        if m == "paint":
            if d.get("timer"):
                GLib.source_remove(d["timer"])
            t = self.tool
            cr = self.ctx()
            if t == "line":
                self.stroke_line(cr, d["x0"], d["y0"], x, y, self.color_for(d["b"]), self.line_w)
            elif t in ("rect", "ellipse", "roundrect"):
                self.shape(cr, t, d["x0"], d["y0"], x, y, d["b"])
            self.size_text = ""
        elif m == "poly":
            self.poly.append((x, y))
            self.drag = {"mode": "polywait", "x1": x, "y1": y, "b": d["b"]}
            self.set_preview()
            self.redraw()
            return True
        elif m in ("curve0", "curvec"):
            if len(self.curve["c"]) >= 2:
                cr = self.ctx()
                self.draw_curve(cr)
                self.curve = None
                self.drag = None
            else:
                self.drag = {"mode": "curvewait", "b": d["b"]}
                self.set_preview()
            self.redraw()
            return True
        self.drag = None
        self.redraw()
        return True

    def click_targets(self):
        """For tools/clicktest.py: every tool, every option of its option box, both sides of the colour box."""
        for i, t in enumerate(TOOLS):
            yield "tool " + t, lambda t=t: self.set_tool("line" if t == "pencil" else "pencil") or self.set_tool(t)
            self.set_tool(t)
            self.draw_options(cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 60, 300)), 0, 0)
            for (_r, (k, v)) in list(self.opt_hits)[1:]:
                if k != "zoom":
                    def pick(k=k, v=v, t=t):
                        self.set_tool(t)
                        {"opaque": lambda: self.mb.items["Draw Opaque"].set_active(v)}.get(k, lambda: setattr(self, {
                            "lw": "line_w", "fill": "fillmode", "erase": "erase_sz", "brush": "brush", "air": "air"}[k], v))()
                        self.toolbox.queue_draw()
                    yield "option %s %s" % (t, v), pick

    def on_leave(self, w, ev):
        self.pos_text = ""
        self.status.queue_draw()

    def finish_shape(self, close=False):
        if self.poly:
            cr = self.ctx()
            pts = self.poly
            col = self.color_for(getattr(self, "poly_btn", 1))
            if close and len(pts) > 2:
                if self.fillmode > 0:
                    cr.move_to(*pts[0])
                    for p in pts[1:]:
                        cr.line_to(*p)
                    cr.close_path()
                    cr.set_source_rgb(*(self.other(self.poly_btn) if self.fillmode == 1 else col))
                    cr.fill()
                if self.fillmode < 2:
                    for (a, b), (c, e) in zip(pts, pts[1:] + [pts[0]]):
                        self.stroke_line(cr, a, b, c, e, col, self.line_w)
            else:
                for (a, b), (c, e) in zip(pts, pts[1:]):
                    self.stroke_line(cr, a, b, c, e, col, self.line_w)
            self.poly = []
        if self.curve:
            self.draw_curve(self.ctx())
            self.curve = None
        self.drag = None
        self.redraw()

    # ------------------------------------------------------------ selection
    def lift_selection(self):
        sx, sy, sw, sh = self.sel
        self.push_undo()
        fs = cairo.ImageSurface(cairo.FORMAT_ARGB32, sw, sh)
        cr = cairo.Context(fs)
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        self.sel_path(cr, -sx, -sy)
        cr.set_source_surface(self.img, -sx, -sy)
        cr.fill()
        if not self.opaque:
            self.key_out(fs, self.bg)
        icr = self.ctx()
        self.sel_path(icr)
        icr.set_source_rgb(*self.tone(self.bg))
        icr.fill()
        self.float = (fs, sx, sy)

    def sel_path(self, cr, dx=0, dy=0):
        """The selected area as a path: the free-form outline or the rectangle."""
        if self.lasso and len(self.lasso) > 2:
            cr.move_to(self.lasso[0][0] + dx, self.lasso[0][1] + dy)
            for x, y in self.lasso[1:]:
                cr.line_to(x + dx, y + dy)
            cr.close_path()
        else:
            x, y, w, h = self.sel
            cr.rectangle(x + dx, y + dy, w, h)

    def key_out(self, surf, col):
        surf.flush()
        mv = memoryview(surf.get_data()).cast("I")
        rep = (int(col[0] * 255) << 16) | (int(col[1] * 255) << 8) | int(col[2] * 255)
        for i in range(len(mv)):
            if mv[i] & 0xFFFFFF == rep:
                mv[i] = 0
        surf.mark_dirty()

    def commit_float(self):
        if self.float is not None:
            fs, fx, fy = self.float
            cr = self.ctx()
            cr.set_source_surface(fs, fx, fy)
            cr.paint()
            self.float = None
            self.sel = self.lasso = None
            self.redraw()

    def sel_surface(self):
        if self.float is not None:
            return self.float[0]
        if self.sel:
            sx, sy, sw, sh = self.sel
            s = cairo.ImageSurface(cairo.FORMAT_RGB24, sw, sh)
            cr = cairo.Context(s)
            fill(cr, 0, 0, sw, sh, self.bg)
            cr.set_antialias(cairo.ANTIALIAS_NONE)
            self.sel_path(cr, -sx, -sy)
            cr.set_source_surface(self.img, -sx, -sy)
            cr.fill()
            return s
        return None

    def copy(self):
        s = self.sel_surface()
        if s is None:
            return
        pb = Gdk.pixbuf_get_from_surface(s, 0, 0, s.get_width(), s.get_height())
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_image(pb)
        cb.set_can_store(None)                             # still there after Paint is closed

    def cut(self):
        self.copy()
        self.clear_sel()

    def clear_sel(self):
        if self.float is not None:
            self.float = None
            self.sel = None
        elif self.sel:
            self.push_undo()
            cr = self.ctx()
            self.sel_path(cr)
            cr.set_source_rgb(*self.tone(self.bg))
            cr.fill()
            self.sel = self.lasso = None
        self.redraw()

    def paste(self):
        pb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_image()
        if pb is not None:
            self.paste_pixbuf(pb)

    def paste_pixbuf(self, pb):
        self.commit_float()
        w, h = pb.get_width(), pb.get_height()
        big = "No"
        if w > self.img.get_width() or h > self.img.get_height():
            big = message(self.win, "Paint", "The image in the clipboard is larger than the bitmap.\n"
                          "Would you like the bitmap enlarged?", "question", ("Yes", "No", "Cancel"))
            if big not in ("Yes", "No"):
                return
        self.push_undo()
        if big == "Yes":
            self.enlarge(max(w, self.img.get_width()), max(h, self.img.get_height()))
        fs = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
        cr = cairo.Context(fs)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        self.set_tool("select")
        self.float = (fs, 0, 0)
        self.sel = (0, 0, w, h)
        self.redraw()

    def select_all(self):
        self.commit_float()
        self.set_tool("select")
        self.lasso = None
        self.sel = (0, 0, self.img.get_width(), self.img.get_height())
        self.redraw()

    def copy_to(self):
        s = self.sel_surface()
        if s is None:
            return
        bits = self.bits
        fn = self.file_dialog("Copy To", Gtk.FileChooserAction.SAVE, "")
        if fn:
            self.write(s, fn)
        self.bits = bits                                   # the type chosen was for that file only

    def paste_from(self):
        fn = self.file_dialog("Paste From", Gtk.FileChooserAction.OPEN)
        if fn:
            try:
                self.paste_pixbuf(gi_pixbuf.Pixbuf.new_from_file(fn))
            except Exception:
                message(self.win, "Paint", "%s\nPaint cannot read this file." % filetools.shown_path(fn), "warning")

    # ------------------------------------------------------------ text
    def open_text(self, x, y, w, h):
        """The text tool's typing area on the picture, with the Fonts bar."""
        iw, ih = self.img.get_width(), self.img.get_height()
        x, y = min(max(0, x), iw - 20), min(max(0, y), ih - 16)
        w, h = min(max(w, 150 if w < 10 else 20), iw - x), min(max(h, 24), ih - y)
        tv = Gtk.TextView()
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.set_halign(Gtk.Align.START)
        tv.set_valign(Gtk.Align.START)
        tv.set_margin_start(self.ORG + x)
        tv.set_margin_top(self.ORG + y)
        tv.set_size_request(w, h)
        prov = Gtk.CssProvider()
        tv.get_style_context().add_provider(prov, 900)
        self.textbox = {"tv": tv, "css": prov, "x": x, "y": y, "w": w, "h": h}
        self.style_text()
        self.over.add_overlay(tv)
        tv.show()
        tv.grab_focus()
        self.show_fontbar()

    def style_text(self):
        t = self.textbox
        if not t:
            return
        name, size, b, i, u = self.font

        def css(c):
            return "rgb(%d,%d,%d)" % tuple(int(v * 255) for v in c)
        t["css"].load_from_data((
            "textview, textview text { font: %s %s %dpt \"%s\"; color: %s; caret-color: %s; background: %s;"
            " text-decoration-line: %s; }"
            % ("italic" if i else "normal", "bold" if b else "normal", size, name.replace('"', ""), css(self.color_for(1)),
               css(self.color_for(1)), css(self.color_for(3)) if self.opaque else "transparent",
               "underline" if u else "none")).encode())

    def commit_text(self):
        t, self.textbox = self.textbox, None
        if not t:
            return
        buf = t["tv"].get_buffer()
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        t["tv"].destroy()
        if self.fontbar:
            self.fontbar.hide()
        if text.strip():
            from gi.repository import Pango, PangoCairo
            self.push_undo()
            cr = self.ctx()
            cr.rectangle(t["x"], t["y"], t["w"], t["h"])
            cr.clip()
            if self.opaque:
                fill(cr, t["x"], t["y"], t["w"], t["h"], self.color_for(3))
            lay = PangoCairo.create_layout(cr)
            name, size, b, i, u = self.font
            fd = Pango.FontDescription()
            fd.set_family(name)
            fd.set_absolute_size(size * 96 / 72 * Pango.SCALE)
            fd.set_weight(Pango.Weight.BOLD if b else Pango.Weight.NORMAL)
            fd.set_style(Pango.Style.ITALIC if i else Pango.Style.NORMAL)
            lay.set_font_description(fd)
            if u:
                at = Pango.AttrList()
                at.insert(Pango.attr_underline_new(Pango.Underline.SINGLE))
                lay.set_attributes(at)
            lay.set_width(t["w"] * Pango.SCALE)
            lay.set_wrap(Pango.WrapMode.WORD_CHAR)
            lay.set_text(text, -1)
            cr.set_source_rgb(*self.color_for(1))
            cr.move_to(t["x"], t["y"])
            PangoCairo.show_layout(cr, lay)
        self.redraw()

    def toggle_fontbar(self, on):
        self.fontbar_on = on
        self.show_fontbar()

    def show_fontbar(self):
        """The floating "Fonts" bar: font, size, bold, italic, underline."""
        if not (self.textbox and self.fontbar_on):
            if self.fontbar:
                self.fontbar.hide()
            return
        if self.fontbar is None:
            w = Gtk.Window(title="Fonts", transient_for=self.win, resizable=False)
            w.set_type_hint(Gdk.WindowTypeHint.UTILITY)
            w.set_accept_focus(True)
            w.set_skip_taskbar_hint(True)
            w.connect("delete-event", lambda *a: self.mb.items["Text Toolbar"].set_active(False) or True)
            row = Gtk.Box(spacing=4)
            row.set_border_width(4)
            fams = sorted(n for n in (f.get_name() for f in self.win.get_pango_context().list_families()) if not n.startswith("PANELESS "))
            names = Gtk.ComboBoxText()
            for i, f in enumerate(fams):
                names.append_text(f)
                if f == self.font[0]:
                    names.set_active(i)
            if names.get_active() < 0 and fams:
                names.set_active(fams.index("Tahoma") if "Tahoma" in fams else 0)
                self.font[0] = names.get_active_text()
            names.set_wrap_width(1)
            names.set_size_request(170, 21)
            sizes = Gtk.ComboBoxText.new_with_entry()
            for z in (8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24, 26, 28, 36, 48, 72):
                sizes.append_text(str(z))
            sizes.get_child().set_width_chars(4)
            sizes.get_child().set_text(str(self.font[1]))
            sizes.set_size_request(56, 21)
            names.connect("changed", lambda c: self.set_font(0, c.get_active_text()))
            sizes.connect("changed", lambda c: c.get_child().get_text().isdigit()
                          and self.set_font(1, max(4, min(400, int(c.get_child().get_text())))))
            row.pack_start(names, False, False, 0)
            row.pack_start(sizes, False, False, 0)
            for k, (n, tip) in enumerate((("bold", "Bold"), ("italic", "Italic"), ("underline", "Underline"))):
                b = Gtk.ToggleButton()
                b.set_image(Gtk.Image.new_from_file(os.path.join(SHARE, "mspaint", "font-%s.png" % n)))
                b.set_always_show_image(True)
                b.set_tooltip_text(tip)
                b.set_size_request(23, 22)
                b.set_focus_on_click(False)
                b.connect("toggled", lambda w, k=k: self.set_font(2 + k, w.get_active()))
                row.pack_start(b, False, False, 0)
            w.add(row)
            self.fontbar = w
        self.fontbar.show_all()
        x, y = self.win.get_position()
        self.fontbar.move(x + 80, y + 2)
        self.win.present()

    def set_font(self, k, v):
        self.font[k] = v
        self.style_text()

    # ------------------------------------------------------------ thumbnail
    def show_thumb(self, on):
        """View > Zoom > Show Thumbnail: the picture at normal size in a small window, while zoomed in."""
        if not on:
            if self.thumb:
                self.thumb.destroy()
            self.thumb = None
            return
        w = Gtk.Window(title="Thumbnail", transient_for=self.win)
        w.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        w.set_skip_taskbar_hint(True)
        w.set_default_size(130, 130)
        da = Gtk.DrawingArea()

        def draw(a, cr):
            fill(cr, 0, 0, a.get_allocated_width(), a.get_allocated_height(), SHADOW)
            ha, va = self.sw.get_hadjustment(), self.sw.get_vadjustment()
            ox = min(int(ha.get_value() / self.zoom), max(0, self.img.get_width() - a.get_allocated_width()))
            oy = min(int(va.get_value() / self.zoom), max(0, self.img.get_height() - a.get_allocated_height()))
            cr.set_source_surface(self.img, -ox, -oy)
            cr.paint()
            return True
        da.connect("draw", draw)
        for adj in (self.sw.get_hadjustment(), self.sw.get_vadjustment()):
            adj.connect("value-changed", lambda *_: self.thumb and self.thumb.queue_draw())
        w.add(da)
        w.connect("delete-event", lambda *a: self.mb.items["Show Thumbnail"].set_active(False) or True)
        self.thumb = w
        w.show_all()
        x, y = self.win.get_position()
        w.move(x + self.win.get_allocated_width() - 160, y + 60)
        self.win.present()

    # ------------------------------------------------------------ menus: file
    def file_dialog(self, title, action, name=None):
        d = Gtk.FileChooserDialog(title=title, transient_for=self.win, action=action)
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("Save" if action == Gtk.FileChooserAction.SAVE else "Open", Gtk.ResponseType.OK)
        save = action == Gtk.FileChooserAction.SAVE
        kinds = (("Monochrome Bitmap (*.bmp;*.dib)", ["*.bmp", "*.dib"]), ("16 Color Bitmap (*.bmp;*.dib)", ["*.bmp", "*.dib"]),
                 ("256 Color Bitmap (*.bmp;*.dib)", ["*.bmp", "*.dib"]), ("24-bit Bitmap (*.bmp;*.dib)", ["*.bmp", "*.dib"]),
                 ("JPEG (*.jpg;*.jpeg)", ["*.jpg", "*.jpeg"]), ("GIF (*.gif)", ["*.gif"]), ("PNG (*.png)", ["*.png"])) if save else \
                (("Bitmap Files (*.bmp)", ["*.bmp", "*.dib"]), ("JPEG (*.jpg;*.jpeg)", ["*.jpg", "*.jpeg"]),
                 ("GIF (*.gif)", ["*.gif"]), ("PNG (*.png)", ["*.png"]),
                 ("All Picture Files", ["*.bmp", "*.dib", "*.png", "*.jpg", "*.jpeg", "*.gif", "*.tif", "*.tiff"]),
                 ("All Files", ["*"]))
        filters = []
        for kind, pats in kinds:
            f = Gtk.FileFilter()
            filters.append(f)
            f.set_name(kind)
            for p in pats:
                f.add_pattern(p)
                f.add_pattern(p.upper())
            d.add_filter(f)
        if save:
            d.set_do_overwrite_confirmation(True)
            d.set_current_name(name if name is not None else self.save_name())
            ext = os.path.splitext(d.get_current_name() or "")[1].lower()
            d.set_filter(filters[{".jpg": 4, ".jpeg": 4, ".gif": 5, ".png": 6}.get(ext) or
                                 (0 if self.mono else {1: 0, 4: 1, 8: 2}.get(self.bits, 3))])
        r = d.run()
        fn = d.get_filename() if r == Gtk.ResponseType.OK else None
        k = filters.index(d.get_filter()) if d.get_filter() in filters else 3
        d.destroy()
        if fn and save:
            self.bits = {0: 1, 1: 4, 2: 8}.get(k, 24)
            stem, ext = os.path.splitext(fn)
            want = (".bmp", ".bmp", ".bmp", ".bmp", ".jpg", ".gif", ".png")[k]
            # a type other than the name's: the type decides, so the file is what its name says
            if not ext or (k > 3 and ext.lower() in FORMATS and FORMATS[ext.lower()] != FORMATS[want]):
                fn = stem + want
                if os.path.exists(fn) and message(self.win, "Paint", "%s already exists.\nDo you want to replace it?"
                                                  % fn, "warning", ("Yes", "No"), "No") != "Yes":
                    return None
        return fn

    bits, own = 24, False                                  # own: a two-colour file whose colours are not black and white

    # -- File menu: recent files, printing
    def changed(self):
        """Selection, undo or zoom changed: the shortcuts follow the menu items' state, so it must always be right."""
        if not self._pending:
            self._pending = GLib.idle_add(self.update_menus, False, priority=GLib.PRIORITY_HIGH_IDLE)

    _pending = 0

    def update_menus(self, opening=True):
        self._pending = 0
        on = self.sel is not None or self.float is not None
        it = self.mb.items
        if opening:
            self.can_paste = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_is_image_available()
        for name, ok in (("Undo", bool(self.undo_stack)), ("Repeat", bool(self.redo_stack)), ("Cut", on), ("Copy", on),
                         ("Clear Selection", on), ("Copy To...", on), ("Paste", self.can_paste),
                         ("Show Grid", self.zoom >= 3), ("Show Thumbnail", self.zoom > 1), ("Clear Image", not on),
                         ("Text Toolbar", self.textbox is not None)):
            it[name].set_sensitive(ok)
        if opening:
            self.fill_recent()
        return False

    def fill_recent(self):
        it = self.mb.items["Recent File"]
        menu = it.get_parent()
        if menu is None:                # the window is closing
            return
        for w in self.recent_items:
            menu.remove(w)
        self.recent_items = []
        files = [f for f in self.ini["mspaint"].get("recent", "").split("\t") if f]
        it.set_visible(not files)
        it.set_no_show_all(bool(files))
        pos = menu.get_children().index(it)
        for k, f in enumerate(files):
            w = Gtk.MenuItem.new_with_mnemonic("_%d %s" % (k + 1, os.path.basename(f).replace("_", "__")))
            w.connect("activate", lambda _w, f=f: self.confirm_save() and self.load(f))
            menu.insert(w, pos + 1 + k)
            w.show()
            self.recent_items.append(w)

    def add_recent(self, fn):
        files = [f for f in self.ini["mspaint"].get("recent", "").split("\t") if f and f != fn]
        self.ini["mspaint"]["recent"] = "\t".join([fn] + files[:3])
        self.save_settings()

    def print_job(self, action):
        self.commit_text()
        op = Gtk.PrintOperation()
        op.set_job_name("%s - Paint" % (os.path.basename(self.path) if self.path else "untitled"))
        op.set_n_pages(1)
        if self.page:
            op.set_default_page_setup(self.page)

        def page(_op, ctx, _n):
            cr = ctx.get_cairo_context()
            k = min(ctx.get_dpi_x() / 96, ctx.get_width() / self.img.get_width(), ctx.get_height() / self.img.get_height())
            cr.scale(k, k)
            cr.set_source_surface(self.img, 0, 0)
            cr.paint()
        op.connect("draw-page", page)
        try:
            op.run(action, self.win)
        except GLib.Error as e:
            message(self.win, "Paint", w2kdlg().S("mspaint", 2248) or e.message, "error")

    page = None

    def print_(self):
        self.print_job(Gtk.PrintOperationAction.PRINT_DIALOG)

    def print_preview(self):
        from .preview import Preview
        if self.view:
            return
        self.commit_text()
        self.commit_float()
        ps, PT = self.page or Gtk.PageSetup(), Gtk.Unit.POINTS

        def page(cr):
            z = min(.75, ps.get_page_width(PT) / self.img.get_width(), ps.get_page_height(PT) / self.img.get_height())
            cr.translate(ps.get_left_margin(PT), ps.get_top_margin(PT))
            cr.scale(z, z)
            cr.set_source_surface(self.img, 0, 0)
            cr.paint()

        def show(t):
            self.help_text = t or None
            self.status.queue_draw()

        def closed():
            self.view = None

        def go():
            self.view.close()
            self.print_()
        self.view = Preview(self.win, self.vb, [page], ps, go, keep=(self.status,), show=show, closed=closed)

    view = None

    def page_setup(self):
        self.page = Gtk.print_run_page_setup_dialog(self.win, self.page, Gtk.PrintSettings())

    def send(self):
        if (not self.path or self.dirty) and not self.save():
            return
        import subprocess
        try:
            subprocess.Popen(["xdg-email", "--attach", self.path])
        except OSError:
            message(self.win, "Paint", "Send Mail failed to send message.", "error")

    def confirm_save(self):
        self.commit_text()
        if not self.dirty:
            return True
        name = os.path.basename(self.path) if self.path else "untitled"
        r = message(self.win, "Paint", "Save changes to %s?" % name, "warning", ("Yes", "No", "Cancel"))
        if r == "Yes":
            return self.save()
        return r == "No"

    def new(self):
        if self.confirm_save():
            self.path, self.bits, self.own = None, 24, False
            self.new_image(*self.default_size())
            self.title()

    def open(self):
        if not self.confirm_save():
            return
        fn = self.file_dialog("Open", Gtk.FileChooserAction.OPEN)
        if fn:
            self.load(fn)

    def load(self, fn):
        try:
            pb = gi_pixbuf.Pixbuf.new_from_file(fn)
        except Exception:                                  # the loader's own words name Linux paths and parts
            message(self.win, "Paint", "%s\nPaint cannot read this file." % filetools.shown_path(fn), "warning")
            return
        self.new_image(pb.get_width(), pb.get_height())
        cr = cairo.Context(self.img)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        self.path = os.path.abspath(fn)
        self.bits, self.own = file_bits(fn)
        if (self.bits == 1) != self.mono and (self.bits != 1 or not self.own):
            self.set_mono(self.bits == 1)
        self.dirty = False
        self.title()
        self.add_recent(self.path)

    def write(self, surf, fn):
        fmt = FORMATS.get(os.path.splitext(fn)[1].lower(), "bmp")
        try:
            if fmt == "bmp" and (self.bits < 24 or self.mono):
                data = indexed_bmp(surf, 1 if self.mono else self.bits, self.own)
            elif fmt == "gif":
                data = gif(surf)
            else:
                pb = Gdk.pixbuf_get_from_surface(surf, 0, 0, surf.get_width(), surf.get_height())
                data = pb.save_to_bufferv(fmt, *((["quality"], ["90"]) if fmt == "jpeg" else ([], [])))[1]
            filetools.write_file(fn, data)
            return True
        except PermissionError:
            message(self.win, "Paint", "%s\nThis file is read-only, or you do not have permission to change it.\n"
                    "Save it with a different file name." % filetools.shown_path(fn), "warning")
        except Exception as e:  # noqa: BLE001
            message(self.win, "Paint", "%s\n%s" % (filetools.shown_path(fn), getattr(e, "strerror", None) or getattr(e, "message", None) or e), "error")
        return False

    def save(self):
        self.commit_text()
        self.commit_float()
        if not self.path or os.path.splitext(self.path)[1].lower() not in FORMATS:
            return self.save_as()                          # new, or read from a type Paint does not write
        if self.write(self.img, self.path):
            self.dirty = False
            self.add_recent(os.path.abspath(self.path))
            return True
        return False

    def save_name(self):
        if not self.path:
            return "untitled.bmp"
        stem, ext = os.path.splitext(os.path.basename(self.path))
        return stem + (ext if ext.lower() in FORMATS else ".bmp")

    def save_as(self):
        self.commit_text()
        self.commit_float()
        bits = self.bits
        fn = self.file_dialog("Save As", Gtk.FileChooserAction.SAVE)
        if not fn:
            return False
        if self.bits < min(bits, 24) and not self.mono and message(
                self.win, "Paint", w2kdlg().S("mspaint", 2297), "warning", ("Yes", "No")) != "Yes":
            self.bits = bits
            return False
        old = self.path
        self.path = fn
        if self.save():
            self.title()
            return True
        self.path, self.bits = old, bits                   # not saved: still the old picture
        return False

    def wallpaper(self, mode):
        self.commit_float()
        if not self.path or self.dirty:
            message(self.win, "Paint", w2kdlg().S("mspaint", 7057), "warning")
            if not self.save():
                return
        import subprocess
        style = "1" if mode == "centered" else "2"
        try:
            out = subprocess.run(["xfconf-query", "-c", "xfce4-desktop", "-l"], capture_output=True, text=True).stdout
            for prop in out.split():
                if prop.endswith("/last-image"):
                    subprocess.run(["xfconf-query", "-c", "xfce4-desktop", "-p", prop, "-s", self.path])
                elif prop.endswith("/image-style"):
                    subprocess.run(["xfconf-query", "-c", "xfce4-desktop", "-p", prop, "-s", style])
        except OSError:
            pass

    # ------------------------------------------------------------ menus: view
    def toggle_tools(self, on):
        self.toolbox.set_visible(on)

    def toggle_colors(self, on):
        self.colorbox.set_visible(on)

    def toggle_status(self, on):
        self.status.set_visible(on)

    def set_zoom(self, z):
        self.commit_text()
        self.zoom = z
        if z == 1 and self.thumb:
            self.mb.items["Show Thumbnail"].set_active(False)
        self.resize_canvas()
        self.toolbox.queue_draw()

    def set_grid(self, on):
        self.grid = on
        self.redraw()

    def zoom_custom(self):
        d = dialog(self.win, "mspaint", 108)
        p = d.page
        p.text(1081, "%d%%" % (self.zoom * 100))
        ids = {1: 1082, 2: 1083, 4: 1084, 6: 1085, 8: 1086}
        p.check(ids.get(self.zoom, 1082), True)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.set_zoom(next(z for z, cid in ids.items() if p.check(cid)))
        d.destroy()

    def view_bitmap(self):
        w = Gtk.Window(type=Gtk.WindowType.TOPLEVEL, title='Paint', skip_taskbar_hint=True)
        w.fullscreen()
        da = Gtk.DrawingArea()

        def draw(widget, cr):
            a = widget.get_allocation()
            cr.set_source_rgb(*SHADOW)
            cr.paint()
            cr.set_source_surface(self.img, (a.width - self.img.get_width()) // 2,
                                  (a.height - self.img.get_height()) // 2)
            cr.paint()
            return True
        da.connect("draw", draw)
        w.add(da)
        w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        w.connect("button-press-event", lambda *a: w.destroy())
        w.connect("key-press-event", lambda *a: w.destroy())
        w.show_all()

    # ------------------------------------------------------------ menus: image
    def transform_img(self, fn, size=None):
        """fn(cr, w, h) sets the transform; size(w, h) gives the new size. Works on the selection if there is one."""
        self.commit_text()
        if self.sel and self.float is None:
            self.lift_selection()
        elif self.float is None:
            self.push_undo()
        src = self.float[0] if self.float else self.img
        w, h = src.get_width(), src.get_height()
        nw, nh = size(w, h) if size else (w, h)
        dst = cairo.ImageSurface(cairo.FORMAT_ARGB32 if self.float else cairo.FORMAT_RGB24, nw, nh)
        cr = cairo.Context(dst)
        if not self.float or self.opaque:
            cr.set_source_rgb(*self.tone(self.bg))
            cr.paint()
        fn(cr, w, h)
        cr.set_source_surface(src, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_NEAREST)
        cr.paint()
        if self.float:
            _, x, y = self.float
            self.float, self.sel, self.lasso = (dst, x, y), (x, y, nw, nh), None
            self.redraw()
        else:
            self.img = dst
            self.resize_canvas()

    def flip_rotate(self):
        d = dialog(self.win, "mspaint", 112)
        p = d.page
        p.check(1087, True)
        p.check(1090, True)

        def angles(*_):
            for cid in (1090, 1091, 1092):
                p.sensitive(cid, p.check(1089))
        for cid in (1087, 1088, 1089):
            p.on(cid, "toggled", angles)
        angles()
        d.show_all()
        ok = d.run() == Gtk.ResponseType.OK
        k = next(i for i, c in enumerate((1087, 1088, 1089)) if p.check(c))
        a = next(i for i, c in enumerate((1090, 1091, 1092)) if p.check(c))
        d.destroy()
        if not ok:
            return
        k = 2 + a if k == 2 else k
        self.transform_img((lambda cr, w, h: (cr.translate(w, 0), cr.scale(-1, 1)),
                            lambda cr, w, h: (cr.translate(0, h), cr.scale(1, -1)),
                            lambda cr, w, h: cr.transform(cairo.Matrix(0, 1, -1, 0, h, 0)),
                            lambda cr, w, h: cr.transform(cairo.Matrix(-1, 0, 0, -1, w, h)),
                            lambda cr, w, h: cr.transform(cairo.Matrix(0, -1, 1, 0, 0, w)))[k],
                           (lambda w, h: (h, w)) if k in (2, 4) else None)

    def stretch(self):
        d = dialog(self.win, "mspaint", 113)
        p = d.page
        for cid, n in ((1055, 114), (1056, 115), (1057, 116), (1058, 117)):
            p.w[cid].set_from_file(os.path.join(SHARE, "mspaint", "ico-%d.png" % n))
        for cid, v in ((1019, "100"), (1020, "100"), (1021, "0"), (1022, "0")):
            p.text(cid, v)
        p.w[1019].grab_focus()
        d.show_all()
        ok, vals = d.run() == Gtk.ResponseType.OK, [p.text(c) for c in (1019, 1020, 1021, 1022)]
        d.destroy()
        if not ok:
            return
        try:
            sx, sy, kx, ky = map(int, vals)
            assert 1 <= sx <= 500 and 1 <= sy <= 500 and abs(kx) <= 89 and abs(ky) <= 89
        except (ValueError, AssertionError):
            message(self.win, "Paint", "Stretch is an integer between 1 and 500, and skew is an integer between -89 and 89.",
                    "warning")
            return
        if (sx, sy, kx, ky) == (100, 100, 0, 0):
            return
        tx, ty = math.tan(math.radians(kx)), math.tan(math.radians(ky))

        def scaled(w, h):
            return max(1, round(w * sx / 100)), max(1, round(h * sy / 100))

        def size(w, h):
            nw, nh = scaled(w, h)
            return nw + int(abs(tx) * nh), nh + int(abs(ty) * nw)

        def tf(cr, w, h):
            nw, nh = scaled(w, h)
            cr.transform(cairo.Matrix(1, ty, tx, 1, max(0, -tx * nh), max(0, -ty * nw)))
            cr.scale(nw / w, nh / h)
        self.transform_img(tf, size)

    def invert(self):
        self.commit_text()
        if self.float is None:
            self.push_undo()
        cr = cairo.Context(self.float[0] if self.float else self.img)
        cr.set_operator(cairo.OPERATOR_DIFFERENCE)
        cr.set_source_rgb(1, 1, 1)
        if self.sel and self.float is None:
            cr.set_antialias(cairo.ANTIALIAS_NONE)
            self.sel_path(cr)
            cr.fill()
        else:
            if self.float:                           # leave the see-through part alone
                cr.set_operator(cairo.OPERATOR_DIFFERENCE)
                cr.mask_surface(self.float[0], 0, 0) if not self.opaque or self.lasso else cr.paint()
            else:
                cr.paint()
        self.redraw()

    def enlarge(self, nw, nh):
        old = self.img
        self.img = cairo.ImageSurface(cairo.FORMAT_RGB24, nw, nh)
        cr = cairo.Context(self.img)
        cr.set_source_rgb(*self.bg)
        cr.paint()
        cr.set_source_surface(old, 0, 0)
        cr.paint()
        self.resize_canvas()

    def attributes(self):
        d = dialog(self.win, "mspaint", 105)
        p = d.page
        m = w2kdlg()
        saved, size = m.S("mspaint", 41755), m.S("mspaint", 41756)
        if self.path and os.path.exists(self.path):
            import time
            st = os.stat(self.path)
            saved = m.S("mspaint", 41757).replace("%s", time.strftime("%m/%d/%Y %I:%M %p", time.localtime(st.st_mtime)))
            size = m.S("mspaint", 41758).replace("%s", "{:,}".format(st.st_size))
        p.text(1071, saved.replace("\t", "   "))
        p.text(1072, size.replace("\t", "       "))
        px = [self.img.get_width(), self.img.get_height()]
        unit = {1028: 96.0, 1029: 96 / 2.54, 1030: 1.0}
        busy = [False]

        def cur():
            return next(u for c, u in unit.items() if p.check(c))

        def show(*_):
            busy[0] = True
            for cid, v in zip((264, 266), px):
                p.text(cid, str(v) if cur() == 1 else "%.2f" % (v / cur()))
            busy[0] = False

        def typed(k, cid):
            if not busy[0]:
                try:
                    px[k] = int(round(float(p.text(cid)) * cur()))
                except ValueError:
                    px[k] = 0
        p.check(1030, True)
        p.check(1079 if self.mono else 1080, True)
        show()
        for cid in unit:
            p.on(cid, "toggled", lambda w: w.get_active() and show())
        for k, cid in enumerate((264, 266)):
            p.on(cid, "changed", lambda w, k=k, cid=cid: typed(k, cid))
        for cid in (1068, 1069, 1070):
            p.sensitive(cid, False)                  # only for GIF pictures in the original

        def default():
            px[:] = self.half_screen()
            show()
        p.click(280, default)
        p.w[264].grab_focus()
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            if min(px) < 1:
                message(d, "Paint", m.S("mspaint", 2299), "warning")
                continue
            mono = p.check(1079)
            if mono and not self.mono:
                if message(d, "Paint", m.S("mspaint", 2298), "warning", ("Yes", "No")) != "Yes":
                    p.check(1080, True)
                    mono = False
            if tuple(px) != (self.img.get_width(), self.img.get_height()):
                self.commit_text()
                self.commit_float()
                self.push_undo()
                self.enlarge(*px)
                self.remember_size()
            if mono != self.mono:
                self.set_mono(mono)
            break
        d.destroy()

    def set_mono(self, on):
        self.mono = on
        if on:
            self.dirty = True
            self.undo_stack, self.redo_stack = [], []
            self.img.flush()
            mv = memoryview(self.img.get_data()).cast("I")
            for i, v in enumerate(mv):
                mv[i] = 0xFFFFFF if 77 * (v >> 16 & 255) + 151 * (v >> 8 & 255) + 28 * (v & 255) >= 32768 else 0
            self.img.mark_dirty()
        n = len(PALETTE)
        self.palette = [(k / (n / 2 - 1) / 2,) * 3 if k < n // 2 else (1 - (k - n // 2) / (n / 2 - 1) / 2,) * 3
                        for k in range(n)] if on else [rgb(c) for c in PALETTE]
        self.fg, self.bg = BLACK, WHITE
        self.colorbox.queue_draw()
        self.redraw()

    def clear_image(self):
        self.commit_text()
        self.commit_float()
        self.push_undo()
        cr = cairo.Context(self.img)
        cr.set_source_rgb(*self.bg)
        cr.paint()
        self.redraw()

    def set_opaque(self, on):
        self.opaque = on
        self.style_text()
        self.toolbox.queue_draw()

    def edit_colors(self, idx=None):
        from .colordlg import choose
        new = choose(self.win, self.fg if idx is None else self.palette[idx], w2kdlg().S("mspaint", 41751, "Edit Colors"))
        if new is None:
            return
        if idx is None:
            idx = self.palette.index(self.fg) if self.fg in self.palette else None
        if idx is not None:
            self.palette[idx] = new
        self.fg = new
        self.style_text()
        self.colorbox.queue_draw()

    # ------------------------------------------------------------ misc
    def on_key(self, w, ev):
        name = Gdk.keyval_name(ev.keyval) or ""
        if name == "F1":
            help_topics(self.win, "mspaint")
            return True
        if self.textbox and name in ("Delete", "Return") or self.textbox and ev.state & Gdk.ModifierType.CONTROL_MASK \
                and name in ("a", "c", "v", "x", "z"):
            return self.textbox["tv"].event(ev)      # editing keys belong to the text, not to the picture
        if name == "Delete" and self.sel:
            self.clear_sel()
            return True
        if name == "Escape" and self.textbox:
            self.commit_text()
            return True
        if name == "Escape":
            if self.poly or self.curve:
                self.finish_shape()
            elif self.float is not None or self.sel:
                self.commit_float()
                self.sel = None
                self.redraw()
            return True
        if name == "Return" and self.poly:
            self.finish_shape(close=True)
            return True
        return False

    def on_close(self, *_):
        if not self.confirm_save():
            return True
        filetools.remember_place(self.win, self.ini["mspaint"])
        self.save_settings()
        Gtk.main_quit()
        return False

    def quit(self):
        self.on_close()


FORMATS = {".bmp": "bmp", ".dib": "bmp", ".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".jpe": "jpeg", ".gif": "gif",
           ".tif": "tiff", ".tiff": "tiff", ".ico": "ico"}


def file_bits(fn):
    """Colour depth of a picture file for Save (1, 4, 8 or 24), and whether a 1-bit file has colours of its own."""
    with open(fn, "rb") as f:
        h = f.read(62)
    if h[:3] == b"GIF":
        return 8, False
    if h[:2] != b"BM" or len(h) < 62:
        return 24, False
    bits = struct.unpack_from("<H", h, 28)[0]
    if bits == 1:
        at = 14 + struct.unpack_from("<I", h, 14)[0]
        return 1, at == 54 and {h[54:57], h[58:61]} != {b"\0\0\0", b"\xff\xff\xff"}
    return (bits if bits in (4, 8) else 24), False


def gif(surf):
    """GIF file (GdkPixbuf only reads them)."""
    from io import BytesIO
    from PIL import Image
    surf.flush()
    im = Image.frombuffer("RGB", (surf.get_width(), surf.get_height()), bytes(surf.get_data()), "raw", "BGRX", surf.get_stride(), 1)
    out = BytesIO()
    im.quantize(256, dither=Image.Dither.NONE).save(out, "GIF")
    return out.getvalue()


def indexed_bmp(surf, bits, own=False):
    """1, 4 and 8 bit .bmp files. A picture with no more colours than fit keeps them exactly; else the Windows system palette
    or the 6x6x6 cube. own: also for two colours."""
    if bits == 1:
        pal = [(0, 0, 0), (255, 255, 255)]
    elif bits == 4:
        pal = [tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) for c in
               "000000 800000 008000 808000 000080 800080 008080 808080 C0C0C0 FF0000 00FF00 FFFF00 0000FF FF00FF 00FFFF FFFFFF".split()]
    else:
        pal = [(r, g, b) for r in range(0, 256, 51) for g in range(0, 256, 51) for b in range(0, 256, 51)] + \
              [(v, v, v) for v in range(4, 254, 7)] + [(128, 0, 0), (0, 128, 0), (0, 0, 128), (192, 192, 192)]
    surf.flush()
    w, h, sp = surf.get_width(), surf.get_height(), surf.get_stride() // 4
    mv = memoryview(surf.get_data()).cast("I")
    if bits > 1 or own:
        cols = set()
        for y in range(h):
            cols.update(v & 0xFFFFFF for v in set(mv[y * sp:y * sp + w]))
            if len(cols) > 1 << bits:
                break
        else:
            cols = {(v >> 16, v >> 8 & 255, v & 255) for v in cols}
            if not cols <= set(pal):
                pal = sorted(cols)
    seen, stride, rows = {}, (w * bits + 31) // 32 * 4, []
    for y in range(h - 1, -1, -1):
        line, acc, n = bytearray(), 0, 0
        for v in mv[y * sp:y * sp + w]:
            v &= 0xFFFFFF
            i = seen.get(v)
            if i is None:
                r, g, b = v >> 16, v >> 8 & 255, v & 255
                i = seen[v] = min(range(len(pal)), key=lambda k: (pal[k][0] - r) ** 2 + (pal[k][1] - g) ** 2 + (pal[k][2] - b) ** 2)
            acc, n = acc << bits | i, n + bits
            if n == 8:
                line.append(acc)
                acc = n = 0
        if n:
            line.append(acc << 8 - n)
        rows.append(bytes(line).ljust(stride, b"\0"))
    data = b"".join(rows)
    table = b"".join(struct.pack("<4B", b, g, r, 0) for r, g, b in pal)
    off = 54 + len(table)
    return struct.pack("<2sIHHI", b"BM", off + len(data), 0, 0, off) + \
        struct.pack("<IiiHHIIiiII", 40, w, h, 1, bits, 0, len(data), 3780, 3780, len(pal), 0) + table + data


def main(argv=None):
    path = argv[1] if argv and len(argv) > 1 else None
    Paint(path)
    Gtk.main()


if __name__ == "__main__":
    main(sys.argv)
