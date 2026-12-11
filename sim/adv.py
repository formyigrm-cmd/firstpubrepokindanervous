"""Advanced team / player statistics for season mode (regular season).
Team: ORTG, DRTG, NRTG, pace, four factors, SRS, Pythagorean wins.
Player: TS%, eFG%, USG%, AST%, TOV%, ORB%/DRB%/TRB%, STL%, BLK%, Oliver ORtg/DRtg, on/off (on-court ORTG/DRTG/net, off-court, on-off),
BPM/OBPM/DBPM (coefficients fit on this simulation's own on/off data - sim/bpm_coef.json; NOT the official BPM coefficients), VORP,
Win Shares (Oliver/Basketball-Reference method: OWS/DWS/WS/WS48)."""
import json, os
COEF_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bpm_coef.json')
FEATS = ['pts', 'tpm', 'ast', 'orb', 'drb', 'stl', 'blk', 'tov', 'pf', 'fga', 'fta']
DEFAULT_COEF = dict(o=dict(i=-3.0, pts=.10, tpm=.35, ast=.30, orb=.25, drb=.05, stl=.10, blk=.05, tov=-.45, pf=-.02, fga=-.12, fta=.00),
                    d=dict(i=-1.0, pts=.00, tpm=.00, ast=.00, orb=.05, drb=.22, stl=.55, blk=.55, tov=.00, pf=-.15, fga=.00, fta=.00))

def load_coef():
    try: return json.load(open(COEF_PATH))
    except Exception: return DEFAULT_COEF

def dv(a, b, d=0.0): return a / b if b else d

def team_table(S):
    rows = {}; lg = dict(pts=0, poss=0, g=0, mp=0)
    for t, r in S.rec.items():
        if 'T' not in r or not r['poss']: continue
        g = r['w'] + r['l']; T, O = r['T'], r['O']
        lg['pts'] += T['pts']; lg['poss'] += r['poss']; lg['g'] += g; lg['mp'] += r['mp']
    if not lg['g']: return {}, lg
    for t, r in S.rec.items():
        if 'T' not in r or not r['poss']: continue
        g = r['w'] + r['l']; T, O = r['T'], r['O']; mp5 = r['mp'] / 5.0
        ortg = 100.0 * T['pts'] / r['poss']; drtg = 100.0 * O['pts'] / r['oposs']
        pyth = T['pts'] ** 14 / (T['pts'] ** 14 + O['pts'] ** 14)
        rows[t] = dict(team=t, name=S.L['teams'][t]['name'], g=g, w=r['w'], l=r['l'], ortg=round(ortg, 1), drtg=round(drtg, 1), nrtg=round(ortg - drtg, 1),
                       pace=round(48.0 * ((r['poss'] + r['oposs']) / 2.0) / mp5, 1) if mp5 else 0, mov=round((T['pts'] - O['pts']) / g, 1),
                       ppg=round(T['pts'] / g, 1), opp_ppg=round(O['pts'] / g, 1), pyth_w=round(pyth * g, 1), pyth_82=round(pyth * 82, 1),
                       efg=round(100 * dv(T['fgm'] + .5 * T['tpm'], T['fga']), 1), tov_pct=round(100 * dv(T['tov'], T['fga'] + .44 * T['fta'] + T['tov']), 1),
                       orb_pct=round(100 * dv(T['orb'], T['orb'] + O['drb']), 1), ftr=round(100 * dv(T['ftm'], T['fga']), 1),
                       opp_efg=round(100 * dv(O['fgm'] + .5 * O['tpm'], O['fga']), 1), opp_tov_pct=round(100 * dv(O['tov'], O['fga'] + .44 * O['fta'] + O['tov']), 1),
                       drb_pct=round(100 * dv(T['drb'], T['drb'] + O['orb']), 1), opp_ftr=round(100 * dv(O['ftm'], O['fga']), 1),
                       ts=round(100 * dv(T['pts'], 2 * (T['fga'] + .44 * T['fta'])), 1), tpa_rate=round(100 * dv(T['tpa'], T['fga']), 1),
                       fg=round(100 * dv(T['fgm'], T['fga']), 1), tp=round(100 * dv(T['tpm'], T['tpa']), 1), ft=round(100 * dv(T['ftm'], T['fta']), 1),
                       ast=round(T['ast'] / g, 1), reb=round((T['orb'] + T['drb']) / g, 1), tov=round(T['tov'] / g, 1), stl=round(T['stl'] / g, 1), blk=round(T['blk'] / g, 1), pf=round(T['pf'] / g, 1))
    # SRS (MOV adjusted for opponents), from the regular-season game log
    mov = {t: [] for t in rows}
    for d, h, a, hs, as_, ot in S.log:
        if h in mov and a in mov: mov[h].append((a, hs - as_)); mov[a].append((h, as_ - hs))
    srs = {t: (sum(m for _, m in L) / len(L) if L else 0.0) for t, L in mov.items()}
    base = dict(srs)
    for _ in range(150):
        srs = {t: base[t] + (sum(srs[o] for o, _ in L) / len(L) if L else 0.0) for t, L in mov.items()}
    mean = sum(srs.values()) / len(srs) if srs else 0
    for t in rows:
        rows[t]['srs'] = round(srs[t] - mean, 2); rows[t]['sos'] = round(srs[t] - base[t] - mean, 2)
    lg_ortg = 100.0 * lg['pts'] / lg['poss'] if lg['poss'] else 0
    lg['ortg'] = lg_ortg; lg['pace'] = 48.0 * (lg['poss'] / (lg['mp'] / 5.0)) if lg['mp'] else 0
    return rows, lg

