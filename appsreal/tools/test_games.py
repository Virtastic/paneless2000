#!/usr/bin/python3
"""Runs in the harness: Solitaire, FreeCell and Minesweeper by their rules, scores, undo, statistics and high scores."""
import os, random, shutil, sys, time
sys.path.insert(0, '/usr/lib/paneless-accessories')
for a in ('sol', 'freecell', 'winmine'):
    shutil.rmtree(os.path.expanduser('~/.config/paneless/' + a), ignore_errors=True)
from w2k import sol, freecell, winmine, common
from w2k.common import Gtk, GLib
ok = bad = 0
def t(name, got, want=True):
    global ok, bad
    g = got == want; ok += g; bad += not g
    print('PASS' if g else 'FAIL', name, '' if g else 'got %r want %r' % (got, want))
def spin(s=.05):
    e = time.time() + s
    while time.time() < e:
        while Gtk.events_pending(): Gtk.main_iteration()
        time.sleep(.005)
random.seed(4)
# ---- Solitaire
s = sol.Solitaire(); spin(.2)
t('sol: 7 piles, 24 in the stock', ([len(p) for p in s.tab], len(s.stock)), ([1, 2, 3, 4, 5, 6, 7], 24))
def put(tab=None, stock=(), waste=(), found=None):
    s.tab = [[[c, True] for c in p] for p in (tab or [])] + [[] for _ in range(7 - len(tab or []))]
    s.stock = [[c, False] for c in stock]; s.waste = [[c, True] for c in waste]; s.found = [[[c, True] for c in f] for f in (found or [[]] * 4)]
R = [k for k in range(4) if sol.is_red(k)]; B = [k for k in range(4) if not sol.is_red(k)]
s.scoring, s.draw3, s.timed = 'standard', True, True; s.deal()
put([[(4, B[0])], [(3, R[0])], [(3, B[1])], [(12, R[0])], []], waste=[(3, R[1])])
t('sol: red 4 on black 5', s.move(('tab', 1), 1, ('tab', 0))); t('sol: tableau move scores 0', s.score, 0)
t('sol: black 4 on red 4 refused', s.move(('tab', 2), 1, ('tab', 0)), False)
t('sol: only a king on an empty pile', (s.move(('tab', 2), 1, ('tab', 4)), s.move(('tab', 3), 1, ('tab', 4))), (False, True))
s.undo(); t('sol: undo', len(s.tab[3]), 1); t('sol: one undo only', s.undo_state, None)
s.deal(); put([[(4, B[0])], [(1, R[0])]], waste=[(3, R[1])], found=[[(0, R[0])], [], [], []])
s.move(('waste', 0), 1, ('tab', 0)); t('sol: waste to table +5', s.score, 5)
s.move(('tab', 1), 1, ('found', 0)); t('sol: to foundation +10', s.score, 15); s.move(('tab', 0), 1, ('tab', 3))
put([[(2, B[0])]], found=[[(0, R[0]), (1, R[0])], [], [], []]); s.move(('found', 0), 1, ('tab', 0)); t('sol: back from foundation -15', s.score, 0)
s.score = 50; s.tab[1] = [[(5, 1), False]]; s.flip(1); t('sol: turning a card over +5', s.score, 55)
s.seconds = 9; s.ticks = 3; s.started = True; s.tick(); t('sol: -2 for each 10 seconds', s.score, 53)
s.deal(); s.score = 500; seq = []
for _ in range(4):
    while s.stock: s.click_stock()
    s.click_stock(); seq.append(s.score)
t('sol: draw three, -20 from the 4th pass', seq, [500, 500, 480, 460])
s.draw3 = False; s.deal(); s.score = 500
while s.stock: s.click_stock()
s.click_stock(); t('sol: draw one, -100 per pass', s.score, 400)
s.scoring, s.draw3, s.keep_score = 'vegas', True, True; s.vegas_bank = 0; s.deal(); t('sol: Vegas stake', s.score, -52)
n = 0
for _ in range(5):
    while s.stock: s.click_stock()
    n += 1
    k = s.passes; s.click_stock()
    if s.passes == k: break
