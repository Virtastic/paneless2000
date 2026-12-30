#!/usr/bin/python3
"""The boxes that Word, Excel and PowerPoint share (Zoom, Spelling, Language, AutoCorrect, Hyperlink, Properties, Macros ...), worked by the keyboard (XTEST), every
result asked from the document.  In a throw-away machine, as the user, with a new Office and nothing else on the screen:
  paneless-office word --writer --norestore --accept='pipe,name=probe;urp'
  (the same with excel --calc and powerpoint --impress)
  shared.py [STEP ...]         one line for each check; exit code 1 if one failed; without steps all of the program that runs
"""
import ctypes
import os
import sys
import time

import uno
from com.sun.star.beans import PropertyValue

local = uno.getComponentContext()
r = local.ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver', local)
for _ in range(60):
    try:
        ctx = r.resolve('uno:pipe,name=probe;urp;StarOffice.ComponentContext')
        break
    except Exception:
        time.sleep(1)
new = lambda n: ctx.ServiceManager.createInstanceWithContext(n, ctx)
frames = new('com.sun.star.frame.Desktop').Frames
frame = next(f for f in (frames.getByIndex(i) for i in range(frames.Count)) if f.getController() and f.getController().getModel())
doc, ctrl = frame.Controller.Model, frame.Controller
app = 'word' if doc.supportsService('com.sun.star.text.TextDocument') else 'excel' if doc.supportsService('com.sun.star.sheet.SpreadsheetDocument') else 'powerpoint'
view = ctrl.ViewCursor if app == 'word' else None
bad = 0

X, T = ctypes.CDLL('libX11.so.6'), ctypes.CDLL('libXtst.so.6')
X.XOpenDisplay.restype = ctypes.c_void_p
X.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
X.XFlush.argtypes = [ctypes.c_void_p]
X.XStringToKeysym.restype = ctypes.c_ulong
T.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
D = X.XOpenDisplay(None)


def key(name, down=None):
    c = X.XKeysymToKeycode(D, X.XStringToKeysym(name.encode()))
    for d in ((1, 0) if down is None else (down,)):
        T.XTestFakeKeyEvent(D, c, d, 0)
    X.XFlush(D)
    time.sleep(0.05)


def press(*combos):
    for combo in combos:
        *mods, last = combo.split('+')
        mods = [{'ctrl': 'Control_L', 'alt': 'Alt_L', 'shift': 'Shift_L'}[m] for m in mods]
        for m in mods:
            key(m, 1)
        key(last)
        for m in mods[::-1]:
            key(m, 0)
        time.sleep(0.3)


SHIFTED = '_%:@#()!'


def write(text):
    for c in text:
        if c.isupper() or c in SHIFTED:
            key('Shift_L', 1)
        key({' ': 'space', '-': 'minus', '.': 'period', '_': 'underscore', ',': 'comma', '%': 'percent', '/': 'slash', ':': 'colon', '@': 'at', '#': 'numbersign', '(': 'parenleft', ')': 'parenright', '!': 'exclam'}.get(c, c))
        if c.isupper() or c in SHIFTED:
            key('Shift_L', 0)
    time.sleep(0.3)


def check(what, good, more=''):
    global bad
    bad += not good
    print('%-4s %s%s' % ('ok' if good else 'FAIL', what, '' if good else '   ' + repr(more)), flush=True)


def run(cmd):
    new('com.sun.star.frame.DispatchHelper').executeDispatch(frame, cmd, '', 0, ())
    time.sleep(1.5)


def box():
    """the title of the box that is open"""
    import subprocess
    out = subprocess.run(['xprop', '-root', '_NET_ACTIVE_WINDOW'], capture_output=True, text=True).stdout.split()[-1]
    t = subprocess.run(['xprop', '-id', out, '_NET_WM_NAME'], capture_output=True, text=True).stdout
    return t.partition(' = ')[2].strip().strip('"')


def steps():
    return list(doc.UndoManager.getAllUndoActionTitles())


def undo():
    press('ctrl+z')
    time.sleep(0.6)


def put(text):
    """the text anew, the Undo list empty"""
    if app == 'word':
        doc.Text.String = text
        view.gotoStart(False)
    elif app == 'excel':
        sh = ctrl.ActiveSheet
        sh.clearContents(1023)
        for i, t in enumerate(text.split('\n')):
            sh.getCellByPosition(0, i).String = t
        ctrl.select(sh.getCellByPosition(0, 0))
    else:
        page = doc.DrawPages.getByIndex(0)
        while page.Count:
            page.remove(page.getByIndex(0))
        s = doc.createInstance('com.sun.star.drawing.TextShape')
        page.add(s)
        p, z = s.Position, s.Size
        p.X, p.Y, z.Width, z.Height = 2000, 2000, 18000, 3000
        s.Position, s.Size = p, z
        s.String = text
    doc.UndoManager.clear()
    frame.ContainerWindow.setFocus()
    time.sleep(0.4)


def now():
    if app == 'word':
        return doc.Text.String
    if app == 'excel':
        return '\n'.join(x for x in (ctrl.ActiveSheet.getCellByPosition(0, i).String for i in range(6)) if x)
    return doc.DrawPages.getByIndex(0).getByIndex(0).String


