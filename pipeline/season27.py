"""Folds 2027 matches into the live cards. 2026 is the starting point; 2027 takes over as maps are played.

For every 2027 map row (maprows27.json, from scrape27.py) the model of 2026 (stats3) takes out:
  - the opposition: the league faced (2026 strength) and the line-up faced, from its five players' own scores. Teams changed
    a lot between the seasons, so last year's team effects are not used,
  - the agent played (an agent that was not in the 2026 pool counts as average).
Then per player:
  S = 2027 line pulled toward the player's 2026 line, which counts as 2 x each stat's evidence (first-year players: toward
  the league's average with 1 x), and the 2026 score on S. The scale, the curve, the leader's point and the face numbers are
  the 2026 ones. A player with no 2027 maps keeps his card exactly. Writes season_update.json for build_live.py."""
import json, os, re, math, collections, datetime
import numpy as np
import stats3, evtop
from stats3 import per_map, STATS, LEAGUE_ELO, ELO_K, INTL
from model2 import LAYER, MODEL, FACE, players as P26, ROLE, RW, TEAMS as TEAMS26, NAME2TAG as N2T26
import build_cards2 as b

HERE = os.path.dirname(os.path.abspath(__file__))
def load(f, d):
    try: return json.load(open(os.path.join(HERE, f), encoding="utf-8"))
    except (OSError, ValueError): return d
PRIOR_MULT = 2.0           # the 2026 line counts as 2 x k rounds of evidence (what is left of a player's edge a year later: 0.7, stats3.CARRY)
MIN_RATE_ROUNDS = 100      # a first-year player gets rated after 100 rounds (about 4-5 maps)
W = {"KO": 1.0, "S1": 1.5, "S2": 2.0, "M1": 3.0, "M2": 3.5, "CH": 4.0}
EVNAME = {"KO": "Kickoff", "S1": "Stage 1", "S2": "Stage 2", "CH": "Champions"}
POS = {"Duelist": "DUEL", "Initiator": "INIT", "Sentinel": "SENTI", "Controller": "CTRL", "Flex": "FLEX"}

rows = load("maprows27.json", [])
places = load("places27.json", {})
scr = load("scrape27_state.json", {"events": {}})
c27 = load("cards2027.json", {"cards": [], "teams": []})
today = datetime.date.today().isoformat()

def done(out):
    json.dump(out, open(os.path.join(HERE, "season_update.json"), "w", encoding="utf-8"), ensure_ascii=False)

if not rows:
    done(dict(season="2027", updated=None, maps=0, cards={}, primes={}, new_cards=[], events=[]))
    print("no 2027 maps yet: cards stay on their 2026 numbers"); raise SystemExit

# ---------- 1. Elo through 2027, from the end-of-2026 values ----------
team_reg = {}
for r in rows:
    if r["region"] in LEAGUE_ELO: team_reg[r["team"]] = r["region"]
def start_elo(t):
    if t in LAYER.elo: return LAYER.elo[t]
    return LEAGUE_ELO.get(team_reg.get(t) or (TEAMS26.get(t) or (None, None))[1], 1450)
elo = {}
maps = {}
for r in rows:
    g = maps.setdefault(r["gid"], dict(date=r["date"], teams={}))
    g["teams"][r["team"]] = r["won"]
for g in sorted(maps.values(), key=lambda g: (g["date"], str(g))):
    if len(g["teams"]) != 2: continue
    (a, wa), (c, wc) = g["teams"].items()
    for t in (a, c): elo.setdefault(t, start_elo(t))
    ea = 1 / (1 + 10 ** ((elo[c] - elo[a]) / 400)); sa = 1.0 if wa > wc else 0.0
    elo[a] += ELO_K * (sa - ea); elo[c] -= ELO_K * (sa - ea)

