# GM Lab — status (Public Beta 1.2, 2026-11-26)
## Working (beta)
- Data: 30 teams / 404 players (data/league.json + league.db); ATL = the user's Hawks (data/hawks.py) in the mod league. 29 real teams from Basketball-Reference 2026-27 YTD (~10-13 games), shrunk to positional priors.
- Engine: sim/{possession,rotation,engine}.py. Props: sim/props.py. Server: server.py. UI: static/index.html.
- Tests: tests/validate.py (A-G), tests/calibrate.py N. Reports in reports/.
## Known gaps / next
- Calibration misses: 3PA ~41 (ref 35-40), assists ~22 (25-27), blocks ~4.4, FTA ~21.4, DRB ~35.9, margin SD high.
- No standings/season mode, no shot chart UI (shots logged in g.shots), no CSV projection import, no RotoWire injuries.
- BOS coach unverified; DAL/Dusty May collision (Hawks coach is Dusty May in fiction).
- Props hold ~4.5%; pregame over-rate bias +2.6pts (test G).
## Run
python3 server.py 8765   -> http://localhost:8765

## Season mode + awards (added 2026-11-15)
- sim/season.py, Season tab, tests/season_test.py (reports/season_validation.txt). Awards: MVP, DPOY, ROY, 6MOY + All-NBA/All-Defense/All-Rookie (3 teams each; real NBA uses 2 for Defense/Rookie).
- Rookies = 2026 first-round class matched by name (7 not in the league file: Flemings, Swain, Quaintance, Lopez, Ejiofor, Carr, Jefferson). Second-rounders/undrafted/fictional rookies (e.g. Knox) are NOT flagged.
- Season starts at 0-0 (does not import the real ~12-game records). Schedule is balanced (16 div / 36 conf / 30 cross-conf) but not the real NBA schedule. No play-in/playoffs yet, no MIP/Clutch/All-Star.
- NOTE: memory says the Hawks roster was updated Nov 14 (Brewer, Reese, Stewart, Halvorsen ...); this sim still has the older ATL roster (Carey, Posley). Needs the new scouting report to swap.

## Play-in, playoffs, player profiles (added 2026-11-15)
- Play-in (7-10), 16-team best-of-7 bracket (2-2-1-1-1 home court), Finals MVP, champion; tighter playoff rotations (+~2.4 min for stars). Live play of your team's play-in/playoff games works.
- Player profiles: click any player name anywhere (PBP, box, lineups, props, bets, roster, awards, leaders, standings drill-down). Tabs: Overview, Stats (per game/per 36/totals/shooting), Game log, Ratings, Honors & injuries.
- Known: series run in lockstep days; no per-series game-day dates; no conference-finals MVP; no playoff awards besides Finals MVP; All-NBA etc. use regular-season stats only.

## Patch 1.1 (engine calibration, advanced stats, DailyDraft)
- tools/calibrate_players.py fits per-player cal multipliers (mn/ug/ag/tv/rb/sl/bk) + team pace_cal; build_data.py merges data/cal.json so rebuilds keep it.
- Assists: ball-movement assist credit, drive-and-kick, bigger ag clamp (90) / ug clamp (24). Top-10 ast 4.1 -> ~7.5 (baseline 8.7); Tolbert tov 5.4 -> ~3.2.
- Known gaps: star pts ~2 under baseline (SGA ~25 vs 29.7), Tolbert ast ~7 vs 11.0; baseline lines are mutually inconsistent (~132 pts/team).
- sim/adv.py + tools/fit_bpm.py (sim/bpm_coef.json); /api/season/adv_teams, /api/season/adv_players; Season > Advanced tab; profile Advanced + On/Off card.
- sim/dailydraft.py + static/dd.js/dd.css; /api/dd/state|enter|play; tests/dd_test.py (HTTP end-to-end) and tests/ui_app.js (Playwright).
- Ideas: min-MPG filter on the Advanced tab (low-minute big men top BPM), DailyDraft in playoffs, multi-day DailyDraft leagues.

