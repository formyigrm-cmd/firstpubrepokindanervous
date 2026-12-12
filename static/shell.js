/* GM Lab shell: intro, main menu, mode navigation, patch notes, mod guide */
const VERSION = 'Public Beta 1.4', BUILD = 'v1.4.0-beta';
const BETA_END = new Date(2026, 10, 21, 23, 59, 59);          // Nov 21, 2026 (subject to change)
const EMBLEM = (s = 150) => `<svg class="emblem" width="${s}" height="${s}" viewBox="0 0 160 160" fill="none"><defs><linearGradient id="eg${s}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5be2ff"/><stop offset=".55" stop-color="#1296ff"/><stop offset="1" stop-color="#ff6b2c"/></linearGradient><radialGradient id="eb${s}" cx=".35" cy=".3" r=".9"><stop offset="0" stop-color="#ffb066"/><stop offset=".6" stop-color="#ff6b2c"/><stop offset="1" stop-color="#b8330f"/></radialGradient></defs><path d="M80 8 141 43v74L80 152 19 117V43Z" stroke="url(#eg${s})" stroke-width="7" stroke-linejoin="round" fill="rgba(10,20,40,.7)"/><path d="M80 24 128 52v56L80 136 32 108V52Z" stroke="url(#eg${s})" stroke-opacity=".35" stroke-width="2" fill="none"/><circle cx="80" cy="84" r="34" fill="url(#eb${s})"/><path d="M46 84h68M80 50v68M55 60c14 14 14 34 0 48M105 60c-14 14-14 34 0 48" stroke="#2a0d03" stroke-width="3.2" stroke-linecap="round" opacity=".85"/><circle cx="62" cy="30" r="4" fill="#5be2ff"/><circle cx="76" cy="20" r="2.6" fill="#5be2ff" opacity=".8"/><circle cx="92" cy="28" r="3.2" fill="#5be2ff" opacity=".9"/></svg>`;
const LOGO = `<svg width="34" height="34" viewBox="0 0 160 160" fill="none"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#5be2ff"/><stop offset="1" stop-color="#ff6b2c"/></linearGradient></defs><path d="M80 8 141 43v74L80 152 19 117V43Z" stroke="url(#lg)" stroke-width="10" stroke-linejoin="round" fill="rgba(10,20,40,.7)"/><circle cx="80" cy="84" r="34" fill="#ff6b2c"/><path d="M46 84h68M80 50v68M55 60c14 14 14 34 0 48M105 60c-14 14-14 34 0 48" stroke="#2a0d03" stroke-width="5" stroke-linecap="round"/></svg>`;
const ICONS = {
  play: '<svg class="ic" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3v18M6 5.5c3 3.5 3 9.5 0 13M18 5.5c-3 3.5-3 9.5 0 13"/></svg>',
  season: '<svg class="ic" viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4M8 15h3"/></svg>',
  gm: '<svg class="ic" viewBox="0 0 24 24"><rect x="3" y="8" width="18" height="12" rx="2"/><path d="M9 8V6a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 13h18M11 13v3h2v-3"/></svg>',
  vault: '<svg class="ic" viewBox="0 0 24 24"><rect x="6" y="3" width="12" height="16" rx="2"/><path d="M3 7v13a1 1 0 0 0 1 1h12M10 9l2 3 2-3"/></svg>',
  dd: '<svg class="ic" viewBox="0 0 24 24"><path d="M3 8a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-2a2 2 0 0 0 0-4Z"/><path d="M14 6v12" stroke-dasharray="2 2"/></svg>',
  notes: '<svg class="ic" viewBox="0 0 24 24"><path d="M6 3h9l4 4v14H6Z"/><path d="M14 3v5h5M9 13h7M9 17h5"/></svg>',
  mod: '<svg class="ic" viewBox="0 0 24 24"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.7 2.7-2.3-.7-.7-2.3Z"/></svg>'
};
const MENU = [
  {id: 'play', icon: 'play', label: 'Play Now', sub: 'Exhibition', desc: 'Jump into a single game. Watch it possession by possession, sim it, and bet player props live.'},
  {id: 'season', icon: 'season', label: 'Season', sub: '82-game season', desc: 'Play a full 2026-27 season with standings, awards, play-in, playoffs and advanced stats.'},
  {id: 'gm', icon: 'gm', label: 'GM Mode', sub: 'Career · up to 80 seasons', hot: 1, badge: 'NEW', desc: 'Take over any of the 30 franchises. Draft, develop, retire, relocate and build a dynasty across decades.'},
  {id: 'dd', icon: 'dd', label: 'DailyDraft', sub: 'Fantasy hoops', badge: 'NEW', desc: 'Draft one player at every position each day under the salary cap and beat the field.'},
  {id: 'vault', icon: 'vault', label: 'Courtside', sub: 'Live feed', badge: 'NEW', desc: 'A Real-style game center: every play as it happens with ratings, reactions and comments, box scores, polls, rankings, and collectible play cards.'},
  {id: 'notes', icon: 'notes', label: 'Update Notes', sub: VERSION, desc: 'Everything new in the public beta, plus known issues.'},
  {id: 'mod', icon: 'mod', label: 'How to Mod', sub: 'league.json', desc: 'Change the default teams and players by editing data/league.json.'}
];
const TIPS = ['Default teams and players live in data/league.json. Edit that file to mod the game.', 'GM Mode careers save to their own slot, so they never touch your default league.', 'Relocation is only available in GM Mode, and only in the offseason.', 'Prospects are fully editable in GM Mode: names, size, OVR/POT and every rating.', 'Export any roster as a file in GM Mode, tweak it, and import it into any team.', 'Press the arrow keys and Enter to navigate this menu.'];
const NOTES = [{
  id: '1.0', tab: 'Public Beta 1.0', title: 'Public Beta 1.0', sub: 'GM Lab is here. The beta runs until Nov 21, 2026 (subject to change).',
  secs: [
    ['new', 'GM Mode', ['<b>Pick any of the 30 teams</b> and run the franchise for 1 to 80 seasons, in three save slots.', 'Full <b>offseason loop</b>: player progression and aging, retirements, <b>draft lottery</b>, a 60-pick two-round draft, free agency and roster management, then the next season.', 'Every season, award and champion goes into <b>league history</b>; players carry <b>career stat lines</b> and honors you can open from any profile.', 'Careers run on a <b>private copy of the league</b>, so your saves never change the default league.']],
    ['new', 'Contracts, salary cap and trades (GM Mode)', ['<b>Every player has a contract</b> with a salary for each remaining year. Rosters show salary and contract length; waived players leave <b>dead money</b> on your books.', '<b>Salary cap, luxury tax and two aprons.</b> The cap grows 3% a year. Pay over the tax line and you are billed $1.50 for every extra $1 at season end. Over the second apron you cannot sign players or take back salary.', '<b>Free agency with exceptions:</b> cap space, the mid-level exception (once a year), minimum contracts and <b>Bird rights</b> to re-sign your own players over the cap. Asking prices cool off each week; CPU teams with room sign the best free agents across four weeks.', '<b>Trade Machine:</b> offer any mix of players and draft picks to any team, ask the AI to balance a deal, or shop an asset on the <b>trading block</b>. Teams judge value, contract surplus, age and whether they are rebuilding or contending. Salary-matching rules apply over the cap, and trades close at the deadline.', 'Draft picks are owned assets: traded picks follow the owner into the lottery and draft.']],
    ['new', 'Front office (GM Mode)', ['<b>Owner goals and job security.</b> Each season the owner sets wins, playoff depth and luxury-tax goals from your roster. A season-end grade moves your job security; fall to 20 after two seasons in a job and you are <b>fired</b> and must pick a new team from the offers. Open the Owner report from the hub.', '<b>Morale.</b> Every player on your roster has a mood driven by winning, playing time against his role, his contract and being shopped. Unhappy rotation players can <b>demand a trade</b>: he will not play for you the rest of the year unless you trade him, and if you do he plays for his new team.', '<b>Trading block.</b> Put a player on the block from the Roster tab: he sits (DNP) until he is traded, you take him off, or the deadline passes, and his morale drops. See what teams would give with Offers.', '<b>Extensions and options.</b> Players in the final year of a deal can be extended: they counter if you lowball, ask less for a player option and more for a team option. Some contracts carry player or team options; you decide your team options in the offseason.', '<b>Scouting.</b> Draft prospects show an estimate with a range. Spend scouting points (12 a class) to narrow a prospect. Drafted players show their true ratings. The Prospects editor is a sandbox and still shows true ratings.']],
    ['new', 'Scores tab and round recaps (Season + GM Mode)', ['The <b>Scores</b> tab now uses the same daily-schedule design as the postseason: a timeline of every day, all of that day\'s games with team records, filters (My team, Close games, Blowouts), a team picker and one-click box scores.', 'Once the play-in starts, <b>weekly recaps become round recaps</b>: Play-In, First Round, Conference Semifinals, Conference Finals and the Finals, each with series cards (seeds, game-by-game results, sweeps, upsets, Game 7s, series star), players of the round, best performances and the injury report. The Finals recap crowns the champion.']],
    ['new', 'New postseason tab (Season + GM Mode)', ['The postseason is now a daily schedule: a timeline of every play-in and playoff day, each with all of that day\'s games, series context (Game 3, X leads 2-1), clinchers and one-click box scores. The <b>Bracket</b> view is now a real two-sided bracket (West and East into the Finals) with the play-in on top. <b>Click any series</b> to open every game in it, with dates, scores, the series score after each game, series leaders and a one-click box score for each game; Prev/Next series buttons move through the bracket.']],
    ['new', 'All-Star break & weekend (Season + GM Mode)', ['About 58% through the schedule the league takes a <b>5-day All-Star break</b> (no games, no DailyDraft slate). New All-Star tab: <b>Team Stars, Team Stripes and Team World</b> in a three-team round robin plus a final for the <b>All-Star Cup</b>, with an MVP.', '<b>Team World</b> is built from the top international players first; the 16 US All-Stars are snake-drafted between Stars and Stripes. Injured selections are replaced.', '<b>Saturday Night:</b> 3-Point Contest (8 shooters, five racks, money rack) and Slam Dunk Contest (4 dunkers, 5 judges). Winners earn Cup points toward their team.', 'All-Star, All-Star MVP and contest titles are saved to player honors (GM Mode). Seasons or saves created before this update have no break. Results are generated when the break begins.']],
    ['new', 'CPU-to-CPU trades & DailyDraft in GM (GM Mode)', ['AI teams now trade with each other during the season (about 1 to 2 deals a week before the deadline, plus offseason bursts). Only non-stars (under 76 OVR) move, and both sides must like the deal. They show up in league news and the weekly recap trade desk.', '<b>DailyDraft now works in GM Mode</b> with its own wallet, following your career\'s games. International players now carry a country.']],
    ['new', 'Weekly recaps (Season + GM Mode)', ['After every 7 days a <b>Weekly recap</b> button lights up in the Season controls (and a card appears on the GM hub). It never pops up on its own; open it when you want it.', 'Performance of the week, best performances, players of the week (East/West), milestones, your team\'s week, <b>every game</b> with its best player (click for the box score, filter by upsets/thrillers/blowouts, or search), the injury report, the trade desk (GM Mode) and the hottest/coldest teams.', 'Browse any earlier week with the W1, W2... timeline or the arrows. Recaps are rebuilt from the season log, so they survive saving and reloading.']],
    ['new', 'Career stats & awards on every player profile (GM Mode)', ['Open any player and use the new <b>Career</b> tab: a year-by-year regular season table (team, age, GP, MIN, PTS/REB/AST/STL/BLK/TO, FG/3P/FT%, TS%, eFG%, +/-, OVR), playoffs by year, a games-weighted career-average row, and this season live at the bottom.', '<b>Honors</b> now keep every award for good: MVP, DPOY, ROY, 6MOY, All-NBA, All-Defense and All-Rookie teams (with tier), Finals MVP, NBA Champion and scoring/rebounding/assists/steals/blocks titles. They show as chips on the Overview and Career tabs and grouped (×N with years) on Honors & injuries. Retired players keep their full history.', 'Tracking starts with the season you begin a career; saves started earlier only fill in from their next completed season (older rows show – for newer columns).']],
    ['new', 'New season wrap-up screen (GM Mode)', ['A full end-of-season page replaces the old recap: champion and Finals MVP, every award with finalists and full stat lines, efficiency splits (FG/3P/FT, TS%, eFG%), the <b>All-NBA, All-Defense and All-Rookie teams with their stats</b>, league leaders, playoff results, your team\'s honors and rating changes. Reopen any recent season from the League tab.', 'Player names are now clickable in the Trade Machine and across the wrap-up.']],
    ['new', 'DailyDraft Props and box scores', ['<b>Props tab in DailyDraft:</b> over/under lines on points, rebounds, assists, threes and PRA for the day\'s players, <b>first-basket</b> picks for every game, and a <b>winner</b> pick for every game, all in a PrizePicks-style slip paid from your DailyDraft wallet. Mix picks (up to 8); every pick must hit, and a player who does not play is voided.', 'Lines come from season-to-date production blended with each player\'s baseline, and prices carry a small house edge. Slips settle automatically when the day is simulated.', '<b>Season box scores:</b> a new Scores tab lists every game by day with a full box score for each, and your schedule results have Box score buttons. Playoff games are included.']],
    ['new', 'Prospects, names and rosters', ['<b>Editable prospects:</b> change name, age, position, size, OVR/POT and every rating; add, delete or regenerate a class; import and export classes.', '<b>Editable names:</b> rename any player and rebrand any team (nickname, colors, coach).', '<b>Import / export rosters:</b> save a team as a file, edit it, and import it into any team. Export the whole league, or start a career from a custom league file.']],
    ['new', 'Relocation (GM Mode only)', ['Move your franchise to one of <b>28 new markets</b> or design your own city, nickname, abbreviation and colors.', 'Divisions and conferences realign automatically so every division stays at five teams; your history follows the franchise.', 'Available in the offseason only, and nowhere outside GM Mode.']],
    ['new', 'Brand new look', ['A new intro, a console-style main menu, a redesigned HUD and a fresh look across every screen.', '<b>DailyDraft</b> is rebuilt as its own app with a lobby, a draft board with a salary-cap meter, and animated results.']],
    ['imp', 'Fixed', ['GM Mode no longer fails with "Unknown prospect" when you sim a season after visiting the Prospects tab.']],
    ['imp', 'Modding', ['Default teams are now modded by editing <b>data/league.json</b> directly. The game itself never writes to that file.', 'The old in-game Roster Editor has been removed. Use GM Mode for in-game editing.']],
    ['warn', 'Known issues', ['No sign-and-trade, contract extensions or CPU-to-CPU trades yet; two-way contracts are simple minimum deals.', 'Star scoring is still a few points under baseline for the very top scorers; assists for the top passers are close but a little low.', 'Simulating a full 82-game season takes around 40 seconds, so long careers take a while. Use "Sim to end of season".']]
  ]}, {
  id: '1.1', tab: 'Patch 1.1', title: 'Patch 1.1: The Big One', sub: 'Engine calibration, advanced stats and the first DailyDraft.',
  secs: [
    ['new', 'DailyDraft', ['Draft one PG, SG, SF, PF and C each day under a $40,000 cap, simulate the day and beat 12 CPU managers.']],
    ['new', 'Advanced stats', ['Team ORTG, DRTG, NRTG, pace, four factors, SRS. Player TS%, USG%, AST%, TOV%, REB%, WS, WS/48, On/Off, BPM and VORP.', 'BPM uses coefficients fit on this simulation, not the official formula.']],
    ['imp', 'Engine', ['Every player is calibrated so per-minute rates land on his baseline line.', 'Top-10 assist average went from 4.1 to about 7.5 per game; Tolbert turnovers from 5.4 to about 3.2; top-10 scoring from 22.5 to about 27.9.', 'Every team is calibrated to its real 2026-27 pace (league average 99.0).']]
  ]}, {
  id: '1.2', tab: 'Patch 1.2', title: 'Patch 1.2: Roles & Rotations', sub: 'A real usage system, rotation timelines and a busier trade market.',
  secs: [
    ['new', 'Strategy tab (GM mode)', ['Set your Option 1, Option 2 and Option 3 scorers, or leave them on Auto.', 'Auto reads what each player actually averaged on his past team or in a past season. Ratings and tendencies are only a last resort for players with no stats.', 'Manual options inherit the shot volume of the team\'s three biggest auto shooters, so a promoted role player gets real first-option shots.']],
    ['new', 'Rotation timelines', ['Build a 48-minute timeline of 16 three-minute blocks, five players each, or generate one automatically.', 'Timelines and player minutes are linked: edit one and the other follows. Turn the timeline off to hand control back to the coach.', 'Garbage time, overtime and clutch minutes still go to the coach.']],
    ['imp', 'Usage and efficiency', ['Fixed: traded stars kept their usage but missed their shots for a year, then cut their volume the next. Shot volume now follows the target from game one.', 'Role comfort: shooting more than you are used to costs accuracy and adds turnovers. Players adapt over roughly 25-30 games.', 'Players on thin rosters inflate their volume and pay for it in efficiency.', 'Assists follow what a player averaged before, wherever he plays. Known limit: a star ball handler still creates a lot on his new team.']],
    ['imp', 'Trades', ['AI teams make far more trades during the season and offseason.', 'New trade deadline rush: a burst of deals around the league just before the deadline.']]
  ]}, {
  id: '1.3', tab: 'Patch 1.3', title: 'Patch 1.3: Usage Fix', sub: 'Stars keep their baseline numbers again.',
  secs: [
    ['imp', 'Usage system fix', ['Fixed: the usage system pulled stars and their teams below their baselines. The controller forced a player\'s real-world shot count, but the engine needs a different number of shots to score the same points, so scorers lost volume and points.', 'Auto usage now converts each player\'s past shot volume into the engine\'s terms. Scoring now stays on his baseline while Option 1/2/3, role comfort and adaptation still work.', 'Options and rotation timelines are coaching decisions: they move shots and minutes between players but are not meant to lower anyone\'s production on their own.']],
    ['imp', 'Season stability', ['The Strategy tab is unchanged. League-wide scoring and win totals were re-checked against usage off over four simulated seasons.']],
    ['new', '2K League roster', ['New default league: the 30 rosters from your 2K League Roster Database (316 players).', '2K letter grades were translated into GM Lab stat lines: grades set shot mix, shooting, passing, rebounding and defense; overall sets scoring volume and minutes.', 'Every player\'s displayed overall is his sheet overall mapped onto the GM Lab scale.', 'The sheet has no coaches, so every team shows a placeholder coach. It also has no nationalities, so Team World in the All-Star game is filled with the next-best players.']],
    ['imp', 'All-Star game', ['Fixed a crash: Team World was filled with only a few players when a league had too few internationals. It now always fields a full team.']]
  ]}, {
  id: '1.4', tab: 'Patch 1.4', title: 'Patch 1.4: True Time & Hardwood Wire', sub: 'Every game live, real 48-minute games, and a league wire fed straight from your save.',
  secs: [
    ['imp', 'Realism pass: baselines hold in GM Mode', ['Fixed the efficiency-and-volume boost in GM Mode. The usage system was still using shot multipliers from the old engine (up to +23% for some stars, plus a league-wide shot budget that pushed extra shots to the top options), which turned a 28 ppg scorer into a 39 ppg, 51% shooter. Targets are now each player\'s real baseline shots, and the budget is each team\'s own healthy volume; extra shots only flow to the options when a real shooter is injured.', 'Accuracy is now calibrated to each player\'s real FG% and 3P% (not to points), with a separate three-point correction, so players shoot their own percentages on their own volume.', 'Cold nights have a floor: a shooter who falls a few makes behind his expected total gets easier looks, so nobody goes 0-for-18. Hot and cold form now carries over several games (streaks) while season averages still land on baselines.', 'Injury minutes now go mostly to the bench instead of the stars.']],
    ['new', 'Commissioner Mode (GM Mode > Tools)', ['Run the league office. Call a lockout: all games, trades and signings stop, injured players heal, and you can simulate weeks or months of nothing. End it by resuming the season exactly where it stopped (calendar dates shift forward), or cancel the rest of the regular season and go straight to the play-in and playoffs from the standings as they stood.', 'Suspend any player for any number of games (served only when his team plays), turn on random league incidents, order trades between any two teams.', 'Injury sandbox: pick any injury from a catalog (or name your own), set exactly how many games he is out with presets from day-to-day to season-ending, or heal anyone instantly.', 'Put a player on the trading block for ANY team: the AI shops blocked players first, they sit out until the deadline, and the block clears when it passes. Rewrite any team\'s game plan: pace, threes, pick and roll, isolation, post-ups, transition, defensive scheme and rotation settings.', 'Spectator mode hands your team to the AI so you can simply watch the league unfold, with +1 week, +1 month and to-the-end-of-season sim buttons. The owner cannot fire you while you spectate. Everything is saved with the career.']],
    ['new', 'Report a bug', ['A Report a bug button (bottom-left on every screen and in Tools) downloads one .zip with your description, the last requests, server and browser errors and, if you tick it, your GM save, so a problem can be reproduced quickly. Nothing is uploaded.']],
    ['new', 'Play any game live', ['Scores now shows today\'s slate. Every game, not just your team\'s, has a Play live button, in the regular season and on the postseason schedule. Nowhere else.', 'While you play one game live, the rest of the slate plays on the same game clock. A scoreboard strip shows every score and flashes on scoring, with pop-ups for finals, clutch time, late lead changes and big runs.', 'If you play another game live, your own game is simulated in the background and counted normally.']],
    ['new', 'True Time', ['A new True Time switch in the Season bar and on the slate. With it on, days no longer run at the pace you pick: a game night plays on the wall clock, every game takes 48 real minutes (plus overtime), and play-by-play appears at the real minute and second.', 'Games tip off in waves like a real night, your game in the first wave. Start the game night, then jump into any game with Watch live: scoreboard, win probability, play-by-play, box score and the other games along the top.', 'Games are recorded the moment they finish, so standings and stats are identical to a normal sim. Skip night finishes every game at once.', 'In True Time you watch; coaching a game live is for normal mode.']],
    ['new', 'DailyDraft follows the clock', ['With True Time on you cannot draft a player, or take a win or first-basket pick, once his game has tipped off. Lineups and slips settle automatically when the night ends.', 'Player props switch from pregame lines to live lines the moment a game starts: the line, price and projection move with the score, minutes and what the player has already done.', 'DailyDraft now lives on Hardwood Wire (Season and GM mode both work there) and is out of the GM Mode menus.']],
    ['new', 'Courtside (new menu entry)', ['<b>A Real-style game center</b>, separate from Hardwood Wire. Every game has a live play-by-play feed worded the Real way: <b>22\' Lead-taking off-steal two</b>, <b>37\' Lead-taking bomb</b>. Each scoring play carries a rating for how much it moved the game.', 'Filters Live / Top / All / Scoring, reactions and comments on any play, a shot chart with the current shot blinking, momentum chart, team stats and a rated box score.', 'Polls (spread, top scorer, second half, Q4) pay karma; karma pays chips. Rankings by performance rating (7 days, 30 days, season) and standings.', 'Play cards moved into a Cards tab: packs, prestige, player cards, achievements. Shot distance is not tracked by the sim, so it is drawn at random by shot type and never changes results.']],
    ['new', 'Hardwood Wire', ['The Hardwood Wire site now runs from your game. Open it from Scores (Hardwood Wire link) or at /hw on the same address. No import: it reads your league, box scores and news directly, and updates as you sim.', 'Live scoreboard and ticker with real scores when True Time is on. Game pages with real-time play-by-play, box score, team stats, four factors, advanced player stats and a game-flow chart.', 'Odds page with spreads, moneylines and totals that move live. Best Props picks the best plays of the day, overs and unders, with the reasons behind each.', 'Advanced stats for every team and player (ORtg, DRtg, pace, TS%, USG%, WS, BPM, VORP, on/off) and on every player and team page.', 'DailyDraft is built into the site: props slips, first basket, game winners and the lineup contest.']],
    ['new', 'A real-length season', ['The regular season now runs from late October to mid-April, with the All-Star break and weekend in mid-February.', 'Schedules are rebuilt: back-to-backs are common (about a dozen a team) but never more than two nights in a row, and never on the second night of a 3-in-4. Existing saves keep their old schedule.']],
    ['imp', 'Shot diet fixes', ['Stars no longer take absurd volume. The engine now runs at your BBGM pace (about 103 possessions) instead of 99, and every player\'s shot count, three-point share and accuracy are calibrated to his baseline line, so nobody has to over-shoot to hit his points. Rotation players keep at least 40% FG and 30% from three on real volume, and nobody is baselined above 21.5 shots or 11.5 threes a game.']],
    ['new', 'Ask (Hardwood Wire)', ['A new Ask tab answers plain-English questions about your league: "who leads the league in assists", "Noel Fleming last 5 games", "most 30 point games", "Powell vs Parker", "Knicks vs Lakers", "best defense", "most points in a game". Answers come with a full table, and player and team names link to their pages.']],
    ['new', 'Save your league (Hardwood Wire)', ['A new Save tab on Hardwood Wire downloads your league as one text file: standings with net rating, league leaders, every player\'s averages and advanced stats, rosters, injuries, playoffs, transactions and box scores. Hand it to a friend, or upload it to ChatGPT or Claude and ask for a summary of your season.', 'Three sizes: Lite (small enough to paste into a chat), Stats only, and Everything with every box score. There is also a Copy text button and a ready-made prompt.']],
    ['new', 'Big-night doubleheaders', ['Opening night, Thanksgiving, Christmas, New Year\'s Day and MLK Day are now two-game days, a marquee doubleheader and nothing else. The NBA Cup is planned for a future update. New seasons only; existing saves keep their schedule.']],
    ['imp', 'Ratings and baselines from your BBGM save', ['Every player\'s baseline (minutes and per-game points, rebounds, assists, steals, blocks, turnovers and shooting) now comes from the 2027 BBGM per-game stats, weighted by games played with the old translated line as a prior for small samples. Ratings, tendencies and rotations were re-derived from those lines and the engine was recalibrated to reproduce them. Team records from the save were not used.']],
    ['imp', 'Under the hood', ['Every game in a night is a real simulation running at game speed, not a replay, so what you watch is what gets recorded.', 'Live games are not saved if you close the game mid-night; unfinished games of a night are lost on restart and the day is replayed.']]
  ]}];
