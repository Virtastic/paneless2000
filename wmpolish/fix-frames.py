#!/usr/bin/env python3
"""PANELESS wmpolish: Windows 2000 frame metrics for the Redmond97 Millennium marco theme.

usage: fix-frames.py THEME_DIR      (e.g. "/usr/share/themes/Redmond97 Millennium")

Edits metacity-1/metacity-theme-1.xml and, if present, metacity-theme-3.xml (helpbtn's copy)
in place. Idempotent (marker comment). Run it after theme-fixes, fonts' vectorizer and
helpbtn/make-theme3.py; if -1 is regenerated later, run it again.

Measured on real Win2K 1x captures (refs/):
  * resizable windows (Notepad): 4 px frame, caption rows 4..21 (18 px), face line at row 22,
    client from row 23. The theme drew a 19 px caption (client at 24): title_vertical_pad 7 -> 6.
  * fixed-size windows and dialogs (Run, Calculator, property sheets; SM_CXFIXEDFRAME):
    3 px frame, caption at (3,3) rows 3..20, client from row 22, caption buttons 1 px further
    right than on a 4 px frame. The theme used the 4 px frame for them: new fixed_geometry
    and *_fixed_* styles, used by the resize="none" frames of normal_set and dialog_set.
Button artwork, colours and the 4 px frames of resizable windows are unchanged.
"""
import re, sys, os

MARK = '<!-- PANELESS wmpolish/fix-frames.py: Win2K 3 px fixed frames, 18 px caption -->'

FIXED_GEOMETRY = '''
	<!-- PANELESS wmpolish: Win2K fixed (non-resizable) frame, SM_CXFIXEDFRAME = 3 -->
	<frame_geometry name="fixed_geometry" has_title="true" rounded_top_left="false" rounded_top_right="false" title_scale="medium" rounded_bottom_left="false" rounded_bottom_right="false">
		<distance name="left_width" value="3"/>
		<distance name="right_width" value="3"/>
		<distance name="bottom_height" value="3"/>
		<distance name="left_titlebar_edge" value="4"/>
		<distance name="right_titlebar_edge" value="5"/>
		<distance name="title_vertical_pad" value="6"/>
		<distance name="button_width" value="17"/>
		<distance name="button_height" value="16"/>
		<border name="title_border" left="0" right="0" top="3" bottom="0"/>
		<border name="button_border" left="0" right="0" top="3" bottom="0"/>
	</frame_geometry>
'''


def style_block(xml, name):
    m = re.search(r'\t<frame_style name="%s"[^>]*>.*?\n\t</frame_style>\n' % re.escape(name), xml, re.S)
    if not m:
        raise SystemExit('fix-frames: style %s not found' % name)
    return m.group(0)


def piece(block, position):
    m = re.search(r'\t\t<piece position="%s">.*?\n\t\t</piece>\n' % position, block, re.S)
    if not m:
        raise SystemExit('fix-frames: piece %s not found' % position)
    return m.group(0)


def to_fixed(titlebar):
    """4 px frame titlebar piece -> 3 px frame (caption at 3,3; 18 px high in a 22 px top)."""
    t = titlebar
    n = t.count('x="4" y="4" width="width-8" height="height-5"')
    if n != 1:
        raise SystemExit('fix-frames: unexpected titlebar gradient (%d)' % n)
    t = t.replace('x="4" y="4" width="width-8" height="height-5"', 'x="3" y="3" width="width-6" height="height-4"')
    t = t.replace('<title x="4+2" y="4+(height-5-title_height)/2"', '<title x="3+2" y="3+(height-4-title_height)/2"')
    return t


def fix(xml):
    if MARK in xml:
        return xml, False
    # 1. 18 px caption on the 4 px frame (top 23 instead of 24)
    g = re.search(r'(<frame_geometry name="normal_geometry".*?</frame_geometry>\n)', xml, re.S).group(1)
    g2 = g.replace('<distance name="title_vertical_pad" value="7"/>', '<distance name="title_vertical_pad" value="6"/>')
    if g2 == g:
        raise SystemExit('fix-frames: normal_geometry title_vertical_pad 7 not found')
    xml = xml.replace(g, g2 + FIXED_GEOMETRY)

    # 2. fixed-frame styles; a style must be defined after its parent and before the set using it
    for kind, anchor in (('normal', '\t<frame_style_set name="normal_set">'),
                         ('dialog', '\t<frame_style_set name="dialog_set"')):
        new = []
        for f in ('focused', 'unfocused'):
            base = '%s_%s_style' % (kind, f)
            tb = to_fixed(piece(style_block(xml, base), 'titlebar'))
            new.append('\t<frame_style name="%s_fixed_%s_style" geometry="fixed_geometry" parent="%s">\n%s\t</frame_style>\n'
                       % (kind, f, base, tb))
        if xml.count(anchor) != 1:
            raise SystemExit('fix-frames: %s not found' % anchor.strip())
        xml = xml.replace(anchor, '\t<!-- PANELESS wmpolish: %s fixed-frame (non-resizable) styles -->\n' % kind + ''.join(new) + '\n' + anchor, 1)

    # 3. resize="none" frames use them
    for kind in ('normal', 'dialog'):
        for focus, f in (('yes', 'focused'), ('no', 'unfocused')):
            old = '<frame focus="%s" state="normal" resize="none" style="%s_%s_style"/>' % (focus, kind, f)
            if xml.count(old) != 1:
                raise SystemExit('fix-frames: %r not found once' % old)
            xml = xml.replace(old, '<frame focus="%s" state="normal" resize="none" style="%s_fixed_%s_style"/>' % (focus, kind, f))

    xml = xml.replace('<metacity_theme>', MARK + '\n<metacity_theme>', 1)
    return xml, True


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    d = os.path.join(sys.argv[1], 'metacity-1')
    done = 0
    for fn in ('metacity-theme-1.xml', 'metacity-theme-3.xml'):
        p = os.path.join(d, fn)
        if not os.path.exists(p):
            continue
        xml, changed = fix(open(p, encoding='utf-8').read())
        if changed:
            open(p, 'w', encoding='utf-8').write(xml)
        print('  -- wmpolish/fix-frames: %s %s' % (fn, 'patched' if changed else 'already patched'))
        done += 1
    if not done:
        raise SystemExit('fix-frames: no metacity theme in %s' % d)


if __name__ == '__main__':
    main()