SPELL = {'word': '.uno:SpellingAndGrammarDialog'}.get(app, '.uno:SpellDialog')
WRONG = 'Thiss is fine.\nThe secnd line and the secnd end.'


def spelling():
    put(WRONG)
    press('F7')
    time.sleep(1.5)
    check('F7 opens Spelling', box().startswith('Spelling'), box())
    press('Escape')
    check('Esc changes nothing', now() == WRONG and not steps(), (now(), steps()))
    put(WRONG)
    run(SPELL)
    press('alt+i')
    if app == 'word':
        press('alt+n', 'alt+c')
    else:
        press('alt+t', 'ctrl+a')
        write('second')
        press('alt+c')
    time.sleep(0.6)
    check('Ignore the first, change the second', now() != WRONG and now().startswith('Thiss') and now().count('secnd') == 1, now())
    check('one Undo step', len(steps()) == 1, steps())
    press('Escape')
    undo()
    check('Undo', now() == WRONG, now())
    if app == 'word':
        put(WRONG)
        run(SPELL)
        press('alt+c', 'alt+u')
        check('Undo in the box takes the change back', now() == WRONG, now())
        press('Escape')
    put(WRONG)
    run(SPELL)
    press('alt+i', 'alt+l')
    time.sleep(0.6)
    check('Change All', 'secnd' not in now(), now())
    check('at the end: a message', box().startswith('Microsoft') or app == 'excel', box())
    press('Return')
    time.sleep(0.4)
    put('Zorgblat and Zorgblat.')
    run(SPELL)
    press('alt+g')
    time.sleep(0.6)
    check('Ignore All: nothing else is wrong', box().startswith('Microsoft') and 'Spelling' not in box(), box())
    press('Return')
    dl = new('com.sun.star.linguistic2.DictionaryList')
    dl.getDictionaryByName('List of Ignored Words').clear()
    put('Zorgblat and Zorgblat.')
    run(SPELL)
    press('alt+a')
    time.sleep(0.6)
    d = dl.getDictionaryByName('standard.dic')
    check('Add: the word is in the dictionary', d is not None and d.getEntry('Zorgblat') is not None)
    press('Return')
    if d is not None:
        d.remove('Zorgblat')
        d.store()
    if app != 'excel':
        put('This is the the end.')
        run(SPELL)
        press('alt+d')
        time.sleep(0.5)
        check('a repeated word is deleted', now() == 'This is the end.', now())
        press('Return')
    if app == 'word':
        put('A testt here. And more.')
        run(SPELL)
        press('alt+shift+colon', 'ctrl+Home')
        write('So ')
        press('alt+c')
        time.sleep(0.5)
        check('typed in the sentence itself', now().startswith('So A testt here. And more.'), now())
        press('Escape')
        put('one fine\nThiss')
        view.goDown(1, False)
        view.gotoStart(False)
        view.goRight(8, True)
        run(SPELL)
        check('a selection: only what is chosen', box() == 'Microsoft Word', box())
        press('y')
        time.sleep(0.6)
        check('Yes: the rest of the document', box().startswith('Spelling'), box())
        press('Escape')


def zoom():
    v = ctrl.ViewSettings if app == 'word' else ctrl
    v.ZoomValue = 90
    run('.uno:Zoom')
    check('Zoom opens', box() == 'Zoom', box())
    press('alt+7', 'Escape') if app != 'powerpoint' else press('alt+6', 'Escape')
    check('Esc: as before', v.ZoomValue == 90, v.ZoomValue)
    for k, n in {'word': (('2', 200), ('7', 75), ('1', 100)), 'excel': (('7', 75), ('5', 50), ('1', 100)), 'powerpoint': (('5', 50), ('6', 66), ('1', 100))}[app]:
        run('.uno:Zoom')
        press('alt+' + k, 'Return')
        time.sleep(0.5)
        check('%d%%' % n, v.ZoomValue == n, v.ZoomValue)
    run('.uno:Zoom')
    press({'word': 'alt+e', 'excel': 'alt+c', 'powerpoint': 'alt+p'}[app], 'ctrl+a')
    write('83')
    press('Return')
    time.sleep(0.5)
    check('83 typed', v.ZoomValue == 83, v.ZoomValue)
    run('.uno:Zoom')
    press({'word': 'alt+e', 'excel': 'alt+c', 'powerpoint': 'alt+p'}[app], 'ctrl+a')
    write('5000')
    press('Return', 'Return', 'Escape')
    check('5000: refused', v.ZoomValue == 83, v.ZoomValue)
    if app == 'word':
        for k, t in (('p', 1), ('t', 0), ('w', 2)):
            run('.uno:Zoom')
            press('alt+' + k, 'Return')
            time.sleep(0.5)
            check({1: 'Page width', 0: 'Text width', 2: 'Whole page'}[t], v.ZoomType == t, (v.ZoomType, v.ZoomValue))
        run('.uno:Zoom')
        press('alt+m', 'Return')
        time.sleep(0.5)
        check('Many pages', v.ZoomValue < 75, (v.ZoomType, v.ZoomValue))
    if app == 'excel':
        ctrl.select(ctrl.ActiveSheet.getCellRangeByName('A1:Z60'))
        run('.uno:Zoom')
        press('alt+f', 'Return')
        time.sleep(0.5)
        a = ctrl.getVisibleRange()
        check('Fit selection', v.ZoomValue < 75 and a.EndColumn >= 25 and a.EndRow >= 59, (v.ZoomValue, a.EndColumn, a.EndRow))
        ctrl.select(ctrl.ActiveSheet.getCellByPosition(0, 0))
    if app == 'powerpoint':
        run('.uno:Zoom')
        press('alt+f', 'Return')
        time.sleep(0.5)
        check('Fit', v.ZoomValue not in (83, 100), (v.ZoomType, v.ZoomValue))
    v.ZoomValue = 100


