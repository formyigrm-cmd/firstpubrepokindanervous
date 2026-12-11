"""Atlanta Hawks = the user's fictional 2026-27 roster (Nov 26 scouting report: Ivey, Knecht, Reese, Koehler, Cenac). Jeremiah Hayes was renamed Jeremiah Ivey at his request.
All players fictional except the real coaches Dusty May / Stephen Silas. Per-game stat lines are ESTIMATES derived from the scouting
reports (guesses sized to each role; none are published numbers)."""
def row(name, num, pos, ht, wt, age, status, mp, pts, trb, ast, stl, blk, tov, fg, fga, t3, t3a, ft, fta, g=12):
    return [name, num, pos, ht, str(wt), str(age), status, str(g), str(mp), str(pts), str(trb), str(ast), str(stl), str(blk), str(tov),
            str(fg), str(fga), str(t3), str(t3a), str(ft), str(fta)]
H = [
 ('Jeremiah Ivey',  row('Jeremiah Ivey','2','PG','6-6',215,22,'',33,22.4,5.4,8.2,1.2,.4,3.6,8.2,17.8,2.2,6.0,3.8,4.8), 'Cade Cunningham-style big lead guard (up from 200 to 215 lb); controls pace through patience, strength and change of pace; sneaky bounce; turnover-prone when forcing reads; wingspan 6-11'),
 ('Dalton Knecht',  row('Dalton Knecht','4','SG','6-4',215,25,'',30,17.5,3.6,2.4,.9,.3,1.5,6.0,13.2,3.2,7.8,2.3,2.8), 'Movement shooter off screens and relocation; secondary creator when no lead guard is on the floor; sneaky bounce, lob catcher; reads passing lanes, rarely fouls; wingspan 6-7'),
 ('Caleb Reese',    row('Caleb Reese','11','SF','6-6',218,21,'',29,9.8,4.5,2.0,1.8,.9,1.0,3.6,8.0,2.0,5.2,.6,.9), 'Catch-and-shoot, cutting complementary wing; exceptional perimeter defender across 1-4; limited ballhandling and self-creation; wingspan 7-1'),
 ('Nikolas Koehler',row('Nikolas Koehler','24','PF','6-9',235,20,'',28,13.1,6.2,1.8,1.2,1.1,1.7,4.8,8.6,1.3,3.4,2.2,3.2), 'Cooper Flagg/Scottie Barnes-hybrid defender-scorer; extreme athlete and finisher; catch-and-shoot only; versatile defender and helper rim protector; wingspan 7-3'),
 ('Chris Cenac Jr.',row('Chris Cenac Jr.','23','C','7-1',255,19,'',28,13.3,9.4,1.3,.6,1.8,1.8,5.0,8.4,.3,1.0,3.0,4.4), 'Jalen Duren-style power big with more length and athleticism; deep post position, screener, lob finisher, offensive glass; developing three; wingspan 7-7'),
 ('Trey McKinley',   row('Trey McKinley','10','PG','6-3',200,25,'',24,14.0,2.6,4.8,1.1,.2,2.2,5.1,11.6,2.0,5.4,1.8,2.2), 'Bench creator, Maxey-inspired toolkit with lower usage; secure with the ball; ball-pressure defensive pest'),
 ('Isaiah Foster Jr.', row('Isaiah Foster Jr.','0','SF','6-6',210,24,'',18,9.8,3.0,1.6,1.4,.3,1.1,3.4,7.6,1.5,3.7,1.5,2.1), 'Ja\'Kobe Walter-style low-usage two-way wing with advanced shot creation; explosive dunker; 7\'0" wingspan'),
 ('Jaylin Stewart',  row('Jaylin Stewart','5','SF','6-7',218,26,'',20,11.0,3.8,1.8,1.0,.4,1.4,4.2,9.0,1.0,2.8,1.6,2.2), 'Physical three-level scorer; strong mid-post game; lockdown defender; 6\'11" wingspan'),
 ('Jalen Kasongo',   row('Jalen Kasongo','24','PF','6-8',225,23,'',14,6.8,3.5,1.0,.8,.6,.9,2.5,5.2,.8,2.1,1.0,1.5), 'Explosive downhill attacker; elite transition finisher; guards 1-4'),
 ('Casey Woods',     row('Casey Woods','44','C','6-9',265,25,'',14,5.6,5.6,1.2,.6,1.9,.9,2.2,3.4,0,0,1.2,2.2), 'Physical paint anchor; disciplined elite rim protector; short-roll passer; lob/putback finisher'),
 ('Killian Hayes', row('Killian Hayes','6','PG','6-5',195,25,'',12,4.2,1.6,3.4,.6,.1,1.2,1.6,3.8,.4,1.4,.6,.8), 'Pass-first second-unit guard; vision, patient handle, pocket passes off the ball screen; inconsistent scorer; strong left-hand preference; length helps complementary defense; wingspan 6-11'),
 ('Drew Halvorsen',  row('Drew Halvorsen','15','SF','6-7',217,27,'',15,5.6,1.8,1.0,.4,.1,.5,1.8,4.4,1.6,3.9,.4,.5), 'Pure spot-up specialist; good passing instincts; limited, attention-prone defender'),
 ('Kameron Knox',    row('Kameron Knox','25','SF','6-8',220,19,'',14,4.6,2.8,1.1,1.2,.5,.8,1.7,4.0,.6,1.9,.6,.9), 'Carter Bryant-style athletic, high-effort perimeter stopper; limited creation and playmaking'),
 ('Terrence Stokes', row('Terrence Stokes','21','PF','6-10',220,23,'',12,3.4,2.6,.9,.6,.8,.5,1.3,2.6,.3,.9,.5,.8), 'Rangy multi-position defender (2-5); decent downhill creation; serviceable spot-up three; 7\'3" wingspan'),
 ('Trey Pollard',  row('Trey Pollard','13','SF','6-8',245,24,'',14,5.6,3.0,.8,.4,.2,.8,2.0,3.8,.6,1.7,1.0,1.4), 'Post Bully Sniper: catch-and-shoot threat with deep-seal post strength; physical rebounder; forceful driver; straightforward passer; wingspan 7-1'),
 ('Amere Brown',     row('Amere Brown','3','SG','5-9',165,22,'TW',0,0,0,0,0,0,0,0,0,0,0,0,0,g=0), 'Undersized three-level scoring guard; knockdown three, soft floater'),
 ('Tyler Stokes',    row('Tyler Stokes','7','SG','6-2',197,21,'TW',0,0,0,0,0,0,0,0,0,0,0,0,0,g=0), 'Developing athletic perimeter shot hunter; confident three-level scorer'),
 ('Jacari Fraser',   row('Jacari Fraser','32','SF','6-8',205,21,'TW',0,0,0,0,0,0,0,0,0,0,0,0,0,g=0), 'Developmental two-way wing; extreme athlete and defender; shooting/creation developing'),
]
HAWKS_PLAYERS = []
for n, r, bio in H:
    d = dict(name=n, row=r, bio=bio)
    if r[6] == 'TW': d['tw'] = True
    HAWKS_PLAYERS.append(d)
