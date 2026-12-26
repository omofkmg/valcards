"""Folds 2027 matches into the live cards. 2026 is the starting point; 2027 takes over as maps are played.

For every 2027 map row (maprows27.json, from scrape27.py) the model of 2026 (stats3) takes out:
  - the opposition: the league faced (2026 strength) and the line-up faced, from its five players' own scores next to the
    average of the league they now play in. Teams changed a lot between the seasons, so last year's team effects are not used,
  - the agent played (an agent that was not in the 2026 pool counts as average).
Then per player: his 2027 line (a map counts half after 240 days, internationals 1.5 times) pulled toward where he started.
  - 2026 VCT players start from their 2026 line. It counts as k / (1 - 0.7^2 x e) rounds per stat, k being the stat's
    evidence and e how well his 2026 season pins his level down: 1.3 x k after 150 rounds, up to 1.8 x k after a full season.
    (bench.py: starting from the full old line tests as well as starting from 70% of its edge, and no card jumps on the
    first map.)
  - newcomers and returning players start from the rating of hist.py (start27.json), which counts for less the less it says,
  - anyone else from his league's average.
The scale, the curve and the face numbers are the 2026 ones; the leader's point moves over with the share of 2027 in the line.
A player with no 2027 maps keeps his card exactly. Writes season_update.json for build_live.py."""
import json, os, re, math, collections, datetime
import numpy as np
import stats3, evtop
from stats3 import per_map, day, STATS, SCORE, CARRY, HALF_LIFE, LEAGUE_ELO, ELO_K, INTL
from model2 import LAYER, MODEL, FACE, players as P26, ROLE, RW, TEAMS as TEAMS26, NAME2TAG as N2T26
import build_cards2 as b

HERE = os.path.dirname(os.path.abspath(__file__))
def load(f, d):
    try: return json.load(open(os.path.join(HERE, f), encoding="utf-8"))
    except (OSError, ValueError): return d
MIN_RATE_ROUNDS = 100      # a first-year player gets rated after 100 rounds (about 4-5 maps)
W = {"KO": 1.0, "S1": 1.5, "S2": 2.0, "M1": 3.0, "M2": 3.5, "CH": 4.0}
EVNAME = {"KO": "Kickoff", "S1": "Stage 1", "S2": "Stage 2", "CH": "Champions"}
POS = {"Duelist": "DUEL", "Initiator": "INIT", "Sentinel": "SENTI", "Controller": "CTRL", "Flex": "FLEX"}

rows = load("maprows27.json", [])
places = load("places27.json", {})
scr = load("scrape27_state.json", {"events": {}})
c27 = load("cards2027.json", {"cards": [], "teams": []})
START = load("start27.json", {})
today = datetime.date.today().isoformat()

def done(out):
    json.dump(out, open(os.path.join(HERE, "season_update.json"), "w", encoding="utf-8"), ensure_ascii=False)

if not rows:
    done(dict(season="2027", updated=None, maps=0, cards={}, primes={}, new_cards=[], events=[]))
    print("no 2027 maps yet: cards stay on their 2026 numbers"); raise SystemExit

# ---------- 1. Elo through 2027, from the end-of-2026 values. An event's cards use it as it stood after the event's last map ----------
team_reg = {}
for r in rows:
    if r["region"] in LEAGUE_ELO: team_reg[r["team"]] = r["region"]
def start_elo(t):
    if t in LAYER.elo: return LAYER.elo[t]
    return LEAGUE_ELO.get(team_reg.get(t) or (TEAMS26.get(t) or (None, None))[1], 1450)
elo, elo_after = {}, {}
maps = {}
for r in rows:
    g = maps.setdefault(r["gid"], dict(date=r["date"], gid=r["gid"], ev=r["ev"], teams={}))
    g["teams"][r["team"]] = r["won"]
