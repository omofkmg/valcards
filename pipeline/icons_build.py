"""MVP and ICON cards of every international since 2021, and the CHAMP / WINNER cards of 2021-2025 (2026's come from
build_cards2.py). MVP: official award where there is one, else what outlets credited. ICON: every event's five best VLR
ratings weighted by rounds played (evtop.py); a five that includes the MVP shows four ICONs, because he has the MVP card.
A player's event has one set of six numbers and one rank, whatever the card: ICON and WINNER of the same event agree."""
import unicodedata, json, math, statistics as st, collections, re
import stats3, vlr, past, evtop
import build_cards2 as b26
from model2 import ROLE, PAST, TEAMS, players as P26
RW = stats3.ROLES
D = json.load(open("icons/icon_rows.json")); vlr.check_fk(D["rows"], vlr.FK_UNIT["icons/icon_rows.json"], "icons/icon_rows.json")
EV26 = [("M1", "Masters Santiago 2026", "masters", "NS"), ("M2", "Masters London 2026", "masters", "LEV"), ("CH", "Champions 2026", "champions", "LOUD")]
_r26 = json.load(open("rows.json"))
for code, name, kind, win in EV26:       # the same columns, both files store FK and FD as a share of rounds
    R_ = [r for r in _r26 if r["ev"] == code]; eid = R_[0]["eid"]; D["events"].append(dict(name=name, kind=kind, year=2026, eid=eid, winner=win, code=code)); D["rows"] += [dict(r, event=name, kind=kind, year=2026) for r in R_]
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
# Masters Shanghai 2024 has no VLR rating on vlr.gg (China-hosted): estimated from kills, deaths, assists and ACS
past.impute(D["rows"])
def event_score(P):
    """Each player's event on the season formula: VLR rating, deaths, damage and KAST with his agents taken out, pulled toward
    the event's average by each stat's evidence, in standard deviations among the event's players."""
    val = {"R": lambda r: r["R"], "dpr": lambda r: r["KPR"] / (r["KD"] or 1), "adr": lambda r: r["ADR"], "kast": lambda r: r["KAST"]}; perf = [0.0] * len(P)
    for s, c in stats3.SCORE.items():
        v = [val[s](r) - PAST._agents(r, s) for r in P]; m = sum(x * r["rounds"] for x, r in zip(v, P)) / sum(r["rounds"] for r in P); k = stats3.EVIDENCE[s]
        v = [(r["rounds"] * x + k * m) / (r["rounds"] + k) for x, r in zip(v, P)]; z = zs(v); perf = [p + c * z(x) for p, x in zip(perf, v)]
    z = zs(perf)
    for r, p in zip(P, perf): r["z"] = z(p)
out = {}
for ev in D["events"]:
    P = [r for r in D["rows"] if r["eid"] == ev["eid"] and (r["rounds"] or 0) >= MIN_R and r["R"] is not None]
    for r in P:
        r["role"] = role_of(r["agents"]); n = r["rounds"]
        r["fkpr"], r["fdpr"] = vlr.fk_rates(dict(r, FK=r["FK"] or 0), vlr.FK_UNIT["icons/icon_rows.json"])   # this file stores FK% / FD%, not counts
        r["kd"] = r["KD"] or 1; r["kpr"] = r["KPR"] or 0
    event_score(P)
    fkrole = {ro: st.mean([r["fkpr"] for r in P if r["role"] == ro] or [st.mean(r["fkpr"] for r in P)]) for ro in RW}
    # damage beyond kills: ADR - b*KPR, b fitted on this event
    xs = [r["kpr"] for r in P]; ys = [r["ADR"] or 0 for r in P]; mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    for r in P:
        cl = ((r["clw"] or 0) + 0.15 * 30) / ((r["cla"] or 0) + 30)   # clutch rate shrunk toward 15% with 30 attempts
        r["raw"] = dict(FIREPOWER=50 * (r["kd"] - 0.7) + 60 * (r["kpr"] - 0.5),
                        ENTRY=250 * (r["fkpr"] - r["fdpr"]) + 100 * (r["fkpr"] - fkrole[r["role"]]),
                        IMPACT=(r["ADR"] or 0) - b * r["kpr"], CLUTCH=100 * cl, UTILITY=apr_n(r), CONSIST=r["KAST"] or 0)
    Z = {a: zs([r["raw"][a] for r in P]) for a in stats3.ATTRS}
    for r in P: r["az"] = {a: Z[a](r["raw"][a]) for a in stats3.ATTRS}
    out[ev["eid"]] = (ev, P)
