# GM Lab — 2K League mod (Patch 1.5)

Default league = the 30 rosters in your "2K League Roster Database" Google Sheet (316 players). Run it as always: `python server.py 8765`.

## How the 2K ratings were translated (build_2k.py)
2K ratings are not GM Lab ratings. Every player is first turned into a per-game stat line, and GM Lab derives all of its ratings from that line (same path the real-data leagues use).
- **Shape of the line from the letter grades.** INS / MID / 3PT set the shot mix, 2P%, 3P% and free-throw rate. PLAY sets assists, REB + height set rebounds, PER D / INT D / ATHL set steals and blocks, IQ nudges efficiency.
- **Volume from overall.** OVR sets scoring volume and the minutes order inside each team (OVR 99 ~ 31 ppg; a non-scorer with a high overall carries less volume).
- **Displayed overall** = the sheet overall mapped to the GM Lab scale (99 stays 99, 80 -> 70, 67 -> 51).
- **League totals** scaled to NBA-like totals (114 pts, 44 reb, 26.5 ast per team). Relative strength between players and teams is kept.
- **Team strength:** each team gets a target record from its minute-weighted roster strength (sheet OVR), and `tools/fit_team_adj.py` nudges defensive ratings so simulated records follow.
- **Engine calibration:** `tools/calibrate_players.py` fits per-player multipliers so the engine reproduces each translated line.

## What is copied vs. made up
Copied exactly: names, teams, positions, heights, weights, ages, jersey numbers, archetype/badges/POT (stored on the player, not used by the engine).
Made up (the sheet does not have them): stat lines (a translation), a placeholder coach for every team, pace (99 for all), team colors/cities (real NBA ones). Nationalities are not in the sheet, so everyone shows USA; Team World in the All-Star game is filled with the next-best players.

## Roster sizes
Sheet rosters are 9-12 players (Hawks 18). Nothing was invented to pad them. In GM mode, AI teams top up from free agents; in Season mode teams play as listed, so injuries to thin teams stretch their minutes.

## Patch 1.3
- Usage-system fix: auto usage is now expressed in engine terms so stars keep their baseline scoring (tests/usage_test.py U19).
- All-Star Team World always fields a full team.
- tools_usage_cal.py regenerates data/usage_cal.json after you change data/league.json lines.

Tests in tests/ were written for the fictional-NBA mod (team codes like KC); they are not valid for this league except usage_test-style checks adapted to it.

## Measured results (simulated seasons, usage off / on)
- Scoring 115.4 / 115.3 points per team (NBA-like); player scoring within ~1.2 ppg of the translated lines on average.
- Best record LAL (sheet's strongest roster), worst POR (sheet's weakest). The thin 9-man teams (PHX, POR) are the weakest in the sim; expect them to finish near the bottom.
- Known limits: a few high-usage stars on weak teams still run hot in the sim (the usage system inflates weak-cast stars on purpose); sheet rosters are thin, so injuries hurt them more than a 13-man NBA roster would.

## Patch 1.4 - True Time & Hardwood Wire
- **Play live**: Scores slate (and the postseason schedule) only. Every game has a Play live button; the other games run on the live game's clock with a scoreboard strip and pop-ups.
- **True Time** (Season bar / slate switch): game nights run on the wall clock. Tip-off waves (0 / 30 / 60 min), 48 real minutes per game, play-by-play at the real clock. Watch any game from Scores; Skip night finishes everything. Watch-only (no coaching) in True Time.
- **DailyDraft** locks players and win / first-basket picks once their game tips off; props flip to live lines. Out of the GM Mode menus; played on Hardwood Wire (Season and GM).
- **Hardwood Wire** is served by the game at `/hw` (`static/hw.html` + `static/hw2.js`, data from `/api/hw/*`, `sim/hw.py`). No import. Live board, game pages, odds, best props, advanced stats, DailyDraft.
- The site needs the game server running; open it from the same address (e.g. http://localhost:8765/hw).
- Tests: `python tests/night_test.py`, `python tests/live_test.py`, `PORT=8799 node tests/ui_live.js`, `PORT=8799 node tests/ui_hw.js` (server running, fresh data).

## Patch 1.5 - BBGM baselines & holiday doubleheaders
- **Baselines**: `python3 tools/apply_bbgm.py SAVE.json.gz` loads a BBGM save's per-game stats (matched by name, weighted w = gp / (gp + 3) against the translated prior), re-derives ratings/tendencies/rotations, then `python3 tools/calibrate_players.py 8 1500` recalibrates the engine. 2K sheet OVR, badges, archetypes and teams are unchanged; BBGM trades and records are ignored.
- **Schedule v3**: day 0 (opening night), Thanksgiving, Christmas, New Year's Day and MLK Day have exactly two games (`HOLIDAY_DAYS` in `sim/season.py`). Existing saves keep their old schedule version.
- **Save tab** on Hardwood Wire: `/api/hw/savefile?level=lite|std|full` (sim/hw.py `snapshot`) returns a Markdown snapshot of the current league for sharing or AI summaries. Lite is about 7k tokens, Stats only about 26k by season end, Everything about 1.9 MB with every box score.
- **Ask tab** on Hardwood Wire: `/api/hw/ask?q=...` (sim/ask.py), a rule-based plain-English stat search over the season's game logs: leaders, single-game highs, threshold counts, game logs, player vs player, team records and head-to-head.
- **Shot-diet fix**: `tools/govern_lines.py` (FG% >= 40, 3P% >= 30 floors by trimming surplus misses; caps 21.5 FGA / 11.5 3PA), `tools/set_pace.py SAVE` (team pace targets from the BBGM save, league 103.2), and `tools/calibrate_players.py` now fits shot COUNT (usage), three-point share (`r3c`) and signed accuracy (`ef`) instead of points only. `sim/model.py` applies `r3c`. Run order: apply_bbgm -> govern_lines -> set_pace -> calibrate_players 10 1500.


## Commissioner Mode + bug reports (1.4 update)
- GM Mode > Tools > Open Commissioner. Code: `sim/commish.py` (state lives in the career save under `comm`; suspensions in `player['susp']`, trading block in `player['cblock']`, calendar offset in `Season.gap`).
- Lockout freezes season routes and roster moves; `lock/end` has two modes: `continue` (dates shift) or `playoffs` (play-in from current standings).
- `POST /api/bugreport` builds a zip (report.json, recent requests, server errors, browser errors, optional save). Tests: `tests/comm_test.py`, `tests/ui_comm.js`.


## Realism pass (1.4 update)
- GM-mode usage: `sim/usage.py` no longer multiplies targets by the old `rho` (now 1.0) and the team shot budget is each team's own healthy volume (`healthy_budget`).
- Engine: accuracy fit to FG% (`ef`) and 3P% (`e3`) in `tools/calibrate_players.py`; cold-night floor in `possession.make_prob` (a shooter behind his expected makes gets easier looks); persistent form (`hot`, set in `Season.record`) gives multi-game streaks.
- Calibration now runs under random absences (`OUT_RATE`, default .055) so full-season averages match baselines. Re-run with `RESETEF=1 python3 tools/calibrate_players.py 9 1500` after changing the engine.