def conf(path, name):
    a = PropertyValue()
    a.Name, a.Value = 'nodepath', '/org.openoffice.Office.' + path
    return new('com.sun.star.configuration.ConfigurationProvider').createInstanceWithArguments('com.sun.star.configuration.ConfigurationAccess', (a,)).getPropertyValue(name)


def typed(text):
    """what becomes of a text that is typed"""
    put('')
    if app == 'powerpoint':
        ctrl.select(doc.DrawPages.getByIndex(0).getByIndex(0))
        press('F2')
    write(text)
    if app != 'word':
        press('Escape' if app == 'powerpoint' else 'Return')
    time.sleep(0.4)
    return now().strip()


def autocorrect():
    box_ = '.uno:AutoCorrectDlg'
    put('')
    run(box_)
    check('AutoCorrect opens', box().startswith('AutoCorrect'), box())
    press('alt+r')
    write('zqx')
    press('alt+w')
    write('Zorgblat Limited')
    press('alt+a', 'Escape')
    check('Cancel: nothing is replaced', typed('zqx ').lower() == 'zqx', now())
    run(box_)
    press('alt+r')
    write('zqx')
    press('alt+w')
    write('Zorgblat Limited')
    press('alt+a', 'Tab', 'Tab')
    press('alt+r')
    write('teh')
    time.sleep(0.2)
    press('alt+d')
    if conf('Common/AutoCorrect', 'TwoCapitalsAtStart'):
        press('alt+o')
    press('alt+r')
    ok_box()
    check('a new pair works', typed('a zqx ') in ('A Zorgblat Limited', 'a Zorgblat Limited'), now())
    check('a deleted pair is gone', 'teh' in typed('a teh b '), now())
    check('two capitals: off', typed('b THe c ').endswith('THe c'), now())
    run(box_)
    press('alt+o', 'alt+r')
    write('zqx')
    press('alt+d')
    write('teh')
    press('alt+w')
    write('the')
    press('alt+a')
    ok_box()
    check('all as before', typed('b THe teh zqx c ').endswith('The the zqx c'), now())
    run(box_)
    press('alt+e')
    time.sleep(0.4)
    check('Exceptions opens', box() == 'AutoCorrect Exceptions', box())
    press('alt+c')
    write('zzq')
    press('alt+a', 'Return')
    time.sleep(0.3)
    ok_box()
    check('after an exception no capital', typed('One zzq. two ').endswith('two'), now())
    run(box_)
    press('alt+e', 'alt+c')
    write('zzq.')
    press('alt+d', 'Return')
    ok_box()
    check('without it a capital', typed('One zzq. two ').endswith('Two'), now())


def ok_box():
    """OK of the box, wherever the focus is"""
    press('Return')
    time.sleep(0.7)
    if box().startswith('AutoCorrect'):
        press('Return')
        time.sleep(0.7)


def autotext():
    put('Kind regards from Zorgblat')
    view.goRight(12, True)
    run('paneless.office:Shared?AutoText')
    check('AutoText opens', box().startswith('AutoCorrect'), box())
    press('alt+x', 'ctrl+a')
    write('zorg greeting')
    press('alt+a', 'alt+x')
    ok_box()
    put('')
    run('paneless.office:Shared?AutoText')
    press('alt+x')
    write('zorg greeting')
    press('alt+i')
    time.sleep(0.7)
    check('a new entry is inserted', now().strip() == 'Kind regards', now())
    undo()
    check('Undo', now().strip() == '', now())
    run('paneless.office:Shared?AutoText')
    press('alt+x')
    write('zorg greeting')
    press('alt+d', 'alt+x')
    ok_box()
    c = new('com.sun.star.text.AutoTextContainer')
    check('and deleted', not any('zorg greeting' in c.getByName(g).Titles for g in c.ElementNames))