json.dump({str(k): dict(ev=v[0], players=[{k2: r[k2] for k2 in ("pid","ign","team","nat","role","rounds","maps","R","z","az","raw","agents","ACS","KD","KAST","ADR","KPR","APR","FK","FD","HS","CL","clw","cla")} for r in v[1]]) for k, v in out.items()},
          open("icons/icon_model.json", "w"), ensure_ascii=False)
for eid, (ev, P) in out.items():
    win = sorted([r for r in P if r["team"] and r["team"].upper().startswith(ev["winner"][:3]) or r["team"] == ev["winner"]], key=lambda r: -r["z"])
    print(f"{ev['name']:26} winner {ev['winner']:5} formula top: " + ", ".join(f"{r['ign']} {r['z']:.2f}" for r in win[:3]))

# ---------------- ICON cards ----------------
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
MVP26 = {"Masters Santiago 2026": "Dambi", "Masters London 2026": "Neon", "Champions 2026": "erde"}      # their cards are made in build_cards2.py
POS = {"Duelist": "DUEL", "Initiator": "INIT", "Controller": "CTRL", "Sentinel": "SENTI", "Flex": "FLEX"}
BOOST = evtop.BOOST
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
 "FUT":"FUT Esports","KC":"Karmine Corp","KRÜ":"KRÜ Esports","TGRD":"The Guard","VKS":"Team Vikings","NU":"NUTURN Gaming","VS":"Vision Strikers","X10":"X10 Esports","XIA":"XERXIA","XSET":"XSET","BLG":"Bilibili Gaming","ZETA":"ZETA DIVISION","GIA":"GIANTX","GLD":"Guild Esports"}
TEAM_NAME.update({k: v[0] for k, v in TEAMS.items() if (k not in TEAM_NAME or k == "LEV") and k != "ENVY"}); TEAM_NAME["ENVY"] = "Team Envy"
cards = []
def short(name): return re.sub(r"^(Masters |LOCK//IN )", lambda m: "LOCK//IN " if "LOCK" in m.group(1) else "", re.sub(r" São Paulo", "", name)).replace(" 20", " '")
def make(ev, r, kind, note, rank):
    raw = evtop.raw(r, ev["kind"]) if kind == "top" else 85 + 5 * r["z"] + BOOST[ev["kind"]]
    p = P26.get(str(r["pid"])) if ev["year"] == 2026 else None      # 2026 has map data: his numbers, role and team name are those of his other 2026 cards
    role = p["role"] if p else r["role"]
    attrs = b26.event_face(str(r["pid"]), ev["code"]) if p else {a: max(40, min(99, round(asoft(71 + 13 * r["az"][a] + b26.EVENT_BOOST)))) for a in stats3.ATTRS}
    slug = re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", ev["name"]).encode("ascii", "ignore").decode().lower())
    won = r["team"] == ev["winner"]
    season = dict(R=r["R"], ACS=r["ACS"], KD=r["KD"], KAST=r["KAST"], ADR=r["ADR"], KPR=r["KPR"], APR=r["APR"], FK=r["FK"], FD=r["FD"], CL=r["CL"], maps=r["maps"], rounds=r["rounds"])
    evrow = dict(code=slug, event=ev["name"], team=r["team"], placement="1st" if won else "–", maps=r["maps"], rounds=r["rounds"], R=r["R"], ACS=r["ACS"], KD=r["KD"],
                 KAST=r["KAST"], ADR=r["ADR"], KPR=r["KPR"], APR=r["APR"], FK=r["FK"], FD=r["FD"], HS=r["HS"], CL=r["CL"], clw=r["clw"], cla=r["cla"], agents=r["agents"])
    return dict(id=f"icon-{slug}-{r['pid']}", pid=r["pid"], ign=r["ign"], team=r["team"], team_full=TEAMS[r["team"]][0] if p and r["team"] in TEAMS else TEAM_NAME.get(r["team"], r["team"]), region="",
                nat={"Shao": "ru"}.get(r["ign"], r["nat"]), role=role, pos=POS[role], igl=False, rookie=bool(p and p["rookie"]), provisional=False, titles=[], dropped=False, sub=False,
                ovr=None, tier="icon", icon=True, icon_kind=kind, year=ev["year"], kind=ev["kind"], won=won, ev_rank=rank,
                label=("MVP · " if kind == "mvp" else "TOP 5 · ") + short(ev["name"]), trophy="champions" if ev["kind"] == "champions" else "masters", featured_event=ev["name"],
                vlr=r["R"], vlr_scope="event", attrs=attrs, season=season, events=[evrow],
                model=dict(role_z=round(r["z"], 2), team_score=None, base_ovr=None, raw=round(raw, 2), mvp_basis=kind if kind != "mvp" else MVP[ev["eid"]][1], mvp_note=note, r_estimated="R" in r.get("est", ())))