const BADGE = {new: 'NEW', imp: 'IMPROVED', fix: 'FIXED', warn: 'KNOWN ISSUES'};
let MENU_SEL = 0, SCREEN = 'intro';

function $id(i) { return document.getElementById(i) }
function mount(id, cls, html) { let e = $id(id); if (!e) { e = document.createElement('div'); e.id = id; document.body.appendChild(e) } e.className = cls; e.innerHTML = html; return e }

/* ---------------- intro ---------------- */
function buildIntro() {
  let dots = ''; for (let i = 0; i < 26; i++) dots += `<i style="left:${Math.random() * 100}%;top:${50 + Math.random() * 50}%;animation-delay:${Math.random() * 7}s;animation-duration:${5 + Math.random() * 5}s"></i>`;
  mount('intro', 'screen', `<div class="intro-beams"></div>
    <svg class="intro-court" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice"><circle cx="800" cy="450" r="170"/><circle class="o" cx="800" cy="450" r="30"/><path d="M800 0V900M0 450H1600"/><rect x="40" y="40" width="1520" height="820" rx="10"/><path class="o" d="M40 300H300V600H40M1560 300H1300V600H1560"/><path d="M300 300A150 150 0 0 1 300 600M1300 300A150 150 0 0 0 1300 600"/></svg>
    <div class="intro-dots">${dots}</div>
    <div class="intro-center">${EMBLEM(150)}<div class="wordmark"><span class="w-gm">GM</span><span class="w-lab">LAB</span></div><div class="intro-line"></div>
      <div class="intro-tag">THE BASKETBALL FRONT OFFICE SIMULATOR</div>
      <div class="intro-beta"><span class="beta">Public Beta</span><span>ENDS NOV 21, 2026 · SUBJECT TO CHANGE</span></div></div>
    <div class="intro-load"><div class="lb"><i id="ldBar"></i></div><div class="lt" id="ldTxt">Loading league data</div></div>
    <div class="intro-press hide" id="introPress">PRESS ANY KEY</div>
    <div class="intro-foot">${VERSION} · ${BUILD}</div>`);
}
async function runIntro() {
  const bar = $id('ldBar'), txt = $id('ldTxt'), t0 = Date.now(); let step = 0;
  const steps = [['Loading league data', () => fetch('/api/teams').then(r => r.json()).then(t => { TEAMS = t })], ['Reading save slots', () => fetch('/api/gm/saves').then(r => r.json()).then(s => { window.GMSAVES = s })], ['Calibrating players', () => new Promise(r => setTimeout(r, 450))], ['Warming up the sim', () => new Promise(r => setTimeout(r, 450))]];
  for (const [t, f] of steps) { txt.textContent = t; try { await f() } catch (e) {} step++; bar.style.width = (step / steps.length * 100) + '%' }
  const wait = Math.max(0, 3300 - (Date.now() - t0)); await new Promise(r => setTimeout(r, wait));
  txt.textContent = 'Ready'; $id('introPress').classList.remove('hide');
  const go = () => { document.removeEventListener('keydown', go); $id('intro').removeEventListener('click', go); leaveIntro() };
  document.addEventListener('keydown', go); $id('intro').addEventListener('click', go);
}
function leaveIntro() { const i = $id('intro'); i.classList.add('out'); setTimeout(() => { i.classList.add('hide'); showMenu(true); if (!seenNotes()) openNotes() }, 520) }

