import math
import json, os
from model2 import players, RW, rolestat, FRAG_W, frag_z, TEAMS, EVNAME, ORDER, place_of, MODEL, FACE, LAYER
C = (76.982, 7.6033, 0.84696)
POS = {"Duelist": "DUEL", "Initiator": "INIT", "Sentinel": "SENTI", "Controller": "CTRL", "Flex": "FLEX"}
ROLE_OVERRIDE = {}
igl = json.load(open("igl.json")) if os.path.exists("igl.json") else {}
from model2 import NAME2TAG as _N2T
# IGLs are matched by team AND name, so a namesake on another team never picks up the credit
IGL_PAIRS = {(_N2T.get(k, k), n.lower()) for k, v in igl.items() if not k.startswith("_") and v for n in v}
IGLS = {n for _, n in IGL_PAIRS}
def is_igl(p): return (p["team"], p["ign"].lower()) in IGL_PAIRS

OVERPERF = json.load(open("team_overperf.json"))
import collections as _co
TEAM_MAPS = _co.Counter()
import stats3 as _s3
for _g in {(r["gid"], r["team"]) for r in _s3.rows}: TEAM_MAPS[_g[1]] += 1
IGL_K = 40   # maps; a few events of over/underperformance is partly luck
def igl_bonus(p):
    # base credit for shotcalling, plus credit for how far the team beat what its players' stats predicted,
    # shrunk by the number of maps the team played
    if not is_igl(p): return 0
    m = TEAM_MAPS.get(p["team"], 0)
    return max(0.05, min(0.25, 0.05 + 0.10 * OVERPERF.get(p["team"], 0) * m / (m + IGL_K)))
SCOUT = {}  # hand-set adjustments from the user's read of the scene
# ---- fixed scale, no calibration to particular players ----
# composite = 85% player (role-relative z, + IGL credit) + 15% team results (standardized),
# then the whole pool is centred at 77 with 8 OVR per standard deviation.
import statistics as _st
_pool = [q for q in players.values() if q["rounds"] >= 300]
_tmu = _st.mean(q["team_score"] for q in _pool); _tsd = _st.pstdev(q["team_score"] for q in _pool)
TEAM_W = 0.15   # team results share (0.25 tried 2026-12-02: lifted sub-1.0 carries like tkzin to 90, so kept at 0.15)
def _comp(zp, team_pts): return (1 - TEAM_W) * zp + TEAM_W * (team_pts - _tmu) / _tsd
_csd = _st.pstdev(_comp(q["zs"], q["team_score"]) for q in _pool)
_cmu = _st.mean(_comp(q["zs"], q["team_score"]) for q in _pool)
def ovr_from(zp, team_pts): return 77 + 8 * (_comp(zp, team_pts) - _cmu) / _csd
# Grand finals: how each player did in the three international grand finals (vlr match rating vs 1.00),
# 10 OVR per 1.00 of rating, capped at +-3 per final; the IGL also takes +1 for a win, -1 for a loss.
GF = json.load(open("gf.json")); GF_WIN = {"M1": "NS", "M2": "LEV", "CH": "LOUD"}
def gf_adj(p):
    t = 0.0
    for ev, rows in GF.items():
        for pid, ign, team, r in rows:
            if pid == p["pid"]:
                t += max(-3, min(3, (r - 1.0) * 10))
                if is_igl(p): t += 1 if team == GF_WIN[ev] else -1
    return round(t, 1)
ROLE_SHIFT = {}
# Soft ceiling (and floor) for regular cards: unchanged from 60 to 94, then each extra point counts for less,
# heading toward 98.45. Nobody can round past 98, and the gaps between top players shrink
# but don't disappear. Special cards (MVP, winners) still go to 99.
_KNEE, _ROOM = 92.0, 5.45   # regular cards top out at 97 (asymptote 97.45)
_FLOOR_KNEE = 50.0   # bend at the bottom: straight from 50 to 92
def soft(x):
    if x > _KNEE: return _KNEE + _ROOM * math.tanh((x - _KNEE) / _ROOM)
    if x < _FLOOR_KNEE: return _FLOOR_KNEE + 4.45 * math.tanh((x - _FLOOR_KNEE) / 4.45)
    return x

def base_ovr(p):
    z = p["zs"] + igl_bonus(p) + ROLE_SHIFT.get(p["natural_role"], 0)  # IGL work does not show in stats
    return round(soft(ovr_from(z, p["team_score"]) + SCOUT.get(p["ign"].lower(), 0)))
def tier_for(o): return "emerald" if o >= 90 else "diamond" if o >= 80 else "gold" if o >= 70 else "silver" if o >= 60 else "bronze"

# Face attributes are absolute: each one is the player's percentile among all VCT players
# (300+ rounds), mapped to 40-99. They no longer bend toward the OVR, so a 72 ENTRY means
# the same thing on every card. Special cards add a small boost on top.
# Face attributes: 71 = pool average, 13 points per standard deviation, then an S-curve
# (straight from 50 to 93, easing into 99 at the top and 40 at the bottom).
def _asoft(x):
    if x > 93: return 93 + 7 * math.tanh((x - 93) / 7)
    if x < 50: return 50 + 10 * math.tanh((x - 50) / 10)
    return x
def face(role, raw, ovr, igl_bonus=False, boost=0):
    return {k: max(40, min(99, round(_asoft(71 + 13 * (v - FACE.amu[k]) / FACE.asd[k] + boost)))) for k, v in raw.items()}

def r2(x, n=2): return None if x is None else round(x, n)

