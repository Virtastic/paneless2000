#!/usr/bin/env python3
"""TABLE.tsv of this round: the texts are here, the numbers come from measuring (table.py > TABLE.tsv)"""
G, RK = 'guidebookgallery.org (%s)', 'Microsoft Windows 2000 Resource Kit picture'
R = [
 ('Date/Time, Date & Time', G % 'gbg_settings_timedate_win2000pro-1-1', '404x341', 128, 0, 'pixel-equal', 'nothing (both with the clock at 2:59:05 PM, January 18, as in the picture; release 6 from round 10)', '-', 'timedate-1.png'),
 ('TCP/IP Properties', 'real picture (refs/tcpip.png, 16 colours)', '404x448', 16245, 0, 'equal in the colours of the reference', 'nothing below the title bar; the picture has few colours, both numbers after bringing ours to them (tools/n16.py)', '-', 'tcpip.png'),
 ('Add Printer Wizard, first page', RK + ' (reskit-add-printer-welcome.gif) and digi-addprinter-1-welcome.jpg', '503x385', 4058, 1, 'equal in the colours of the reference', 'texts and buttons against the Resource Kit picture: 1 px at the end of the line; the picture at the left (printui.dll 426) can only be held against a JPEG: 8x8 means at most 9 of 255 apart, before 153 (tools/wizmeas.py). Round 10 had 65717 against a cut of the picture 1 px off', 'no better real picture found', 'printer.png'),
 ('Add Printer Wizard, pages Local or Network, Port, Driver, Name, Sharing, Test Page', 'digi.com (digi-addprinter-2..8.jpg)', '503x385', '-', '-', 'equal apart from contents', 'the references are JPEG: no pixel count; dark pixels of texts and options compared region by region lie on the same places; names of ports and printers', '-', 'printer-pages.png'),
 ('Network Connection Wizard, types', RK + ' (ncw.png)', '503x385', '-', '-', 'equal apart from contents', 'which types can be used here (two greyed), two sentences name our devices', '-', 'ncw.png'),
 ('Display, Appearance', G % 'gbg_settings_appearance_win2000pro-1-2', '404x448', 505, 17, 'equal apart from contents', '17 px of the greyed italic letter I on its button', 'no: one single real picture, letter without a rule', 'display-3.png'),
 ('Open', G % 'gbg_interface_dialogs_openfile_win2000pro.png', '563x347', 229, 16, 'equal apart from contents', '13 px text cursor, 3 single px', '-', 'open.png'),
 ('Color, custom colours open', G % 'gbg_interface_dialogs_colourselector_win2000pro.png', '453x324', 15358, 205, 'equal apart from contents', '192 px title (Edit Colors of Paint), 13 px text cursor; release 6 was measured with another colour chosen, so part of its number is contents', '-', 'colour.png'),
 ('Getting Started', G % 'welcome.png', '484x347', 959, 221, 'equal apart from contents', '216 px mouse pointer and focus dots of the reference, 5 single px', '-', 'welcome.png'),
 ('Power Options, UPS', G % 'gbg_settings_power_win2000pro-1-5', '404x448', 1068, 150, 'equal apart from a greyed control', 'Select... greyed: no program here talks to a UPS', 'only with a UPS service (package nut)', 'power-5.png'),
 ('Regional Options, General', G % 'gbg_settings_international_win2000pro-1-1', '404x478', 1940, 359, 'equal apart from a greyed control', '254 px Set default... greyed, 105 px ticks (all language groups are installed)', '-', 'intl-1.png'),
 ('Regional Options, Date', G % 'gbg_settings_international_win2000pro-1-5', '404x478', 2127, 593, 'equal apart from contents', 'the two sample dates', '-', 'intl-5.png'),
 ('Local Area Connection Properties', 'real picture (refs/lanprops.png, 16 colours)', '367x430 / 367x443', 24170, 4265, 'equal apart from contents and a page', 'no Sharing page: 13 px lower window and one tab less (2992 px of the bottom edge, 176 px tab); name of the adapter 689, Install and Uninstall greyed 358, taskbar icon switched on 21, underlined letters 29', 'see REPORT.md', 'lanprops.png'),
 ('Font', G % 'gbg_interface_dialogs_font_win2000pro.png', '437x344', 2414, 1743, 'equal apart from contents', 'names of the fonts (both with Arial chosen; release 6 from round 10); scroll box of the sizes 1 px shorter (rounding of GTK)', '-', 'font.png'),
 ('Display, Settings', G % 'gbg_settings_display_win2000pro', '404x448', 1767, 1225, 'equal apart from contents', 'name of the monitor, resolution and its marks, 1 px', '-', 'display-6.png'),
 ('Display, Effects', G % 'gbg_settings_appearance_win2000pro-1-4', '404x448', 3920, 2760, 'equal apart from greyed controls', 'state of the ticks, two options and the icon buttons greyed, scroll box', '-', 'display-5.png'),
 ('Mouse, Pointers', G % 'gbg_settings_mouse_win2000pro-1-2', '404x448', 2515, 2515, 'drawing differs', 'coloured moving pointers instead of the still black and white ones; pointer shadow greyed (586 px)', 'decision of the owner: which pointers', 'mouse-2.png'),
]
print('\t'.join(('window', 'reference (source)', 'size ours / real', 'px different, release 6', 'px different, now', 'verdict', 'what differs now', 'fixable?', 'picture')))
for r in R:
    r = [str(v) for v in r]
    if '/' not in r[2]:
        r[2] += ' / ' + r[2]
    r[8] = 'compare/' + r[8]
    print('\t'.join(r))