for g in sorted(maps.values(), key=lambda g: (g["date"], g["gid"])):
    if len(g["teams"]) != 2: continue
    (a, wa), (c, wc) = g["teams"].items()
    for t in (a, c): elo.setdefault(t, start_elo(t))
    ea = 1 / (1 + 10 ** ((elo[c] - elo[a]) / 400)); sa = 1.0 if wa > wc else 0.0
    elo[a] += ELO_K * (sa - ea); elo[c] -= ELO_K * (sa - ea)
    if g["ev"] in ("M1", "M2", "CH"): elo_after[g["ev"]] = dict(elo)

# ---------- 2. what the opposition and the agent were worth on every map ----------
cards27 = {str(c["pid"]): c for c in c27["cards"]}
def edge(pid, league):
    """A player's rating next to the average of the league he now plays in: how much harder he makes a line-up to play against."""
    avg = MODEL.target(None, league)["R"]
    if pid in MODEL.S: return MODEL.S[pid]["R"] - avg
    z = ((cards27.get(pid) or {}).get("model") or {}).get("role_z")
    return 0.0 if z is None else MODEL.smu["R"] + z * MODEL.psd * MODEL.ssd["R"] - avg
side = collections.defaultdict(list)
for r in rows: side[(r["gid"], r["team"])].append(str(r["pid"]))
def league_of(tag, reg): return team_reg.get(tag) or (TEAMS26.get(tag) or (None, None))[1] or (reg if reg in LEAGUE_ELO else None)      # None: a team from nowhere counts as average
def timed(rs, end):
    """The same rows with their weight as of a day: a map counts half after HALF_LIFE days, internationals INTL times."""
    return [dict(r, _w=r["rounds"] * 0.5 ** ((end - day(r)) / HALF_LIFE) * (INTL if r["ev"] in ("M1", "M2", "CH") else 1.0)) for r in rs]
rows = timed(rows, max(day(r) for r in rows))
for r in rows:
    r["_m"] = per_map(r); r["_lg"], r["_olg"] = league_of(r["team"], r["region"]), league_of(r["opp"], r["region"])
    five = side[(r["gid"], r["opp"])]; e = sum(edge(q, r["_olg"]) for q in five) / len(five) if five else 0.0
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

def line(rs):
    """The stats printed for some of a player's maps. None where vlr.gg has nothing: some maps played in China come without a
    rating, damage or KAST. A missing rating is estimated from the rest of the line; R_est says most of it is."""
    n = sum(r["rounds"] for r in rs); rd = lambda v, d=None: None if v is None else round(v) if d is None else round(v, d); pc = lambda v, d: None if v is None else round(100 * v, d)
    R = wavg(rs, lambda r: r["_m"]["R"]); est = R is not None and sum(r["rounds"] for r in rs if r["R"] is None) >= 0.5 * n
    return dict(R=rd(R, 2), R_est=est, ACS=rd(wavg(rs, lambda r: r["ACS"])), KD=round(sum(r["K"] for r in rs) / max(1, sum(r["D"] for r in rs)), 2),
                KAST=rd(wavg(rs, lambda r: r["KAST"])), ADR=rd(wavg(rs, lambda r: r["ADR"]), 1), KPR=round(sum(r["K"] for r in rs) / n, 2), APR=rd(wavg(rs, lambda r: r["_m"]["apr"]), 2),
                FK=pc(wavg(rs, lambda r: r["_m"]["fkpr"]), 1), FD=pc(wavg(rs, lambda r: r["_m"]["fdpr"]), 1), HS=rd(wavg(rs, lambda r: r["HS"])), CL=None, clw=None, cla=None,
                maps=len({r["gid"] for r in rs}), rounds=int(n), agents=[[a, round(100 * k / len(rs))] for a, k in collections.Counter(r["agent"] for r in rs).most_common(3)])
def season_line(rs): return {k: v for k, v in line(rs).items() if k not in ("R_est", "HS", "clw", "cla", "agents")}

# ---- where a player's 2027 line starts, and how many rounds that start is worth
def worth(model, pid):
    n, kb = model.raw[pid][1], model.begin[pid][1]
    return {s: k / (1 - CARRY ** 2 * max(0.0, 1 - k / (n.get(s, 0) + kb[s]))) for s, k in model.k.items()}
