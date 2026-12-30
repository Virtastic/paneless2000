#!/usr/bin/env python3
"""Builds the Win2K UI templates in rootfs/usr/share/paneless/linuxapps/overlays from the programs' own templates
(tools/src-ui/*.orig.*, extracted from the 26.04 packages with `gresource extract`)."""
import os, sys, copy
import xml.etree.ElementTree as ET
H = os.path.dirname(os.path.abspath(__file__)); SRC = H + '/src-ui/'; OUT = H + '/../rootfs/usr/share/paneless/linuxapps/overlays/'

def X(s): return ET.fromstring(s)
def by_id(root, i): return next(e for e in root.iter() if e.get('id') == i)
def parent_of(root, el): return next(p for p in root.iter() for c in p if c is el)
def take(root, i):
    """remove the <child> holding object id i and return the object"""
    o = by_id(root, i); c = parent_of(root, o); parent_of(root, c).remove(c); return o
def prop(o, name, val):
    if name is None: return
    for p in o.findall('property'):
        if p.get('name').replace('_', '-') == name.replace('_', '-'): o.remove(p)
    if val is not None:
        e = ET.Element('property', name=name); e.text = val
        o.insert(len(o.findall('property')), e)    # after the others: GtkButton's icon-name must follow label
def child(box, o):
    c = ET.SubElement(box, 'child'); c.append(o)
def sep(): return X('<object class="GtkSeparator"><property name="orientation">vertical</property></object>')
def btn(icon, tip, action): return X('<object class="GtkButton"><property name="icon-name">%s</property><property name="tooltip-text" translatable="yes">%s</property><property name="action-name">%s</property></object>' % (icon, tip, action))
def menu(ident, spec):
    """spec: [(title, [[(label, action, target)|(label, submenu-id-element)], ...sections])]"""
    m = ET.Element('menu', id=ident)
    def attr(e, n, v, tr=False):
        a = ET.SubElement(e, 'attribute', name=n); a.text = v
        if tr: a.set('translatable', 'yes')
    for title, sections in spec:
        sm = ET.SubElement(m, 'submenu'); attr(sm, 'label', title, True)
        for sec in sections:
            s = ET.SubElement(sm, 'section')
            for it in sec:
                if isinstance(it, ET.Element): s.append(it); continue
                i = ET.SubElement(s, 'item'); attr(i, 'label', it[0], True); attr(i, 'action', it[1])
                if len(it) > 2: attr(i, 'target', it[2])
    return m
def write(root, path):
    os.makedirs(os.path.dirname(OUT + path), exist_ok=True)
    ET.indent(root, ' '); ET.ElementTree(root).write(OUT + path, encoding='UTF-8', xml_declaration=True)