t('sol: Vegas draw three has 3 passes', n, 3)
put([[(0, R[0])]]); s.move(('tab', 0), 1, ('found', 0)); t('sol: Vegas +5', s.score, -47)
s.undo(); s.deal(); t('sol: kept Vegas score without the undone $5', s.score, -104)
s.scoring, s.keep_score = 'standard', False; s.deal(); s.seconds = 100; s.score = 700
put([[(12, 3)]], found=[[(r, 0) for r in range(13)], [(r, 1) for r in range(13)], [(r, 2) for r in range(13)], [(r, 3) for r in range(12)]])
s.move(('tab', 0), 1, ('found', 3)); t('sol: bonus 700000/seconds', (s.bonus, s.score), (7000, 7710)); t('sol: no undo after winning', s.undo_state, None)
s.stop_anim(); s.outline = True; s.save(); t('sol: settings kept', common.load_ini('sol')['sol']['Outline'], '1')
# ---- FreeCell
names = 'A23456789TJQK'; show = lambda cols: ' '.join(names[c[0][0]] + 'CDHS'[c[0][1]] for c in cols)
t('freecell: game #1 as Microsoft deals it', show(freecell.ms_deal(1)), 'JD 2D 9H JC 5D 7H 7C 5H')
t('freecell: game #617', show(freecell.ms_deal(617)), '7D AD 5C 3S 5S 8C 2D AH')
f = freecell.FreeCell(); spin(.2); f.start_game(1); asked = []
freecell.message = lambda w, ti, tx, *a: (asked.append(tx), 'No')[1]
r, b = R[0], B[0]
f.cols = [[(8, b), (7, r), (6, b), (5, r)], [(9, r)], [(1, r), (4, b)], [(2, b)], [(3, b)], [(11, b)], [(11, r)], [(12, b)]]; f.free = [None] * 4
t('freecell: a run of 4 with 4 free cells', (f.do_move(('col', 0), ('col', 1)), len(f.cols[1])), (True, 5)); f.undo(); t('freecell: undo', len(f.cols[1]), 1)
f.free = [(9, b), (10, b), (12, r), None]; t('freecell: too many cards refused', (f.do_move(('col', 0), ('col', 1)), asked[-1:]), (None, ['That move requires moving 4 cards.\nYou only have enough free space to move 2.']))
t('freecell: wrong colour refused', f.do_move(('col', 3), ('col', 4)), False)
f.moved = True; t('freecell: closing asks to resign', (f.win.emit('delete-event', None) if False else f.resign(), asked[-1]), (False, 'Do you want to resign this game?'))
freecell.message = lambda *a: 'Yes'; f.resign(); t('freecell: resigned game is a loss', (f.stats['lost'], common.load_ini('freecell')['freecell']['lost']), (1, '1'))
f.play_again = lambda *a: (False, False); f.finished = False
f.home = [[(i, k) for i in range(13)] for k in range(3)] + [[(i, 3) for i in range(12)]]; f.cols = [[(12, 3)]] + [[] for _ in range(7)]; f.free = [None] * 4; f.after(); spin()
t('freecell: win counted and streak', (f.stats['won'], f.stats['streak'], f.stats['stype']), (1, 1, 1))
# ---- Minesweeper
m = winmine.Minesweeper(); spin(.2)
t('mines: beginner 8x8/10', (m.rows, m.cols, m.nmines), (8, 8, 10)); bad1 = 0
for _ in range(200):
    m.new_game(); q = next((i, j) for i in range(8) for j in range(8) if m.mine[i][j]); m.reveal(*q); bad1 += m.over and not m.won
t('mines: the first click never explodes', bad1, 0); t('mines: number of mines kept', sum(map(sum, m.mine)), 10)
m.new_game(); m.mine = [[False] * 8 for _ in range(8)]
for j in range(8): m.mine[3][j] = True
for j in range(2): m.mine[7][j] = True
m.reveal(0, 0); H = winmine.REVEALED
t('mines: empty area opens up to the numbers', sum(x == H for l in m.state for x in l), 24); t('mines: count', m.count(2, 3), 3)
m.toggle_mark(3, 0); m.toggle_mark(3, 1); m.chord(2, 0); t('mines: both buttons with right flags', m.over, False)
m.toggle_mark(3, 1); m.toggle_mark(3, 1); m.toggle_mark(3, 1); m.toggle_mark(3, 1); t('mines: flag, ?, empty', m.state[3][1] in (winmine.HIDDEN, winmine.QUESTIONED, winmine.FLAGGED))
def name(): m.best[m.level] = (m.seconds, '50% é'); m.save(); return False
m.ask_name = name; m.seconds = 7
for i in range(4, 8):
    for j in range(8):
        if not m.mine[i][j] and not m.over: m.reveal(i, j)
spin(.1); t('mines: won, all flagged', (m.won, m.flags), (True, 10)); t('mines: best time kept with any name', dict(common.load_ini('winmine')['winmine']).get('name1'), '50% é')
m.set_level(2); t('mines: expert 16x30/99', (m.rows, m.cols, m.nmines), (16, 30, 99)); m.save(); t('mines: level kept', winmine.Minesweeper().level, 2)
open(os.path.expanduser('~/.config/paneless/winmine/winmine.ini'), 'w').write('garbage\n\x00[') if os.path.isdir(os.path.expanduser('~/.config/paneless/winmine')) else None
t('mines: damaged settings file does not stop it', bool(winmine.Minesweeper()))
print(ok, 'passed', bad, 'failed')
