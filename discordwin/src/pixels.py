# 16x16 pictures drawn for the Discord window (letters = colours, see PAL in make-art.py)
def _(s): return '\n'.join(s.split())
ART['no'] = _('''................ ................ ................ ................ ................ ................ ................ .........RRRRR.. ........RR...RR. .......RR...RRRR .......RR..RR.RR .......RR.RR..RR .......RRRR...RR ........RR...RR. .........RRRRR.. ................''')
def man(a, b, c, badge=None):
    """MSN Messenger's little person: head and shoulders, a = light, b = body, c = dark"""
    s = '''................
......KKKK......
.....KabbcK.....
....KaWbbbcK....
....KabbbbcK....
....KbbbbbcK....
.....KbbbcK.....
......KccK......
....KKKbbKKK....
...KabbbbbbcK...
..KaabbbbbbbcK..
..KabbbbbbbbcK..
..KabbbbbbbbcK..
..KbbbbbbbbccK..
...KKKKKKKKKK...
................'''
    s = s.replace('a', '\1').replace('b', '\2').replace('c', '\3').replace('\1', a).replace('\2', b).replace('\3', c)
    if badge:
        l = [list(r) for r in s.split('\n')]
        for y, r in enumerate(badge.split()):
            for x, ch in enumerate(r):
                if ch != '.': l[y + 16 - len(badge.split())][x + 16 - len(r)] = ch
        s = '\n'.join(''.join(r) for r in l)
    return s