# An MVP who won it twice, and a player who made the top five of several events, has a card for each.
for eid, (ev, P) in out.items():
    names, basis, src = MVP.get(eid, ([], None, "")); elig, med = evtop.ranked(P); place = {id(r): i for i, r in enumerate(elig, 1)}
    mv = [next(x for x in P if x["ign"].lower() == n.lower()) for n in names]
    for r in mv:
        others = [n for n in names if n != r["ign"]]
        cards.append(make(ev, r, "mvp", f"MVP: {src}" + (f"; also credited: {', '.join(others)}" if others else "") + (". " + evtop.note(place[id(r)], r, len(elig), med) if id(r) in place else ""), place.get(id(r))))
    skip = {r["pid"] for r in mv} | {r["pid"] for r in P if r["ign"] == MVP26.get(ev["name"])}
    for i, r in enumerate(elig[:evtop.TOP_N], 1):
        if r["pid"] not in skip: cards.append(make(ev, r, "top", evtop.note(i, r, len(elig), med), i))
_tops = [c for c in cards if c["icon_kind"] == "top"]
_m = st.mean(c["model"]["raw"] for c in _tops); _sd = st.pstdev(c["model"]["raw"] for c in _tops)
for c in cards:
    c["model"]["icon_z"] = round((c["model"]["raw"] - _m) / _sd, 2)
    c["ovr"] = 99 if c["icon_kind"] == "mvp" else evtop.ovr(c["model"]["raw"], _m, _sd)
print(f"ICON raw scores: mean {_m:.2f}, sd {_sd:.2f} (evtop.py has {evtop.MEAN}, {evtop.SD})")
# ---------------- WINNER / CHAMP cards, 2021-2025 (LOCK//IN counts as a Masters) ----------------
# Every player on the winning roster with 50+ rounds at the event, except the event's MVP (he has the MVP card).
# OVR = 85 + 5 x event role score + boost (Champions 5, Masters/LOCK//IN 3), eased into 99 from 92, never below 90. A winner who
# is also one of the event's five ICONs gets the ICON's OVR on both cards (build_live.py).
def short_ev(name):
    yy = "'" + name[-2:]
    if name.startswith("Champions"): return "Champions " + yy
    if name.startswith("LOCK"): return "LOCK//IN " + yy
    return re.sub(r" 20\d\d$", "", name) + " " + yy
winners = []
for eid, (ev, P) in out.items():
    if ev["year"] >= 2026: continue
    mvps = {n.lower() for n in MVP.get(eid, ([], None, ""))[0]}
    place = {id(r): i for i, r in enumerate(evtop.ranked(P)[0], 1)}
    for r in sorted([r for r in P if r["team"] == ev["winner"]], key=lambda r: -r["z"]):
        if r["ign"].lower() in mvps: continue
        raw = 85 + 5 * r["z"] + BOOST[ev["kind"]]
        c = make(ev, r, "winner", None, place.get(id(r)))
        champ = ev["kind"] == "champions"
        c.update(id=c["id"].replace("icon-", "ev-", 1), tier="champions" if champ else "masters", icon=False, icon_kind=None,
                 ovr=max(90, round(ease(raw))), label=short_ev(ev["name"]) + " Winner")
        c["model"].update(raw=round(raw, 2), mvp_basis=None, mvp_note=None)
        winners.append(c)
_eo = [e["name"] for e in D["events"]]
cards.sort(key=lambda c: (_eo.index(c["featured_event"]), c["icon_kind"] != "mvp", -c["model"]["raw"]))
json.dump(dict(cards=cards, winners=winners, events=D["events"], mvp={str(k): v[0] for k, v in MVP.items()}, rule="ICON: an event's five best VLR ratings weighted by rounds played; 97 + 1.5 x (score - average) / SD, kept to 95-99. MVP cards are always 99."), open("icons.json", "w"), ensure_ascii=False)
for c in cards: print(f"{c['featured_event']:26} {c['icon_kind']:4} {c['ign']:10} {c['team']:5} {c['pos']:5} #{c['ev_rank']:<3} raw {c['model']['raw']:6.2f} OVR {c['ovr']}")
print(len(cards), 'cards; tags without names:', sorted({c['team'] for c in cards} - set(TEAM_NAME)))
