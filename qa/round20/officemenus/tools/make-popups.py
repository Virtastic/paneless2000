#!/usr/bin/env python3
"""make-popups.py: writes the right-click menus of Word, Excel and PowerPoint (popupmenu/*.xml) out of the tables below.
usage: make-popups.py OUT ICONS.zip STOCK
  OUT        folder that gets office-word/, office-excel/, office-ppt/ (rootfs/... below each)
  ICONS.zip  images_office2000.zip: a command without a picture in it gets menu:style="text"
  STOCK      LibreOffice's own files (swriter/popupmenu/*.xml ...): menus that Office 2000 does not have keep their entries, without foreign pictures
A line: command | label with ~ before the underlined letter [| t = no picture in Office 2000, r = radio]; '-' separator; '> name | label' ... '<' submenu.
LibreOffice leaves out what a place does not allow (disabled entries, doubled separators, empty submenus), so one table serves several of Office's menus.
"""
import os, re, sys, zipfile
from xml.sax.saxutils import escape
OUT, ZIP, STOCK = sys.argv[1:4]
z = zipfile.ZipFile(ZIP); have = {n[7:-4] for n in z.namelist() if n.startswith('cmd/sc_')}
have |= {'incrementlevel', 'decrementlevel', 'editannotation'}        # tools/add-icon-links.py
have |= {l.split()[0][7:-4] for l in z.read('links.txt').decode().splitlines() if l.startswith('cmd/sc_')}

CCP = 'Cut | Cu~t\nCopy | ~Copy\nPaste | ~Paste\n-\n'
# no separators inside Hyperlink: LibreOffice hides a submenu only when it is quite empty, and off a link there must be none
# Office's own submenus (Microsoft's list of Excel 2000's command bars: O&rder, &Grouping)
LINK = '''> HyperlinkMenu | ~Hyperlink
EditHyperlink | ~Edit Hyperlink... | t
OpenHyperlinkOnCursor | ~Open | t
CopyHyperlinkLocation | ~Copy Hyperlink | t
RemoveHyperlink | ~Remove Hyperlink | t
<
'''
def order(fwd, back, text):
    s = f'''> ArrangeMenu | O~rder
BringToFront | Bring to Fron~t
SendToBack | Send to Bac~k
{fwd} | Bring ~Forward
{back} | Send ~Backward
'''
    return s + ('SetObjectToForeground | B~ring in Front of Text\nSetObjectToBackground | Send Be~hind Text\n' if text else '') + '<\n'
