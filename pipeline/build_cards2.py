"""The 2026 cards: OVR, the six numbers and the 2026 MVP, CHAMP and WINNER cards.

OVR = 77 + 8 x the player's score (stats3: this season's line with opponents, leagues and agents taken out, starting from
his own last two years; 1.0 = one standard deviation among the 276 pros with 300+ rounds), +1 for in-game leaders, eased
into 97. Team results are not in it: placements predict who wins a map, not who plays better on it, and trophies have
their own cards."""
import json, math, os, collections as _co, statistics as _st
from model2 import players, TEAMS, EVNAME, ORDER, place_of, MODEL, FACE, LAYER, PAST, NAME2TAG as _N2T
import stats3 as _s3
POS = {"Duelist": "DUEL", "Initiator": "INIT", "Sentinel": "SENTI", "Controller": "CTRL", "Flex": "FLEX"}
igl = json.load(open("igl.json")) if os.path.exists("igl.json") else {}
# leaders are matched by team AND name, so a namesake on another team never picks up the credit
IGL_PAIRS = {(_N2T.get(k, k), n.lower()) for k, v in igl.items() if not k.startswith("_") and v for n in v}
def is_igl(p): return (p["team"], p["ign"].lower()) in IGL_PAIRS
IGL_OVR = 1              # calling a game costs a leader some of his own numbers. Flat: how far a team beat its players' numbers earlier says nothing about later
def igl_bonus(p): return IGL_OVR if p and is_igl(p) else 0
def ovr_from(z, leader=0): return 77 + 8 * z + leader

# Regular cards run from 60 to 97. Straight up to 92; above it each extra point counts for less, heading toward 97.45, so
# the gaps between top players shrink but don't disappear. Special cards (MVP, winners) go to 99.
FLOOR, _KNEE, _ROOM = 60, 92.0, 5.45
def soft(x): return _KNEE + _ROOM * math.tanh((x - _KNEE) / _ROOM) if x > _KNEE else x
def regular(z, leader=0):
    """The OVR printed on a season card."""
    return max(FLOOR, round(soft(ovr_from(z, leader))))

def base_ovr(p): return regular(p["zs"], igl_bonus(p))
_LINES = {f: {p: LAYER.agg(LAYER.by[p], f)[0] for p in MODEL.S} for f in ("_m", "_a", "_n")}
_AVG = {f: {k: _st.mean(_LINES[f][p][k] for p in MODEL.pool if _LINES[f][p][k] is not None) for k in _s3.SCORE} for f in _LINES}
def why(pid, leader=0):
    """How a season number comes about, in OVR points around the average pro's 77: what the season's stats alone would give,
    then what the opposition and the agents change (each step measured against the average pro's), how far a season of that
    length is pulled toward his league's average, what his own earlier seasons change (nothing when he has none), and the
    leader's point. The curve near the top and the rounding are left out; the page settles them."""
    if any(_LINES[f][pid][k] is None for f in _LINES for k in _s3.SCORE): return None
    p = players[pid]; alone = MODEL.shrink(*MODEL.raw[pid], MODEL.target(p["natural_role"], p["region"]))       # the same season without his past
    at = [ovr_from(MODEL.zscore({k: _LINES[f][pid][k] - _AVG[f][k] + MODEL.smu[k] for k in _s3.SCORE})) for f in ("_m", "_a", "_n")] + [ovr_from(MODEL.zscore(alone)), ovr_from(MODEL.z[pid])]
    return [round(float(x), 1) for x in (at[0] - 77, at[1] - at[0], at[2] - at[1], at[3] - at[2], at[4] - at[3], leader)]
def tier_for(o): return "emerald" if o >= 90 else "diamond" if o >= 80 else "gold" if o >= 70 else "silver" if o >= 60 else "bronze"

# Face attributes: 71 = pool average, 13 points per standard deviation, then an S-curve
# (straight from 50 to 93, easing into 99 at the top and 40 at the bottom).
def _asoft(x):
    if x > 93: return 93 + 7 * math.tanh((x - 93) / 7)
    if x < 50: return 50 + 10 * math.tanh((x - 50) / 10)
    return x
def face(role, raw, ovr, boost=0):
    return {k: max(40, min(99, round(_asoft(71 + 13 * (v - FACE.amu[k]) / FACE.asd[k] + boost)))) for k, v in raw.items()}
