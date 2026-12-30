"""What stands where in Tools > Options of Word 2000, Excel 2000 and PowerPoint 2000, in pixels.
Written by us: the places and underlined letters were read from pictures of the original windows, no file of Office is used.
A control's first word is the setting it shows (paneless_options.py in Office's extension); '' = nothing behind it in LibreOffice: grey.
y is always the middle of the line."""

HEAD, TEXT, CHECK, RADIO, EDIT, COMBO, BUTTON, SPIN, LIST, BOX, AREA = range(11)


def head(y, t, x=3): return (HEAD, '', x, y, 0, 13, t, {})
def text(x, y, t, w=0, **o): return (TEXT, o.pop('key', ''), x, y, w, 13, t, o)
def check(key, x, y, t, on=False, **o): return (CHECK, key, x, y, 0, 16, t, dict(o, on=on))
def radio(key, x, y, t, val=None, **o): return (RADIO, key, x, y, 0, 16, t, dict(o, val=val))
def edit(key, x, y, w, **o): return (EDIT, key, x, y, w, 20, '', o)
def combo(key, x, y, w, items=(), **o): return (COMBO, key, x, y, w, 21, '', dict(o, items=items))
def button(key, x, y, w, t, **o): return (BUTTON, key, x, y, w, 24, t, o)
def spin(key, x, y, w, lo, hi, **o): return (SPIN, key, x, y, w, 20, '', dict(o, lo=lo, hi=hi))
def lst(key, x, y, w, h, **o): return (LIST, key, x, y, w, h, '', o)        # y of these three: the upper edge
def box(key, x, y, w, h, t='', **o): return (BOX, key, x, y, w, h, t, o)
def area(key, x, y, w, h, **o): return (AREA, key, x, y, w, h, '', o)


COLORS = [('Black', 0x000000), ('Blue', 0x0000FF), ('Turquoise', 0x00FFFF), ('Bright Green', 0x00FF00), ('Pink', 0xFF00FF), ('Red', 0xFF0000),
          ('Yellow', 0xFFFF00), ('White', 0xFFFFFF), ('Dark Blue', 0x000080), ('Teal', 0x008080), ('Green', 0x008000), ('Violet', 0x800080),
          ('Dark Red', 0x800000), ('Dark Yellow', 0x808000), ('Gray-50%', 0x808080), ('Gray-25%', 0xC0C0C0)]
AUTHOR = [(-1, 'By author')] + [(v, n) for n, v in COLORS]
AUTO = [(-1, 'Auto')] + [(v, n) for n, v in COLORS]
MARK = [(0, '(none)'), (1, 'Bold'), (2, 'Italic'), (3, 'Underline'), (4, 'Double underline')]
DELMARK = [(0, '(none)'), (3, 'Strikethrough')]
LINES = [(0, '(none)'), (1, 'Left border'), (2, 'Right border'), (3, 'Outside border')]
UNITS = [(8, 'Inches'), (2, 'Centimeters'), (1, 'Millimeters'), (6, 'Points'), (7, 'Picas')]

# the 56 colours of an Excel 2000 workbook, as the Color page shows them
PALETTE = ((0x000000, 0x993300, 0x333300, 0x003300, 0x003366, 0x000080, 0x333399, 0x333333),
           (0x800000, 0xFF6600, 0x808000, 0x008000, 0x008080, 0x0000FF, 0x666699, 0x808080),
           (0xFF0000, 0xFF9900, 0x99CC00, 0x339966, 0x33CCCC, 0x3366FF, 0x800080, 0x969696),
           (0xFF00FF, 0xFFCC00, 0xFFFF00, 0x00FF00, 0x00FFFF, 0x00CCFF, 0x993366, 0xC0C0C0),
           (0xFF99CC, 0xFFCC99, 0xFFFF99, 0xCCFFCC, 0xCCFFFF, 0x99CCFF, 0xCC99FF, 0xFFFFFF),
           (0x9999FF, 0x993366, 0xFFFFCC, 0xCCFFFF, 0x660066, 0xFF8080, 0x0066CC, 0xCCCCFF),
           (0x000080, 0xFF00FF, 0xFFFF00, 0x00FFFF, 0x800080, 0x800000, 0x008080, 0x0000FF))