GROUP = '> ObjectMenu | ~Grouping\nFormatGroup | ~Group\nFormatUngroup | ~Ungroup\n<\n'
W_ORDER, C_ORDER, P_ORDER = order('ObjectForwardOne', 'ObjectBackOne', True), order('ObjectForwardOne', 'ObjectBackOne', False), order('Forward', 'Backward', False)
FIELD = '''UpdateSelectedField | ~Update Field | t
FieldDialog | ~Edit Field... | t
UpdateCurIndex | ~Update Field | t
EditCurIndex | ~Edit Field... | t
RemoveTableOf | Cle~ar | t
IndexEntryDialog | ~Edit Field... | t
AuthoritiesEntryDialog | ~Edit Field... | t
ContentControlProperties | Propert~ies... | t
EditFootnote | N~ote Options... | t
CurrentFootnoteDialog | N~ote Options... | t
-
IncrementLevel | ~Decrease Indent
DecrementLevel | ~Increase Indent
-
'''
SYN = '-\nThesaurusFromContext | S~ynonyms | t\n'
WORD = {
 'text': CCP + FIELD + '''FontDialog | ~Font...
ParagraphDialog | ~Paragraph...
BulletsAndNumberingDialog | Bullets and ~Numbering...
-
HyperlinkDialog | ~Hyperlink...
''' + LINK + SYN,
 'table': CCP + FIELD + '''InsertTable | ~Insert Table...
MergeCells | ~Merge Cells
SplitCell | S~plit Cells...
-
DistributeRows | Distribute Rows Eve~nly
DistributeColumns | Distribute Columns Evenl~y
-
BorderDialog | ~Borders and Shading... | t
> TableCellAlign | Cell Ali~gnment
CellVertTop | Align ~Top | t
CellVertCenter | ~Center Vertically | t
CellVertBottom | Align ~Bottom | t
<
> TableAutoFitMenu | ~AutoFit
SetOptimalColumnWidth | AutoFit to ~Contents | t
SetColumnWidth | ~Fixed Column Width | t
<
-
TableDialog | Table P~roperties... | t
-
BulletsAndNumberingDialog | Bullets and ~Numbering...
-
HyperlinkDialog | ~Hyperlink...
''' + LINK,
 'graphic': CCP + '''ExternalEdit | ~Edit Picture | t
AvailableToolbars?Toolbar:string=graphicobjectbar | Show Picture Toolba~r | t
-
''' + GROUP + W_ORDER + '''-
GraphicDialog | ~Format Picture...
-
HyperlinkDialog | ~Hyperlink...
''',
 'frame': CCP + W_ORDER + '''-
FrameDialog | ~Format Text Box... | t
-
HyperlinkDialog | ~Hyperlink...
''',
 'draw': CCP + '''AddTextBox | Add Te~xt | t
-
''' + GROUP + W_ORDER + '''-
FormatArea | ~Format AutoShape... | t
-
HyperlinkDialog | ~Hyperlink...
''',
 'drawtext': CCP + '''FontDialog | ~Font...
ParagraphDialog | ~Paragraph...
-
''' + LINK + SYN,
 'oleobject': CCP + W_ORDER + '-\nFrameDialog | ~Format Object... | t\n-\n',
 'media': CCP + W_ORDER + '-\nTransformDialog | ~Format Object... | t\n',
 'form': CCP + 'ControlProperties | ~Properties | t\n-\n' + GROUP + W_ORDER + '-\nTransformDialog | ~Format Control... | t\n',
 'annotation': CCP + 'DeleteComment | Delete Co~mment\n',
 'preview': 'PageUp | P~revious Page | t\nPageDown | ~Next Page | t\n-\nPrintPagePreview | ~Print... | t\nZoom | ~Zoom... | t\n-\nClosePreview | ~Close | t\n',
}
X_COMMENT = '''InsertAnnotation | Insert Co~mment
EditAnnotation | ~Edit Comment
DeleteNote | Delete Co~mment
ShowNote | Sh~ow Comment | t
HideNote | Hide C~omment | t
-
'''
X_SPECIAL = 'Cut | Cu~t\nCopy | ~Copy\nPaste | ~Paste\nPasteSpecial | Paste ~Special... | t\n-\n'
X_CELL = X_SPECIAL + 'InsertCell | ~Insert... | t\nDeleteCell | ~Delete... | t\nClearContents | Clear Co~ntents | t\n-\n' + X_COMMENT + 'FormatCellDialog | ~Format Cells... | t\n'
X_MACRO = '-\nAssignMacro | Assig~n Macro... | t\n-\n'
X_LINK = '-\nHyperlinkDialog | ~Hyperlink...\n'
EXCEL = {
 'cell': X_CELL + 'DataSelect | Pic~k From List... | t\n' + X_LINK,
 'pagebreak': X_CELL + '''-
InsertRowBreak | Insert Page ~Break | t
DeleteAllBreaks | Reset All Page ~Breaks | t
-
DefinePrintArea | ~Set Print Area | t
AddPrintArea | ~Add to Print Area | t
DeletePrintArea | R~eset Print Area | t
-
PageFormatDialog | Page Set~up... | t
''',
 'rowheader': X_SPECIAL + '''InsertRowsBefore | ~Insert | t
DeleteRows | ~Delete | t
ClearContents | Clear Co~ntents | t
-
FormatCellDialog | ~Format Cells... | t
RowHeight | ~Row Height... | t
HideRow | ~Hide | t
ShowRow | ~Unhide | t
''',
 'colheader': X_SPECIAL + '''InsertColumnsBefore | ~Insert | t
DeleteColumns | ~Delete | t
ClearContents | Clear Co~ntents | t
-
FormatCellDialog | ~Format Cells... | t
ColumnWidth | ~Column Width... | t
HideColumn | ~Hide | t
ShowColumn | ~Unhide | t
''',
 'sheettab': '''TableDeselectAll | ~Ungroup Sheets | t
Insert | ~Insert... | t
Remove | ~Delete | t
RenameTable | ~Rename | t
Move | ~Move or Copy... | t
TableSelectAll | ~Select All Sheets | t
-
BasicIDEAppear | ~View Code | t
''',
 'celledit': CCP + 'FontDialog | ~Format Cells... | t\n-\n' + LINK,
 'formulabar': CCP + 'FontDialog | ~Format Cells... | t\n',
 'graphic': CCP + 'AvailableToolbars?Toolbar:string=graphicobjectbar | Show Picture Toolba~r | t\n-\n' + GROUP + C_ORDER + X_MACRO + 'TransformDialog | ~Format Picture... | t\n' + X_LINK,
 'draw': CCP + GROUP + C_ORDER + X_MACRO + 'FormatArea | ~Format AutoShape... | t\n' + X_LINK,
 'drawtext': CCP + 'FontDialog | ~Format Text Box... | t\n-\n' + LINK,
 'oleobject': CCP + C_ORDER + X_MACRO + 'TransformDialog | ~Format Object... | t\n-\n',
 'media': CCP + C_ORDER + '-\nTransformDialog | ~Format Object... | t\n',
 'form': CCP + 'ControlProperties | ~Properties | t\n-\n' + GROUP + C_ORDER + '-\nTransformDialog | ~Format Control... | t\n',
 'pivot': CCP + 'DataDataPilotRun | ~Wizard... | t\nRecalcPivotTable | ~Refresh Data | t\n-\nDataPilotFilter | ~Field Settings... | t\nDeletePivotTable | ~Delete | t\n',
 'preview': 'PreviousPage | ~Previous | t\nNextPage | ~Next | t\n-\nPageFormatDialog | ~Setup... | t\n-\nClosePreview | ~Close | t\n',
}
P_ANIM = 'AnimationEffects | ~Action Settings... | t\nCustomAnimation | Custo~m Animation... | t\n-\n'
P_SLIDE = 'SlideLayoutMenu | Slide ~Layout'
LAYOUTS = '> SlideLayoutMenu | Slide ~Layout\n' + ''.join(f'AssignLayout?WhatLayout:long={n} | {t} | t\n' for n, t in ((0, 'Title Slide'), (1, 'Bulleted List'), (3, '2 Column Text'),
    (12, 'Text & Object'), (15, 'Object & Text'), (14, 'Object over Text'), (16, 'Text over Object'), (18, '4 Objects'), (19, 'Title Only'), (32, 'Centered Text'), (20, 'Blank'))) + '<\n'