def language():
    put('one two')
    if app == 'word':
        view.goRight(3, True)
        tag = lambda: doc.Text.createTextCursorByRange(doc.Text.Start).CharLocale
    else:
        s = doc.DrawPages.getByIndex(0).getByIndex(0)
        ctrl.select(s)

        def tag():
            c = s.createTextCursor()
            c.gotoStart(False)
            c.goRight(1, True)
            return c.CharLocale
    run('paneless.office:Shared?Language')
    check('Language opens', box() == 'Language', box())
    press('End', 'Escape')
    check('Esc changes nothing', tag().Country == 'US', tag().Country)
    run('paneless.office:Shared?Language')
    write('Greek')
    press('Return')
    if box() == 'Language':
        press('Return')
    time.sleep(0.4)
    if app == 'word':
        c = doc.Text.createTextCursor()
        c.gotoStart(False)
        c.goRight(1, True)
        check('the chosen words are Greek', c.CharLocale.Language == 'el', c.CharLocale.Language)
        c.gotoEnd(False)
        check('the rest is not', c.CharLocale.Language == 'en', c.CharLocale.Language)
    else:
        check('the text is Greek', tag().Language == 'el', tag().Language)
    undo()
    check('Undo', tag().Language == 'en', tag().Language)


def link():
    """the address of the link in the text or the cell, and its text"""
    if app == 'excel':
        c = ctrl.ActiveSheet.getCellByPosition(0, 0)
        e = c.TextFields.createEnumeration()
        return (e.nextElement().URL if e.hasMoreElements() else '', c.String)
    text = doc.Text if app == 'word' else doc.DrawPages.getByIndex(0).getByIndex(0)
    ps = text.createEnumeration()
    while ps.hasMoreElements():
        e = ps.nextElement().createEnumeration()
        while e.hasMoreElements():
            x = e.nextElement()
            if app == 'word' and x.HyperLinkURL:
                return x.HyperLinkURL, x.String
            if app != 'word' and x.TextPortionType == 'TextField':
                return x.TextField.URL, x.TextField.Representation
    return '', ''


def mark():
    """the word "site" is chosen, or its cell"""
    if app == 'word':
        put('See the site today.')
        view.goRight(8, False)
        view.goRight(4, True)
    elif app == 'excel':
        put('site')
    else:
        put('site')
        ctrl.select(doc.DrawPages.getByIndex(0).getByIndex(0))
        press('F2', 'ctrl+a')
        time.sleep(0.3)


def hyperlink():
    mark()
    press('ctrl+k')
    time.sleep(1.2)
    check('Ctrl+K opens Insert Hyperlink', box() == 'Insert Hyperlink', box())
    write('www.example.com')
    press('Escape')
    check('Esc: no link', link()[0] == '', link())
    mark()
    run('.uno:HyperlinkDialog')
    write('www.example.com')
    press('Return')
    time.sleep(0.7)
    check('a Web page', link() == ('http://www.example.com', 'site'), link())
    if app != 'powerpoint':
        run('.uno:HyperlinkDialog')
        check('on the link: Edit Hyperlink', box() == 'Edit Hyperlink', box())
        press('alt+t', 'ctrl+a')
        write('place')
        press('alt+m')
        write('me@example.com')
        press('alt+u')
        write('One two')
        press('Return')
        time.sleep(0.7)
        check('changed into an e-mail address', link() == ('mailto:me@example.com?subject=One%20two', 'place'), link())
        undo()
        check('one Undo step', link() == ('http://www.example.com', 'site'), link())
        run('.uno:HyperlinkDialog')
        press('alt+r')
        time.sleep(0.7)
        check('Remove Link', link()[0] == '' and 'site' in now(), (link(), now()))
    mark()
    if app == 'word':
        doc.Text.insertControlCharacter(doc.Text.End, 0, False)
        doc.Text.insertString(doc.Text.End, 'The Chapter', False)
        c = doc.Text.createTextCursorByRange(doc.Text.End)
        c.ParaStyleName = 'Heading 1'
    run('.uno:HyperlinkDialog')
    press('alt+a')
    time.sleep(0.2)
    press(*{'word': ('Down', 'Down', 'Return'), 'excel': ('Return',), 'powerpoint': ('End', 'Return')}[app])
    time.sleep(0.7)
    want = {'word': '#_The_Chapter', 'excel': '#Sheet1.A1', 'powerpoint': '#Slide 1'}[app]
    check('a place in the document', link()[0] == want, link())
    if app == 'word':
        check('there is a bookmark for it', doc.Bookmarks.hasByName('_The_Chapter'))
    mark()
    import os
    ext = {'word': '.doc', 'excel': '.xls', 'powerpoint': '.ppt'}[app]
    for folder in ('~/', '~/My Documents/'):
        path = os.path.expanduser(folder + 'Zorgblat-new' + ext)
        if os.path.exists(path):
            os.remove(path)
    run('.uno:HyperlinkDialog')
    press('alt+n')
    write('Zorgblat-new')
    press('alt+l', 'Return')
    time.sleep(2.5)
    made = uno.fileUrlToSystemPath(link()[0]) if link()[0].startswith('file:') else ''         # beside the document, or in My Documents
    check('a new document is made and linked', os.path.exists(made) and made.endswith('/Zorgblat-new' + ext), link())
    if os.path.exists(made) and made.endswith('/Zorgblat-new' + ext):
        os.remove(made)
    if app == 'excel':
        put('')
        ctrl.ActiveSheet.getCellByPosition(0, 0).Value = 7
        run('.uno:HyperlinkDialog')
        write('www.example.com')
        press('Return')
        time.sleep(0.6)
        c = ctrl.ActiveSheet.getCellByPosition(0, 0)
        check('a number stays a number', c.Value == 7 and 'www.example.com' in c.Formula, c.Formula)
    if app == 'powerpoint':
        press('Escape')
        s = doc.DrawPages.getByIndex(0).getByIndex(0)
        ctrl.select(s)
        run('.uno:HyperlinkDialog')
        press('alt+a', 'Down', 'Down', 'Return')
        time.sleep(0.6)
        act = lambda: s.OnClick
        check('a shape: Next Slide', getattr(act(), 'value', None) == 'NEXTPAGE', act())
        undo()
        check('Undo', getattr(act(), 'value', 'NONE') == 'NONE', act())