def simple_scan():
    r = ET.parse(SRC + 'simple-scan-app-window.orig.ui').getroot()
    crop = copy.deepcopy(next(e for e in by_id(r, 'context-menu') if e.tag == 'submenu'))
    r.insert(2, menu('menubar', [
        ('_File', [[('_New Document', 'app.new_document')], [('_Save As...', 'app.save')], [('_Print...', 'app.print'), ('Sen_d...', 'app.email')], [('E_xit', 'app.quit')]]),
        ('_Edit', [[('_Copy', 'app.copy_page'), ('_Delete', 'app.delete_page')], [('Rotate _Left', 'app.rotate_left'), ('Rotate _Right', 'app.rotate_right'), crop],
                   [('Move L_eft', 'app.move_left'), ('Move R_ight', 'app.move_right'), ('Re_order Pages...', 'app.reorder')]]),
        ('_Scan', [[('_Single Page', 'app.scan_single'), ('All Pages From _Feeder', 'app.scan_adf'), ('_Multiple Pages From Flatbed', 'app.scan_batch')], [('S_top', 'app.scan_stop')],
                   [('_Text', 'app.document_hint', 'text'), ('_Image', 'app.document_hint', 'photo')], [('_Options...', 'app.preferences')]]),
        ('_Help', [[('_Help Topics', 'app.help')], [('_About Document Scanner', 'app.about')]])]))
    w = next(e for e in r if e.tag == 'template'); prop(w, 'width_request', '320'); prop(w, 'height_request', '240')
    box = next(p for p in w.findall('property') if p.get('name') == 'content')[0]
    scan, stop, opts, save = (take(r, i) for i in ('scan_button', 'stop_button', 'scan_options_menu', 'save_button'))
    crop_b, dele = take(r, 'crop_button'), take(r, 'delete_button')
    head, bar = by_id(r, 'header_bar'), by_id(r, 'action_bar')
    prop(head, 'visible', '0')                         # kept (the program binds it) but never shown
    for c in list(bar): bar.remove(c)
    prop(bar, 'visible', '0')
    # toolbar
    prop(save, 'icon_name', 'document-save'); prop(opts, 'icon_name', 'pan-down'); prop(opts, 'always-show-arrow', '0')
    st = opts.find('style');  opts.append(X('<style><class name="paneless-split"/></style>'))
    s = stop.find('style'); stop.remove(s)
    prop(crop_b, 'icon-name', 'edit-cut'); prop(dele, 'icon-name', 'edit-delete')
    tb = X('<object class="GtkBox" id="paneless_toolbar"><property name="orientation">horizontal</property><style><class name="toolbar"/></style></object>')
    new = X('<object class="GtkButton"><property name="icon-name">document-new</property><property name="tooltip-text" translatable="yes">New Document</property><property name="action-name">app.new_document</property></object>')
    for o in (new, save, btn('document-print', 'Print', 'app.print'), sep(), scan, opts, stop, sep(),
              btn('object-rotate-left', 'Rotate Left', 'app.rotate_left'), btn('object-rotate-right', 'Rotate Right', 'app.rotate_right'), crop_b, dele): child(tb, o)
    mb = X('<object class="GtkPopoverMenuBar" id="paneless_menubar"><property name="menu-model">menubar</property></object>')
    kids = list(box); at = kids.index(next(c for c in kids if c.find('object') is head))
    for o in (tb, mb):
        c = ET.Element('child'); c.append(o); box.insert(at, c)
    status = X('<object class="GtkBox"><child><object class="GtkLabel"><property name="label" translatable="yes">For Help, press F1</property><property name="xalign">0</property><property name="hexpand">1</property><style><class name="paneless-pane"/></style></object></child><style><class name="paneless-statusbar"/></style></object>')
    child(box, status)
    prop(by_id(r, 'status_page'), 'icon_name', 'scanner')
    write(r, 'simple-scan/app-window.ui')
    open(OUT + 'simple-scan/map', 'w').write('/org/gnome/SimpleScan/ui/app-window.ui app-window.ui\n')

def transmission():
    r = ET.parse(SRC + 'transmission-MainWindow.orig.ui').getroot()
    # colour toolbar icons, icon-only like Win2K's own toolbars; every action keeps its tooltip
    for i, icon in (('open_file_button', 'document-open'), ('torrent_properties_button', 'document-properties')):
        b = by_id(r, i)
        for c in b.findall('child'): b.remove(c)
        prop(b, 'icon-name', icon)
    prop(by_id(r, 'remove_torrent_button'), 'icon-name', 'edit-delete')
    tb = by_id(r, 'toolbar'); start = parent_of(r, by_id(r, 'start_torrent_button'))
    c = ET.Element('child'); c.append(sep()); tb.insert(list(tb).index(start), c)
    # status bar: sunken panes, small colour icons for the two menus
    st = by_id(r, 'statusbar'); prop(st, 'spacing', '2')
    prop(by_id(r, 'gear_button_image'), 'icon-name', 'document-properties')
    prop(by_id(r, 'ratio_button_image'), 'icon-name', 'utilities-system-monitor')
    s = st.find('style'); st.remove(s)
    st.append(X('<style><class name="paneless-statusbar"/></style>'))
    fixed = next(o for o in st.iter('object') if o.get('class') == 'GtkFixed'); prop(fixed, None, None)
    fixed.append(X('<style><class name="paneless-pane"/></style>'))
    for i in ('download_speed_label', 'upload_speed_label', 'statistics_label'):
        l = by_id(r, i); prop(l, 'margin-start', None); prop(l, 'margin-end', None); l.append(X('<style><class name="paneless-pane"/></style>'))
    write(r, 'transmission-gtk/MainWindow.ui')
    open(OUT + 'transmission-gtk/map', 'w').write('/com/transmissionbt/transmission/MainWindow.ui MainWindow.ui\n')

