import unicodedata
import json, math, statistics as st, collections, re
D = json.load(open("icons/icon_rows.json"))
import vlr as _v; _v.check_fk(D["rows"], _v.FK_UNIT["icons/icon_rows.json"], "icons/icon_rows.json")
src = open("model2.py").read()
ROLE = {}
exec("\n".join(l for l in src.split("\n")[6:11]))
import stats3, vlr
RW = stats3.RW
AM = json.load(open("icons/agent_apr.json"))       # agent assist means from the 2026 map data
MIN_R = 50
def role_of(agents):
    rc = collections.Counter()
    for a, p in agents:
        if a == "chamber": rc["Duelist"] += p * .5; rc["Sentinel"] += p * .5
        elif ROLE.get(a) in RW: rc[ROLE[a]] += p
    if not rc: return "Flex"
    top, sh = rc.most_common(1)[0]
    return top if sh / (sum(rc.values()) or 1) >= 0.6 else "Flex"
def apr_n(r):
    tot = sum(p for _, p in r["agents"]) or 1
    m = sum(p * AM.get(a, AM["_all"]) for a, p in r["agents"]) / tot
    return (r["APR"] or 0) - m + AM["_all"]
def zs(vals): mu = st.mean(vals); sd = st.pstdev(vals) or 1; return lambda v: (v - mu) / sd
# Masters Shanghai 2024 has no VLR rating on vlr.gg (China-hosted): estimate R from ACS, fitted on the other events
_xy = [(r["ACS"], r["R"]) for r in D["rows"] if r["R"] is not None and r["ACS"] and (r["rounds"] or 0) >= MIN_R]
_mx = st.mean(x for x, _ in _xy); _my = st.mean(y for _, y in _xy)
_b = sum((x - _mx) * (y - _my) for x, y in _xy) / sum((x - _mx) ** 2 for x, _ in _xy); _a = _my - _b * _mx
for r in D["rows"]:
    if r["R"] is None and r["ACS"]: r["R"] = round(_a + _b * r["ACS"], 2); r["R_est"] = True
out = {}
for ev in D["events"]:
    P = [r for r in D["rows"] if r["eid"] == ev["eid"] and (r["rounds"] or 0) >= MIN_R and r["R"] is not None]
    for r in P:
        r["role"] = role_of(r["agents"]); n = r["rounds"]
        r["fkpr"], r["fdpr"] = vlr.fk_rates(dict(r, FK=r["FK"] or 0), vlr.FK_UNIT["icons/icon_rows.json"])   # this file stores FK% / FD%, not counts
        r["kd"] = r["KD"] or 1; r["kpr"] = r["KPR"] or 0
    fkrole = {ro: st.mean([r["fkpr"] for r in P if r["role"] == ro] or [st.mean(r["fkpr"] for r in P)]) for ro in RW}
    # damage beyond kills: ADR - b*KPR, b fitted on this event
    xs = [r["kpr"] for r in P]; ys = [r["ADR"] or 0 for r in P]; mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    for r in P:
        cl = ((r["clw"] or 0) + 0.15 * 30) / ((r["cla"] or 0) + 30)   # clutch rate shrunk toward 15% with 30 attempts
        r["raw"] = dict(FIREPOWER=50 * (r["kd"] - 0.7) + 60 * (r["kpr"] - 0.5),
                        ENTRY=250 * (r["fkpr"] - r["fdpr"]) + 100 * (r["fkpr"] - fkrole[r["role"]]),
                        IMPACT=(r["ADR"] or 0) - b * r["kpr"], CLUTCH=100 * cl, UTILITY=apr_n(r), CONSIST=r["KAST"] or 0)
    Z = {a: zs([r["raw"][a] for r in P]) for a in stats3.ATTRS}; ZR = zs([r["R"] for r in P])
    for r in P:
        r["az"] = {a: Z[a](r["raw"][a]) for a in stats3.ATTRS}
        r["perf"] = 0.6 * sum(RW[r["role"]][a] * r["az"][a] for a in stats3.ATTRS) + 0.4 * ZR(r["R"])
    allp = [r["perf"] for r in P]; gm, gs = st.mean(allp), st.pstdev(allp)
    for r in P:
        rp = [x["perf"] for x in P if x["role"] == r["role"]]
        mu, sd = (st.mean(rp), st.pstdev(rp)) if len(rp) >= 5 else (gm, gs)
        r["z"] = (r["perf"] - mu) / (sd or 1) + 0.10 * r["az"]["FIREPOWER"]
    out[ev["eid"]] = (ev, P)