def macros():
    lib = new('com.sun.star.script.ApplicationScriptLibraryContainer')
    lib.loadLibrary('Standard')
    mods = lib.getByName('Standard')
    if mods.hasByName('Zorg'):
        mods.removeByName('Zorg')
    how = {'word': 'ThisComponent.Text.String = "done"', 'excel': 'ThisComponent.CurrentController.ActiveSheet.getCellByPosition(0, 0).String = "done"',
           'powerpoint': 'ThisComponent.DrawPages.getByIndex(0).getByIndex(0).String = "done"'}[app]
    mods.insertByName('Zorg', "Sub AZorgOne\n'\n' AZorgOne Macro\n' Writes a word\n'\n%s\nEnd Sub\n\nSub AZorgTwo\nEnd Sub\n" % how)
    put('before')
    press('alt+F8')
    time.sleep(1)
    check('Alt+F8 opens Macros', box() in ('Macros', 'Macro'), box())
    if app == 'excel':
        press('alt+o')
        time.sleep(0.3)
        check('Macro Options', box() == 'Macro Options', box())
        write('q')
        press('Return')
        time.sleep(0.5)
    press('Return')
    time.sleep(1)
    check('Run: the macro has worked', now() == 'done', now())
    if app == 'excel':
        put('before')
        press('ctrl+q')
        time.sleep(1)
        check('its shortcut key works', now() == 'done', now())
    run('.uno:RunMacro')
    press('alt+m', 'ctrl+a')
    write({'excel': 'PERSONAL.XLS!'}.get(app, '') + 'AZorgTwo')
    press('alt+d')
    time.sleep(0.4)
    press('y')
    time.sleep(0.5)
    press('Escape')
    time.sleep(0.3)
    check('Delete', 'AZorgTwo' not in mods.getByName('Zorg') and 'AZorgOne' in mods.getByName('Zorg'))
    if app == 'excel':
        sc = new('com.sun.star.ui.ModuleUIConfigurationManagerSupplier').getUIConfigurationManager('com.sun.star.sheet.SpreadsheetDocument').getShortCutManager()
        sc.removeCommandFromAllKeyEvents('vnd.sun.star.script:Standard.Zorg.AZorgOne?language=Basic&location=application')
        sc.store()
    mods.removeByName('Zorg')
    lib.storeLibraries()


def properties():
    p = doc.DocumentProperties
    own = p.UserDefinedProperties
    put('One two three')
    for x in list(own.PropertySetInfo.Properties):
        own.removeProperty(x.Name)
    p.Title = p.Subject = ''
    run('.uno:SetDocumentProperties')
    time.sleep(0.5)
    check('Properties opens', box().endswith('Properties'), box())
    press('alt+t', 'ctrl+a')
    write('Zorg title')
    press('Escape')
    check('Esc changes nothing', p.Title == '', p.Title)
    run('.uno:SetDocumentProperties')
    time.sleep(0.3)
    press('alt+t', 'ctrl+a')
    write('Zorg title')
    press('alt+k')
    write('one, two')
    press('alt+m')
    write('The Boss')
    press('ctrl+Tab', 'ctrl+Tab', 'ctrl+Tab')
    time.sleep(0.3)
    press('alt+n')
    write('Client')
    press('alt+v')
    write('Zorgblat')
    press('alt+a', 'alt+n')
    write('Seven')
    press('alt+t', 'Down', 'Down', 'alt+v')
    write('7')
    press('alt+a')
    press('Return')
    time.sleep(0.6)
    has = {x.Name: own.getPropertyValue(x.Name) for x in own.PropertySetInfo.Properties}
    check('title, keywords, manager', p.Title == 'Zorg title' and p.Keywords == ('one', 'two') and has.get('Manager') == 'The Boss', (p.Title, p.Keywords, has))
    check('custom: a text and a number', has.get('Client') == 'Zorgblat' and has.get('Seven') == 7, has)
    a = PropertyValue()
    a.Name, a.Value = 'FilterName', {'word': 'MS Word 97', 'excel': 'MS Excel 97', 'powerpoint': 'MS PowerPoint 97'}[app]
    h = PropertyValue()
    h.Name, h.Value = 'Hidden', True
    u = 'file:///tmp/zorg-props.' + {'word': 'doc', 'excel': 'xls', 'powerpoint': 'ppt'}[app]
    doc.storeToURL(u, (a,))
    d = new('com.sun.star.frame.Desktop').loadComponentFromURL(u, '_blank', 0, (h,))
    q = d.DocumentProperties.UserDefinedProperties
    got = {x.Name: q.getPropertyValue(x.Name) for x in q.PropertySetInfo.Properties}
    check('saved in the format of Office 97 and read again', d.DocumentProperties.Title == 'Zorg title' and got.get('Client') == 'Zorgblat' and got.get('Manager') == 'The Boss', got)
    d.close(True)