EVENT_BOOST = 6          # on every card of an event. ICON, MVP, CHAMP and WINNER of one event are the same matches, so they show the same six numbers
def event_raw(event, season): return {k: 0.75 * event[k] + 0.25 * season[k] for k in event}      # three quarters the event, one quarter the season, like the OVR

def r2(x, n=2): return None if x is None else round(x, n)

# ---- winner-card context: equal pull for every winning run, plus how dominant the run was ----
WINNERS = [("M1", "NS"), ("M2", "LEV"), ("CH", "LOUD")]
def _run_perf():
    """Performance rating of every team at each international: avg opponent Elo + 400*log10(rounds won / rounds lost)."""
    out = {}
    for ev in ("M1", "M2", "CH"):
        agg = _co.defaultdict(lambda: [0, 0, []]); seen = set()
        for r in _s3.rows:
            if r["ev"] != ev or (r["gid"], r["team"]) in seen: continue
            seen.add((r["gid"], r["team"])); a = agg[r["team"]]; a[0] += r["won"]; a[1] += r["lost"]; a[2].append(r["_oppelo"])
        for t, (w, l, o) in agg.items(): out[(t, ev)] = _st.mean(o) + 400 * math.log10(w / l)
    return out
RUN_PERF = _run_perf(); _PMU = {ev: _st.mean(v for (t, e), v in RUN_PERF.items() if e == ev) for ev in ("M1", "M2", "CH")}
_PSD = math.sqrt(_st.mean((v - _PMU[ev]) ** 2 for (t, ev), v in RUN_PERF.items()))       # how far apart the teams at one event are
WIN_ROUNDS = _st.mean(sum(r["rounds"] for r in LAYER.by[p["pid"]] if r["ev"] == ev)
                      for ev, tag in WINNERS for p in players.values() if any(e["code"] == ev and e["team"] == tag for e in p["events"]))
def event_face(pid, ev):
    """The six numbers of a player's event in 2026, for every card he has from it."""
    p = players[pid]; won = any(e["code"] == ev and (ev, e["team"]) in WINNERS for e in p["events"])
    return face(p["natural_role"], event_raw(FACE.event(pid, ev, WIN_ROUNDS if won else None)[1], p["raw_attrs"]), None, EVENT_BOOST)
def dominance_z(tag, ev): return (RUN_PERF[(tag, ev)] - _PMU[ev]) / _PSD      # next to the other teams at that event
DOM_OVR, LIFT_W = 1.2, 0.75      # winner cards: points per SD of run dominance; how much of the gap between event and season form counts

KIND = {"KO": "kickoff", "S1": "stage", "S2": "stage", "M1": "masters", "M2": "masters", "CH": "champions"}
def titles_of(p):
    out = []
    for e in p["events"]:
        if (e["placement"] or "").startswith("1st"):
            reg = TEAMS[e["team"]][1]
            name = {"KO": f"{reg} Kickoff", "S1": f"{reg} Stage 1", "S2": f"{reg} Stage 2", "M1": "Masters Santiago",
                    "M2": "Masters London", "CH": "Champions Shanghai"}[e["code"]]
            out.append(dict(code=e["code"], kind=KIND[e["code"]], name=name, team=e["team"]))
    return out

def card(p, kind="base", ev=None, ovr=None, label=None, trophy=None):
    role = p["role"]
    b = base_ovr(p)
    if ovr is None: ovr = b
    if ev: vlr, scope, f = next(x["R"] for x in p["events"] if x["code"] == ev), "event", event_face(p["pid"], ev)
    else: vlr, scope, f = round(p["s"]["R"], 2), "season", face(p["natural_role"], p["raw_attrs"], ovr)
    s = p["s"]
    return dict(
        id=f"{p['ign'].lower()}-{kind}", pid=p["pid"], ign=p["ign"], team=p["team"], team_full=p["team_full"], region=p["region"],
        nat=p["nat"], role=role, pos=POS[role], igl=is_igl(p), rookie=p["rookie"], provisional=p.get("provisional", False), titles=titles_of(p), dropped=p["dropped"], sub=p.get("sub", False), ovr=ovr, tier=(kind if kind not in ("base", "prime") else tier_for(ovr)), prime=(kind == "prime"),
        label=label, trophy=trophy, featured_event=EVNAME[ev] if ev else None, featured_code=ev, vlr=vlr, vlr_scope=scope, attrs=f,
        season=dict(R=r2(s["R"]), ACS=round(s["ACS"]), KD=r2(s["KD"]), KAST=round(s["KAST"]), ADR=r2(s["ADR"], 1), KPR=r2(s["KPR"]),
                    APR=r2(s["APR"]), FK=r2(s["FK"], 1), FD=r2(s["FD"], 1), CL=r2(s["CL"], 1), maps=p["maps"], rounds=p["rounds"]),
        events=[{k: v for k, v in e.items() if k != "agents"} | {"agents": e["agents"][:3]} for e in p["events"]],
        model=dict(role_z=round(p["zs"], 2), base_ovr=b, why=why(p["pid"], igl_bonus(p)) if p["pid"] in MODEL.S else None),
    )