CLOCK = '..KKKKK.. .KWWWWWK. KWWWKWWWK KWWWKWWWK KWWWKKKWK KWWWWWWWK KWWWWWWWK .KWWWWWK. ..KKKKK..'
STOP = '..rrrrr.. .rRRRRRr. rRRRRRRRr rRRRRRRRr rRWWWWWRr rRRRRRRRr rRRRRRRRr .rRRRRRr. ..rrrrr..'
ART['on'] = man('E', 'N', 'n'); ART['away'] = man('E', 'N', 'n', CLOCK); ART['busy'] = man('E', 'N', 'n', STOP); ART['off'] = man('W', 'g', 'G')
ART['live'] = man('Q', 'P', 'm'); ART['bot'] = man('C', 'c', 'b')
ART['discord16'] = _('''................ ................ ....KK....KK.... ..KKQQKKKKQPKK.. .KQQPPPPPPPPPpK. .KQPPPPPPPPPPpK. KQPPPPPPPPPPPPpK KQPPWWPPPPWWPPpK KQPWWWPPPPWWWPpK KQPPWWPPPPWWPPpK KQPPPPPPPPPPPPpK KQPPKPPPPPPKPPpK .KPpPKKKKKKPppK. ..KKK......KKK.. ................ ................''')
ART['smile'] = _('''................ .....KKKKKK..... ...KKYYYYYYKK... ..KYYYYYYYYYYK.. ..KYYYYYYYYYYK.. .KYYYKYYYYKYYYK. .KYYYKYYYYKYYYK. .KYYYKYYYYKYYYK. .KYYYYYYYYYYYYK. .KYYKYYYYYYKYYK. .KYYYKYYYYKYYyK. ..KYYYKKKKYYyK.. ..KYYYYYYYYyyK.. ...KKYYYYyyKK... .....KKKKKK..... ................''')
ART['clip'] = _('''................ .........KKK.... ........K...K... .......K.KK..K.. ......K.K..K.K.. .....K.K..K..K.. ....K.K..K..K... ...K.K..K..K.... ..K.K..K..K..... ..K.K.K..K...... ..K..K..K....... ..K....K........ ...K..K......... ....KK.......... ................ ................''')
ART['plus'] = _('''................ ................ ......KKKK...... ......KNnK...... ......KNnK...... ......KNnK...... ..KKKKKNnKKKKK.. ..KNNNNNNNNNnK.. ..KnnnnNnnnnnK.. ..KKKKKNnKKKKK.. ......KNnK...... ......KNnK...... ......KNnK...... ......KKKK...... ................ ................''')
ART['hash'] = _('''................ ................ .....bb...bb.... .....bb...bb.... .....bb..bb..... ..bbbbbbbbbbbb.. ..bbbbbbbbbbbb.. ....bb...bb..... ....bb...bb..... ..bbbbbbbbbbbb.. ..bbbbbbbbbbbb.. ....bb..bb...... ...bb...bb...... ...bb...bb...... ................ ................''')
ART['page'] = _('''................ ..KKKKKKKKK..... ..KWWWWWWWKK.... ..KWbWWWbWKWK... ..KWbWWWbWKKKK.. ..KbbbbbbbbWWK.. ..KWbWWWbWWWWK.. ..KWbWWWbWWWWK.. ..KbbbbbbbbWWK.. ..KWbWWWbWWWWK.. ..KWbWWWbWWWWK.. ..KWWWWWWWWWWK.. ..KWWWWWWWWWWK.. ..KWWWWWWWWWWK.. ..KKKKKKKKKKKK.. ................''')
ART['reply'] = _('''................ ................ ......KK........ .....KBK........ ....KBBK........ ...KBBBKKKKK.... ..KBBBBBBBBBKK.. .KBBBBBBBBBBBBK. ..KBBBBBBBBBBBK. ...KBBBKKKKBBBK. ....KBBK...KBBK. .....KBK...KBBK. ......KK..KBBK.. .........KBBK... .........KKK.... ................''')
ART['forward'] = '\n'.join(r[::-1] for r in ART['reply'].split('\n'))
ART['edit'] = _('''................ ...........KK... ..........KRRK.. .........KgRRRK. ........KYggRRK. .......KYYYggK.. ......KYYYYYK... .....KYYYYyK.... ....KYYYYyK..... ...KYYYYyK...... ..KSYYYyK....... ..KSSYyK........ ..KKSSK......... ..KKKK.......... ................ ................''')
ART['pin'] = _('''................ ................ .......KK....... ......KRRKK..... ......KRRRRKK... ......KRWRRRRK.. .....KRRRWRRRK.. ....KRRRRRRrK... ...KRRRRRRRrK... ...KKRRRRrrK.... .....KKRrrK..... ....K..KKrK..... ...K.....K...... ..K............. .K.............. ................''')
ART['bell'] = _('''................ .......KK....... ......KYYK...... .....KYYYyK..... ....KYWYYYyK.... ....KYWYYYyK.... ....KYWYYYyK.... ....KYWYYYyK.... ....KYWYYYyK.... ...KYWYYYYYyK... ..KYYYYYYYYYyK.. ..KKKKKKKKKKKK.. ......KyyK...... .......KK....... ................ ................''')
ART['bell-off'] = _('''R.............R. .RR....KK....RR. ..RR..KYYK..RR.. ...RRKYYYyKRR... ....RRWYYYRR.... ....KRRYYRRK.... ....KYRRRRyK.... ....KYWRRYyK.... ....KYRRRRyK.... ...KYRRYYRRyK... ..KYRRYYYYRRyK.. ..KRRKKKKKKRRK.. ..RR..KyyK..RR.. .RR....KK....RR. RR............RR ................''')
ART['gift'] = _('''................ ....KK....KK.... ...KRRK..KRRK... ...KR.RKKR.RK... ....KRRRRRRK.... ..KKKKKRRKKKKK.. ..KBBBBRRBBBbK.. ..KBBBBRRBBBbK.. ..KKKKKRRKKKKK.. ...KBBBRRBBbK... ...KBBBRRBBbK... ...KBBBRRBBbK... ...KBBBRRBBbK... ...KbbbRRbbbK... ...KKKKKKKKKK... ................''')
ART['thread'] = _('''................ ..KKKKKKKKK..... .KWWWWWWWWWK.... .KWbbbbbbWWK.... .KWWWWWWWWWKK... .KWbbbbWKKKKKKK. .KWWWWWKYYYYYYYK .KKKWKKKYbbbbbYK ...KWK.KYYYYYYYK ...KK..KYbbbYYYK ...K...KYYYYYYYK ........KKKYYKK. ..........KYK... ..........KK.... ..........K..... ................''')
ART['chat'] = _('''................ ................ ...KKKKKKKKKK... ..KWWWWWWWWWWK.. .KWWbbbbbbbbWWK. .KWWWWWWWWWWWWK. .KWWbbbbbbWWWWK. .KWWWWWWWWWWWWK. .KWWbbbbbbbbWWK. ..KWWWWWWWWWWK.. ...KKKWWKKKKK... .....KWK........ .....KK......... .....K.......... ................ ................''')
ART['hangup'] = _('''................ ................ ................ .....KKKKKK..... ...KKRRRRRRKK... ..KRRRWWRRRRRK.. .KRRRRRRRRRRRRK. .KRRRRKKKKRRRRK. .KRRRrK..KRRRrK. .KRRrrK..KRRrrK. ..KKKK....KKKK.. ................ ................ ................ ................ ................''')
ART['more'] = _('''................ ................ ................ ................ ................ ................ ................ ..KK...KK...KK.. ..KK...KK...KK.. ................ ................ ................ ................ ................ ................ ................''')
ART['download'] = _('''................ ................ ......KKKK...... ......KBBK...... ......KBBK...... ......KBBK...... ...KKKKBBKKKK... ....KBBBBBBK.... .....KBBBBK..... ......KBBK...... .......KK....... ..KKKKKKKKKKKK.. ..KgggggggNggK.. ..KGGGGGGGGGGK.. ..KKKKKKKKKKKK.. ................''')
ART['inbox'] = _('''................ ................ ...KKKKKKKKKK... ...KWWWWWWWWK... ..KWWbbbbbbWWK.. ..KWWWWWWWWWWK.. .KWWWbbbbbbWWWK. .KWWWWWWWWWWWWK. KKKKKWWWWWWKKKKK KggggKWWWWKggggK KgggggKKKKgggggK KggggggggggggggK KgggggggggggggGK KGGGGGGGGGGGGGGK KKKKKKKKKKKKKKKK ................''')
ART['compass'] = _('''................ .....KKKKKK..... ...KKCCCCCCKK... ..KCCCCCCCCRKK.. ..KCCCCCCRRCCK.. .KCCCCCRRRCCCCK. .KCCCCRRRCCCCCK. .KCCCCRKKRCCCCK. .KCCCWKKKWCCCCK. .KCCCCWWWCCCCcK. .KCCCWWWCCCCCcK. ..KCWWCCCCCCcK.. ..KWCCCCCCCccK.. ...KKCCCCccKK... .....KKKKKK..... ................''')
ART['crown'] = _('''................ ................ ................ .......KK....... ..KK..KYYK..KK.. .KYYK.KYYK.KYYK. .KYYYKYYYYKYYYK. ..KYYYYYYYYYYK.. ..KYYYYYYYYYyK.. ..KYYYYYYYYYyK.. ...KYYYYYYYyK... ...KyyyyyyyyK... ...KKKKKKKKKK... ................ ................ ................''')
ART['gif'] = _('''................ ................ KKKKKKKKKKKKKKKK KWWWWWWWWWWWWWWK KWWmmmWmmmWmmmWK KWmmWWWWmWWmWWWK KWmmWWWWmWWmWWWK KWmmWmmWmWWmmWWK KWmmWWmWmWWmWWWK KWmmWWmWmWWmWWWK KWWmmmWmmmWmWWWK KWWWWWWWWWWWWWWK KKKKKKKKKKKKKKKK ................ ................ ................''')
ART['sticker'] = _('''................ ..KKKKKKKKKKKK.. ..KYYYYYYYYYYK.. ..KYYYYYYYYYYK.. ..KYYKYYYYKYYK.. ..KYYKYYYYKYYK.. ..KYYYYYYYYYYK.. ..KYYYYYYYYYYK.. ..KYKYYYYYYKYK.. ..KYYKKYYKKYYK.. ..KYYYYKKYYKKK.. ..KYYYYYYYKWWK.. ..KYYYYYYYKWK... ..KYYYYYYYKK.... ..KKKKKKKKK..... ................''')
ART['screen'] = _('''................ ..KKKKKKKKKKKK.. .KggggggggggggK. .KgKKKKKKKKKKgK. .KgKccccccccKgK. .KgKccccNcccKgK. .KgKcccNNNccKgK. .KgKccNNNNNcKgK. .KgKccccNcccKgK. .KgKccccNcccKgK. .KgKKKKKKKKKKgK. .KggggggggggRgK. ..KKKKKKKKKKKK.. ....KggggggK.... ...KKKKKKKKKK... ................''')
ART['close'] = _('''................ ................ ................ ....KK....KK.... .....KK..KK..... ......KKKK...... .......KK....... ......KKKK...... .....KK..KK..... ....KK....KK.... ................ ................ ................ ................ ................ ................''')
ART['check'] = _('''................ ................ ................ .............n.. ............nn.. ...........nnn.. ..n.......nnn... ..nn.....nnn.... ..nnn...nnn..... ...nnn.nnn...... ....nnnnn....... .....nnn........ ......n......... ................ ................ ................''')

