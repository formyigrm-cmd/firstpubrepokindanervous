"""Play-by-play text generated from the simulated events (called at the moment each event is decided)."""
def pick(rng, xs): return xs[rng.randrange(len(xs))]

def bring_up(rng, h): return pick(rng, [f"{h} brings the ball up the floor.", f"{h} walks it up and calls the set.", f"{h} pushes the ball up against the pressure."])
def push(rng, h): return pick(rng, [f"{h} pushes it in transition!", f"{h} takes off up the floor on the break.", f"{h} ignites the fast break."])
def screen(rng, s, h): return pick(rng, [f"{s} sets a screen at the top of the key for {h}.", f"{s} comes up to screen for {h}.", f"{s} sets the high ball screen."])
def cov(rng, kind, d, h, s):
    return {'drop': f"{s}'s man drops into the paint; {h} sees space in the middle.", 'switch': f"They switch: {d} picks up {h}.",
            'hedge': f"{s}'s defender hedges hard on {h}.", 'blitz': f"They BLITZ {h} with two defenders!", 'under': f"{d} goes under the screen."}.get(kind, '')
def iso(rng, h, d): return pick(rng, [f"{h} clears out and isolates against {d}.", f"{h} sizes up {d} up top.", f"{d} is alone on {h} on the wing."])
def post(rng, p, d): return pick(rng, [f"{p} seals {d} deep on the block.", f"{p} backs {d} down in the post.", f"Entry pass to {p}, posting up {d}."])
def dho(rng, h, s): return pick(rng, [f"{h} hands it off to {s} on the wing.", f"Dribble hand-off from {h} to {s}."])
def offscr(rng, s, sh): return pick(rng, [f"{sh} curls off a screen from {s}.", f"{sh} sprints off the staggered screens."])
def swing(rng, p, q): return pick(rng, [f"{p} swings it to {q}.", f"{p} reverses the ball to {q}.", f"Quick ball movement: {p} finds {q}."])
def cut(rng, c, p): return pick(rng, [f"{c} cuts from the weak side as {p} dribbles.", f"{c} slips backdoor!"])
def reject(rng, h): return f"{h} rejects the screen and attacks the paint."
def kick(rng, p, q, where='corner'): return pick(rng, [f"{p} kicks it to {q} in the {where}.", f"{p} drives, collapses the defense and kicks out to {q}.", f"{p} finds {q} with a skip pass."])
def lob(rng, p, q): return pick(rng, [f"{p} throws it up top of the rim for {q}!", f"Pocket pass from {p} to {q} rolling to the rim."])

SHOT = {
 ('three', 'catch'): ["{s} rises for three", "{s} spots up and fires from deep", "{s} lets it fly from the wing"],
 ('three', 'pullup'): ["{s} pulls up from three", "{s} steps into a pull-up three"],
 ('three', 'stepback'): ["{s} steps back for three", "{s} creates space and launches a step-back three"],
 ('three', 'trans'): ["{s} pulls up for a transition three"], ('three', 'heave'): ["{s} heaves it from deep"], ('three', 'drive'): ["{s} pulls up from deep"],
 ('mid', 'pullup'): ["{s} pulls up from the elbow", "{s} rises for the midrange jumper", "{s} stops on a dime for the pull-up"],
 ('mid', 'catch'): ["{s} catches and shoots the midrange", "{s} knocks down... er, shoots the elbow jumper"],
 ('mid', 'fade'): ["{s} turns and fades away", "{s} shoots the turnaround jumper"], ('mid', 'floater'): ["{s} floats a runner over the big", "{s} lofts the floater"],
 ('mid', 'post'): ["{s} turns over his shoulder for the hook"], ('mid', 'drive'): ["{s} pulls up in the lane"], ('mid', 'stepback'): ["{s} steps back for the long two"],
 ('rim', 'drive'): ["{s} attacks the rim", "{s} drives and goes up strong", "{s} gets into the paint and finishes at the rim"],
 ('rim', 'dunk'): ["{s} rises for the dunk", "{s} throws it down"], ('rim', 'cut'): ["{s} cuts and gets a layup look", "{s} cuts to the rim"],
 ('rim', 'post'): ["{s} drop-steps and goes up", "{s} spins baseline and finishes"], ('rim', 'putback'): ["{s} goes up for the putback", "{s} tips it back up"],
 ('rim', 'trans'): ["{s} finishes at the rim in transition", "{s} goes up in transition"], ('rim', 'catch'): ["{s} catches and finishes at the rim"],
 ('rim', 'pullup'): ["{s} gets to the cup"], ('rim', 'stepback'): ["{s} gets to the cup"], ('rim', 'floater'): ["{s} floats it up"], ('rim', 'fade'): ["{s} goes up"],
 ('rim', 'heave'): ["{s} throws it up"], ('mid', 'trans'): ["{s} pulls up in transition"], ('mid', 'cut'): ["{s} pops a short jumper"], ('mid', 'dunk'): ["{s} shoots it"],
 ('mid', 'putback'): ["{s} puts it back up"], ('three', 'post'): ["{s} fires from deep"], ('three', 'cut'): ["{s} fires from deep"], ('three', 'dunk'): ["{s} fires from deep"],
 ('three', 'putback'): ["{s} fires from deep"], ('three', 'floater'): ["{s} fires from deep"], ('mid', 'heave'): ["{s} heaves it up"],
}
def shot(rng, zone, style, s):
    t = SHOT.get((zone, style)) or SHOT.get((zone, 'catch')) or ["{s} shoots"]
    return pick(rng, t).format(s=s)
def made(rng, zone, pts, ast=None):
    base = pick(rng, ["GOOD!", "It's good!", "Got it!", "BUCKET!", "Drains it!"])
    if zone == 'three': base = pick(rng, ["GOOD! Three!", "BANG! Three-pointer!", "Splash!", "From downtown... GOOD!"])
    return base + (f" ({ast} assists)" if ast else "")
def missed(rng, zone): return pick(rng, ["No good.", "Rims out.", "Off the iron.", "Short.", "Misses."])
def block(rng, b): return pick(rng, [f"BLOCKED by {b}!", f"{b} swats it away!", f"Rejected by {b}!"])
def reb(rng, r, off): return (f"{r} grabs the offensive rebound." if off else pick(rng, [f"{r} secures the defensive rebound.", f"{r} with the board."]))