/* ---------------- main menu ---------------- */
function betaLeft() { const d = Math.ceil((BETA_END - new Date()) / 864e5); return d }
async function buildMenu() {
  let items = MENU.map((m, i) => `<button class="mi ${m.hot ? 'hotitem' : ''}" data-i="${i}" style="animation-delay:${i * 70}ms">${ICONS[m.icon]}<span class="lb">${m.label}<small>${m.sub}</small></span>${m.badge ? `<span class="badge new">${m.badge}</span>` : ''}</button>`).join('');
  const bl = betaLeft(), cd = bl > 0 ? `<div class="pc">${bl} DAY${bl === 1 ? '' : 'S'} LEFT</div>` : '<div class="pc">BETA ENDED</div>';
  mount('menu', 'screen hide', `<div class="menu-bg"></div><div class="menu-watermark">GM LAB</div>
    <div class="menu-top">${LOGO}<div class="wordmark"><span class="w-gm">GM</span><span class="w-lab">LAB</span></div><span class="beta">Public Beta</span><div class="sp"></div><div class="clock" id="menuClock"></div></div>
    <div class="menu-body"><div><div class="menu-list" id="menuList">${items}</div><div class="menu-desc" id="menuDesc"></div></div>
    <div class="menu-side" id="menuSide"></div></div>
    <div class="menu-foot"><span class="tip" id="menuTip"></span><span>↑ ↓ Navigate</span><span>Enter Select</span><span>${VERSION}</span></div>`);
  $$('#menuList .mi').forEach(b => { b.onmouseenter = () => selMenu(+b.dataset.i); b.onclick = () => runMenu(MENU[+b.dataset.i].id) });
  await refreshMenuSide(cd); tickClock(); rotateTip();
}
async function refreshMenuSide(cd) {
  cd = cd || (betaLeft() > 0 ? `<div class="pc">${betaLeft()} DAY${betaLeft() === 1 ? '' : 'S'} LEFT</div>` : '<div class="pc">BETA ENDED</div>');
  let s = null; try { s = await fetch('/api/gm/saves').then(r => r.json()) } catch (e) {}
  const live = s && s.saves.filter(x => !x.empty && !x.broken).sort((a, b) => (b.saved || '').localeCompare(a.saved || ''))[0];
  const hero = live
    ? `<div class="mcard hero" style="--hc:${live.color}66"><div class="k">Continue your career</div><h4>${live.name}</h4><p>${live.season} · Season ${live.idx} of ${live.max} · ${live.titles} title${live.titles === 1 ? '' : 's'}</p><button class="pri" id="mcCont">Continue</button></div>`
    : `<div class="mcard hero"><div class="k">GM Mode</div><h4>Build a dynasty</h4><p>Pick any of the 30 teams and run the franchise for up to 80 seasons.</p><button class="pri" id="mcNew">Start a career</button></div>`;
  $id('menuSide').innerHTML = hero + `<div class="mcard"><div class="k">Public Beta</div><h4>Ends Nov 21, 2026</h4><p style="margin-bottom:8px">Subject to change.</p>${cd}</div>
    <div class="mcard"><div class="k">What's new</div><h4>${NOTES[0].title}</h4><ul><li>GM Mode with 80-season careers</li><li>Editable prospects, names and rosters</li><li>Franchise relocation</li><li>All-new look and DailyDraft app</li></ul><button id="mcNotes">Read the notes</button></div>`;
  const c = $id('mcCont'); if (c) c.onclick = () => runMenu('gm'); const n = $id('mcNew'); if (n) n.onclick = () => runMenu('gm'); $id('mcNotes').onclick = () => openNotes();
}
function selMenu(i) { MENU_SEL = (i + MENU.length) % MENU.length; $$('#menuList .mi').forEach((b, k) => b.classList.toggle('sel', k === MENU_SEL)); $id('menuDesc').textContent = MENU[MENU_SEL].desc }
function showMenu(anim) {
  SCREEN = 'menu'; $id('hud').classList.add('hide'); $id('app').classList.add('hide'); const m = $id('menu'); m.classList.remove('hide'); closeAllSheets();
  if (anim) { m.classList.remove('enter'); void m.offsetWidth; m.classList.add('enter') }
  selMenu(MENU_SEL); refreshMenuSide();
}
function runMenu(id) {
  if (id === 'notes') return openNotes(); if (id === 'mod') return openMod();
  if (id === 'play') return enterMode('play'); if (id === 'season') return enterMode('season');
  if (id === 'vault') return window.openVault(); if (id === 'gm') return enterMode('gm'); if (id === 'dd') return enterDD();
}
document.addEventListener('keydown', e => {
  if (SCREEN !== 'menu' || document.querySelector('.sheet')) return;
  if (e.key === 'ArrowDown') { selMenu(MENU_SEL + 1); e.preventDefault() } else if (e.key === 'ArrowUp') { selMenu(MENU_SEL - 1); e.preventDefault() } else if (e.key === 'Enter') runMenu(MENU[MENU_SEL].id);
});
function tickClock() { const c = $id('menuClock'); if (!c) return; const d = new Date(); c.textContent = d.toLocaleDateString(undefined, {weekday: 'short', month: 'short', day: 'numeric', year: 'numeric'}).toUpperCase() + '  ·  ' + d.toLocaleTimeString(undefined, {hour: '2-digit', minute: '2-digit'}); setTimeout(tickClock, 15000) }
let tipI = 0; function rotateTip() { const t = $id('menuTip'); if (!t) return; t.textContent = 'TIP: ' + TIPS[tipI++ % TIPS.length]; setTimeout(rotateTip, 6500) }