## GM Lab Public Beta 1.0 (2026-11-17)
- GM Mode (X-Mode: gm): sim/gm.py career engine, 3 save slots (data/saves, never shipped), up to 80 seasons, progression/retirement, lottery + 60-pick draft, free agency, editable names/prospects, roster/prospect/league import-export, relocation (GM mode ONLY, offseason only).
- UI shell: static/shell.js|css (intro, main menu, notes, mod guide), theme.css (global theme), gm.js|css (GM screens), dd.js|css (DailyDraft app).
- Default teams are modded ONLY by editing data/league.json (the game never writes it).
- Tests: gm_test.py (engine + HTTP), validate.py, season_test.py, dd_test.py; Playwright: ui_shell.js, ui_gm.js, ui_app.js (NODE_PATH=$(npm root -g) node tests/ui_x.js, server on PORT, default 8799, GMLAB_SAVES=<tmp dir>).
- GM contracts/cap/trades (2026-11-17): sim/cap.py (cap lines, market pay, exceptions, tax, rookie scale), sim/trade.py (AI valuation, legality, balance, trading block, execute), Career.* in gm.py, /api/gm/{fa,fa/advance,payrolls,trade/*}; tests/cap_test.py, tests/ui_cap.js. Open: tune CPU payroll discipline (some CPU teams drift over apron 2 by season 3), extensions, sign-and-trade, CPU-CPU trades.
- Known: no extensions/sign-and-trade; star scoring still slightly under baseline; season sim ~40 s; league.db is vestigial.

## DailyDraft Props + box scores (2026-11-17)
- sim/dprops.py (lines, winner and first-basket pricing, slips settle from glog/log/first), DailyDraft.props_state/place_slip/settle_slips, /api/dd/props, /api/dd/slip, /api/season/box, /api/season/scores; Season.first (first basket per game) and team tag at glog[20]; UI: Props tab in dd.js, Scores tab + boxModal in index.html. Tests: tests/props_test.py, tests/ui_props.js. ui_gm.js has an occasional timing flake on tab waits.
- Open: DailyDraft stays out of GM mode by design; no quarter scores in rebuilt box scores; props pay by odds (parlay), not PrizePicks flat multipliers.

## Career history (2026-11-18)
- gm.py hist rows now 19 fields (adds TS/eFG/+-/playoffs/age) and honors include All-NBA/Defense/Rookie tiers, Finals MVP, champion, stat titles; profile Career tab + grouped Honors (index.html careerTab/honGroups). Tests: tests/career_hist_test.py, tests/ui_career.js. Old saves: 14-field rows render '–'. Open: no pre-career history, no career-high/records page, no all-time leaderboards.

## Weekly recap (2026-11-19)
- sim/recap.py builds a recap per 7-day week from glog/injlog/trade log; /api/season/recap?week=N; static/recap.js+recap.css (Season tab 'Weekly recap', #sRecap launcher, GM hub card). Tests: tests/recap_test.py, tests/ui_recap.js. Open: recaps of past seasons are not kept after the offseason; playoffs have no recap; no recap for DailyDraft.

## Front office + postseason (2026-11-23)
- sim/front.py: owner goals/security/firing (take_job), morale + trade demands (p.demand, dnp), trading block (p.block, DNP until deadline via Season.unavailable), extensions + contract options (ctr.opt), scouting fog (p.scout, fogged()). Career.week_tick runs cpu trades + morale + block expiry each week.
- server: /api/gm/owner, ext, ext/do, option/decide, block/set, scout, owner/newjob, and /api/season/postdays. GMLAB_TEST=1 enables /api/gm/_test (tests only).
- UI: roster mood/block/extend, hub owner card, fired modal, draft scouting; static/post.js+post.css postseason daily schedule. Tests: tests/front_test.py, ui_front.js, ui_post.js.
- Open: CPU teams have no morale/demands/blocks; Prospects editor shows true ratings; owner goals use roster rank only; extensions ignore cap/apron checks; no hold-outs.
- (11-23) Scores tab now uses SCR (static/post.js), same daily UI as postseason; round recaps (sim/recap.py build_round, static/rrecap.js RRC) replace weekly recaps once the play-in starts; GM hub recap card switches to the round recap in the postseason. Tests: tests/rround_test.py, ui_post.js.

## Patch 1.2 (2026-11-26)
- Strategy tab: usage options + rotation timeline (sim/usage.py, sim/timeline.py). Tests: tests/usage_test.py, tests/ui_strategy.js.
- Open: assists on a new team still run high for star handlers; timeline is 3-minute blocks.