HAWKS_TEAM = dict(
 coach='Dusty May (asst. Stephen Silas)', record='6-6', pace=101.5,
 starters_names=['Jeremiah Ivey','Dalton Knecht','Caleb Reese','Nikolas Koehler','Chris Cenac Jr.'],
 rotation_names=['Jeremiah Ivey','Dalton Knecht','Caleb Reese','Nikolas Koehler','Chris Cenac Jr.','Trey McKinley','Jaylin Stewart','Isaiah Foster Jr.','Drew Halvorsen','Jalen Kasongo','Casey Woods','Killian Hayes','Kameron Knox','Terrence Stokes','Trey Pollard'],
 tmin={'Jeremiah Ivey':33,'Dalton Knecht':30,'Caleb Reese':29,'Nikolas Koehler':28,'Chris Cenac Jr.':28,'Trey McKinley':24,'Jaylin Stewart':20,'Isaiah Foster Jr.':18,'Drew Halvorsen':15,'Jalen Kasongo':14,'Casey Woods':14,'Killian Hayes':12,'Kameron Knox':12,'Terrence Stokes':10,'Trey Pollard':8},
 identity=dict(pace=101.5, trans=1.3, scheme='switch', three=.40, pnr=.34, iso=.10, post=.07, help=.55),
 coach_cfg=dict(depth=10, starter_cap=33, timeout_eager=.5, hack=False, clutch_pull=True),
 notes=['FICTIONAL ROSTER: your Hawks scouting report (Nov 26 2026 version: Ivey, Knecht, Reese, Koehler, Cenac). Coach Dusty May; asst. Stephen Silas.',
        'Stat lines are ESTIMATES built from the scouting-report profiles; ratings are hand-tuned from the written profiles.'])