P_DESIGN = LAYOUTS + 'ThemeDialog | Slide ~Color Scheme... | t\nSlideSetup | Bac~kground... | t\nPresentationLayout | Apply Design ~Template...\n'
def p_object(name, first='', fmt='FormatArea'):
    return CCP + first + '-\n' + GROUP + P_ORDER + '-\n' + P_ANIM + f'{fmt} | ~Format {name}... | t\n' + X_LINK
# Edit Points does nothing on an AutoShape or a line (tried): only for freeforms
P_POINTS = 'ToggleObjectBezierMode | ~Edit Points | t\n'
PPT = {
 'drawtext': CCP + 'FontDialog | ~Font...\nOutlineBullet | ~Bullets and Numbering...\n-\n' + 'HyperlinkDialog | ~Hyperlink...\n' + LINK,
 'textbox': p_object('Text Box'),
 'outline': CCP + 'OutlineLeft | P~romote\nOutlineRight | ~Demote\nOutlineUp | Move ~Up\nOutlineDown | Move Dow~n\nOutlineCollapse | Co~llapse\nOutlineExpand | E~xpand\n-\nFontDialog | ~Font...\nOutlineBullet | ~Bullets and Numbering...\n-\nHyperlinkDialog | ~Hyperlink...\n',
 'page': CCP + 'ShowRuler | ~Ruler | t\nHelplinesVisible | ~Guides | t\n-\n' + P_DESIGN + '-\nSlideChangeWindow | Slide T~ransition... | t\n',
 'pagepane': CCP + 'InsertSlide | ~New Slide...\nDeleteSlide | ~Delete Slide | t\n-\n' + P_DESIGN + '-\nSlideChangeWindow | Slide T~ransition... | t\nHideSlide | ~Hide Slide\nShowSlide | ~Hide Slide\n',
 'pagepanenosel': CCP + 'InsertSlide | ~New Slide...\n',
 'pagepanemaster': CCP + 'DeleteMasterPage | ~Delete Master | t\nRenameMasterPage | ~Rename Master... | t\n-\nSlideSetup | Bac~kground... | t\n',
 'pagepanenoselmaster': CCP + 'InsertMasterPage | ~New Slide Master | t\n',
 'graphic': p_object('Picture', 'ExternalEdit | ~Edit Picture | t\nAvailableToolbars?Toolbar:string=graphicobjectbar | Show Picture Toolba~r | t\n', 'TransformDialog'),
 'draw': p_object('AutoShape'), 'line': p_object('AutoShape', '', 'FormatLine'), 'curve': p_object('AutoShape', P_POINTS), 'connector': p_object('AutoShape', '', 'FormatLine'),
 'measure': p_object('AutoShape', '', 'FormatLine'), 'multiselect': p_object('Object'), 'group': p_object('Object'),
 '3dobject': p_object('AutoShape'), '3dscene': p_object('AutoShape'), '3dscene2': p_object('AutoShape'),
 'oleobject': p_object('Object', '', 'TransformDialog') + '-\n', 'media': p_object('Object', '', 'TransformDialog'),
 'form': CCP + 'ControlProperties | ~Properties | t\n-\n' + GROUP + P_ORDER + '-\nTransformDialog | ~Format Control... | t\n',
 'table': CCP + '''InsertRowsBefore | ~Insert Rows
DeleteRows | ~Delete Rows
InsertColumnsBefore | I~nsert Columns
DeleteColumns | De~lete Columns
MergeCells | ~Merge Cells
SplitCell | S~plit Cell...
-
TableDialog | Bord~ers and Fill... | t
-
FontDialog | ~Font...
OutlineBullet | ~Bullets and Numbering...
''' + X_LINK + LINK,
}
HEAD = '''<?xml version="1.0" encoding="UTF-8"?>
<!-- {what}: right-click menu of Office 2000, written by qa/round20/officemenus/tools/make-popups.py: change it there. Based on LibreOffice's file (MPL 2.0). -->
<menu:menupopup xmlns:menu="http://openoffice.org/2001/menu">
'''
def picture(cmd):
    return re.sub(r'\?.*', '', cmd).lower() in have