def start_of(pid, role, league):
    if pid in MODEL.S: return MODEL.S[pid], worth(MODEL, pid), FACE.S[pid], worth(FACE, pid)
    h = START.get(pid)
    if h:
        S = dict(MODEL.target(role, league)); S.update({s: MODEL.smu[s] + h["z"] * MODEL.psd * MODEL.ssd[s] * (1 if c > 0 else -1) for s, c in SCORE.items()})     # a line that scores what hist.py gave him
        m = 1 / (1 - (CARRY * h["rel"]) ** 2); return S, {s: k * m for s, k in MODEL.k.items()}, h["face"], {s: k * m for s, k in FACE.k.items()}
    return MODEL.target(role, league), MODEL.k, FACE.target(role, league), FACE.k
def rating(pid, rs, role):
    """(score line, face line, score, leader's point, OVR) of a player over some 2027 maps."""
    S0, k, F0, kf = start_of(pid, role, rs[-1]["_lg"]); st, n = LAYER.agg(rs, "_n"); sf, nf = LAYER.agg(rs, "_a")
    S, F = MODEL.shrink(st, n, S0, k), FACE.shrink(sf, nf, F0, kf); z = MODEL.zscore(S); new = n["R"] / (n["R"] + k["R"])
    p, base = P26.get(pid), cards27.get(pid) or {}; lead = b.IGL_OVR * ((1 - new) * bool(p and b.is_igl(p)) + new * bool(base.get("igl")))
    return S, F, z, lead, b.regular(z, lead)
def role_for(pid, rs):
    r = (P26.get(pid) or {}).get("natural_role") or (cards27.get(pid) or {}).get("role"); return r if r in RW else role_from(rs)

out_cards, new_cards = {}, []
team_maps = collections.defaultdict(set)
for r in rows: team_maps[r["team"]].add(r["gid"])
for pid, rs in by.items():
    rs.sort(key=lambda r: (r["date"], r["gid"]))
    rounds = sum(r["rounds"] for r in rs)
    p = P26.get(pid); base = cards27.get(pid); role = role_for(pid, rs)
    if pid not in MODEL.S and rounds < MIN_RATE_ROUNDS and (base is None or base.get("unrated")): continue       # too few 2027 rounds to rate a newcomer yet
    S, SF, z, leader, ovr = rating(pid, rs, role)
    tag = rs[-1]["team"]                                 # the team he played for most recently
    evs = []
    for ev in sorted({r["ev"] for r in rs}, key=lambda e: list(W).index(e)):
        er = [r for r in rs if r["ev"] == ev]; t = er[-1]["team"]; reg = er[-1]["region"]
        ename = next((e["name"] for e in scr.get("events", {}).values() if e["ev"] == ev and (e["region"] == reg)), EVNAME.get(ev, ev))
        ename = re.sub(r" 2027$", "", ename) if reg == "Intl" else EVNAME.get(ev, ev)      # the league is on the card already
        evs.append(dict(line(er), code=ev, event=f"{ename} '27", team=t, placement=team_ev.get(t, {}).get(ev)))
    now, n_maps = season_line(rs), len({r["gid"] for r in rs}); fresh = rounds >= MIN_RATE_ROUNDS or not base or base.get("unrated")
    upd = dict(ovr=ovr, tier=b.tier_for(ovr), attrs=b.face(role, FACE.attrs(SF, role), ovr), unrated=False, historical=False, label=None, role=role, pos=POS[role],
               vlr=now["R"] if fresh else (base or {}).get("vlr"), vlr_est=line(rs)["R_est"] if fresh else (base or {}).get("vlr_est", False),
               vlr_scope="2027 season" if rounds >= MIN_RATE_ROUNDS else (base or {}).get("vlr_scope", "season"),
               scope_label="2027 so far", season=now,
               provisional=(rounds + (p["rounds"] if p else 0)) < stats3.POOL_MIN,
               season27=dict(R=now["R"], maps=n_maps, rounds=int(rounds)),
               events=evs + [e for e in ((base or {}).get("events") or []) if "'27" not in str(e.get("event"))][-4:],
               model=dict((base or {}).get("model") or {}, role_z=round(z, 2), base_ovr=ovr, why=None, was=(base or {}).get("ovr"), rounds27=int(rounds)))
    if base:
        if tag != base.get("team") and tag in {t["tag"] for t in c27["teams"]}:
            t = next(t for t in c27["teams"] if t["tag"] == tag)
            upd.update(team=tag, team_full=t["name"], region=t["region"], moved_from=base.get("team"), free_agent=False)
        out_cards[pid] = upd
    else:   # a player who wasn't on any announced roster: a stand-in until he has played half of his team's maps
        t = next((t for t in c27["teams"] if t["tag"] == tag), None)
        if not t: continue
        new_cards.append(dict(upd, pid=pid, ign=rs[-1]["ign"], nat=rs[-1].get("nat"), team=tag, team_full=t["name"], region=t["region"],
                              igl=False, rookie=pid not in P26, dropped=False, sub=2 * n_maps < len(team_maps[tag]), rumored=False, moved_from=None, titles=[], label=None,
                              trophy=None, real=None))