# ---------- 2. what the opposition and the agent were worth on every map ----------
cards27 = {str(c["pid"]): c for c in c27["cards"]}
def edge(pid):
    """A player's rating next to his league's average: how much harder he makes a line-up to play against."""
    p = P26.get(pid)
    if p and pid in MODEL.S: return MODEL.S[pid]["R"] - MODEL.target(p["natural_role"], p["region"])["R"]
    c = cards27.get(pid) or {}; z = (c.get("model") or {}).get("role_z")
    return 0.0 if z is None else z * MODEL.psd * MODEL.ssd["R"] - (MODEL.target(None, c.get("region"))["R"] - MODEL.smu["R"])
side = collections.defaultdict(list)
for r in rows: side[(r["gid"], r["team"])].append(str(r["pid"]))
def league_of(tag, reg): return team_reg.get(tag) or (TEAMS26.get(tag) or (None, None))[1] or (reg if reg in LEAGUE_ELO else "Americas")
for r in rows:
    r["_m"] = per_map(r); r["_oppelo"] = elo.get(r["opp"], start_elo(r["opp"])); r["_lg"], r["_olg"] = league_of(r["team"], r["region"]), league_of(r["opp"], r["region"])
    r["_w"] = r["rounds"] * (INTL if r["ev"] in ("M1", "M2", "CH") else 1.0)
    five = side[(r["gid"], r["opp"])]; e = sum(edge(q) for q in five) / len(five) if five else 0.0
    LAYER.adjust(r, {s: LAYER.faced(s, r["_olg"]) + LAYER.lineup[s] * e for s in STATS})

# ---------- 3. team results: shown on the cards, not part of a rating ----------
NAME2TAG = dict(N2T26)
for t in c27["teams"]: NAME2TAG[t["name"]] = t["tag"]
team_ev = collections.defaultdict(dict)      # tag -> {ev code: placement}
for key, lst in places.items():
    ev, reg = key.split("-", 1)
    for p, tid, name in lst:
        tag = NAME2TAG.get(name)
        if tag: team_ev[tag][ev] = p

# ---------- 4. players ----------
by = collections.defaultdict(list)
for r in rows: by[str(r["pid"])].append(r)
def role_from(rs):
    rc = collections.Counter()
    for r in rs:
        a = r["agent"]
        if a == "chamber": rc["Duelist"] += r["rounds"] * .5; rc["Sentinel"] += r["rounds"] * .5
        elif ROLE.get(a) in RW: rc[ROLE[a]] += r["rounds"]
    if not rc: return "Flex"
    top, sh = rc.most_common(1)[0]
    return top if sh / sum(rc.values()) >= 0.6 else "Flex"
def wavg(rs, f):
    v = [(f(r), r["rounds"]) for r in rs if f(r) is not None]; t = sum(w for _, w in v)
    return sum(x * w for x, w in v) / t if t else None