MVP_BONUS = 6            # an MVP card is always 99; what the MVP adds to the winner formula is at least this
P = {p["ign"].lower(): p for p in players.values()}
cards = []
SPECIAL = [("M1", "NS", "dambi", "Santiago", "masters"), ("M2", "LEV", "neon", "London", "masters"), ("CH", "LOUD", "erde", "Shanghai", "champions")]
for ev, tag, mvp, city, troph in SPECIAL:
    roster = [p for p in players.values() if any(e["code"] == ev and e["team"] == tag for e in p["events"])]
    for p in roster:
        boost = 5 if ev == "CH" else 3   # winning the event is the point of the card
        # special card = his regular card + event prestige + how much better he played at the event than over the
        # season (in OVR, at 0.75 weight) + how dominant the team's run was; then eases into the card type's cap
        _, _, z_ev, _ = MODEL.event(p["pid"], ev, WIN_ROUNDS)
        lift, dom = LIFT_W * 8 * (z_ev - MODEL.z[p["pid"]]), DOM_OVR * dominance_z(tag, ev)
        wov = base_ovr(p) + boost + lift + dom
        top = 99   # MVP 99; CHAMP and WINNER cards run 90-99
        R_ = top + 0.45 - 92
        ease = lambda x: 92 + R_ * math.tanh((x - 92) / R_) if x > 92 else x   # eases into the cap from 92 instead of cutting
        if p["ign"].lower() == mvp:
            c = card(p, "mvp", ev, 99, f"MVP · {'Champions' if ev == 'CH' else city} '26", troph)
        else:
            wov = max(90, round(ease(wov)))
            c = card(p, "champions" if ev == "CH" else "masters", ev, wov,
                     "Champions '26 Winner" if ev == "CH" else f"Masters {city} '26 Winner", troph)
        c["model"]["why"] = [base_ovr(p), boost, round(float(lift), 1), round(float(dom), 1), max(MVP_BONUS, round(99 - wov)) if p["ign"].lower() == mvp else 0]      # his season card, the title, his form at the event, the team's run, the MVP
        cards.append(c)
# PRIME (made in primes.py): the player's best VCT year, shown as his card with upgraded numbers. The year score is
# eased hard into a cap of 94 (97 if the season card is 90+, 98 for a 97), floored at season + 2 before easing and
# always at least +1 over the season card. These two curve helpers are shared with primes.py.
PRIME_FLOOR_LIFT = 2
def prime_cap(b): return 94 if b < 90 else 97 if b < 97 else 98
def prime_ease(x, b):
    cap = prime_cap(b); knee = cap - 6; R = cap + 0.45 - knee
    return knee + R * math.tanh((x - knee) / R) if x > knee else x
for p in players.values():
    cards.append(card(p))

# team meta (region, placements per event)
teams = {}
for tag, (full, region) in TEAMS.items():
    res = {}
    for ev in ORDER:
        played = any(e["code"] == ev and e["team"] == tag for p in players.values() for e in p["events"])
        res[EVNAME[ev]] = (place_of(ev, region, tag) or "Group stage") if played else None
    teams[tag] = dict(tag=tag, name=full, region=region, results=res)

if __name__ == "__main__":
    json.dump(dict(cards=cards, teams=teams, event_order=[EVNAME[e] for e in ORDER]), open("cards2.json", "w"), ensure_ascii=False)
    import collections
    print(len(cards), collections.Counter(c["tier"] for c in cards))
    for c in cards:
        if c["ign"].lower() in ("brawk", "blowz", "marteen", "davih", "jitboys", "lukxo", "erde", "neon", "dambi"):
            print(c["id"], c["ovr"], c["tier"], c["pos"], c["attrs"])
    