HAWKS_RATING_OVERRIDES = {
 'Jeremiah Ivey': dict(creat=90, hand=86, pass_=88, pull=80, mid=82, three=74, fin=80, ft=82, perd=66, spd=62, str=72, vert=66, ath=68, stam=80, sec=58, clutch=80, drive=82, stl=62, blk=40),
 'Dalton Knecht': dict(three=90, catch=90, pull=76, mid=78, ft=84, creat=58, hand=62, pass_=60, fin=72, dunk=66, vert=78, ath=70, perd=60, stl=74, aware=82, fould=82, swt=62),
 'Caleb Reese': dict(ath=86, spd=78, vert=82, perd=95, swt=92, stl=86, blk=70, three=82, catch=86, pull=64, mid=66, ft=78, creat=42, hand=58, pass_=60, fin=76, str=72, aware=90, nav=86, drive=66),
 'Nikolas Koehler': dict(ath=94, spd=84, vert=92, fin=90, dunk=94, rimp=74, intd=70, perd=82, swt=84, blk=76, stl=72, three=72, catch=76, pull=40, mid=55, ft=70, creat=45, hand=52, pass_=56, str=82, orb=72, drb=70, drive=82),
 'Chris Cenac Jr.': dict(str=96, post=80, fin=92, dunk=94, rimp=88, intd=86, blk=80, orb=90, drb=80, ath=82, vert=86, spd=62, three=58, catch=56, mid=52, ft=62, pass_=52, perd=38, swt=30, fould=66, stl=40),
 'Killian Hayes': dict(pass_=88, hand=74, creat=70, pnr=78, three=52, pull=50, mid=56, fin=44, ath=40, spd=52, perd=62, stl=62, str=38, fould=40, sec=50),
 'Trey Pollard': dict(str=90, post=62, orb=70, drb=66, three=64, catch=68, fin=66, dunk=68, ath=58, spd=50, perd=60, swt=56, pass_=46, creat=30, drive=54),
 'Trey McKinley': dict(hand=88, creat=80, three=80, pull=82, pass_=76, pnr=82, fin=66, str=38, perd=66, stl=84, fould=50, sec=84, spd=88),
 'Isaiah Foster Jr.': dict(three=80, catch=82, stl=82, perd=78, nav=84, fin=80, creat=74, pull=72, drive=78, dunk=90, ath=88, vert=90, sec=60),
 'Jaylin Stewart': dict(perd=90, swt=76, str=84, post=76, mid=80, three=70, fin=84, creat=66, drive=74, ath=72, spd=60, fould=60, stl=70, ft=80),
 'Jalen Kasongo': dict(ath=92, spd=90, three=70, catch=74, fin=84, dunk=92, perd=84, swt=84, drive=76, creat=52, fould=56, orb=72, str=76),
 'Casey Woods': dict(rimp=95, intd=94, blk=88, fin=88, ft=40, fould=92, orb=88, drb=82, str=95, three=18, mid=28, swt=36, stl=60, ath=72, pass_=66),
 'Drew Halvorsen': dict(three=94, catch=95, perd=38, spd=45, ath=42, creat=30, fin=50, swt=35, pass_=66, aware=40),
 'Kameron Knox': dict(perd=94, stl=86, swt=94, three=66, creat=35, hand=45, pass_=32, fin=60, fould=40, orb=62, drb=66, ath=86, oaware=34),
 'Terrence Stokes': dict(ath=84, fin=76, three=52, blk=72, rimp=76, perd=76, swt=86, orb=72, drb=70, fould=44, creat=46, drive=64, stl=68),
 'Amere Brown': dict(three=84, pull=82, mid=80, creat=74, hand=80, pass_=66, ath=50, spd=72, fin=46, perd=40, str=20, vert=40, stl=56, ft=86),
 'Tyler Stokes': dict(three=78, pull=78, ath=84, perd=58, creat=62, str=36, hand=64, fin=68),
 'Jacari Fraser': dict(ath=96, vert=95, spd=88, perd=78, swt=80, three=45, creat=40, drive=70, fin=76, dunk=94, hand=48, stl=68),
}