out_cards, new_cards = {}, []
for pid, rs in by.items():
    rs.sort(key=lambda r: (r["date"], r["gid"]))
    rounds = sum(r["rounds"] for r in rs)
    p = P26.get(pid); base = cards27.get(pid)
    role = (p or {}).get("natural_role") or (base or {}).get("role") or role_from(rs)
    if role not in RW: role = role_from(rs)
    stN, nN = LAYER.agg(rs, "_n"); stA, nA = LAYER.agg(rs, "_a")
    if p and pid in MODEL.S:
        S = MODEL.shrink(stN, {k: v / PRIOR_MULT for k, v in nN.items()}, MODEL.S[pid])
        SF = FACE.shrink(stA, {k: v / PRIOR_MULT for k, v in nA.items()}, FACE.S[pid])
    else:
        if rounds < MIN_RATE_ROUNDS and (base is None or base.get("unrated")):
            continue                                   # too few 2027 rounds to rate a newcomer yet
        lg = rs[-1]["_lg"]; S = MODEL.shrink(stN, nN, MODEL.target(role, lg)); SF = FACE.shrink(stA, nA, FACE.target(role, lg))
    z = MODEL.zscore(S); AF = FACE.attrs(SF, role)
    tag = rs[-1]["team"]                                 # the team he played for most recently
    leader = b.IGL_OVR if (p and b.is_igl(p)) or (base and base.get("igl")) else 0
    ovr = round(b.soft(b.ovr_from(z, leader)))
    attrs = b.face(role, AF, ovr)
    evs = []
    for ev in sorted({r["ev"] for r in rs}, key=lambda e: list(W).index(e)):
        er = [r for r in rs if r["ev"] == ev]; t = er[-1]["team"]; reg = er[-1]["region"]
        ename = next((e["name"] for e in scr.get("events", {}).values() if e["ev"] == ev and (e["region"] == reg)), EVNAME.get(ev, ev))
        rr = sum(r["rounds"] for r in er)
        evs.append(dict(code=ev, event=f"{ename} '27", team=t, placement=team_ev.get(t, {}).get(ev), maps=len({r["gid"] for r in er}), rounds=int(rr),
                        R=round(wavg(er, lambda r: r["R"]), 2), ACS=round(wavg(er, lambda r: r["ACS"]) or 0), KD=round(sum(r["K"] for r in er) / max(1, sum(r["D"] for r in er)), 2),
                        KAST=round(wavg(er, lambda r: r["KAST"]) or 0), ADR=round(wavg(er, lambda r: r["ADR"]) or 0, 1),
                        KPR=round(sum(r["K"] for r in er) / rr, 2), APR=round(sum(r["A"] or 0 for r in er) / rr, 2),
                        FK=round(sum(r["FK"] or 0 for r in er) / rr * 100, 1), FD=round(sum(r["FD"] or 0 for r in er) / rr * 100, 1),
                        HS=round(wavg(er, lambda r: r["HS"]) or 0), CL=None, clw=None, cla=None, agents=[[a, round(100 * n / len(er))] for a, n in collections.Counter(r["agent"] for r in er).most_common(3)]))
    R27 = wavg(rs, lambda r: r["R"])
    upd = dict(ovr=ovr, tier=b.tier_for(ovr), attrs=attrs, unrated=False, role=role, pos=POS[role],
               vlr=round(R27, 2) if rounds >= MIN_RATE_ROUNDS or not base or base.get("unrated") else (base or {}).get("vlr"),
               vlr_scope="2027 season" if rounds >= MIN_RATE_ROUNDS else (base or {}).get("vlr_scope", "season"),
               scope_label=f"2027 so far ({len({r['gid'] for r in rs})} maps), 2026 as the starting point" if p else f"2027 so far ({len({r['gid'] for r in rs})} maps)",
               provisional=(rounds + (p["rounds"] if p else 0)) < stats3.POOL_MIN,
               season27=dict(R=round(R27, 2), maps=len({r["gid"] for r in rs}), rounds=int(rounds)),
               events=evs + [e for e in ((base or {}).get("events") or []) if "'27" not in str(e.get("event"))][-4:],
               model=dict((base or {}).get("model") or {}, role_z=round(z, 2), base_ovr=ovr, why=None, was=(base or {}).get("ovr"), rounds27=int(rounds)))
    if base:
        if tag != base.get("team") and tag in {t["tag"] for t in c27["teams"]}:
            t = next(t for t in c27["teams"] if t["tag"] == tag)
            upd.update(team=tag, team_full=t["name"], region=t["region"], moved_from=base.get("team"), free_agent=False)
        out_cards[pid] = upd
    else:   # a player who wasn't on any announced roster
        t = next((t for t in c27["teams"] if t["tag"] == tag), None)
        if not t: continue
        new_cards.append(dict(upd, pid=pid, ign=rs[-1]["ign"], nat=rs[-1].get("nat"), team=tag, team_full=t["name"], region=t["region"],
                              igl=False, rookie=pid not in P26, dropped=False, sub=False, rumored=False, moved_from=None, titles=[], label=None,
                              trophy=None, real=None))