def paste():
    put('One two three')
    if app == 'word':
        c = doc.Text.createTextCursor()
        c.goRight(3, True)
        c.CharWeight = 150
        view.gotoStart(False)
        view.goRight(7, True)
    else:
        ctrl.select(doc.DrawPages.getByIndex(0).getByIndex(0))
        press('F2', 'ctrl+a')
    press('ctrl+c')
    time.sleep(0.8)
    if app == 'word':
        put('')
        doc.Text.createTextCursor().setAllPropertiesToDefault()
    run('.uno:PasteSpecial')
    time.sleep(0.4)
    check('Paste Special opens', box() == 'Paste Special', box())
    press('Escape')
    run('.uno:PasteSpecial')
    press('alt+a')
    write('U')
    press('Return')
    time.sleep(0.8)
    if app == 'word':
        c = doc.Text.createTextCursor()
        c.goRight(3, True)
        check('as Unformatted Text', now() == 'One two' and c.CharWeight == 100, (now(), c.CharWeight))
        put('')
        run('.uno:PasteSpecial')
        press('alt+a')
        write('F')
        press('Return')
        time.sleep(0.8)
        c.gotoStart(False)
        c.goRight(3, True)
        check('as Formatted Text (RTF)', now().strip() == 'One two' and c.CharWeight == 150, (now(), c.CharWeight))
    else:
        check('as Unformatted Text', 'One two three' in now(), now())
        press('Escape')


def changes():
    put('One two three')
    run('paneless.office:Shared?HighlightChanges')
    check('Highlight Changes opens', box() == 'Highlight Changes', box())
    press('alt+t', 'Escape')
    check('Esc: not switched on', not doc.RecordChanges)
    run('paneless.office:Shared?HighlightChanges')
    press('alt+t', 'Return')
    time.sleep(0.5)
    check('changes are tracked', doc.RecordChanges)
    count = lambda: sum(1 for _ in iter_(doc.Redlines))
    view.gotoStart(False)
    write('Zero ')
    view.gotoEnd(False)
    write(' four')
    check('two changes', count() == 2, count())
    view.gotoStart(False)
    run('.uno:AcceptTrackedChanges')
    time.sleep(0.4)
    check('Accept or Reject Changes opens', box() == 'Accept or Reject Changes', box())
    press('alt+f')
    time.sleep(0.4)
    press('alt+r')
    time.sleep(0.6)
    check('Reject the first', now() == 'One two three four' and count() == 1, (now(), count()))
    press('alt+u')
    time.sleep(0.6)
    check('Undo in the box', now() == 'Zero One two three four' and count() == 2, (now(), count()))
    press('alt+c')
    time.sleep(0.4)
    press('y')
    time.sleep(0.6)
    check('Accept All', now() == 'Zero One two three four' and count() == 0, (now(), count()))
    press('Escape')
    run('paneless.office:Shared?HighlightChanges')
    press('alt+t', 'Return')
    time.sleep(0.5)
    check('and off again', not doc.RecordChanges)


def mouse(x, y, times=0, drag=None):
    """the pointer to a place of the screen; times = how often the left button is pressed there"""
    T.XTestFakeMotionEvent(D, -1, int(x), int(y), 0)
    X.XFlush(D)
    time.sleep(0.15)
    for _ in range(times):
        for d in (1, 0):
            T.XTestFakeButtonEvent(D, 1, d, 0)
            X.XFlush(D)
            time.sleep(0.03)
    if drag:
        T.XTestFakeButtonEvent(D, 1, 1, 0)
        for k in range(1, 21):
            T.XTestFakeMotionEvent(D, -1, int(x + (drag - x) * k / 20), int(y), 0)
            X.XFlush(D)
            time.sleep(0.04)
        time.sleep(0.3)
        T.XTestFakeButtonEvent(D, 1, 0, 0)
        X.XFlush(D)
    time.sleep(0.4)


def corner():
    """the lower left corner of Office's window on the screen"""
    w = ctypes.c_ulong(frame.ContainerWindow.getWindowHandle(uno.ByteSequence(b'\0' * 16), 6).WindowHandle)
    a = [ctypes.c_int() for _ in range(6)]
    root = ctypes.c_ulong()
    X.XGetGeometry(ctypes.c_void_p(D), w, ctypes.byref(root), *(ctypes.byref(v) for v in a))
    x, y, child = ctypes.c_int(), ctypes.c_int(), ctypes.c_ulong()
    X.XTranslateCoordinates(ctypes.c_void_p(D), w, root, 0, a[3].value, ctypes.byref(x), ctypes.byref(y), ctypes.byref(child))
    return x.value, y.value