# ---------- 5. 2027 Masters and Champions: MVP, CHAMP and WINNER cards (same formula as 2026) ----------
# Special = season OVR + boost (Champions 5, Masters 3) + 0.75 x lift (event z vs season z, every winning run counted as
# the same length) + run dominance; eased into 99, CHAMP/WINNER at least 90. Everything as it stood on the event's last
# day, so a card somebody owns doesn't move with later matches. MVP: the official MVP once he's entered in mvp27.json
# ({"<event slug>": "<player>"}); until then the winner with the best event score, marked as a formula pick.
import unicodedata
slugify = lambda s: re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())
mvp27 = {slugify(k): v for k, v in load("mvp27.json", {}).items()}
def run_perf(ev):
    agg = collections.defaultdict(lambda: [0, 0, []]); seen = set(); at = elo_after.get(ev, elo)
    for r in rows:
        if r["ev"] != ev or (r["gid"], r["team"]) in seen: continue
        seen.add((r["gid"], r["team"])); a = agg[r["team"]]; a[0] += r["won"]; a[1] += r["lost"]; a[2].append(at.get(r["opp"], start_elo(r["opp"])))
    return {t: sum(o) / len(o) + 400 * math.log10(max(w, 1) / max(l, 1)) for t, (w, l, o) in agg.items() if o}
def ease99(x):
    R = 99 + 0.45 - 92
    return 92 + R * math.tanh((x - 92) / R) if x > 92 else x