def write(part, module, name, body, what):
    d = f'{OUT}/{part}/rootfs/usr/lib/libreoffice/share/config/soffice.cfg/modules/{module}/popupmenu'; os.makedirs(d, exist_ok=True)
    out, ind = [], '  '
    for line in body.splitlines():
        if not line: continue
        if line == '-':
            if not out or 'menuseparator' in out[-1] or 'menupopup>' in out[-1]: continue
            out.append(ind + '<menu:menuseparator/>')
        elif line == '<':
            ind = ind[:-4]; out += [ind + '  </menu:menupopup>', ind + '</menu:menu>']
        else:
            f = [x.strip() for x in line.lstrip('> ').split(' | ')]; cmd = escape(f[0], {'"': '&quot;'}); label = escape(f[1], {'"': '&quot;'})
            if line[0] == '>': out += [f'{ind}<menu:menu menu:id=".uno:{cmd}" menu:label="{label}">', ind + '  <menu:menupopup>']; ind += '    '
            else:
                text = 't' in f[2:] or not picture(f[0])
                out.append(f'{ind}<menu:menuitem menu:id=".uno:{cmd}" menu:label="{label}"' + (' menu:style="text"' if text else '') + '/>')
    while 'menuseparator' in out[-1] and name != 'oleobject': out.pop()
    open(f'{d}/{name}.xml', 'w').write(HEAD.format(what=what) + '\n'.join(out) + '\n</menu:menupopup>\n')
# menus with nothing like them in Office 2000: LibreOffice's entries, only without pictures that are not ours
KEEP = {('office-word', 'swriter'): ['anchor', 'formrichtext', 'insertfield'], ('office-excel', 'scalc'): ['anchor', 'audit', 'formrichtext'],
        ('office-ppt', 'simpress'): ['formrichtext', 'gluepoint', 'bezier', 'objectalign']}
def keep(part, module, name):
    s = open(f'{STOCK}/{module}/popupmenu/{name}.xml').read()
    def fix(m):
        t = m.group(0)
        return t if 'menu:style' in t or picture(re.search(r'\.uno:([^"]*)', t)[1]) else t.replace('/>', ' menu:style="text"/>')
    d = f'{OUT}/{part}/rootfs/usr/lib/libreoffice/share/config/soffice.cfg/modules/{module}/popupmenu'; os.makedirs(d, exist_ok=True)
    open(f'{d}/{name}.xml', 'w').write(re.sub(r'<menu:menuitem [^>]*/>', fix, s))
for part, module, menus, what in (('office-word', 'swriter', WORD, 'Microsoft Word'), ('office-excel', 'scalc', EXCEL, 'Microsoft Excel'), ('office-ppt', 'simpress', PPT, 'Microsoft PowerPoint')):
    for name, body in menus.items():
        assert os.path.exists(f'{STOCK}/{module}/popupmenu/{name}.xml'), name
        write(part, module, name, body, what)
for (part, module), names in KEEP.items():
    for n in names: keep(part, module, n)
print('done')