json.dump({str(k): dict(ev=v[0], players=[{k2: r[k2] for k2 in ("pid","ign","team","nat","role","rounds","maps","R","z","az","raw","agents","ACS","KD","KAST","ADR","KPR","APR","FK","FD","HS","CL","clw","cla")} for r in v[1]]) for k, v in out.items()},
          open("icons/icon_model.json", "w"), ensure_ascii=False)
for eid, (ev, P) in out.items():
    win = sorted([r for r in P if r["team"] and r["team"].upper().startswith(ev["winner"][:3]) or r["team"] == ev["winner"]], key=lambda r: -r["z"])
    print(f"{ev['name']:26} winner {ev['winner']:5} formula top: " + ", ".join(f"{r['ign']} {r['z']:.2f}" for r in win[:3]))

# ---------------- ICON cards ----------------
# MVP rule: official award where one exists; otherwise the player outlets credited; where outlets disagree,
# the formula picks between the names they credited.
# MVP cards: every player credited as MVP (official award from 2024; before that, each name outlets credited).
# MVP cards only where Riot gave an official MVP award (from Champions 2024 on). Earlier events get TOP 3 cards only.
# MVP cards: Riot's official award (Champions 2024 on), the VLR.gg MVP Award (2023), and the media/community pick before that.
MVP = {
 353: (["TenZ"], "community", "media/community pick; no official award"),
 466: (["Chronicle"], "community", "media/community pick (Strafe); no official award"),
 449: (["zeek"], "community", "media/community pick (Strafe); no official award"),
 926: (["yay"], "community", "media/community pick; no official award"),
 1014: (["Shao"], "community", "media/community pick (Strafe); no official award"),
 1015: (["aspas"], "community", "media/community pick (Strafe), disputed with pANcada; no official award"),
 1188: (["Leo"], "vlr", "VLR.gg MVP Award; no official award"),
 1494: (["Alfajer"], "vlr", "VLR.gg MVP Award; no official award"),
 1657: (["Demon1"], "vlr", "VLR.gg MVP Award; no official award"),
 1921: (["zekken"], "community", "media/community pick (Strafe); no official award"),
 1999: (["t3xture"], "community", "media/community pick (Strafe); no official award"),
 2097: (["ZmjjKK"], "official", "Riot's first official Champions MVP"),
 2281: (["Meteor"], "official", "official Masters MVP"),
 2282: (["f0rsakeN"], "official", "official Masters MVP, panel vote"),
 2283: (["brawk"], "official", "official Champions MVP"),
}
ONLY_MVP = {1188}   # LOCK//IN gets a single ICON: its MVP
K_EVENT = 300   # rounds (~13 maps) of event-average rating added before ranking TOP 3 picks
TOP_N = 5   # best players of the event: top 3 role scores, any team, at least the event's median rounds
POS = {"Duelist": "DUEL", "Initiator": "INIT", "Controller": "CTRL", "Sentinel": "SENTI", "Flex": "FLEX"}
BOOST = {"champions": 5, "masters": 3, "lockin": 3}
def ease(x, top=99, knee=92):
    R = top + 0.45 - knee
    return knee + R * math.tanh((x - knee) / R) if x > knee else x
def asoft(x):
    if x > 93: return 93 + 7 * math.tanh((x - 93) / 7)
    if x < 50: return 50 + 10 * math.tanh((x - 50) / 10)
    return x
TEAM_NAME = {"SEN":"Sentinels","GMB":"Gambit Esports","ACE":"Acend","OPTC":"OpTic Gaming","FPX":"FunPlus Phoenix","LOUD":"LOUD","FNC":"FNATIC","EG":"Evil Geniuses",
 "GEN":"Gen.G","EDG":"EDward Gaming","T1":"T1","PRX":"Paper Rex","NRG":"NRG",
 "100T":"100 Thieves","C9":"Cloud9","G2":"G2 Esports","KRX":"DRX","LEV":"Leviatán","MIBR":"MIBR","NAVI":"Natus Vincere","TH":"Team Heretics","TL":"Team Liquid","VIT":"Team Vitality","WOL":"Wolves Esports",
 "FUT":"FUT Esports","KC":"Karmine Corp","KRÜ":"KRÜ Esports","TGRD":"The Guard","VKS":"Vivo Keyd","VS":"Vision Strikers","X10":"X10 Esports","XIA":"XERXIA","XSET":"XSET","BLG":"Bilibili Gaming","ZETA":"ZETA DIVISION","GIA":"GIANTX","GLD":"Guild Esports"}
