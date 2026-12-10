"""Folds 2027 matches into the live cards. 2026 is the starting point; 2027 takes over as maps are played.

For every 2027 map row (maprows27.json, from scrape27.py):
  - opponent strength: team Elo carried on from the end of 2026 through the 2027 maps (same K, same start values),
  - each stat divided by the 2026 opponent slope, agent averages and the agent/Operator effects taken out, exactly as
    the 2026 model does it (stats3.Layer's fitted values, reused as they are),
then per player:
  S = shrink(2027 stats, toward the player's 2026 stats, with the 2026 line counting as 2 x the per-stat reliability k)
  (first-year players shrink toward the role average with 1 x k, as in 2026), and the 2026 score formula on S.
Team results: 2027 placements (places27.json) count by the same event weights, with the 2026 team score kept as
3 weights' worth of prior. OVR, curve, IGL credit and face attributes are the 2026 formulas unchanged.
A player with no 2027 maps keeps his card exactly. Writes season_update.json for build_live.py."""
import json, os, re, math, collections, datetime
import numpy as np
import stats3
from stats3 import per_map, STATS, AGENT_NORM, LEAGUE_ELO, ELO_K
from model2 import LAYER, MODEL, FACE, players as P26, ROLE, RW, TEAMS as TEAMS26, NAME2TAG as N2T26
import build_cards2 as b

HERE = os.path.dirname(os.path.abspath(__file__))
def load(f, d):
    try: return json.load(open(os.path.join(HERE, f), encoding="utf-8"))
    except (OSError, ValueError): return d
PRIOR_MULT = 2.0           # the 2026 line counts as 2 x k rounds of evidence
TS_PRIOR_W = 3.0           # the 2026 team score counts as 3 event weights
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

# ---------- 2. per-map adjustments with the 2026 model's fitted values ----------
opsh = lambda r: (r["opk"] / r["K"]) if (r.get("opk") is not None and r["K"]) else None
for r in rows:
    r["_m"] = per_map(r)
    r["_oppelo"] = elo.get(r["opp"], start_elo(r["opp"]))
    r["_d"] = (r["_oppelo"] - LAYER.eref) / 100
    r["_a"] = {s: (None if r["_m"][s] is None else r["_m"][s] / (1 + LAYER.gamma[s] * r["_d"])) for s in STATS}
    a = r["_a"]
    a["kastnk"] = None if (a["kast"] is None or a["rwk"] is None) else a["kast"] / 100 - a["rwk"]
    a["opk"] = r.get("opk")
    for s in AGENT_NORM:
        v = a[s]; am = LAYER.agent_mean[s]
        a[s + "_n"] = None if v is None else v - am.get(r["agent"], am["_all"]) + am["_all"]
    o = opsh(r); n = {}
    for s in LAYER.FX_STATS:
        v = a.get(s)
        if v is None: n[s] = None; continue
        f = LAYER.fx[s]; n[s] = v - f["agent"].get(r["agent"], 0) - f["op"] * ((o if o is not None else LAYER.op_mean) - LAYER.op_mean)
    r["_n"] = {"R": n["R"], "kpr": n["kpr"], "dpr": n["dpr"], "adr": n["adr"], "kast": n["kast"], "mk": n["mk"], "clp": n["clp"],
               "apr_n": n["apr"], "fkpr_n": n["fkpr"], "fdpr_n": n["fdpr"], "plde_n": n["plde"], "kastnk_n": n["kastnk"], "opk": r.get("opk")}

# ---------- 3. team results ----------
NAME2TAG = dict(N2T26)
for t in c27["teams"]: NAME2TAG[t["name"]] = t["tag"]
def place_pts(p, intl):
    if p is None: return 1.0 if intl else 0.5
    m = re.match(r"\d+", p); n = int(m.group(0)) if m else 99
    return {1: 10, 2: 7, 3: 5, 4: 4}.get(n, 3 if n <= 6 else 2 if n <= 8 else 1 if n <= 12 else 0.5)
