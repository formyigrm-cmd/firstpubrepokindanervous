"""Fit this simulation's BPM coefficients: ridge regression of on-court rating (relative to team) on per-100 box features. Usage: fit_bpm.py [seasons]"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from sim.season import Season
from sim.adv import FEATS, team_table
def solve(A, b):
    n = len(b); M = [r[:] + [b[i]] for i, r in enumerate(A)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]
                for c in range(i, n + 1): M[r][c] -= f * M[i][c]
    return [M[i][n] / M[i][i] for i in range(n)]
def ridge(X, y, w, lam):
    n = len(X[0]); A = [[sum(w[k] * X[k][i] * X[k][j] for k in range(len(X))) + (lam * sum(w) / len(w) if i == j and i > 0 else 0) for j in range(n)] for i in range(n)]
    b = [sum(w[k] * X[k][i] * y[k] for k in range(len(X))) for i in range(n)]
    return solve(A, b)
def main(ns=4):
    L = json.load(open(os.path.join(ROOT, 'data', 'league.json'))); rows = []
    for sd in range(ns):
        S = Season(L, seed=500 + sd); S.advance_to_end(); teams, lg = team_table(S)
        by = {}
        for pid, s in S.pst.items():
            t = L['players'][pid]['team']
            if s['opo'] < 1500 or s['dpo'] < 1500: continue
            fe = [1.0] + [100.0 * s[k] / s['opo'] for k in FEATS]
            by.setdefault(t, []).append((fe, 100.0 * s['pfo'] / s['opo'], 100.0 * s['pao'] / s['dpo'], s['opo']))
        for t, ps in by.items():
            W = sum(p[3] for p in ps)
            m = [sum(p[3] * p[0][i] for p in ps) / W for i in range(len(FEATS) + 1)]
            mo = sum(p[3] * p[1] for p in ps) / W; md = sum(p[3] * p[2] for p in ps) / W
            for fe, o, d, w in ps: rows.append(([1.0] + [fe[i] - m[i] for i in range(1, len(fe))], o - mo, -(d - md), w))
    X = [r[0] for r in rows]; w = [r[3] for r in rows]; C = {}
    for nm, idx in (('o', 1), ('d', 2)):
        c = ridge(X, [r[idx] for r in rows], w, 4000.0)
        C[nm] = dict(i=0.0, **{k: round(c[j + 1], 4) for j, k in enumerate(FEATS)})
        pred = [sum(c[j] * r[0][j] for j in range(len(c))) for r in rows]; y = [r[idx] for r in rows]; sw = sum(w)
        my = sum(wi * yi for wi, yi in zip(w, y)) / sw
        r2 = 1 - sum(wi * (yi - pi) ** 2 for wi, yi, pi in zip(w, y, pred)) / sum(wi * (yi - my) ** 2 for wi, yi in zip(w, y))
        print(nm, 'n', len(rows), 'R2 %.3f' % r2, C[nm])
    json.dump(C, open(os.path.join(ROOT, 'sim', 'bpm_coef.json'), 'w'), indent=1)
if __name__ == '__main__': main(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