/* ---------------- modes ---------------- */
const NAVS = {
  play: [['new', 'New Game'], ['game', 'Game'], ['box', 'Box Score'], ['props', 'Props']],
  season: [['season', 'Season'], ['dd', 'DailyDraft']]
};
const MODE_TITLE = {play: ['Play Now', 'Exhibition'], season: ['Season', '2026-27'], gm: ['GM Mode', 'Career']};
function enterMode(m) {
  MODE = m; SCREEN = 'app'; $id('menu').classList.add('hide'); $id('hud').classList.remove('hide'); $id('app').classList.remove('hide');
  document.body.classList.toggle('gm', m === 'gm'); $id('hudMode').innerHTML = MODE_TITLE[m][0] + '<small>' + MODE_TITLE[m][1] + '</small>';
  $id('hudBank').classList.toggle('hide', m !== 'play'); $id('hudExtra').innerHTML = '';
  window.scrollTo(0, 0);
  if (m === 'gm') { if (window.gmOpen) gmOpen(); return }
  const nav = $id('subnav'); nav.innerHTML = NAVS[m].map(([v, l]) => `<button data-v="${v}">${l}</button>`).join('');
  $$('#subnav button').forEach(b => b.onclick = () => b.dataset.v === 'dd' ? enterDD(true) : show(b.dataset.v));
  show(m === 'play' ? 'new' : 'season');
}
async function enterDD(fromSeason) {
  if (!fromSeason) enterMode('season');
  const s = await fetch('/api/season/state').then(r => r.json());
  if (!s.active) { toast('Start a season first, then open DailyDraft.', 5000); return }
  window.openDailyDraft();
}
function toMenu() { showMenu(true) }