# DrawEdge() borders, used as border-image: sunken pane, window/menu, push button, default push button
ART['edge-sunken'] = _('GGGGW GDDFW GD.FW GFFFW WWWWW'); ART['edge-window'] = _('FFFFD FWWGD FW.GD FGGGD DDDDD'); ART['edge-button'] = _('WWWWD WFFGD WF.GD WGGGD DDDDD'); ART['edge-pressed'] = _('DDDDW DGGFW DG.FW DFFFW WWWWW')
ART['edge-etched'] = _('GGGGW GWWGW GW.GW GGGGW WWWWW')
ART['tree-minus'] = _('GGGGGGGGG GWWWWWWWG GWWWWWWWG GWWWWWWWG GWKKKKKWG GWWWWWWWG GWWWWWWWG GWWWWWWWG GGGGGGGGG')
ART['tree-plus'] = _('GGGGGGGGG GWWWWWWWG GWWWKWWWG GWWWKWWWG GWKKKKKWG GWWWKWWWG GWWWKWWWG GWWWWWWWG GGGGGGGGG')
ART['arrow-down'] = _('KKKKKKK .KKKKK. ..KKK.. ...K...'); ART['arrow-right'] = _('K... KK.. KKK. KKKK KKK. KK.. K...')

ART['fullscreen'] = _('''................ .KKKKKKKKKKKKKK. .KbbbbbbbbbWWWK. .KKKKKKKKKKKKKK. .KWWWWWWWWWWWWK. .KWKKKWWWWKKKWK. .KWKKWWWWWWKKWK. .KWKWKWWWWKWKWK. .KWWWWWWWWWWWWK. .KWKWKWWWWKWKWK. .KWKKWWWWWWKKWK. .KWKKKWWWWKKKWK. .KWWWWWWWWWWWWK. .KKKKKKKKKKKKKK. ................ ................''')
ART['arrow-r'] = _('''................ ................ ................ .......KK....... .......KNK...... .......KNNK..... ..KKKKKKNNNK.... ..KNNNNNNNNNK... ..KNNNNNNNNNK... ..KKKKKKNNNK.... .......KNNK..... .......KNK...... .......KK....... ................ ................ ................''')
ART['arrow-l'] = '\n'.join(r[::-1] for r in ART['arrow-r'].split('\n'))