GRID = [(0xC0C0C0, 'Automatic')] + [(v, n) for n, v in COLORS if v != 0xC0C0C0]


def track(y, title, k, marks, colors, sample):
    return [head(y, title), text(12, y + 23, 'M&ark:' if k == 'ins' else 'Ma&rk:' if k == 'del' else 'Mar&k:' if k == 'fmt' else '&Mark:'),
            combo(k + '_mark', 62, y + 23, 128, marks), text(12, y + 48, {'ins': '&Color:', 'del': 'Co&lor:', 'fmt': 'C&olor:', 'line': 'Colo&r:'}[k]),
            combo(k + '_color', 62, y + 48, 128, colors, swatch=True), text(214, y + 14, 'Preview'), area(k + '_preview', 214, y + 23, 160, 36, sample=sample)]


WORD = (394, 322, [
    ['View', 'General', 'Edit', 'Print', 'Save', 'Spelling & Grammar'],
    ['Track Changes', 'User Information', 'Compatibility', 'File Locations']], {
    'View': [
        head(14, 'Show'),
        check('', 13, 32, '&Highlight', True), check('bookmarks', 13, 50, 'Boo&kmarks'), check('statusbar', 13, 68, 'Stat&us bar'), check('tips', 13, 86, 'Scree&nTips'),
        check('', 136, 32, 'A&nimated text', True), check('hscroll', 136, 50, 'Hori&zontal scroll bar'), check('vscroll', 136, 68, 'Vertical scroll &bar'),
        check('placeholders', 136, 86, '&Picture placeholders'),
        check('codes', 274, 32, '&Field codes'), text(274, 52, 'Fi&eld shading:'), combo('shading', 274, 71, 112, [(False, 'Never'), (True, 'Always')]),
        head(109, 'Formatting marks'),
        check('marks.tabs', 13, 127, '&Tab characters'), check('marks.spaces', 13, 145, '&Spaces'), check('marks.paras', 13, 163, 'Paragraph &marks'),
        check('marks.hidden', 136, 127, 'H&idden text'), check('marks.hyphens', 136, 145, 'Optional h&yphens'), check('marks.all', 136, 163, '&All'),
        head(186, 'Print and Web Layout options'),
        check('drawings', 13, 204, 'Dra&wings'), check('', 13, 222, 'Object an&chors'),
        check('bounds', 136, 204, 'Te&xt boundaries'), check('vruler', 136, 222, 'Verti&cal ruler (Print view only)'),
        head(245, 'Outline and Normal options'),
        check('', 13, 263, '&Wrap to window'), check('', 13, 283, '&Draft font'),
        text(136, 264, 'St&yle area width:', off=True), spin('', 240, 262, 79, 0, 0, shown='0"')],
    'General': [
        head(14, 'General options'),
        check('', 13, 32, 'Background repagination', True), check('blue', 13, 50, 'Bl&ue background, white text'), check('', 13, 68, 'Provide feedback with &sound'),
        check('', 13, 86, 'Provide feedbac&k with animation'), check('', 13, 104, 'Confirm con&version at Open'), check('links', 13, 122, 'Update automatic &links at Open'),
        check('', 13, 140, 'Mail as a&ttachment', True), check('recent.on', 13, 158, '&Recently used file list:'), spin('recent', 150, 158, 52, 1, 9), text(210, 159, '&entries'),
        check('', 13, 176, 'Help for &WordPerfect users'), check('', 13, 194, 'Navigation keys for Wor&dPerfect users'),
        text(7, 223, '&Measurement units:'), combo('units', 150, 222, 104, UNITS), check('', 30, 245, 'Show pi&xels for HTML features'),
        button('', 162, 304, 110, 'We&b Options...'), button('', 279, 304, 110, 'E-mai&l Options...')],
    'Edit': [
        head(14, 'Editing options'),
        check('', 13, 32, '&Typing replaces selection', True), check('dragdrop', 13, 50, '&Drag-and-drop text editing'), check('inspaste', 13, 68, '&Use the INS key for paste'),
        check('overtype', 13, 86, 'O&vertype mode'), text(12, 112, '&Picture editor:', off=True), combo('', 12, 131, 162, shown='Microsoft Word'),
        check('', 183, 32, 'Use smart cut and pa&ste'), check('', 183, 50, 'Tabs and &backspace set left indent'), check('', 183, 68, '&Allow accented uppercase in French'),
        check('', 183, 86, 'When selecting, automatically select'), text(202, 100, 'entire &word', off=True),
        head(160, 'Click and type'), check('clicktype', 13, 179, 'Enable &click and type'), text(12, 202, 'D&efault paragraph style:', off=True), combo('', 203, 202, 184, shown='Normal')],
    'Print': [
        head(14, 'Printing options'),
        check('', 13, 32, '&Draft output'), check('', 13, 50, '&Update fields', True), check('', 13, 68, 'Update &links'), check('', 13, 86, 'Allow A4/Letter paper re&sizing', True),
        check('', 222, 32, '&Background printing', True), check('', 222, 50, 'Print PostScript over te&xt'), check('', 222, 68, '&Reverse print order'),
        head(110, 'Include with document'),
        check('', 13, 129, 'Document &properties'), check('', 13, 148, '&Field codes'), check('print_notes', 13, 167, '&Comments'),
        check('print_hidden', 183, 129, 'H&idden text'), check('print_drawings', 183, 148, 'Dra&wing objects'),
        head(190, 'Options for current document only'), check('', 13, 208, 'Pri&nt data only for forms'),
        text(12, 236, 'Default &tray:', off=True), combo('', 93, 236, 168, shown='Use printer settings'),
        head(262, 'Options for Duplex Printing'), check('', 13, 281, 'Fr&ont of the sheet', True), check('', 183, 281, 'B&ack of the sheet', True)],
    'Save': [
        head(14, 'Save options'),
        check('backup', 13, 32, 'Always create &backup copy'), check('', 13, 50, 'Allow &fast saves'), check('', 13, 68, '&Allow background saves', True), check('embed', 13, 86, '&Embed TrueType fonts'),
        check('embed_used', 30, 104, 'Embed characters i&n use only'),
        check('props', 193, 32, 'Prompt for document propert&ies'), check('', 193, 50, 'Pr&ompt to save Normal template'), check('', 193, 68, 'Save &data only for forms'),
        check('autorec', 13, 124, '&Save AutoRecover info every:'), spin('autorec_min', 220, 124, 57, 1, 120), text(282, 125, '&minutes'),
        text(9, 153, 'Save &Word files as:'), combo('format', 125, 153, 262, 'formats'), check('', 13, 176, 'Disab&le features not supported by Word 97'),
        head(204, 'File sharing options for "%s"'),
        text(12, 226, '&Password to open:', off=True), edit('', 12, 244, 160), text(212, 226, 'Password to &modify:', off=True), edit('', 212, 244, 160),
        check('readonly', 13, 270, '&Read-only recommended')],
    'Spelling & Grammar': [
        head(14, 'Spelling'),
        check('spell_type', 13, 32, 'Check s&pelling as you type'), check('', 13, 50, 'Hide &spelling errors in this document'), check('', 13, 68, 'A&lways suggest corrections', True),
        check('', 13, 86, 'Suggest from &main dictionary only'), check('spell_upper', 13, 104, 'Ignore words in &UPPERCASE'), check('spell_digits', 13, 122, 'Ignore words with num&bers'),
        check('', 13, 140, 'Ignore Internet and &file addresses', True), text(214, 86, '&Custom dictionary:', off=True), combo('', 214, 105, 173, shown='CUSTOM.DIC'), button('', 277, 134, 110, '&Dictionaries...'),
        head(166, 'Grammar'),
        check('gram_type', 13, 185, 'Check &grammar as you type'), check('', 13, 203, 'Hide gramma&tical errors in this document'), check('gram_spell', 13, 221, 'C&heck grammar with spelling'),
        check('', 13, 239, 'Show &readability statistics'), text(245, 185, '&Writing style:', off=True), combo('', 245, 204, 142, shown='Standard'), button('', 277, 232, 110, 'S&ettings...'),
        button('!recheck', 14, 270, 122, 'Chec&k Document')],
    'Track Changes': track(14, 'Inserted text', 'ins', MARK, AUTHOR, 'Inserted text') + track(90, 'Deleted text', 'del', DELMARK, AUTHOR, 'Deleted text')
        + track(166, 'Changed formatting', 'fmt', MARK, AUTHOR, 'Changed formatting') + track(242, 'Changed lines', 'line', LINES, AUTO, ''),
    'User Information': [
        head(14, 'User information'), text(13, 34, '&Name:'), edit('user', 13, 52, 267), text(13, 75, '&Initials:'), edit('initials', 13, 92, 60),
        text(13, 118, '&Mailing address:'), lst('address', 13, 127, 267, 76, edit=True)],
    'Compatibility': [
        head(14, 'Compatibility options for %s'), button('', 14, 41, 126, 'Font Sub&stitution...'), text(12, 74, 'Rec&ommended options for:', off=True), combo('', 13, 93, 239, shown='Custom'),
        text(12, 124, 'O&ptions:'), lst('compat', 13, 135, 375, 146), button('', 299, 304, 90, '&Default...')],
    'File Locations': [
        head(14, 'File locations'), text(3, 34, '&File types:', key='placehead'), text(190, 34, 'Location:'), lst('places', 4, 44, 383, 168), button('!modify', 299, 233, 90, '&Modify...')]})