PLACE_PTS = {"1st": 10, "2nd": 7, "3rd": 5, "4th": 4}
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
RUN_PERF = _run_perf(); _PMU = _st.mean(RUN_PERF.values()); _PSD = _st.pstdev(RUN_PERF.values())
WIN_ROUNDS = _st.mean(sum(r["rounds"] for r in LAYER.by[p["pid"]] if r["ev"] == ev)
                      for ev, tag in WINNERS for p in players.values() if any(e["code"] == ev and e["team"] == tag for e in p["events"]))
def dominance_z(tag, ev): return (RUN_PERF[(tag, ev)] - _PMU) / _PSD

def event_ovr(p, ev):
    """Same OVR formula on this event's stats (shrunk toward his own season level) and team result.
    Winner cards: every winning run is treated as the same length, and the team part adds run dominance."""
    e = [x for x in p["events"] if x["code"] == ev][0]
    won = (e["placement"] or "").startswith("1st")
    _, _, z, _ = MODEL.event(p["pid"], ev, WIN_ROUNDS if won else None)
    pts = PLACE_PTS.get(e["placement"] or "", 2) + (dominance_z(e["team"], ev) * _tsd if won else 0)
    return ovr_from(z + igl_bonus(p) + ROLE_SHIFT.get(p["natural_role"], 0), pts)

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
    role = ROLE_OVERRIDE.get(p["ign"], p["role"])
    b = base_ovr(p)
    if ovr is None: ovr = b
    raw = p["raw_attrs"]; vlr = round(p["s"]["R"], 2); scope = "season"
    if ev:
        e = [x for x in p["events"] if x["code"] == ev][0]
        _, ea, _, _ = FACE.event(p["pid"], ev, WIN_ROUNDS)
        raw = {k: 0.75 * ea[k] + 0.25 * raw[k] for k in ea}   # same 75/25 event/season split as the OVR
        vlr = e["R"]; scope = "event"
    f = face(p["natural_role"], raw, ovr, boost=({"mvp": 6, "champions": 4, "masters": 3, "prime": 2}.get(kind, 0)))
    s = p["s"]
    return dict(
        id=f"{p['ign'].lower()}-{kind}", pid=p["pid"], ign=p["ign"], team=p["team"], team_full=p["team_full"], region=p["region"],
        nat=p["nat"], role=role, pos=POS[role], igl=is_igl(p), rookie=p["rookie"], provisional=p.get("provisional", False), titles=titles_of(p), dropped=p["dropped"], sub=p.get("sub", False), ovr=ovr, tier=(kind if kind not in ("base", "prime") else tier_for(ovr)), prime=(kind == "prime"),
        label=label, trophy=trophy, featured_event=EVNAME[ev] if ev else None, featured_code=ev, vlr=vlr, vlr_scope=scope, attrs=f,
        season=dict(R=r2(s["R"]), ACS=round(s["ACS"]), KD=r2(s["KD"]), KAST=round(s["KAST"]), ADR=r2(s["ADR"], 1), KPR=r2(s["KPR"]),
                    APR=r2(s["APR"]), FK=r2(s["FK"], 1), FD=r2(s["FD"], 1), CL=r2(s["CL"], 1), maps=p["maps"], rounds=p["rounds"]),
        events=[{k: v for k, v in e.items() if k != "agents"} | {"agents": e["agents"][:3]} for e in p["events"]],
        model=dict(role_z=round(p["zs"], 2), igl_bonus=round(ovr_from(p["zs"] + igl_bonus(p), p["team_score"]) - ovr_from(p["zs"], p["team_score"]), 1), scout_adj=SCOUT.get(p["ign"].lower(), 0), gf_adj=0, team_score=round(p["team_score"], 2), base_ovr=b),
    )

MVP_BONUS = 6
EVENT_W = 0.75   # a winner card is mostly about that event; at 0.75 every MVP earns 99 without a fixed number
P = {p["ign"].lower(): p for p in players.values()}
cards = []
SPECIAL = [("M1", "NS", "dambi", "Santiago", "masters"), ("M2", "LEV", "neon", "London", "masters"), ("CH", "LOUD", "erde", "Shanghai", "champions")]
for ev, tag, mvp, city, troph in SPECIAL:
    roster = [p for p in players.values() if any(e["code"] == ev and e["team"] == tag for e in p["events"])]
    for p in roster:
        boost = 5 if ev == "CH" else 3   # winning the event is the point of the card; placement is already inside event_ovr
        # special card = his regular card + event prestige + how much better he played at the event than over the
        # season (in OVR, at 0.75 weight) + how dominant the team's run was; then eases into the card type's cap
        _, _, z_ev, _ = MODEL.event(p["pid"], ev, WIN_ROUNDS)
        lift = 8 * (1 - TEAM_W) * (z_ev - MODEL.z[p["pid"]]) / _csd
        dom = 8 * TEAM_W * dominance_z(tag, ev) / _csd
        wov = base_ovr(p) + boost + 0.75 * lift + dom
        top = 99   # MVP 99; CHAMP and WINNER cards run 90-99
        R_ = top + 0.45 - 92
        ease = lambda x: 92 + R_ * math.tanh((x - 92) / R_) if x > 92 else x   # eases into the cap from 92 instead of cutting
        if p["ign"].lower() == mvp:
            # MVP = the same winner formula plus an MVP bonus, so the number is earned, not fixed at 99
            c = card(p, "mvp", ev, round(ease(wov + MVP_BONUS)), f"MVP · {'Champions' if ev == 'CH' else 'Masters'} {city}", troph)
            if mvp == "erde": c["attrs"]["CLUTCH"] = 99
        else:
            wov = max(90, round(ease(wov)))
            c = card(p, "champions" if ev == "CH" else "masters", ev, wov,
                     "Champions 2026 Winner" if ev == "CH" else f"Masters {city} Winner", troph)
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
    