ART['menu-check'] = _('......K .....KK K...KKK KK.KKK. KKKKK.. .KKK... ..K....'); ART['menu-dot'] = _('....... ..KKK.. .KKKKK. .KKKKK. .KKKKK. ..KKK.. .......')
ART['caption-x'] = _('KK....KK .KK..KK. ..KKKK.. ...KK... ..KKKK.. .KK..KK. KK....KK')
ART['radio'] = _('....GGGG.... ..GGDDDDGG.. .GDDWWWWDDW. .GDWWWWWWFW. GDWWWWWWWWFW GDWWWWWWWWFW GDWWWWWWWWFW GDWWWWWWWWFW .GDWWWWWWFW. .GFFWWWWFFW. ..WWFFFFWW.. ....WWWW....')
ART['radio-on'] = _('....GGGG.... ..GGDDDDGG.. .GDDWWWWDDW. .GDWWWWWWFW. GDWWWKKWWWFW GDWWKKKKWWFW GDWWKKKKWWFW GDWWWKKWWWFW .GDWWWWWWFW. .GFFWWWWFFW. ..WWFFFFWW.. ....WWWW....')
ART['thumb-down'] = _('WWWWWWWWWWD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD WFFFFFFFFGD .WFFFFFFGD. ..WFFFFGD.. ...WFFGD... ....WGD.... .....D.....')
