#!/usr/bin/env python3
"""Sanity governor for baseline lines: nobody gets a shot diet the league would not recognise.
 - 3P% floor 30% on 3+ attempts, FG% floor 40% on 8+ attempts: the surplus MISSES are trimmed (made shots, and so points, are kept)
 - ceilings of 21.5 FGA and 11.5 3PA a game (the excess is scaled off with the points it would have produced)
Tendencies (shot volume, three-point rate) are re-derived from the governed line. Run before tools/calibrate_players.py."""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import build_2k as B2
BD = B2.BD; K = ['pts', 'reb', 'ast', 'stl', 'blk', 'tov', 'fg', 'fga', 'tp', 'tpa', 'ft', 'fta']
FG_MIN, TP_MIN, FGA_MAX, TPA_MAX = .40, .30, 21.5, 11.5

def govern(l):
    o = dict(l); fg, fga, tp, tpa = l['fg'], l['fga'], l['tp'], l['tpa']
    if tpa >= 3 and tp / tpa < TP_MIN: d = tpa - tp / TP_MIN; tpa -= d; fga -= d
    if fga >= 8 and fg / fga < FG_MIN: nf = fg / FG_MIN; tpa = min(tpa, tpa * nf / fga); fga = nf
    if tpa > TPA_MAX:
        ex = tpa - TPA_MAX; r = tp / tpa; fga -= ex; fg -= ex * r; tp -= ex * r; tpa = TPA_MAX
    if fga > FGA_MAX:
        s = FGA_MAX / fga; ex = fga - FGA_MAX; two = (fg - tp) * (1 - s); fg *= s; tp *= s; tpa *= s; fga = FGA_MAX
    n = dict(l); n.update(fg=fg, fga=fga, tp=tp, tpa=tpa); n['pts'] = 2 * (n['fg'] - n['tp']) + 3 * n['tp'] + n['ft']
    # points can only fall by the shots removed; keep the rounding tidy
    return {k: round(v, 3) for k, v in n.items()}

def main():
    lp = os.path.join(ROOT, 'data/league.json'); L = json.load(open(lp)); ch = []
    for p in L['players'].values():
        l = p['line']
        if (p.get('mpg') or 0) < 8: continue
        n = govern(l)
        if abs(n['fga'] - l['fga']) < .05 and abs(n['tpa'] - l['tpa']) < .05: continue
        ch.append((p['name'], round(l['fga'], 1), round(n['fga'], 1), round(l['tpa'], 1), round(n['tpa'], 1), round(100 * l['fg'] / l['fga'], 1), round(100 * n['fg'] / n['fga'], 1), round(l['pts'], 1), round(n['pts'], 1)))
        ht = p['ht']; row = [p['name'], p['num'], p['pos'], '%d-%d' % (ht // 12, ht % 12), str(p['wt']), str(p['age']), '', '70', B2.f(p['mpg'])] + [B2.f(n[k], 2) for k in K]
        p['tend'] = BD.derive(p['name'], p['team'], row)['tend']; p['line'] = n
        p['flags'] = [f for f in p.get('flags', []) if 'shot diet' not in f] + ['shot diet governed (FG% >= 40, 3P% >= 30, <= 21.5 FGA, <= 11.5 3PA)']
    json.dump(L, open(lp, 'w'), ensure_ascii=False, indent=1)
    print(len(ch), 'players governed'); [print('  %-20s FGA %s->%s  3PA %s->%s  FG%% %s->%s  PTS %s->%s' % c) for c in ch]

if __name__ == '__main__': main()