specials, done_ev = [], set()
for e in sorted(scr.get("events", {}).values(), key=lambda e: e["eid"]):
    if e["ev"] not in ("M1", "M2", "CH") or e["ev"] in done_ev: continue
    lst = places.get(f"{e['ev']}-Intl") or []
    first = next((name for p_, tid, name in lst if p_ == "1st"), None)      # teams that are out get their place first ("9th-12th"), the winner last
    tag = NAME2TAG.get(first) if first else None
    if not tag: continue                                       # not finished yet
    champ = e["ev"] == "CH"; slug = slugify(e["name"] + (" 2027" if not e["name"].endswith("2027") else ""))
    name = e["name"] if e["name"].endswith("2027") else e["name"] + " 2027"
    end = max((day(r) for r in rows if r["ev"] == e["ev"]), default=None)
    if end is None: continue                                   # placed on vlr.gg, but no match read yet
    perf = run_perf(e["ev"]); mu = sum(perf.values()) / len(perf); boost = 5 if champ else 3
    def numbers(er, rs, role, SF, won):
        """The six numbers of his event, the same on every card he has from it. A winner's run counts as the average winning run, like his OVR."""
        st, n = LAYER.agg(er, "_a"); n = {k: v * b.WIN_ROUNDS / (n["R"] or 1) for k, v in n.items()} if won else n
        return b.face(role, b.event_raw(FACE.attrs(FACE.shrink(st, n, SF), role), FACE.attrs(SF, role)), None, b.EVENT_BOOST)
    def played(pid):       # his maps at the event, and his season up to its last day
        rs = timed([r for r in by[pid] if day(r) <= end], end); return [r for r in rs if r["ev"] == e["ev"]], rs
    def entry(pid, er, rs):
        role = role_for(pid, rs); S, SF, z_s, lead, so = rating(pid, rs, role); base = cards27.get(pid) or {}
        stN, nN = LAYER.agg(er, "_n"); scale = b.WIN_ROUNDS / (nN["R"] or 1); SE = MODEL.shrink(stN, {k: v * scale for k, v in nN.items()}, S)
        z_e = MODEL.zscore(SE); lift = b.LIFT_W * 8 * (z_e - z_s); t = er[-1]["team"]; dom = b.DOM_OVR * (perf.get(t, mu) - mu) / b._PSD
        return dict(pid=pid, rs=er, role=role, z_e=z_e, wov=so + boost + lift + dom, why=[so, boost, round(float(lift), 1), round(float(dom), 1)],
                    attrs=numbers(er, rs, role, SF, er[-1]["team"] == tag),
                    base=base, ign=er[-1]["ign"], nat=er[-1].get("nat"), team=t)
    field_ = {pid: played(pid) for pid in by if any(r["ev"] == e["ev"] for r in by[pid])}
    roster = [entry(pid, er, rs) for pid, (er, rs) in field_.items() if er[-1]["team"] == tag and len({r["gid"] for r in er}) >= 3]
    if not roster: continue
    done_ev.add(e["ev"])
    named = slugify(mvp27.get(slug) or "")
    mv = next((x for x in roster if named and slugify(x["ign"]) == named), None)
    if named and not mv:                                       # an MVP who didn't win the event
        mv = next((entry(pid, er, rs) for pid, (er, rs) in field_.items() if slugify(er[-1]["ign"]) == named), None)
        if mv: roster.append(mv)
        else: print(f"WARNING mvp27.json: nobody called {mvp27[slug]!r} played at {name}; the formula's pick stays"); named = ""
    mv = mv or max(roster, key=lambda x: x["z_e"])
    tname = lambda tg: next((t for t in c27["teams"] if t["tag"] == tg), {"name": tg, "region": ""})
    city = name.replace("Masters ", "").replace(" 2027", ""); short = f"{city} '27"
    for x in roster:
        is_mvp = x is mv; t = tname(x["team"])
        kind = "mvp" if is_mvp else "champions" if champ else "masters"
        ovr = 99 if is_mvp else max(90, round(ease99(x["wov"])))
        why = x["why"] + [max(b.MVP_BONUS, round(99 - x["wov"])) if is_mvp else 0]
        ln, bs = line(x["rs"]), x["base"]
        specials.append(dict(id=f"ev-{slug}-{x['pid']}", pid=x["pid"], ign=x["ign"], team=x["team"], team_full=t["name"], region=t.get("region", ""),
                             nat=bs.get("nat") or x["nat"], role=x["role"], pos=POS[x["role"]], igl=bs.get("igl", False), rookie=False, provisional=False,
                             titles=[], dropped=False, sub=False, ovr=ovr, tier=kind, prime=False, kind=kind, year=2027, event=slug,
                             label=f"MVP · {short}" if is_mvp else f"{'' if champ else 'Masters '}{short} Winner",
                             trophy="champions" if champ else "masters", featured_event=name, featured_code=e["ev"], vlr=ln["R"], vlr_est=ln["R_est"], vlr_scope="event",
                             attrs=x["attrs"], season=season_line(x["rs"]),
                             events=[dict(ln, code=e["ev"], event=name, team=x["team"], placement="1st" if x["team"] == tag else "–")],
                             model=dict(role_z=round(x["z_e"], 2), base_ovr=None, why=why,
                                        mvp_basis=("official" if named else "formula") if is_mvp else None,
                                        mvp_note=("" if named else "Formula pick until the official MVP is entered") if is_mvp else None),
                             pk=[f"ev-{slug}-{x['pid']}", x["pid"]]))
    # ICON cards: the event's five best VLR ratings, weighted by rounds played (evtop.py); the MVP has his own card. A winner who
    # is one of the five has both cards, with the same numbers on them (his OVR: build_live.py)
    field = []
    for pid, (er, rs) in field_.items():
        rr = sum(r["rounds"] for r in er); R = wavg(er, lambda r: r["_m"]["R"])
        if rr >= 50 and R is not None: field.append(dict(pid=pid, er=er, up=rs, rounds=rr, maps=len({r["gid"] for r in er}), R=R))
    elig, med = evtop.ranked(field) if field else ([], 0)
    for i, x in enumerate(elig[:evtop.TOP_N], 1):
        if x["pid"] == mv["pid"]: continue
        er, bs, role = x["er"], cards27.get(x["pid"]) or {}, role_for(x["pid"], x["up"]); tg = er[-1]["team"]; ln = line(er)
        o = evtop.ovr(evtop.raw(x, "champions" if champ else "masters")); a = numbers(er, x["up"], role, rating(x["pid"], x["up"], role)[1], tg == tag)
        specials.append(dict(id=f"icon-{slug}-{x['pid']}", pid=x["pid"], ign=er[-1]["ign"], team=tg, team_full=tname(tg)["name"], region="", nat=bs.get("nat") or er[-1].get("nat"), role=role, pos=POS[role], igl=False, rookie=False, provisional=False,
                             titles=[], dropped=False, sub=False, ovr=o, tier="icon", icon=True, icon_kind="top", kind="icon", year=2027, event=slug, won=tg == tag, ev_rank=i, label=f"TOP 5 · {short}",
                             trophy="champions" if champ else "masters", featured_event=name, vlr=ln["R"], vlr_est=ln["R_est"], vlr_scope="event", attrs=a, season=season_line(er),
                             events=[dict(ln, code=slug, event=name, team=tg, placement="1st" if tg == tag else "–")],
                             model=dict(role_z=round(x["zR"], 2), base_ovr=None, mvp_basis="top", mvp_note=evtop.note(i, x, len(elig), med)), pk=[f"icon-{slug}-{x['pid']}", f"ev-{slug}-{x['pid']}", f"pr-{x['pid']}", x["pid"]]))
    print(f"{name}: {tname(tag)['name']} won, {sum(1 for x in roster if x['team'] == tag)} cards, MVP {mv['ign']} ({'official' if named else 'formula pick'}), {sum(1 for c in specials if c['event'] == slug and c['kind'] == 'icon')} ICONs")