COMPAT = [('c_leading', "Don't add leading (extra space) between rows of text"), ('c_shift', "Don't expand character spaces on the line ending Shift-Return"),
          ('c_html', "Don't use HTML paragraph auto spacing"), ('c_printer', 'Use printer metrics to lay out document'), ('c_trail', 'Wrap trailing spaces to next line')]

EXCEL = (462, 280, [['View', 'Calculation', 'Edit', 'General'], ['Transition', 'Custom Lists', 'Chart', 'Color']], {
    'View': [
        head(14, 'Show'), check('formulabar', 13, 35, '&Formula bar'), check('statusbar', 138, 35, '&Status bar'), check('', 263, 35, '&Windows in Taskbar', True),
        head(60, 'Comments'), radio('comments', 13, 80, '&None', 0), radio('comments', 163, 80, 'Comment &indicator only', 1), radio('comments', 313, 80, 'Co&mment && indicator', 2),
        head(105, 'Objects'), radio('objects', 13, 125, 'Show &all', 0), radio('', 163, 125, 'Show &placeholders'), radio('objects', 313, 125, 'Hi&de all', 2),
        head(150, 'Window options'),
        check('breaks', 13, 170, 'Page brea&ks'), check('formulas', 13, 189, 'Fo&rmulas'), check('grid', 13, 208, '&Gridlines'), text(12, 232, 'Gridlines &color:'), combo('gridcolor', 86, 231, 98, GRID, swatch=True),
        check('headers', 163, 170, 'Row && column h&eaders'), check('outline', 163, 189, '&Outline symbols'), check('zeros', 163, 208, '&Zero values'),
        check('hscroll', 313, 170, 'Horizon&tal scroll bar'), check('vscroll', 313, 189, '&Vertical scroll bar'), check('sheettabs', 313, 208, 'Sheet ta&bs')],
    'Calculation': [
        head(14, 'Calculation'), radio('auto', 13, 35, '&Automatic', True), radio('', 13, 54, 'Automatic except &tables'), radio('auto', 191, 35, '&Manual', False), check('', 209, 54, 'Recalculate before sa&ve', True),
        button('!calcnow', 368, 38, 88, 'Calc &Now (F9)'), button('!calcsheet', 368, 68, 88, 'Calc &Sheet'),
        check('iterate', 13, 96, '&Iteration'), text(30, 118, 'Maximum it&erations:'), edit('iter_max', 130, 117, 54, num=(1, 32767)), text(238, 118, 'Maximum &change:'), edit('iter_change', 329, 117, 54, num=(0.0, 1e9)),
        head(148, 'Workbook options'), check('', 13, 169, 'Update &remote references', True), check('precision', 13, 188, '&Precision as displayed'), check('date1904', 13, 207, '1904 &date system'),
        check('', 239, 169, 'Save external &link values', True), check('labels', 239, 188, 'Accept la&bels in formulas')],
    'Edit': [
        head(14, 'Settings'), check('', 13, 35, '&Edit directly in cell', True), check('', 13, 54, 'Allow cell &drag and drop', True), check('overwrite', 49, 73, '&Alert before overwriting cells'),
        check('moveenter', 13, 92, '&Move selection after Enter'), text(48, 111, 'Di&rection:'), combo('direction', 169, 113, 61, [(0, 'Down'), (1, 'Right'), (2, 'Up'), (3, 'Left')]),
        check('', 13, 139, 'F&ixed decimal'), text(48, 158, '&Places:', off=True), spin('', 169, 159, 58, 0, 0, shown='2'),
        check('', 13, 181, 'Cut, copy, and s&ort objects with cells', True), check('asklinks', 13, 200, 'Ask to &update automatic links'), check('', 13, 219, 'Provide feedback with A&nimation'),
        check('autocomplete', 13, 238, 'Enable Auto&Complete for cell values'),
        check('extend', 239, 35, 'Extend &list formats and formulas'), check('', 239, 54, 'Enable automatic percen&t entry', True)],
    'General': [
        head(14, 'Settings'), check('r1c1', 13, 35, 'R1&C1 reference style'), check('', 13, 54, 'Ign&ore other applications'), check('recent.on', 13, 73, '&Recently used file list:'),
        spin('recent', 142, 74, 57, 1, 9), text(205, 74, 'e&ntries'),
        check('props', 215, 35, '&Prompt for workbook properties'), check('', 215, 54, 'Provide feedback with &sound'), check('', 215, 92, '&Zoom on roll with IntelliMouse'),
        button('', 345, 114, 110, 'We&b Options...'),
        text(10, 144, 'S&heets in new workbook:'), spin('sheets', 212, 144, 57, 1, 255), text(10, 169, 'St&andard font:', off=True), combo('', 212, 169, 147, shown='Arial'), text(367, 170, 'Siz&e:', off=True),
        combo('', 395, 169, 57, shown='10'), text(10, 194, '&Default file location:'), edit('work', 212, 194, 240), text(10, 218, 'A&lternate startup file location:', off=True), edit('', 212, 218, 240),
        text(10, 242, 'User &name:'), edit('user', 212, 242, 240)],
    'Transition': [
        text(3, 16, 'Save E&xcel files as:'), combo('format', 99, 15, 234, 'formats'),
        head(45, 'Settings'), text(12, 68, 'Microsoft Excel &menu or Help key:', off=True), edit('', 178, 67, 36, shown='/'), radio('', 32, 89, 'Microsoft &Excel menus', True), radio('', 32, 108, 'Lotus &1-2-3 Help', False),
        check('', 13, 127, 'Transition navigation &keys'),
        head(152, 'Sheet Options'), check('', 13, 173, 'Transition formula e&valuation'), check('', 13, 192, 'Transition form&ula entry')],
    'Custom Lists': [
        text(4, 15, 'Custom &lists:'), lst('lists', 4, 25, 175, 160), text(188, 15, 'List &entries:'), lst('entries', 188, 25, 181, 162, edit=True),
        button('!add', 378, 36, 78, '&Add'), button('!delete', 378, 66, 78, '&Delete'),
        text(21, 203, 'Press Enter to separate list entries.'), text(21, 221, '&Import list from cells:'), edit('importfrom', 188, 222, 181), button('!import', 378, 223, 78, 'I&mport')],
    'Chart': [
        head(14, 'Active chart'), text(12, 35, 'Plot empty cells as:', off=True), radio('', 114, 35, '&Not plotted (leave gaps)', True), radio('', 114, 54, '&Zero', False), radio('', 114, 73, '&Interpolated', False),
        check('', 13, 92, '&Plot visible cells only', True), check('', 239, 92, 'Chart sizes with window &frame'),
        head(118, 'Chart tips'), check('', 13, 139, '&Show names', True), check('', 239, 139, 'Show &values', True)],
    'Color': [
        text(12, 16, 'S&tandard colors:', off=True), area('palette', 164, 14, 146, 136), text(12, 120, 'Chart &fills:', off=True), text(12, 136, 'Chart &lines:', off=True),
        button('', 325, 20, 130, '&Modify...'), button('', 325, 50, 130, '&Reset'),
        box('', 4, 160, 311, 42, 'Copy colors from'), combo('', 13, 184, 293, shown='')]})