cards = []
def short(name): return re.sub(r"^(Masters |LOCK//IN )", lambda m: "LOCK//IN " if "LOCK" in m.group(1) else "", re.sub(r" São Paulo", "", name)).replace(" 20", " '")
def make(ev, r, kind, note, rank):
    raw = 85 + 5 * (r["zR"] if kind == "top" else r["z"]) + BOOST[ev["kind"]]
    attrs = {a: max(40, min(99, round(asoft(71 + 13 * r["az"][a] + 6)))) for a in stats3.ATTRS}
    slug = re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", ev["name"]).encode("ascii", "ignore").decode().lower())
    won = r["team"] == ev["winner"]
    season = dict(R=r["R"], ACS=r["ACS"], KD=r["KD"], KAST=r["KAST"], ADR=r["ADR"], KPR=r["KPR"], APR=r["APR"], FK=r["FK"], FD=r["FD"], CL=r["CL"], maps=r["maps"], rounds=r["rounds"])
    evrow = dict(code=slug, event=ev["name"], team=r["team"], placement="1st" if won else "–", maps=r["maps"], rounds=r["rounds"], R=r["R"], ACS=r["ACS"], KD=r["KD"],
                 KAST=r["KAST"], ADR=r["ADR"], KPR=r["KPR"], APR=r["APR"], FK=r["FK"], FD=r["FD"], HS=r["HS"], CL=r["CL"], clw=r["clw"], cla=r["cla"], agents=r["agents"])
    return dict(id=f"icon-{slug}-{r['pid']}", pid=r["pid"], ign=r["ign"], team=r["team"], team_full=TEAM_NAME.get(r["team"], r["team"]), region="",
                nat={"Shao": "ru"}.get(r["ign"], r["nat"]), role=r["role"], pos=POS[r["role"]], igl=False, rookie=False, provisional=False, titles=[], dropped=False, sub=False,
                ovr=None, tier="icon", icon=True, icon_kind=kind, year=ev["year"], kind=ev["kind"], won=won, ev_rank=rank,
                label=("MVP · " if kind == "mvp" else "TOP 5 · ") + short(ev["name"]), trophy="champions" if ev["kind"] == "champions" else "masters", featured_event=ev["name"],
                vlr=r["R"], vlr_scope="event", attrs=attrs, season=season, events=[evrow],
                model=dict(role_z=round(r["z"], 2), team_score=None, base_ovr=None, raw=round(raw, 2), mvp_basis=kind if kind != "mvp" else MVP[ev["eid"]][1], mvp_note=note, r_estimated=bool(r.get("R_est"))))
# One ICON per player. MVP cards first: a player credited at several events keeps the one with his best event score.
# TOP 3 slots: each event keeps as many as before (3 minus its MVPs already in its top 3), filled best-score-first
# across all events from players without an ICON yet.
mvp_c, slots, pool = [], {}, []
for eid, (ev, P) in out.items():
    names, basis, src = MVP.get(eid, ([], None, ""))
    ranked = sorted(P, key=lambda r: -r["z"]); rank = {id(r): i + 1 for i, r in enumerate(ranked)}
    mv = [next(x for x in P if x["ign"].lower() == n.lower()) for n in names]
    for r in mv:
        others = [n for n in names if n != r["ign"]]
        note = f"MVP: {src}" + (f"; also credited: {', '.join(others)}" if others else "") + f". #{rank[id(r)]} role score at the event"
        mvp_c.append((85 + 5 * r["z"] + BOOST[ev["kind"]], ev, r, note, rank[id(r)]))
    med = min(st.median(r["rounds"] for r in P), 100)   # at least the median rounds, capped at 100 (~4 maps) for knockout events
    # TOP 3 picks go by VLR rating at the event (players with enough rounds), not role score
    # rating shrunk toward the event average by sample size: 5 good maps shouldn't beat a full deep run
    _all = [r for r in P if r["rounds"] >= med]
    _m0 = sum(r["R"] * r["rounds"] for r in _all) / sum(r["rounds"] for r in _all)
    for r in _all: r["Rs"] = (r["rounds"] * r["R"] + K_EVENT * _m0) / (r["rounds"] + K_EVENT)
    elig = sorted(_all, key=lambda r: -r["Rs"])
    _mu = st.mean(r["Rs"] for r in elig); _sd = st.pstdev(r["Rs"] for r in elig) or 1
    for r in elig: r["zR"] = (r["Rs"] - _mu) / _sd
    rrank = {id(r): i + 1 for i, r in enumerate(elig)}
    slots[eid] = TOP_N - sum(1 for r in elig[:TOP_N] if r in mv)
    if eid in ONLY_MVP: slots[eid] = 0
    for r in elig:
        if r not in mv and rrank[id(r)] <= 5:   # strictly the event's top 5 by rating
            pool.append((85 + 5 * r["zR"] + BOOST[ev["kind"]], ev, r, f"#{rrank[id(r)]} at the event by sample-weighted rating ({r['R']:.2f} over {r['maps']:.0f} maps) among the {len(elig)} players with {med:.0f}+ rounds; top 5", rrank[id(r)]))
