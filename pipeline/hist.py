import json, collections
import build_cards2 as b
from model2 import RW, ROLE, TEAMS, MODEL, FACE, LAYER, players as P26
import stats3, numpy as np, statistics as st
o = json.load(open("old_rows.json")); meta = o["meta"]
def t2name(slug):
    s = slug.replace("challengers-2026-", "").replace("china-evolution-series-2026-", "CN Evo ").replace("vct-2026-china-threshold", "CN Threshold")
    return " ".join(w.capitalize() if not w.isupper() else w for w in s.replace("-", " ").split())[:22]
def info(title):
    if title.startswith("T2 2026: "): return 2026, "T2", t2name(title[9:]), None
    yr = 2026 if "2026" in title else 2025 if "2025" in title else 2024
    if "Champions 20" in title: return yr, "CH", "Shanghai" and "Champions", None
    if "Masters" in title: return yr, "M", title.split("Masters ")[1].replace(" 2025", ""), None
    reg = [r for r in ("Americas", "EMEA", "Pacific", "China") if r in title][0]
    code = "KO" if "Kickoff" in title else "S1" if "Stage 1" in title else "S2"
    return yr, code, {"KO": "Kickoff", "S1": "Stage 1", "S2": "Stage 2"}[code], reg
W = {"KO": 1, "S1": 1.5, "S2": 2, "M": 3, "CH": 4, "T2": 1.2}; YW = {2026: 1.5, 2025: 1.0, 2024: 0.6}
POS = {"Duelist": "DUEL", "Initiator": "INIT", "Sentinel": "SENTI", "Controller": "CTRL", "Flex": "FLEX"}
c27 = json.load(open("cards2027.json"))
by = collections.defaultdict(list)
for r in o["rows"]:
    if r["rounds"] and r["R"] is not None: by[r["pid"]].append(r)
# 2026 tier-2 games (Challengers, China Evolution Series, China Threshold): weaker field
T2 = json.load(open("t2_rows.json")); T2_ADJ = -0.12
for r in T2["rows"]:
    if r["rounds"] and r["R"] is not None:
        eid = "8" + str(r["eid"]); meta[eid] = "T2 2026: " + T2["meta"][r["eid"]]
        by[r["pid"]].append(dict(r, eid=eid, tier2=True))
# 2026 games for teams outside the card set (play-in / qualifier teams)
EV26 = {"KO": "Kickoff", "S1": "Stage 1", "S2": "Stage 2", "M1": "Masters Santiago", "M2": "Masters London", "CH": "Champions 2026"}
for r in json.load(open("rows.json")):
    if r["rounds"] and r["R"] is not None:
        eid = "9" + str(r["eid"]); r = dict(r, eid=eid, playin=r["team"] not in TEAMS)
        meta[eid] = ("VCT 2026: " + (r["region"] + " " if r["region"] != "Intl" else "") + EV26[r["ev"]])
        by[r["pid"]].append(r)
SWT = {"KO": 1.0, "S1": 1.2, "S2": 1.4, "M": 1.5, "CH": 1.75, "T2": 1.0}
G = LAYER.gamma
def row_factor(r, k):
    """Opponent strength for event-level rows: domestic rows face their league's average (Riot GPR), internationals the global average."""
    yr, code, _, reg = info(meta[r["eid"]])
    d = (stats3.LEAGUE_ELO[reg] - LAYER.eref) / 100 if reg else 0.0
    f = 1 / (1 + G[k] * d)
    if r.get("tier2") and k in ("R", "kpr", "adr", "fkpr"): f *= 1 + T2_ADJ   # weaker field (K/D down 12% through kills)
    return f
def agent_norm(r, v, k):
    tot = sum(p for _, p in r["agents"]) or 1
    m = sum(p * LAYER.agent_mean[k].get(a, LAYER.agent_mean[k]["_all"]) for a, p in r["agents"]) / tot
    return v - m + LAYER.agent_mean[k]["_all"]
def fallback(rs, rel_w=None):
    """Season-style stats from event totals (no map data): missing pieces fall back to the role mean via shrinkage."""
    acc = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in rs:
        yr, code, _, _ = info(meta[r["eid"]]); n = r["rounds"]; w = SWT[code] * n * (rel_w or {}).get(yr, 1)
        kpr = r["KPR"]; kd = r["KD"] or 1; vals = dict(R=r["R"], kpr=kpr, dpr=kpr / kd if kd else None, apr_n=agent_norm(r, r["APR"] or 0, "apr"),
            fkpr_n=agent_norm(r, (r["FK"] or 0) / n, "fkpr"), fdpr_n=agent_norm(r, (r["FD"] or 0) / n, "fdpr"), adr=r["ADR"], kast=r["KAST"])
        for k, v in vals.items():
            if v is None: continue
            base = k[:-2] if k.endswith("_n") else k
            v = v * row_factor(r, base) if base in G else v
            acc[k][0] += w * v; acc[k][1] += w; acc[k][2] += n * (0.5 if r.get("tier2") else 1)   # Challengers rounds count half toward the sample
    S = {k: a / b for k, (a, b, _) in acc.items() if b}; n = {k: c for k, (_, _, c) in acc.items()}
    return S, n
def role_of(rs, w):
    rc = collections.Counter()
    for r in rs:
        for a, p in r["agents"]:
            if a == "chamber": rc["Duelist"] += w(r) * p * .5; rc["Sentinel"] += w(r) * p * .5
            elif a in ROLE and ROLE[a] in RW: rc[ROLE[a]] += w(r) * p
    tot = sum(rc.values()) or 1; top, share = rc.most_common(1)[0]
    return top if share / tot >= 0.6 else "Flex"