def sheets():
    """the tabs are narrower than LibreOffice's own: does the pointer still meet them?"""
    s = doc.Sheets
    for i in range(1, 9):
        if not s.hasByName('Sheet%d' % i):
            s.insertNewByName('Sheet%d' % i, s.Count)
    time.sleep(0.5)
    left, bottom = corner()
    k = int(os.environ.get('PANELESS_SCALE') or 1)  # 2 on a screen of twice the size
    y = bottom - (21 + 8) * k                   # the status bar is 21 high, the row of tabs 15
    at = lambda i: left + (87 + 51 * (i - 1)) * k
    got = []
    for i in (1, 2, 3, 8, 7, 1, 5):
        mouse(at(i), y, 1)
        got.append(ctrl.ActiveSheet.Name)
    check('a click on each tab', got == ['Sheet%d' % i for i in (1, 2, 3, 8, 7, 1, 5)], (got, left, bottom))
    time.sleep(0.6)
    mouse(at(7), y, 2)
    time.sleep(0.5)
    press('ctrl+a')
    write('Zorg')
    press('Return')
    time.sleep(0.4)
    check('a double click renames', s.ElementNames[6] == 'Zorg', s.ElementNames)
    s.getByIndex(6).Name = 'Sheet7'
    mouse(at(6), y, 0, at(2) - 12 * k)
    time.sleep(0.6)
    check('a tab dragged to another place', s.ElementNames[1] == 'Sheet6', s.ElementNames)


def iter_(e):
    e = e.createEnumeration()
    while e.hasMoreElements():
        yield e.nextElement()


def protect():
    put('One two three')
    run('.uno:ProtectTraceChangeMode')
    time.sleep(0.4)
    check('Protect Document opens', box() == 'Protect Document', box())
    press('alt+p')
    write('zorg')
    press('Return')
    time.sleep(0.4)
    write('zorg')
    press('Return')
    time.sleep(0.6)
    check('changes are tracked and locked', doc.RecordChanges and len(doc.RedlineProtectionKey) > 0)
    run('.uno:ProtectTraceChangeMode')
    time.sleep(0.4)
    check('Unprotect Document asks', box() == 'Unprotect Document', box())
    write('wrong')
    press('Return')
    time.sleep(0.4)
    press('Return')
    check('a wrong password: still locked', len(doc.RedlineProtectionKey) > 0)
    write('zorg')
    press('Return')
    time.sleep(0.6)
    check('the right one: open', len(doc.RedlineProtectionKey) == 0)
    doc.RecordChanges = False
    press('Escape')


def file_of(name, flt, fill):
    """a file made here: its address"""
    u = 'file:///tmp/' + name
    a, h = PropertyValue(), PropertyValue()
    a.Name, a.Value, h.Name, h.Value = 'FilterName', flt, 'Hidden', True
    d = new('com.sun.star.frame.Desktop').loadComponentFromURL('private:factory/' + ('scalc' if name.endswith('.xls') else 'swriter'), '_blank', 0, (h,))
    fill(d)
    d.storeToURL(u, (a,))
    d.close(True)
    return u


def first_cell(m, text):
    m.Sheets.getByIndex(0).getCellByPosition(0, 0).String = text


def objects():
    put('here')
    file_of('zorg-e.xls', 'MS Excel 97', lambda d: first_cell(d, 'embedded'))
    page = lambda: ctrl.ActiveSheet.DrawPage if app == 'excel' else doc.DrawPages.getByIndex(0)
    count = lambda: doc.EmbeddedObjects.Count if app == 'word' else sum(1 for i in range(page().Count) if page().getByIndex(i).ShapeType.endswith('OLE2Shape'))
    n = count()
    run('.uno:InsertObject')
    time.sleep(0.4)
    check('Object opens', box() in ('Object', 'Insert Object'), box())
    press('Escape')
    check('Esc: nothing is inserted', count() == n, count())
    run('.uno:InsertObject')
    time.sleep(0.3)
    if app == 'powerpoint':
        press('alt+f', 'alt+e')
    else:
        press('ctrl+Tab')
        time.sleep(0.2)
        press('alt+n')
    write('/tmp/zorg-e.xls')
    press('Return')
    time.sleep(2)
    check('a file as an object', count() == n + 1, count())
    if count() == n + 1:
        if app == 'word':
            x = doc.EmbeddedObjects.getByIndex(doc.EmbeddedObjects.Count - 1).ExtendedControlOverEmbeddedObject
            x.changeState(1)
            m = x.Component
        else:
            m = page().getByIndex(page().Count - 1).Model
        check('with what the file holds', m.Sheets.getByIndex(0).getCellByPosition(0, 0).String == 'embedded', m.Sheets.ElementNames)
        undo()
        check('Undo', count() == n, count())
    run('.uno:InsertObject')
    time.sleep(0.3)
    press('alt+o' if app != 'powerpoint' else 'alt+t')
    write('mmm')
    press('Return')
    time.sleep(2.5)
    check('a new worksheet object, open for editing', count() == n + 1, count())
    press('Escape', 'Escape', 'Escape')
    time.sleep(0.5)