# ---------- 5. 2027 Masters and Champions: MVP, CHAMP and WINNER cards (same formula as 2026) ----------
# Special = season OVR + boost (Champions 5, Masters 3) + 0.75 x lift (event z vs season z, every winning run counted as
# the same length) + run dominance; eased into 99, CHAMP/WINNER at least 90. MVP: the official MVP once it's entered in
# mvp27.json ({"<event slug>": "<player>"}); until then the winner with the best event score, marked as a formula pick.
import unicodedata
slugify = lambda s: re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())
mvp27 = load("mvp27.json", {})
season_z = {}
def player_S(pid, rs, role):
    stN, nN = LAYER.agg(rs, "_n"); stA, nA = LAYER.agg(rs, "_a")
    if pid in MODEL.S:
        return MODEL.shrink(stN, {k: v / PRIOR_MULT for k, v in nN.items()}, MODEL.S[pid]), FACE.shrink(stA, {k: v / PRIOR_MULT for k, v in nA.items()}, FACE.S[pid])
    lg = rs[-1]["_lg"]; return MODEL.shrink(stN, nN, MODEL.target(role, lg)), FACE.shrink(stA, nA, FACE.target(role, lg))
def run_perf(ev):
    agg = collections.defaultdict(lambda: [0, 0, []]); seen = set()
    for r in rows:
        if r["ev"] != ev or (r["gid"], r["team"]) in seen: continue
        seen.add((r["gid"], r["team"])); a = agg[r["team"]]; a[0] += r["won"]; a[1] += r["lost"]; a[2].append(r["_oppelo"])
    return {t: sum(o) / len(o) + 400 * math.log10(max(w, 1) / max(l, 1)) for t, (w, l, o) in agg.items() if o}
def ease99(x):
    R = 99 + 0.45 - 92
    return 92 + R * math.tanh((x - 92) / R) if x > 92 else x