team_ev = collections.defaultdict(dict)      # tag -> {ev code: placement}
for key, lst in places.items():
    ev, reg = key.split("-", 1)
    for p, tid, name in lst:
        tag = NAME2TAG.get(name)
        if tag: team_ev[tag][ev] = p
played = collections.defaultdict(set)
for r in rows: played[r["team"]].add(r["ev"])

# ---------- 4. players ----------
by = collections.defaultdict(list)
for r in rows: by[str(r["pid"])].append(r)
cards27 = {str(c["pid"]): c for c in c27["cards"]}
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
        S = MODEL.shrink(stN, nN, MODEL.role_mean[role]); SF = FACE.shrink(stA, nA, FACE.role_mean[role])
    A = MODEL.attrs(S, role); z = MODEL.zscore(S, A, role); AF = FACE.attrs(SF, role)
    tag = rs[-1]["team"]                                 # the team he played for most recently
    # team score: 2027 placements by event weight, the 2026 score as prior
    ts26 = p["team_score"] if p else b._tmu
    num = den = 0.0
    for ev in played.get(tag, ()):
        pl = team_ev.get(tag, {}).get(ev); intl = ev in ("M1", "M2", "CH")
        if pl is None and not any(k.startswith(ev + "-") for k in places): continue   # event still running
        num += W[ev] * place_pts(pl, intl); den += W[ev]
    ts = (num + TS_PRIOR_W * ts26) / (den + TS_PRIOR_W)
    igl = b.igl_bonus(p) if p else (0.05 if base and base.get("igl") else 0)
    ovr = round(b.soft(b.ovr_from(z + igl, ts)))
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
               model=dict((base or {}).get("model") or {}, role_z=round(z, 2), team_score=round(ts, 2), base_ovr=ovr, rounds27=int(rounds)))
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
    return MODEL.shrink(stN, nN, MODEL.role_mean[role]), FACE.shrink(stA, nA, FACE.role_mean[role])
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
    dom = 8 * b.TEAM_W * ((perf.get(tag, mu) - mu) / sd) / b._csd
    roster = []
    for pid, rs in by.items():
        er = [r for r in rs if r["ev"] == e["ev"] and r["team"] == tag]
        if len({r["gid"] for r in er}) < 3: continue
        p = P26.get(pid); base = cards27.get(pid) or {}
        role = (p or {}).get("natural_role") or base.get("role") or role_from(rs)
        if role not in RW: role = role_from(rs)
        S, SF = player_S(pid, rs, role)
        z_s = MODEL.zscore(S, MODEL.attrs(S, role), role)
        stN, nN = LAYER.agg(er, "_n"); stA, nA = LAYER.agg(er, "_a")
        tot = sum(r["rounds"] for r in er); scale = b.WIN_ROUNDS / tot
        SE = MODEL.shrink(stN, {k: v * scale for k, v in nN.items()}, S); SEF = FACE.shrink(stA, {k: v * scale for k, v in nA.items()}, SF)
        z_e = MODEL.zscore(SE, MODEL.attrs(SE, role), role)
        so = (out_cards.get(pid) or {}).get("ovr") or base.get("ovr") or round(b.soft(b.ovr_from(z_s, b._tmu)))
        lift = 8 * (1 - b.TEAM_W) * (z_e - z_s) / b._csd
        roster.append(dict(pid=pid, rs=er, role=role, z_e=z_e, wov=so + (5 if champ else 3) + 0.75 * lift + dom,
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
        ovr = round(ease99(x["wov"] + b.MVP_BONUS)) if is_mvp else max(90, round(ease99(x["wov"])))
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
                             model=dict(role_z=round(x["z_e"], 2), team_score=None, base_ovr=None,
                                        mvp_basis=("official" if named else "formula") if is_mvp else None,
                                        mvp_note=("" if named else "Formula pick until the official MVP is entered") if is_mvp else None),
                             pk=[f"ev-{slug}-{x['pid']}", x["pid"]]))
    print(f"{name}: {t['name']} won, {len(roster)} cards, MVP {mv['ign']} ({'official' if named else 'formula pick'})")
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