def links():
    put('here')
    if app == 'word':
        u = file_of('zorg-l.doc', 'MS Word 97', lambda d: setattr(d.Text, 'String', 'linked text'))
        s = doc.createInstance('com.sun.star.text.TextSection')
        f = uno.createUnoStruct('com.sun.star.text.SectionFileLink')
        f.FileURL = u
        s.FileLink = f
        doc.Text.insertTextContent(doc.Text.End, s, False)
        where = lambda: s.FileLink.FileURL
    else:
        u = file_of('zorg-l.xls', 'MS Excel 97', lambda d: first_cell(d, 'linked'))
        doc.Sheets.insertNewByName('Zorg', doc.Sheets.Count)
        s = doc.Sheets.getByName('Zorg')
        s.link(u, 'Sheet1', '', '', uno.Enum('com.sun.star.sheet.SheetLinkMode', 'NORMAL'))
        where = lambda: s.LinkUrl if s.LinkMode.value != 'NONE' else ''
    time.sleep(0.5)
    run({'word': '.uno:LinkDialog', 'excel': '.uno:EditLinks'}[app])
    time.sleep(0.5)
    check('Links opens', box() == 'Links', box())
    press('alt+b')
    time.sleep(0.4)
    press('n')
    time.sleep(0.4)
    check('No: the link stays', where() == u, where())
    press('alt+b')
    time.sleep(0.4)
    press('y')
    time.sleep(0.6)
    check('Break Link', where() == '', where())
    press('Escape')
    if app == 'excel':
        doc.Sheets.removeByName('Zorg')


def tracking():
    put('here')
    run('.uno:TraceChangeMode')
    time.sleep(0.4)
    check('Highlight Changes opens', box() == 'Highlight Changes', box())
    press('alt+t', 'Return')
    time.sleep(0.5)
    check('changes are tracked', doc.RecordChanges)
    run('.uno:TraceChangeMode')
    time.sleep(0.4)
    press('alt+t', 'Return')
    time.sleep(0.5)
    check('and off again', not doc.RecordChanges)


def readonly():
    """a file that cannot be written: typing works, Save asks for another name, the file stays as it was"""
    import hashlib
    ext, flt, fac = {'word': ('doc', 'MS Word 97', 'swriter'), 'excel': ('xls', 'MS Excel 97', 'scalc'), 'powerpoint': ('ppt', 'MS PowerPoint 97', 'simpress')}[app]
    home = os.path.expanduser('~/')
    old, copy = home + 'Zorg only.' + ext, home + 'Zorg copy.' + ext
    for p in os.listdir(home):
        if p.startswith(('Zorg only.', 'Zorg copy.')):          # made by an earlier run of this test
            os.remove(home + p)
    a, h = PropertyValue(), PropertyValue()
    a.Name, a.Value, h.Name, h.Value = 'FilterName', flt, 'Hidden', True
    desk = new('com.sun.star.frame.Desktop')
    d = desk.loadComponentFromURL('private:factory/' + fac, '_blank', 0, (h,))
    d.storeToURL('file://' + old.replace(' ', '%20'), (a,))
    d.close(True)
    os.chmod(old, 0o444)
    was = hashlib.md5(open(old, 'rb').read()).digest()
    d = desk.loadComponentFromURL('file://' + old.replace(' ', '%20'), '_blank', 0, ())
    time.sleep(3)
    f = d.CurrentController.Frame
    check('no lock, and the title says so', not d.isReadonly() and 'Zorg only' in f.Title and 'ead-Only' in f.Title, (d.isReadonly(), f.Title))
    check('it does not count as changed', not d.isModified())
    f.ContainerWindow.setFocus()
    time.sleep(0.5)
    if app == 'powerpoint':
        press('ctrl+m')
        time.sleep(1.5)
        press('Return')                         # New Slide asks for the layout
    else:
        write('Typed')
        press('Return')
    time.sleep(0.6)
    check('typing works', d.isModified())
    press('ctrl+s')
    time.sleep(2)
    check('Save asks for a name', box() == 'Save As', box())
    press('ctrl+a')
    write('Zorg copy')
    press('Return')
    time.sleep(2.5)
    check('saved under another name', d.URL.endswith('Zorg%20copy.' + ext) and os.path.exists(copy), d.URL)
    check('the title, too', 'Zorg copy' in f.Title and 'ead-Only' not in f.Title, f.Title)
    check('the file is as it was', hashlib.md5(open(old, 'rb').read()).digest() == was)
    d.setModified(False)
    d.close(True)
    time.sleep(1)


STEPS = [spelling, zoom, autocorrect, hyperlink, macros, properties, objects, readonly] + {'word': [autotext, language, paste, changes, protect, links], 'excel': [links, tracking, sheets], 'powerpoint': [language, paste]}[app]                                    # every program


if __name__ == '__main__':
    want = sys.argv[1:]
    for x in want:
        if x not in [s.__name__ for s in STEPS]:
            sys.exit('no step %s here' % x)
    for s in STEPS:
        if not want or s.__name__ in want:
            try:
                s()
            except Exception as e:
                check(s.__name__, False, '%s %s' % (type(e).__name__, e))
                press('Escape', 'Escape')
    print('%d failed' % bad if bad else 'all right')
    sys.exit(bool(bad))