/* ---------------- patch notes + mod guide ---------------- */
function seenNotes() { try { return localStorage.getItem('gmlab.notes') === VERSION && localStorage.getItem('gmlab.notesAlways') !== '1' } catch (e) { return false } }
function closeAllSheets() { $$('.sheet').forEach(s => s.remove()) }
function openNotes(tab) {
  closeAllSheets(); let cur = tab || 0; let always = false; try { always = localStorage.getItem('gmlab.notesAlways') === '1' } catch (e) {}
  const sh = document.createElement('div'); sh.className = 'sheet'; document.body.appendChild(sh);
  const draw = () => {
    const n = NOTES[cur];
    sh.innerHTML = `<div class="panel"><div class="banner"><div class="k">UPDATE NOTES</div><h2>${n.title}</h2><p>${n.sub}</p></div>
      <div class="tabrow">${NOTES.map((x, i) => `<button data-i="${i}" class="${i === cur ? 'on' : ''}">${x.tab}</button>`).join('')}</div>
      <div class="scroll">${n.secs.map(([b, t, items]) => `<div class="sec"><span class="badge ${b}">${BADGE[b]}</span>${t}</div><ul>${items.map(i => `<li>${i}</li>`).join('')}</ul>`).join('')}</div>
      <div class="foot"><label><input type="checkbox" id="nAlways" ${always ? 'checked' : ''}> Show at every launch</label><span class="sp"></span><span class="muted">${VERSION} · ${BUILD}</span><button class="pri" id="nOk">Continue</button></div></div>`;
    sh.querySelectorAll('.tabrow button').forEach(b => b.onclick = () => { cur = +b.dataset.i; draw() });
    $id('nAlways').onchange = e => { try { localStorage.setItem('gmlab.notesAlways', e.target.checked ? '1' : '0') } catch (x) {} };
    $id('nOk').onclick = () => { try { localStorage.setItem('gmlab.notes', VERSION) } catch (x) {} sh.remove() };
  };
  draw();
}
function openMod() {
  closeAllSheets(); const sh = document.createElement('div'); sh.className = 'sheet'; document.body.appendChild(sh);
  sh.innerHTML = `<div class="panel"><div class="banner"><div class="k">MODDING</div><h2>How to mod GM Lab</h2><p>Every default team and player lives in one plain text file.</p></div>
    <div class="scroll"><div class="sec"><span class="badge imp">STEP 1</span>Open the file</div><ul><li>Open the game folder, then <code>data/league.json</code> in any text editor.</li><li><b>Close the game first</b> (stop the server), edit, save, then start it again.</li></ul>
    <div class="sec"><span class="badge imp">STEP 2</span>Edit teams and players</div><ul><li><code>teams</code> holds the 30 franchises: <code>name</code>, <code>city</code>, <code>nick</code>, <code>color</code>, <code>coach</code>, <code>starters</code>, <code>rotation</code> and the <code>players</code> list of player ids.</li><li><code>players</code> holds every player: <code>name</code>, <code>pos</code>, <code>age</code>, <code>ht</code> (inches), <code>wt</code>, <code>ovr</code>, <code>ratings</code> (0-99) and <code>tend</code> (shot tendencies).</li></ul>
<pre>"ATL_nasirtolbert": {
  "name": "Nasir Tolbert", "pos": "PG", "age": 22, "ht": 78, "wt": 200,
  "ratings": { "three": 84, "pass": 90, "spd": 72, ... },
  "tend": { "fga36": 22.2, "r3": 0.338, ... }, "tmin": 33 }</pre>
    <div class="sec"><span class="badge imp">OPTIONAL</span>Contracts and the cap (GM Mode)</div><ul><li>Add <code>"ctr": {"s": [35.0, 37.5, 40.0]}</code> to any player to set his salary in $ millions for each remaining year (first number = this season).</li><li>Add <code>"capcfg": {"base": 165.0, "growth": 0.03}</code> at the top level to change the starting cap and its yearly growth. Players without a contract get one generated from their rating.</li></ul>
    <div class="sec"><span class="badge warn">IMPORTANT</span>What the game does and does not change</div><ul><li>Play Now and Season always read <code>data/league.json</code>. They never write to it, so your edits are safe.</li><li>GM Mode copies the league into your save slot when you start a career. Edits made inside GM Mode (names, prospects, relocation) live in that save only.</li><li>To start a GM career from a different league file, use <b>GM Mode, New Career, Import a league file</b>.</li><li>Keep exactly 30 teams, and keep every id listed in a team's <code>players</code> present in <code>players</code>.</li></ul></div>
    <div class="foot"><span class="sp"></span><button class="pri" id="nOk">Got it</button></div></div>`;
  $id('nOk').onclick = () => sh.remove();
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') { const s = document.querySelector('.sheet'); if (s) s.remove() } });

/* ---------------- boot ---------------- */
function bootShell() {
  document.title = 'GM Lab';
  $id('hudHome').onclick = toMenu; $id('hudBack').onclick = toMenu;
  buildIntro(); buildMenu(); runIntro();
}
window.addEventListener('DOMContentLoaded', bootShell);

if (location.hash === '#vault') window.addEventListener('load', () => setTimeout(() => window.openVault(), 1500));