FXMAP = {"R": "R", "kpr": "kpr", "dpr": "dpr", "adr": "adr", "kast": "kast", "apr_n": "apr", "fkpr_n": "fkpr", "fdpr_n": "fdpr"}
def z_of(rs, role, rel_w=None):
    S, n = fallback(rs, rel_w)
    SF = FACE.shrink(S, n, FACE.role_mean[role]); AF = FACE.attrs(SF, role)          # card face: as played
    # rating: remove agent effects using the agent mix (no map-level Operator data for these rows)
    mix = collections.Counter()
    for r in rs:
        for a, p in r["agents"]: mix[a] += r["rounds"] * p
    t = sum(mix.values()) or 1
    SR = dict(S)
    for k, base in FXMAP.items():
        if k in SR: SR[k] = SR[k] - sum(v / t * LAYER.fx[base]["agent"].get(a, 0) for a, v in mix.items())
    SR = MODEL.shrink(SR, n, MODEL.role_mean[role]); AR = MODEL.attrs(SR, role)
    return MODEL.zscore(SR, AR, role), SF, AF
# reliability of older seasons: correlation of a player's 2025 (2024) score with his 2026 score
rel = {}
for yr in (2025, 2024):
    xs, ys = [], []
    for pid, q in P26.items():
        if q["rounds"] < 300 or pid not in by: continue
        rs = [r for r in by[pid] if info(meta[r["eid"]])[0] == yr and not r.get("tier2")]
        if sum(r["rounds"] for r in rs) < 300: continue
        xs.append(z_of(rs, q["natural_role"])[0]); ys.append(q["zs"])
    rel[yr] = max(0.0, float(np.corrcoef(xs, ys)[0, 1])) if len(xs) > 20 else {2025: 0.6, 2024: 0.35}[yr]
    print("reliability", yr, round(rel[yr], 2), "from", len(xs), "players")
rel[2026] = 1.0
PRIOR = st.mean(q["zs"] for q in P26.values() if q["rounds"] >= 300 and q["rookie"])   # average first-year VCT player
print("prior (first-year players' mean z)", round(PRIOR, 2))
for c in c27["cards"]:
    if not c["unrated"] or c["pid"] not in by: continue
    rs = sorted(by[c["pid"]], key=lambda r: int(r["eid"]))
    def w(r):
        yr, code, _, _ = info(meta[r["eid"]]); return SWT[code] * rel[yr] * r["rounds"]
    role = role_of(rs, w)
    z_all, S, a = z_of(rs, role, rel)
    last = max(info(meta[r["eid"]])[0] for r in rs)
    z = PRIOR + rel[last] * (z_all - PRIOR)      # carry the score, not the raw stats, toward a first-year prior
    ovr = round(b.soft(b.ovr_from(z, b._tmu)))   # neutral team-results score
    rounds = sum(r["rounds"] for r in rs)
    s = {k: sum(r[k] * r["rounds"] for r in rs if r[k] is not None) / max(1, sum(r["rounds"] for r in rs if r[k] is not None))
         for k in ["R", "ACS", "KD", "KAST", "ADR", "KPR", "APR", "FK", "FD", "CL"]}
    years = sorted({info(meta[r["eid"]])[0] for r in rs})
    ev = []
    for r in rs:
        yr, code, name, reg = info(meta[r["eid"]])
        ev.append(dict(code=code, event=f"{name} '{str(yr)[2:]}", team=r["team"], placement=None, maps=int(r["maps"] or 0), rounds=int(r["rounds"]),
                       R=r["R"], ACS=r["ACS"], KD=r["KD"], KAST=r["KAST"], ADR=r["ADR"], KPR=r["KPR"], APR=r["APR"], FK=r["FK"], FD=r["FD"],
                       HS=r["HS"], CL=r["CL"], clw=None, cla=None, agents=r["agents"][:3]))
    ev = ev[-6:]
    c.update(unrated=False, historical=True, hist_years=years, nat=rs[-1]["nat"], role=role, pos=POS[role], ovr=ovr, tier=b.tier_for(ovr),
             attrs=b.face(role, a, ovr), provisional=rounds < stats3.POOL_MIN, vlr=round(s["R"], 2), vlr_scope="career", events=ev,
             season=dict(R=round(s["R"], 2), ACS=round(s["ACS"]), KD=round(s["KD"], 2), KAST=round(s["KAST"]), ADR=round(s["ADR"], 1), KPR=round(s["KPR"], 2),
                         APR=round(s["APR"], 2), FK=round(s["FK"], 1), FD=round(s["FD"], 1), CL=round(s["CL"], 1), maps=int(sum(r["maps"] or 0 for r in rs)), rounds=int(rounds)),
             model=dict(role_z=round(z, 2), team_score=round(b._tmu, 2), base_ovr=ovr, igl_bonus=0, scout_adj=0),
             label=("2026 Challengers stats" if all(r.get("tier2") for r in rs) else None) or f"{'–'.join(str(y) for y in ([years[0], years[-1]] if len(years) > 1 else years))} stats")
    print(c["ign"], c["team"], role, ovr, years, round(s["R"], 2), int(rounds))
json.dump(c27, open("cards2027.json", "w"), ensure_ascii=False)