def player_table(S, min_gp=1, team=None):
    teams, lg = team_table(S)
    if not teams: return []
    C = load_coef()
    lg_ppp = lg['pts'] / lg['poss']; lg_pace = lg['pace']; lg_ppg = lg['pts'] / lg['g'] / 2.0 * 2.0 / 2.0
    lg_ppg = lg['pts'] / lg['g']       # points per team-game
    out = []; byteam = {}
    for pid, s in S.pst.items():
        pl = S.L['players'].get(pid)
        if not pl: continue                                  # retired after the season ended
        t = pl['team']; r = S.rec[t]
        if 'T' not in r or s['gp'] < 1 or s['sec'] <= 0: continue
        T, O = r['T'], r['O']; MP = s['sec'] / 60.0; TmMP = r['mp']; mp5 = TmMP / 5.0
        fga, fta, tov, fgm, ftm, tpm, pts, ast, orb, drb, stl, blk, pf = (s[k] for k in ('fga', 'fta', 'tov', 'fgm', 'ftm', 'tpm', 'pts', 'ast', 'orb', 'drb', 'stl', 'blk', 'pf'))
        trb = orb + drb; tmreb = T['orb'] + T['drb']; oreb = O['orb'] + O['drb']
        f = MP / mp5 if mp5 else 0
        d = dict(pid=pid, name=pl['name'], team=t, pos=pl['pos'], gp=s['gp'], gs=s['gs'], mp=round(MP, 1), mpg=round(MP / s['gp'], 1))
        d['ts'] = round(100 * dv(pts, 2 * (fga + .44 * fta)), 1); d['efg'] = round(100 * dv(fgm + .5 * tpm, fga), 1)
        d['usg'] = round(100 * dv((fga + .44 * fta + tov) * mp5, MP * (T['fga'] + .44 * T['fta'] + T['tov'])), 1)
        d['ast_pct'] = round(100 * dv(ast, f * T['fgm'] - fgm), 1); d['tov_pct'] = round(100 * dv(tov, fga + .44 * fta + tov), 1)
        d['orb_pct'] = round(100 * dv(orb * mp5, MP * (T['orb'] + O['drb'])), 1); d['drb_pct'] = round(100 * dv(drb * mp5, MP * (T['drb'] + O['orb'])), 1)
        d['trb_pct'] = round(100 * dv(trb * mp5, MP * (tmreb + oreb)), 1)
        d['stl_pct'] = round(100 * dv(stl * mp5, MP * r['oposs']), 1); d['blk_pct'] = round(100 * dv(blk * mp5, MP * (O['fga'] - O['tpa'])), 1)
        d['ftr'] = round(dv(fta, fga), 3); d['tpar'] = round(dv(s['tpa'], fga), 3)
        d['gmsc36'] = round(36.0 * (pts + .4 * fgm - .7 * fga - .4 * (fta - ftm) + .7 * orb + .3 * drb + stl + .7 * ast + .7 * blk - .4 * pf - tov) / MP, 1) if MP else 0
        # ---- Oliver individual ORtg / DRtg
        try:
            tm_fgm, tm_fga, tm_ast, tm_ftm, tm_fta, tm_tov, tm_orb, tm_pts, tm_3pm = T['fgm'], T['fga'], T['ast'], T['ftm'], T['fta'], T['tov'], T['orb'], T['pts'], T['tpm']
            ftp = dv(ftm, fta, .75)
            qast = f * (1.14 * dv(tm_ast - ast, tm_fgm)) + dv((dv(tm_ast, TmMP) * MP * 5 - ast), (dv(tm_fgm, TmMP) * MP * 5 - fgm)) * (1 - f)
            fg_part = fgm * (1 - .5 * dv(pts - ftm, 2 * fga) * qast) if fga else 0
            ast_part = .5 * dv((tm_pts - tm_ftm) - (pts - ftm), 2 * (tm_fga - fga)) * ast
            ft_part = (1 - (1 - ftp) ** 2) * .4 * fta
            tm_ftp = dv(tm_ftm, tm_fta, .75)
            tm_scposs = tm_fgm + (1 - (1 - tm_ftp) ** 2) * tm_fta * .4
            tm_orbp = dv(tm_orb, tm_orb + O['drb']); tm_play = dv(tm_scposs, tm_fga + tm_fta * .4 + tm_tov)
            orb_w = dv((1 - tm_orbp) * tm_play, (1 - tm_orbp) * tm_play + tm_orbp * (1 - tm_play))
            orb_part = orb * orb_w * tm_play
            scposs = (fg_part + ast_part + ft_part) * (1 - dv(tm_orb, tm_scposs) * orb_w * tm_play) + orb_part
            fgx = (fga - fgm) * (1 - 1.07 * tm_orbp); ftx = ((1 - ftp) ** 2) * .4 * fta
            totposs = scposs + fgx + ftx + tov
            pp_fg = 2 * (fgm + .5 * tpm) * (1 - .5 * dv(pts - ftm, 2 * fga) * qast) if fga else 0
            pp_ast = 2 * dv(tm_fgm - fgm + .5 * (tm_3pm - tpm), tm_fgm - fgm) * .5 * dv((tm_pts - tm_ftm) - (pts - ftm), 2 * (tm_fga - fga)) * ast
            pp_orb = orb * orb_w * tm_play * dv(tm_pts, tm_scposs)
            pprod = (pp_fg + pp_ast + ftm) * (1 - dv(tm_orb, tm_scposs) * orb_w * tm_play) + pp_orb
            d['ortg_ind'] = round(100 * dv(pprod, totposs), 1) if totposs > 0 else None
            # defense
            dor = dv(O['orb'], O['orb'] + T['drb']); dfg = dv(O['fgm'], O['fga']); fmwt = dv(dfg * (1 - dor), dfg * (1 - dor) + (1 - dfg) * dor)
            stops1 = stl + blk * fmwt * (1 - 1.07 * dor) + drb * (1 - fmwt)
            oft = dv(O['ftm'], O['fta'], .75)
            stops2 = (dv(O['fga'] - O['fgm'] - T['blk'], TmMP) * fmwt * (1 - 1.07 * dor) + dv(O['tov'] - T['stl'], TmMP)) * MP + dv(pf, T['pf']) * .4 * O['fta'] * (1 - oft) ** 2
            stops = stops1 + stops2; tm_poss = r['poss']
            stop_pct = dv(stops * TmMP, tm_poss * MP)
            d_pts_sc = dv(O['pts'], O['fgm'] + (1 - (1 - oft) ** 2) * O['fta'] * .4)
            tm_drtg = 100.0 * O['pts'] / r['oposs']
            drtg_ind = tm_drtg + .2 * (100 * d_pts_sc * (1 - stop_pct) - tm_drtg)
            d['drtg_ind'] = round(drtg_ind, 1)
            # win shares
            marg_o = pprod - .92 * lg_ppp * totposs
            tm_pace = 48.0 * ((r['poss'] + r['oposs']) / 2.0) / mp5 if mp5 else lg_pace
            mppw = .32 * lg_ppg * dv(tm_pace, lg_pace, 1.0)
            marg_d = dv(MP, TmMP) * r['oposs'] * (1.08 * lg_ppp - drtg_ind / 100.0)
            d['ows'] = round(dv(marg_o, mppw), 2); d['dws'] = round(dv(marg_d, mppw), 2); d['ws'] = round(d['ows'] + d['dws'], 2); d['ws48'] = round(dv(d['ws'], MP) * 48, 3)
        except ZeroDivisionError:
            d['ortg_ind'] = d['drtg_ind'] = None; d['ows'] = d['dws'] = d['ws'] = d['ws48'] = 0
        # ---- on / off
        opo, dpo = s['opo'], s['dpo']
        if opo > 20 and dpo > 20:
            on_o = 100.0 * s['pfo'] / opo; on_d = 100.0 * s['pao'] / dpo
            offp, offd = r['poss'] - opo, r['oposs'] - dpo
            off_o = 100.0 * (T['pts'] - s['pfo']) / offp if offp > 20 else None; off_d = 100.0 * (O['pts'] - s['pao']) / offd if offd > 20 else None
            d.update(on_ortg=round(on_o, 1), on_drtg=round(on_d, 1), on_net=round(on_o - on_d, 1), off_ortg=None if off_o is None else round(off_o, 1),
                     off_drtg=None if off_d is None else round(off_d, 1), off_net=None if off_o is None or off_d is None else round(off_o - off_d, 1),
                     onoff=None if off_o is None or off_d is None else round((on_o - on_d) - (off_o - off_d), 1), pm100=round(100.0 * s['pm'] / opo, 1))
            # BPM raw (per 100 own possessions on court)
            fe = {'pts': pts, 'tpm': tpm, 'ast': ast, 'orb': orb, 'drb': drb, 'stl': stl, 'blk': blk, 'tov': tov, 'pf': pf, 'fga': fga, 'fta': fta}
            ro = C['o']['i'] + sum(C['o'][k] * 100.0 * fe[k] / opo for k in FEATS); rd = C['d']['i'] + sum(C['d'][k] * 100.0 * fe[k] / opo for k in FEATS)
            d['_ro'] = ro; d['_rd'] = rd; d['f'] = f
        byteam.setdefault(t, []).append(d); out.append(d)
    # team adjustment so minute-weighted BPM sums to team rating
    for t, L in byteam.items():
        tr = teams.get(t)
        if not tr: continue
        L2 = [x for x in L if '_ro' in x]
        so = sum(x['f'] * x['_ro'] for x in L2); sd = sum(x['f'] * x['_rd'] for x in L2); sf = sum(x['f'] for x in L2) or 1
        ao = ((tr['ortg'] - lg['ortg']) - so) / sf; ad = ((lg['ortg'] - tr['drtg']) - sd) / sf
        for x in L2:
            x['obpm'] = round(x['_ro'] + ao, 1); x['dbpm'] = round(x['_rd'] + ad, 1); x['bpm'] = round(x['obpm'] + x['dbpm'], 1)
            x['vorp'] = round((x['bpm'] + 2.0) * x['f'] * (tr['g'] / 82.0), 2)
    for x in out: x.pop('_ro', None); x.pop('_rd', None); x.pop('f', None)
    out = [x for x in out if x['gp'] >= min_gp and (team is None or x['team'] == team)]
    return out