def atril():
    os.makedirs(OUT + 'atril', exist_ok=True)
    r = ET.parse(SRC + 'atril-toolbar.orig.xml').getroot()
    tb = r.find('toolbar')
    for c in list(tb): tb.remove(c)
    # Acrobat Reader 4 order: open/print, navigation pane, page buttons, page number, zoom, fit, find
    for n in 'FileOpenRecent FilePrint | ViewSidebar | GoFirstPage GoPreviousPage GoNextPage GoLastPage PageSelector | ViewZoomOut ViewZoomIn ViewZoom | ViewFitPage ViewFitWidth | EditFind'.split():
        ET.SubElement(tb, 'separator') if n == '|' else ET.SubElement(tb, 'toolitem', name=n)
    write(r, 'atril/toolbar.xml')
    open(OUT + 'atril/map', 'w').write('/org/mate/atril/shell/ui/toolbar.xml toolbar.xml\n')

def engrampa():
    r = ET.parse(SRC + 'engrampa-menus-toolbars.orig.ui').getroot()
    # WinZip "Classic" toolbar: every large button has its caption
    for i, label in (('tool_new_item', 'New'), ('tool_open_recent_item', 'Open'), ('tool_extract_item', 'Extract'), ('tool_add_files_item', 'Add'),
                     ('tool_add_folder_item', 'Add Folder'), ('tool_stop_item', 'Stop')):
        o = by_id(r, i)
        for n in ('label', 'use_underline'): prop(o, n, None)
        prop(o, 'label', label); next(p for p in o.findall('property') if p.get('name') == 'label').set('translatable', 'yes')
    # no Stop on the tool bar (View > Stop, Esc and the progress box do it): programs of 2000 had none, and it was red when off
    stop = r.find(".//object[@id='tool_stop_item']"); bar = [c for c in r.find(".//object[@id='tool_stop_item']/../..")]
    for i, c in enumerate(bar):
        if c.find('object') is stop:
            for o in (stop, bar[i - 1].find('object')): o.find("property[@name='visible']").text = '0'
    write(r, 'engrampa/menus-toolbars.ui')
    open(OUT + 'engrampa/map', 'w').write('/org/mate/Engrampa/ui/menus-toolbars.ui menus-toolbars.ui\n')

def ristretto():
    # Imaging for Windows order: File Edit View Page Zoom Help; New/Open Save Print | Copy | zoom | pages
    r = ET.parse(SRC + 'ristretto-main_window_ui.orig.xml').getroot()
    mb = r.find("menubar"); v = mb.find("menu[@action='view-menu']"); go = mb.find("menu[@action='go-menu']")
    zoom = v.find("menu[@action='zoom-menu']"); v.remove(zoom); mb.insert(list(mb).index(go) + 1, zoom)
    ET.SubElement(go, 'separator')
    for a in ('rotation-menu', 'flip-menu'):
        m = v.find("menu[@action='%s']" % a); v.remove(m); go.append(m)
    for a in ('zoom-menu', 'rotation-menu', 'flip-menu'): ET.SubElement(v, 'menu', action=a)   # the program greys these by path; GtkUIManager hides empty menus
    kids = list(v)                                     # the separator that stood before the moved menus
    for x, y in zip(kids, kids[1:]):
        if x.tag == y.tag == 'separator': v.remove(x)
    for m in r.iter():                                  # no stock "Open with" list, Xfce help pages or history cleaner in Imaging
        kids = list(m)
        for i, c in enumerate(kids):
            if c.get('action') in ('open-with-menu', 'clear-private-data', 'contents'):
                m.remove(c)
                if i + 1 < len(kids) and kids[i + 1].tag == 'separator': m.remove(kids[i + 1])
    tb = r.find("toolbar[@name='main-toolbar']")
    for c in list(tb): tb.remove(c)
    for n in ('open save-copy print | copy-image delete | zoom-in zoom-out zoom-100 zoom-fit | back +placeholder-slideshow forward '
              '| rotate-ccw rotate-cw =separator-1 =separator-2 +placeholder-fullscreen').split():
        if n == '|': ET.SubElement(tb, 'separator')
        elif n[0] == '=': ET.SubElement(tb, 'separator', name=n[1:])       # the program looks these two up by name (stretching gaps)
        elif n[0] == '+': ET.SubElement(tb, 'placeholder', name=n[1:])
        else: ET.SubElement(tb, 'toolitem', action=n)
    write(r, 'ristretto/main_window_ui.xml')
    open(OUT + 'ristretto/map', 'w').write('/org/xfce/ristretto/main_window_ui.xml main_window_ui.xml\n')

for f in (simple_scan, transmission, atril, engrampa, ristretto): f()
