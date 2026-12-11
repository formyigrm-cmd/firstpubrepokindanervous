# Raw research file schema (one JSON file per team: data/raw/<ABBR>.json)
{
 "abbr":"BOS","name":"Boston Celtics","coach":"Name","as_of":"2026-11-12",
 "record_2627":"W-L or null",
 "team_2526":{"pace":null,"ortg":null,"drtg":null,"wins":null,"losses":null},
 "sources":["urls used"],
 "uncertain":["free-text list of anything you could not verify"],
 "players":[
  {"name":"Full Name","num":"0","pos":"PG|SG|SF|PF|C","ht_in":78,"wt":205,"age":27,
   "status":"active|two-way|injured: <injury, expected return>|out for season|unsigned",
   "gs_2627":null,"g_2627":null,"mpg_2627":null,"pts_2627":null,
   "base_season":"2025-26|2024-25|college|intl|g-league|career",
   "g":0,"mpg":0.0,"pts":0.0,"reb":0.0,"orb":0.0,"drb":0.0,"ast":0.0,"stl":0.0,"blk":0.0,"tov":0.0,"pf":0.0,
   "fgm":0.0,"fga":0.0,"fg3m":0.0,"fg3a":0.0,"ftm":0.0,"fta":0.0,
   "usg":null,"notes":"rookie/acquired via trade etc."}
 ]
}
All stats are PER GAME (not totals, not per-36). Use null for unknown; NEVER invent numbers.