specials, done_ev = [], set()
for e in sorted(scr.get("events", {}).values(), key=lambda e: e["eid"]):
    if e["ev"] not in ("M1", "M2", "CH") or e["ev"] in done_ev: continue
    lst = places.get(f"{e['ev']}-Intl") or []
    first = next((name for p_, tid, name in lst if p_.startswith("1")), None)
    tag = NAME2TAG.get(first) if first else None
    if not tag: continue                                       # not finished yet
    champ = e["ev"] == "CH"; slug = slugify(e["name"] + (" 2027" if not e["name"].endswith("2027") else ""))
    name = e["name"] if e["name"].endswith("2027") else e["name"] + " 2027"
    perf = run_perf(e["ev"]); vals = list(perf.values())
    mu = sum(vals) / len(vals); sd = (sum((v - mu) ** 2 for v in vals) / len(vals)) ** .5 or 1
    dom = b.DOM_OVR * (perf.get(tag, mu) - mu) / sd
    roster = []
    for pid, rs in by.items():
        er = [r for r in rs if r["ev"] == e["ev"] and r["team"] == tag]
        if len({r["gid"] for r in er}) < 3: continue
        p = P26.get(pid); base = cards27.get(pid) or {}
        role = (p or {}).get("natural_role") or base.get("role") or role_from(rs)
        if role not in RW: role = role_from(rs)
        S, SF = player_S(pid, rs, role)
        z_s = MODEL.zscore(S)
        stN, nN = LAYER.agg(er, "_n"); stA, nA = LAYER.agg(er, "_a")
        scale = b.WIN_ROUNDS / (nN["R"] or 1)
        SE = MODEL.shrink(stN, {k: v * scale for k, v in nN.items()}, S); SEF = FACE.shrink(stA, {k: v * scale for k, v in nA.items()}, SF)
        z_e = MODEL.zscore(SE)
        so = (out_cards.get(pid) or {}).get("ovr") or base.get("ovr") or round(b.soft(b.ovr_from(z_s)))
        boost, lift = 5 if champ else 3, b.LIFT_W * 8 * (z_e - z_s)
        roster.append(dict(pid=pid, rs=er, role=role, z_e=z_e, wov=so + boost + lift + dom, why=[so, boost, round(lift, 1), round(dom, 1)],
                           raw={k: 0.75 * v + 0.25 * x for (k, v), x in zip(FACE.attrs(SEF, role).items(), FACE.attrs(SF, role).values())},
                           base=base, ign=er[-1]["ign"], nat=er[-1].get("nat")))
    if not roster: continue
    done_ev.add(e["ev"])
    named = (mvp27.get(slug) or "").lower()
    mv = next((x for x in roster if x["ign"].lower() == named), None) if named else max(roster, key=lambda x: x["z_e"])
    t = next((t for t in c27["teams"] if t["tag"] == tag), {"name": tag, "region": ""})
    city = name.replace("Masters ", "").replace(" 2027", "")
    for x in roster:
        is_mvp = x is mv
        kind = "mvp" if is_mvp else "champions" if champ else "masters"
        ovr = 99 if is_mvp else max(90, round(ease99(x["wov"])))
        why = x["why"] + [max(b.MVP_BONUS, round(99 - x["wov"])) if is_mvp else 0]
        er = x["rs"]; rr = sum(r["rounds"] for r in er); bs = x["base"]
        line = dict(R=round(wavg(er, lambda r: r["R"]), 2), ACS=round(wavg(er, lambda r: r["ACS"]) or 0), KD=round(sum(r["K"] for r in er) / max(1, sum(r["D"] for r in er)), 2),
                    KAST=round(wavg(er, lambda r: r["KAST"]) or 0), ADR=round(wavg(er, lambda r: r["ADR"]) or 0, 1), KPR=round(sum(r["K"] for r in er) / rr, 2),
                    APR=round(sum(r["A"] or 0 for r in er) / rr, 2), FK=round(sum(r["FK"] or 0 for r in er) / rr * 100, 1), FD=round(sum(r["FD"] or 0 for r in er) / rr * 100, 1),
                    CL=None, maps=len({r["gid"] for r in er}), rounds=int(rr))
        specials.append(dict(id=f"ev-{slug}-{x['pid']}", pid=x["pid"], ign=x["ign"], team=tag, team_full=t["name"], region=t.get("region", ""),
                             nat=bs.get("nat") or x["nat"], role=x["role"], pos=POS[x["role"]], igl=bs.get("igl", False), rookie=False, provisional=False,
                             titles=[], dropped=False, sub=False, ovr=ovr, tier=kind, prime=False, kind=kind, year=2027, event=slug,
                             label=(f"MVP · {'Champions' if champ else 'Masters ' + city}" if is_mvp else f"Champions 2027 Winner" if champ else f"Masters {city} Winner"),
                             trophy="champions" if champ else "masters", featured_event=name, featured_code=e["ev"], vlr=line["R"], vlr_scope="event",
                             attrs=b.face(x["role"], x["raw"], ovr, boost={"mvp": 6, "champions": 4, "masters": 3}[kind]), season=line,
                             events=[dict(code=e["ev"], event=name, team=tag, placement="1st", maps=line["maps"], rounds=line["rounds"], R=line["R"], ACS=line["ACS"],
                                          KD=line["KD"], KAST=line["KAST"], ADR=line["ADR"], KPR=line["KPR"], APR=line["APR"], FK=line["FK"], FD=line["FD"], HS=None, CL=None,
                                          clw=None, cla=None, agents=[])],
                             model=dict(role_z=round(x["z_e"], 2), base_ovr=None, why=why,
                                        mvp_basis=("official" if named else "formula") if is_mvp else None,
                                        mvp_note=("" if named else "Formula pick until the official MVP is entered") if is_mvp else None),
                             pk=[f"ev-{slug}-{x['pid']}", x["pid"]]))
    # ICON cards: the event's five best VLR ratings, weighted by rounds played (evtop.py); the MVP has his own card
    field = []
    for pid, rs in by.items():
        er = [r for r in rs if r["ev"] == e["ev"] and r["R"] is not None]; rr = sum(r["rounds"] for r in er)
        if rr >= 50: field.append(dict(pid=pid, er=er, rounds=rr, maps=len({r["gid"] for r in er}), R=wavg(er, lambda r: r["R"])))
    elig, med = evtop.ranked(field) if field else ([], 0)
    for i, x in enumerate(elig[:evtop.TOP_N], 1):
        if mv and x["pid"] == mv["pid"]: continue
        er, bs = x["er"], cards27.get(x["pid"]) or {}; role = (P26.get(x["pid"]) or {}).get("natural_role") or bs.get("role") or role_from(er); rr = x["rounds"]; tg = er[-1]["team"]
        if role not in RW: role = role_from(er)
        tn = next((q["name"] for q in c27["teams"] if q["tag"] == tg), tg); o = evtop.ovr(evtop.raw(x, "champions" if champ else "masters"))
        line = dict(R=round(x["R"], 2), ACS=round(wavg(er, lambda r: r["ACS"]) or 0), KD=round(sum(r["K"] for r in er) / max(1, sum(r["D"] for r in er)), 2), KAST=round(wavg(er, lambda r: r["KAST"]) or 0), ADR=round(wavg(er, lambda r: r["ADR"]) or 0, 1),
                    KPR=round(sum(r["K"] for r in er) / rr, 2), APR=round(sum(r["A"] or 0 for r in er) / rr, 2), FK=round(sum(r["FK"] or 0 for r in er) / rr * 100, 1), FD=round(sum(r["FD"] or 0 for r in er) / rr * 100, 1), CL=None, maps=x["maps"], rounds=int(rr))
        S, SF = player_S(x["pid"], by[x["pid"]], role); stA, nA = LAYER.agg(er, "_a"); SEF = FACE.shrink(stA, nA, SF)
        specials.append(dict(id=f"icon-{slug}-{x['pid']}", pid=x["pid"], ign=er[-1]["ign"], team=tg, team_full=tn, region="", nat=bs.get("nat") or er[-1].get("nat"), role=role, pos=POS[role], igl=False, rookie=False, provisional=False,
                             titles=[], dropped=False, sub=False, ovr=o, tier="icon", icon=True, icon_kind="top", kind="icon", year=2027, event=slug, won=tg == tag, ev_rank=i, label=f"TOP 5 · {'Champions' if champ else city} '27",
                             trophy="champions" if champ else "masters", featured_event=name, vlr=line["R"], vlr_scope="event", attrs=b.face(role, FACE.attrs(SEF, role), o, boost=6), season=line,
                             events=[dict(code=slug, event=name, team=tg, placement="1st" if tg == tag else "–", HS=None, clw=None, cla=None, agents=[[a, round(100 * n / len(er))] for a, n in collections.Counter(r["agent"] for r in er).most_common(3)], **line)],
                             model=dict(role_z=round(x["zR"], 2), base_ovr=None, mvp_basis="top", mvp_note=evtop.note(i, x, len(elig), med)), pk=[f"icon-{slug}-{x['pid']}", f"ev-{slug}-{x['pid']}", f"pr-{x['pid']}", x["pid"]]))
    print(f"{name}: {t['name']} won, {len(roster)} cards, MVP {mv['ign']} ({'official' if named else 'formula pick'}), {sum(1 for c in specials if c['event'] == slug and c['kind'] == 'icon')} ICONs")