used = set()
for raw, ev, r, note, rk in sorted(mvp_c, key=lambda t: -t[0]):
    if r["pid"] in used: continue
    used.add(r["pid"]); cards.append(make(ev, r, "mvp", note, rk))
for raw, ev, r, note, rk in sorted(pool, key=lambda t: -t[0]):
    if r["pid"] in used or slots[ev["eid"]] <= 0: continue
    used.add(r["pid"]); slots[ev["eid"]] -= 1; cards.append(make(ev, r, "top", note, rk))
_tops = [c for c in cards if c["icon_kind"] == "top"]
_m = st.mean(c["model"]["raw"] for c in _tops); _sd = st.pstdev(c["model"]["raw"] for c in _tops)
for c in cards:
    c["model"]["icon_z"] = round((c["model"]["raw"] - _m) / _sd, 2)
    c["ovr"] = 99 if c["icon_kind"] == "mvp" else int(min(99, max(95, 97 + 1.5 * c["model"]["icon_z"])) + 0.5)
# ---------------- WINNER / CHAMP cards, 2021-2025 (LOCK//IN counts as a Masters) ----------------
# Every player on the winning roster with 50+ rounds at the event, except the event's MVP (he has the MVP card).
# OVR = 85 + 5 x event role score + boost (Champions 5, Masters/LOCK//IN 3), eased into 99 from 92, never below 90.
# Face attributes: 71 + 13 x event z + boost (Champions 4, Masters/LOCK//IN 3), same S-curve as every card.
FACE_BOOST = {"champions": 4, "masters": 3, "lockin": 3}
def short_ev(name):
    yy = "'" + name[-2:]
    if name.startswith("Champions"): return "Champions " + yy
    if name.startswith("LOCK"): return "LOCK//IN " + yy
    return re.sub(r" 20\d\d$", "", name) + " " + yy
winners = []
for eid, (ev, P) in out.items():
    mvps = {n.lower() for n in MVP.get(eid, ([], None, ""))[0]}
    ranked = sorted(P, key=lambda r: -r["z"]); rank = {id(r): i + 1 for i, r in enumerate(ranked)}
    for r in sorted([r for r in P if r["team"] == ev["winner"]], key=lambda r: -r["z"]):
        if r["ign"].lower() in mvps: continue
        raw = 85 + 5 * r["z"] + BOOST[ev["kind"]]
        c = make(ev, r, "winner", f"#{rank[id(r)]} role score at the event among {len(P)} players with {MIN_R}+ rounds", rank[id(r)])
        champ = ev["kind"] == "champions"
        c.update(id=c["id"].replace("icon-", "ev-", 1), tier="champions" if champ else "masters", icon=False, icon_kind=None,
                 ovr=max(90, round(ease(raw))), label=short_ev(ev["name"]) + " Winner",
                 attrs={a: max(40, min(99, round(asoft(71 + 13 * r["az"][a] + FACE_BOOST[ev["kind"]])))) for a in stats3.ATTRS})
        c["model"].update(raw=round(raw, 2), mvp_basis=None, mvp_note=None)
        winners.append(c)
_eo = [e["name"] for e in D["events"]]
cards.sort(key=lambda c: (_eo.index(c["featured_event"]), c["icon_kind"] != "mvp", -c["model"]["raw"]))
json.dump(dict(cards=cards, winners=winners, events=D["events"], mvp={str(k): v[0] for k, v in MVP.items()}, rule="score = 85 + 5 x event role score + event boost (Champions 5, Masters/LOCK//IN 3); MVP cards are always 99; TOP 3 = 97 + 1.5 x (score - TOP 3 average) / TOP 3 SD, kept to 95-99. one ICON per player. MVP cards for Riot's official MVP (Champions 2024 on), the VLR.gg MVP Award (2023) or the media/community pick before that; LOCK//IN has only its MVP; TOP 3 cards to each event's best VLR ratings (top 5 only), any team, among players without another ICON"), open("icons.json", "w"), ensure_ascii=False)
for c in cards: print(f"{c['featured_event']:26} {c['icon_kind']:4} {c['ign']:10} {c['team']:5} {c['pos']:5} #{c['ev_rank']:<3} raw {c['model']['raw']:6.2f} OVR {c['ovr']}")
print(len(cards), 'cards; tags without names:', sorted({c['team'] for c in cards} - set(TEAM_NAME)))