events27 = sorted({c["event"] for c in specials})
ev_out = [dict(slug=sl, name=next(c["featured_event"] for c in specials if c["event"] == sl), year=2027,
               kind="champions" if any(c["trophy"] == "champions" for c in specials if c["event"] == sl) else "masters",
               winner=next(c["team"] for c in specials if c["event"] == sl and c["events"][0]["placement"] == "1st")) for sl in events27]

last = max(r["date"] for r in rows) if rows else None          # data-driven: an unchanged night rebuilds identical files
done(dict(season="2027", updated=last, as_of=(last or today)[:10],
          maps=len(maps), cards=out_cards, new_cards=new_cards, primes={}, events=ev_out, special_cards=specials))
if __name__ == "__main__":
    moved = sorted(out_cards.items(), key=lambda kv: -abs(kv[1]["ovr"] - (cards27.get(kv[0]) or {}).get("ovr", kv[1]["ovr"])))[:12]
    print(f"{len(maps)} maps, {len(out_cards)} cards updated, {len(new_cards)} new players")
    for pid, u in moved:
        o = (cards27.get(pid) or {}).get("ovr"); print(f"  {(cards27.get(pid) or {}).get('ign', pid):12} {o} -> {u['ovr']}  ({u['season27']['maps']} maps, R {u['season27']['R']})")