POWERPOINT = (394, 306, [['View', 'General', 'Edit', 'Print', 'Save', 'Spelling and Style']], {
    'View': [
        head(14, 'Show'), check('startbox', 13, 34, 'Startup &dialog'), check('newslide', 13, 53, '&New slide dialog'), check('statusbar', 13, 72, '&Status bar'), check('ruler', 13, 91, '&Vertical ruler'),
        check('', 13, 110, '&Windows in taskbar', True),
        head(136, 'Slide show'), check('rightmenu', 13, 156, '&Popup menu on right mouse click', True), check('popupbutton', 13, 175, 'Show popup menu &button'), check('blackend', 13, 194, '&End with black slide', True)],
    'General': [
        head(14, 'General options'), check('', 13, 34, 'Provide &feedback with sound to screen elements'), check('recent.on', 13, 55, '&Recently used file list:'), spin('recent', 150, 55, 52, 1, 9), text(210, 56, '&entries'),
        check('', 13, 77, '&Link sounds with file size greater than', True), spin('', 232, 77, 57, 0, 0, shown='100'), text(296, 78, '&Kb', off=True),
        head(106, 'User information'), text(12, 128, '&Name:'), edit('user', 70, 128, 230), text(12, 153, '&Initials:'), edit('initials', 70, 153, 60), button('', 279, 288, 110, '&Web Options...')],
    'Edit': [
        head(14, 'Text'), check('smartquotes', 13, 34, 'Replace straight &quotes with smart quotes'), check('', 13, 53, 'When selecting, automatically select entire &word', True),
        check('', 13, 72, '&Use smart cut and paste', True), check('', 13, 91, '&Drag-and-drop text editing', True),
        head(117, 'Charts'), check('', 13, 137, '&New charts take on PowerPoint font'),
        head(163, 'Undo'), text(12, 185, '&Maximum number of undos:'), spin('undo', 150, 184, 57, 3, 150)],
    'Print': [
        head(14, 'Printing options'), check('', 13, 34, '&Background printing', True), check('', 13, 53, 'Print &TrueType fonts as graphics'), check('', 13, 72, 'Print inserted &objects at printer resolution'),
        head(98, 'Options for current document only'), text(12, 118, 'When document is printed via the Print button or binder:'),
        radio('', 13, 137, '&Use the most recently used print settings'), radio('printwhat.on', 13, 156, 'Use the &following default print settings:', True),
        text(30, 180, 'Print &what:'), combo('printwhat', 94, 180, 192, [('s', 'Slides'), ('h2', 'Handouts (2 slides per page)'), ('h3', 'Handouts (3 slides per page)'), ('h4', 'Handouts (4 slides per page)'),
                                                                     ('h6', 'Handouts (6 slides per page)'), ('h9', 'Handouts (9 slides per page)'), ('n', 'Notes Pages'), ('o', 'Outline View')]),
        check('gray', 31, 204, '&Grayscale'), check('blackwhite', 31, 223, '&Pure black and white'), check('', 31, 242, 'Include &animations'),
        check('fitpaper', 214, 204, '&Scale to fit paper'), check('', 214, 223, 'F&rame slides'), check('hiddenslides', 214, 242, 'Print &hidden slides')],
    'Save': [
        head(14, 'Save options'), check('', 13, 34, 'Allow &fast saves'), check('props', 13, 53, '&Prompt for file properties'),
        check('autorec', 13, 74, '&Save AutoRecover info every'), spin('autorec_min', 180, 74, 57, 1, 120), text(243, 75, '&minutes'), check('', 13, 95, '&Convert charts when saving as previous version', True),
        text(9, 124, 'S&ave PowerPoint files as:'), combo('format', 9, 144, 270, 'formats'), text(9, 173, '&Default file location:'), edit('work', 9, 192, 270)],
    'Spelling and Style': [
        head(14, 'Spelling'), check('spell_type', 13, 34, 'Check &spelling as you type'), check('', 13, 53, '&Hide spelling errors in this document'), check('', 13, 72, 'A&lways suggest corrections', True),
        check('spell_upper', 13, 91, 'Ignore words in &UPPERCASE'), check('spell_digits', 13, 110, 'Ignore words with num&bers'),
        head(136, 'Style'), check('', 13, 156, '&Check style'), button('', 279, 158, 110, 'Style &Options...')]})

APPS = {'word': WORD, 'excel': EXCEL, 'powerpoint': POWERPOINT}
