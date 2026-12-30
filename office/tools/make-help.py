#!/usr/bin/python3
"""Help topics of Word, Excel and PowerPoint: office/tools/helptext/*.txt -> office/rootfs/usr/share/paneless/office-help/<program>/{contents.txt,topics/*.htm}.
All texts are our own, written after what the programs do here; none are Microsoft's.  Excel's function reference: names of functions and arguments as in Excel 2000,
the descriptions are LibreOffice's (helptext/functions.json, MPL 2.0).
Source: "@@ Book" (without a name: back to the top), "@ file | Title | keyword; keyword", then lines: "1. step", "* item", "! note", "== heading", "[a.htm] [b.htm]" links,
anything else a paragraph.  {document} and the like are replaced (first line of the program's file).  %common N: the Nth book of common.txt."""
import html
import json
import os
import re

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEXT = os.path.join(HERE, 'office/tools/helptext')
OUT = os.path.join(HERE, 'office/rootfs/usr/share/paneless/office-help')
SAME = [('CTRL+N', 'New'), ('CTRL+O', 'Open'), ('CTRL+S', 'Save'), ('F12', 'Save As'), ('CTRL+P', 'Print'), ('CTRL+W', 'Close'), ('CTRL+Z', 'Undo'), ('CTRL+X', 'Cut'), ('CTRL+C', 'Copy'), ('CTRL+V', 'Paste'),
        ('CTRL+A', 'Select all'), ('CTRL+F', 'Find'), ('CTRL+H', 'Replace'), ('CTRL+K', 'Insert a hyperlink'), ('F7', 'Check spelling'), ('CTRL+B', 'Bold'), ('CTRL+I', 'Italic'), ('CTRL+U', 'Underline')]
KEYS = {
    'word': SAME + [('CTRL+D', 'Font'), ('CTRL+G', 'Go to'), ('F5', 'Go to'), ('CTRL+HOME', 'Go to the beginning of the document'), ('CTRL+END', 'Go to the end of the document'), ('CTRL+ENTER', 'New page'),
                    ('CTRL+SHIFT+ENTER', 'New column'), ('SHIFT+ENTER', 'New line in the same paragraph'), ('CTRL+SHIFT+SPACEBAR', 'Space at which the line does not break'),
                    ('CTRL+L', 'Align left'), ('CTRL+E', 'Center'), ('CTRL+R', 'Align right'), ('CTRL+J', 'Justify'), ('CTRL+1', 'Single line spacing'), ('CTRL+5', 'One-and-a-half line spacing'),
                    ('CTRL+2', 'Double line spacing'), ('CTRL+M', 'Increase the indent'), ('CTRL+SHIFT+M', 'Decrease the indent'), ('CTRL+SPACEBAR', 'Remove formatting from the selected text'),
                    ('SHIFT+F3', 'Change the case'), ('F3', 'Insert an AutoText entry whose name was typed'), ('F9', 'Update fields')],
    'excel': SAME + [('F2', 'Change the contents of the cell'), ('F5', 'Go to'), ('CTRL+1', 'Format cells'), ('CTRL+D', 'Fill down'), ('CTRL+R', 'Fill right'), ('F4', 'Change between absolute and relative references, in a formula'),
                     ('F9', 'Calculate'), ('CTRL+F3', 'Define a name'), ('F11', 'Create a chart'), ('CTRL+HOME', 'Go to cell A1'), ('CTRL+END', 'Go to the last cell with data'), ('CTRL+PAGE DOWN', 'Next worksheet'),
                     ('CTRL+PAGE UP', 'Previous worksheet'), ('CTRL+SPACEBAR', 'Select the column'), ('SHIFT+SPACEBAR', 'Select the row'), ('CTRL+9', 'Hide the row'), ('CTRL+0', 'Hide the column'), ('DELETE', 'Clear the cells')],
    'powerpoint': SAME + [('CTRL+M', 'New slide'), ('CTRL+D', 'Duplicate the selected object'), ('F5', 'Start the slide show'), ('PAGE DOWN', 'Next slide'), ('PAGE UP', 'Previous slide'),
                          ('CTRL+L', 'Align left'), ('CTRL+E', 'Center'), ('CTRL+R', 'Align right'), ('CTRL+J', 'Justify')]}
KEYS = {a: t + [('F1', 'Help')] for a, t in KEYS.items()}
HEAD = '<html><head><meta charset="utf-8"><title>%s</title><meta name="keywords" content="%s"><link rel="stylesheet" href="../../../help/topics/w2khelp.css"></head><body>\n<h1>%s</h1>\n'


def books(name):
    """[(title of the book, [lines])]"""
    out = [(None, [])]
    with open(os.path.join(TEXT, name), encoding='utf-8') as f:
        for line in f.read().splitlines():
            if line.startswith('@@'):
                out.append((line[2:].strip(), []))
            elif line.strip():
                out[-1][1].append(line)
    return out