events27 = sorted({c["event"] for c in specials})
ev_out = [dict(slug=sl, name=next(c["featured_event"] for c in specials if c["event"] == sl), year=2027,
               kind="champions" if any(c["kind"] == "champions" or (c["kind"] == "mvp" and c["trophy"] == "champions") for c in specials if c["event"] == sl) else "masters",
               winner=next(c["team"] for c in specials if c["event"] == sl)) for sl in events27]

last = max(r["date"] for r in rows) if rows else None          # data-driven: an unchanged night rebuilds identical files
done(dict(season="2027", updated=last, as_of=(last or today)[:10],
          maps=len(maps), cards=out_cards, new_cards=new_cards, primes={}, events=ev_out, special_cards=specials))
if __name__ == "__main__":
    moved = sorted(out_cards.items(), key=lambda kv: -abs(kv[1]["ovr"] - (cards27.get(kv[0]) or {}).get("ovr", kv[1]["ovr"])))[:12]
    print(f"{len(maps)} maps, {len(out_cards)} cards updated, {len(new_cards)} new players")
    for pid, u in moved:
        o = (cards27.get(pid) or {}).get("ovr"); print(f"  {(cards27.get(pid) or {}).get('ign', pid):12} {o} -> {u['ovr']}  ({u['season27']['maps']} maps, R {u['season27']['R']})")