def body(lines, titles):
    out, now = [], None

    def close():
        nonlocal now
        if now:
            out.append('</%s>' % now[:2])
        now = None
    for x in lines:
        x = re.sub(r'&(?!\w+;)', '&amp;', x)
        kind, text = ('ol', re.sub(r'^\d+\. ', '', x)) if re.match(r'\d+\. ', x) else ('ul', x[2:]) if x.startswith('* ') else ('ul class="note"', x[2:]) if x.startswith('! ') else (None, x)
        if kind != now or kind is None:
            close()
            if kind and kind.endswith('"note"'):
                out.append('<h2>Note</h2>')
            if kind:
                out.append('<%s>' % kind)
                now = kind
        if kind:
            out.append('<li>%s</li>' % text)
        elif x.startswith('== '):
            out.append('<h2>%s</h2>' % x[3:])
        elif x.startswith('['):
            out.append('<p class="related">%s</p>' % '<br>'.join('<a href="%s">%s</a>' % (f, titles[f]) for f in re.findall(r'\[(.*?)\]', x)))
        else:
            out.append('<p>%s</p>' % x)
    close()
    return '\n'.join(out)


def functions(topics, contents):
    with open(os.path.join(TEXT, 'functions.json'), encoding='utf-8') as f:
        t = json.load(f)
    contents.append('Function Reference')
    for group, fs in t.items():
        contents.append('  ' + group)
        for n, (args, what, about) in sorted(fs.items()):
            fn = 'fn_%s.htm' % n.lower().replace('.', '_')
            contents.append('    %s|%s' % (n, fn))
            names = [a.strip('[]') for a in args if a != '...']
            show = ''.join(', ' * (i > 0) + ('...' if a == '...' else '<b>%s</b>' % a if a[0] != '[' else a[1:-1]) for i, a in enumerate(args))
            text = '<p>%s</p>\n<h2>Syntax</h2>\n<p><b>%s</b>(%s)</p>\n' % (html.escape(what), n, show)
            for i, a in enumerate(names):
                about_it = about[min(i, len(about) - 1)] if about and (len(about) >= len(names) or '...' in args) else ''
                if about_it:
                    text += '<p><i>%s</i>&nbsp;&nbsp;%s</p>\n' % (a, html.escape(re.sub(r'\s*;\s*\.\.\.', ', ...', about_it.strip())))
            if any(a[0] == '[' for a in args):
                text += '<ul class="note"><li>Names that are not bold can be left out.</li></ul>\n'
            text += '<p class="related"><a href="function.htm">Use a function</a></p>\n'
            topics[fn] = (n, '%s function; %s functions' % (n, group), text)


def make(app):
    parts = books(app + '.txt')
    fill = dict(x.strip().partition('=')[::2] for x in parts[0][1].pop(0).split(';'))
    common, flat = books('common.txt')[1:], []
    for book, lines in parts:
        now = []
        flat.append((book, now))
        for x in lines:
            if x.startswith('%common'):
                b = common[int(x.split()[1])]
                now = list(b[1])
                flat.append((b[0], now))
            elif x == '%functions':
                flat.append(('%functions', []))
            else:
                now.append(x)
    topics, contents, raw = {}, [], []
    for book, lines in flat:
        if book == '%functions':
            raw.append((book, None, None, None, None))
            continue
        for x in lines:
            for k, v in fill.items():
                x = x.replace('{%s}' % k, v)
            if x.startswith('@ '):
                fn, title, keys = [y.strip() for y in x[2:].split('|')]
                raw.append((book and book.replace('{Program}', fill['Program']), fn, title, keys, []))
            else:
                raw[-1][4].append(x)
    titles, last = {r[1]: r[2] for r in raw}, None
    for book, fn, title, keys, lines in raw:
        if book == '%functions':
            functions(topics, contents)
            continue
        if book != last and book:
            contents.append(book)
        last = book
        contents.append('%s%s|%s' % ('  ' if book else '', title, fn))
        if lines == ['{keys}']:
            text = '<table class="keys">\n%s\n</table>\n' % '\n'.join('<tr><td><b>%s</b></td><td>%s</td></tr>' % x for x in KEYS[app])
        else:
            text = body(lines, titles) + '\n'
        topics[fn] = (title, keys, text)
    top = os.path.join(OUT, app, 'topics')
    os.makedirs(top, exist_ok=True)
    for f in os.listdir(top):
        os.unlink(os.path.join(top, f))
    for fn, (title, keys, text) in topics.items():
        with open(os.path.join(top, fn), 'w', encoding='utf-8') as f:
            f.write(HEAD % (html.escape(title), html.escape(keys), html.escape(title)) + text + '</body></html>\n')
    with open(os.path.join(OUT, app, 'contents.txt'), 'w', encoding='utf-8') as f:
        f.write('# made by office/tools/make-help.py\n' + '\n'.join(contents) + '\n')
    return len(topics)


if __name__ == '__main__':
    for a in ('word', 'excel', 'powerpoint'):
        print(a, make(a), 'topics')
