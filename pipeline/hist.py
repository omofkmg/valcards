"""Ratings for 2027 cards whose player has no 2026 VCT card: returning players (2024-2026 VCT rows) and newcomers
(their record below VCT, from t2_rows.json). Everything here is fitted on data; nothing is set per player.

Newcomers. A stat line from Challengers is not a VCT stat line, so it is translated the way baseball and hockey translate
minor-league numbers: take the players who made the same jump before (a year below VCT, then a VCT season), and for each
stat use  factor = their VCT value / their value the year before  (round-weighted). How much a translated line says about
the VCT season that follows is fitted the same way (the correlation across those players) and pulls the score toward the
average first-year player. Tier 3 (qualifiers, third-party cups) has its own factors and its own, lower, reliability and is
only used when a player has fewer than MIN_T2 rounds anywhere else.
"""
import collections, json, re
import build_cards2 as b
from model2 import ROLE, TEAMS, MODEL, FACE, PAST, players as P26
import stats3, past, yearz, numpy as np, statistics as st, vlr
from t2_pull import MIN_T2, FIRST_YEAR, MOVER_ROUNDS

o = json.load(open("old_rows.json")); meta = o["meta"]
vlr.check_fk(o["rows"], vlr.FK_UNIT["old_rows.json"], "old_rows.json")
def prep(r, unit, **kw):
    fk, fd = vlr.fk_rates(r, unit)
    if r.get("KAST") is None and not r.get("FK") and not r.get("FD"): fk = fd = None   # scoreboard-only event: first kills are not recorded there (a 0 is a blank)
    return dict(r, fkpr=fk, fdpr=fd, **kw)
_REG = [("North America", "NA"), ("LATAM North", "LAN"), ("LATAM South", "LAS"), ("Latin America", "LATAM"), ("LATAM", "LATAM"), ("Southeast Asia", "SEA"),
        ("Brazil", "BR"), ("Korea & Japan", "KR-JP"), ("Korea", "KR"), ("Japan", "JP"), ("Türkiye", "TR"), ("France", "FR"), ("Spain", "ES"), ("DACH", "DACH"),
        ("MENA", "MENA"), ("NORTH//EAST", "N//E"), ("Northern Europe", "N//E"), ("North: Polaris", "N//E"), ("East Surge", "East"), ("EMEA", "EMEA"),
        ("Italy", "IT"), ("Portugal", "PT"), ("Thailand", "TH"), ("Indonesia", "ID"), ("Philippines", "PH"), ("Malaysia/Singapore", "MY/SG"),
        ("Taiwan/Hong Kong", "TW/HK"), ("South Asia", "S Asia"), ("Oceania", "OCE"), ("Vietnam", "VN")]
_PHASE = [(r"(?:Stage|Split) (\d)", r"St \1"), (r"Kickoff", "KO"), (r"Season Finals|LAN Finals|Regional Playoffs|Finals", "Finals"), (r"Promotion(/Relegation)?", "Promo"),
          (r"Road to Ascension", "RtA"), (r"Masters", "Masters"), (r"Showdown", "Showdown"), (r"Consolidation", "Consol"), (r"ECLIPSE", "Eclipse")]
def tname(name):
    """Short event name for the card's event table (the columns are narrow): 'Challengers 2026: Japan Split 2' -> 'JP St 2'."""
    if re.search(r"Ascension", name) and "Road to" not in name: return "Ascension"
    if "China Evolution Series" in name:
        m = re.search(r"Act (\d)", name); return "CN Evo " + (f"Act {m.group(1)}" if m else "Epilogue" if "Epilogue" in name else "").strip()
    if "Threshold" in name: return "CN Threshold"
    m = re.search(r"China National Tournament Season (\d+)", name)
    if m: return f"VCNT S{m.group(1)}" + (" Quals" if "Qualifier" in name else "")
    if "Challengers" in name:
        reg = next((b for a, b in _REG if a in name), "")
        ph = next((re.sub(p, r, re.search(p, name).group(0)) for p, r in _PHASE if re.search(p, name)), "")
        if reg or ph: return (reg + " " + ph).strip()
    s = re.sub(r"^(VCT|Champions Tour) 20\d\d:? ", "", name)
    s = re.sub(r"\b20\d\d\b:?", "", s).replace("Qualifiers", "Quals").replace("Qualifier", "Quals").replace("  ", " ").strip(" :-")
    return s if len(s) <= 16 else s[:15].rstrip() + "…"
def info(title):
    m = re.match(r"(T[23]) (20\d\d): (.*)", title)
    if m: return int(m.group(2)), m.group(1), tname(m.group(3)), None
    yr = 2026 if "2026" in title else 2025 if "2025" in title else 2024
    if "Champions 20" in title: return yr, "CH", "Champions", None
    if "Masters" in title: return yr, "M", title.split("Masters ")[1].replace(" 2025", ""), None
    reg = [r for r in ("Americas", "EMEA", "Pacific", "China") if r in title][0]
    code = "KO" if "Kickoff" in title else "S1" if "Stage 1" in title else "S2"
    return yr, code, {"KO": "Kickoff", "S1": "Stage 1", "S2": "Stage 2"}[code], reg
POS = {"Duelist": "DUEL", "Initiator": "INIT", "Sentinel": "SENTI", "Controller": "CTRL", "Flex": "FLEX"}

# ---------------------------------------------------------------------------------------------------- rows
by = collections.defaultdict(list)       # VCT rows 2024-2026
for r in o["rows"]:
    if r["rounds"]: by[r["pid"]].append(prep(r, vlr.FK_UNIT["old_rows.json"]))
# 2026 VCT rows, including teams outside the card set (play-in / qualifier teams)
EV26 = {"KO": "Kickoff", "S1": "Stage 1", "S2": "Stage 2", "M1": "Masters Santiago", "M2": "Masters London", "CH": "Champions 2026"}
_r26 = json.load(open("rows.json")); vlr.check_fk(_r26, vlr.FK_UNIT["rows.json"], "rows.json")
_r26_code = {}
for r in _r26:
    if r["rounds"]:
        eid = "9" + str(r["eid"]); _r26_code[eid] = r["ev"]
        meta[eid] = ("VCT 2026: " + (r["region"] + " " if r["region"] != "Intl" else "") + EV26[r["ev"]])
        by[r["pid"]].append(prep(r, vlr.FK_UNIT["rows.json"], eid=eid, playin=r["team"] not in TEAMS))
# below VCT, 2024-2026: tier 2 (Challengers leagues, Ascension, China Evolution Series / Threshold) and tier 3
byT = collections.defaultdict(list)
T = json.load(open("t2_rows.json", encoding="utf-8"))
for eid, rows in T["rows"].items():
    e = T["events"][eid]
    if e["tier"] not in ("T2", "T3") or e["year"] < FIRST_YEAR: continue
    key = "8" + eid; meta[key] = f"{e['tier']} {e['year']}: {e['name']}"
    for a in rows:
        r = dict(zip(T["cols"], a))
        if r["rounds"]: byT[r["pid"]].append(prep(r, vlr.FK_UNIT["t2_rows.json"], eid=key, tier=e["tier"], tier2=True))

for _n in past.impute([r for rs in list(by.values()) + list(byT.values()) for r in rs]): print(_n)
for d in (by, byT):
    for pid in list(d): d[pid] = [r for r in d[pid] if r["R"] is not None]

TF = {}                                   # tier -> {stat: factor}; filled by the fit below
def yr_of(r): return info(meta[r["eid"]])[0]
def rounds_of(rs): return sum(r["rounds"] for r in rs)
for rs in list(by.values()) + list(byT.values()):
    for r in rs:
        kpr = r["KPR"]; t = meta[r["eid"]]; r["_v"] = dict(R=r["R"], kpr=kpr, dpr=kpr / (r["KD"] or 1), apr=r["APR"] or 0.0, fkpr=r["fkpr"], fdpr=r["fdpr"], adr=r["ADR"], kast=r["KAST"])
        if r.get("tier"): r["_yr"] = yr_of(r); continue
        yr, code, _, reg = info(t); r["_yr"], r["_reg"] = yr, reg; r["_title"] = t if yr < 2026 or reg else past.EV26[_r26_code[r["eid"]]]
def value(r, s, agents=True):
    """One stat of one row on the VCT scale of 2026. VCT rows: the league faced and the agents taken out (past.py). Rows
    below VCT: the fitted translation to VCT level, agents taken out."""
    if not r.get("tier"): return PAST.value(r, s, agents)
    v = r["_v"][s]
    return None if v is None else (v - (PAST._agents(r, s) if agents else 0.0)) * TF.get(r["tier"], {}).get(s, 1.0)
def line(rs, agents=True, relf=None):
    S, n = {}, {}
    for s in past.BASE:
        v = [(value(r, s, agents), r["rounds"] * (stats3.INTL if not r.get("tier") and not r["_reg"] else 1.0) * (relf(r) if relf else 1.0)) for r in rs]; v = [x for x in v if x[0] is not None and x[1]]
        t = sum(w for _, w in v)
        if t: S[s] = sum(a * w for a, w in v) / t; n[s] = t
    return S, n
def role_of(rs, w):
    rc = collections.Counter()
    for r in rs:
        for a, p in r["agents"]:
            if a == "chamber": rc["Duelist"] += w(r) * p * .5; rc["Sentinel"] += w(r) * p * .5
            elif a in ROLE: rc[ROLE[a]] += w(r) * p
    if not rc: return "Flex"
    tot = sum(rc.values()) or 1; top, share = rc.most_common(1)[0]
    return top if share / tot >= 0.6 else "Flex"
def z_of(rs, role, relf=None):
    """(score, face stats, face numbers) of a set of rows, pulled toward the average VCT line by each stat's evidence."""
    S = MODEL.shrink(*line(rs, True, relf), MODEL.target(role)); F = FACE.shrink(*line(rs, False, relf), FACE.target(role))
    return MODEL.zscore(S), F, FACE.attrs(F, role)

# ---------------------------------------------------------------------------------------------------- fits
# reliability of older VCT seasons: correlation of a player's 2025 (2024) score with his 2026 score
rel = {}
for yr in (2025, 2024):
    xs, ys = [], []
    for pid, q in P26.items():
        if q["rounds"] < 300 or pid not in by: continue
        rs = [r for r in by[pid] if yr_of(r) == yr]
        if rounds_of(rs) < 300: continue
        xs.append(z_of(rs, q["natural_role"])[0]); ys.append(q["zs"])
    rel[yr] = max(0.0, float(np.corrcoef(xs, ys)[0, 1])) if len(xs) > 20 else {2025: 0.6, 2024: 0.35}[yr]
    print("reliability", yr, round(rel[yr], 2), "from", len(xs), "players")
rel[2026] = 1.0
PRIOR = st.mean(q["zs"] for q in P26.values() if q["rounds"] >= 300 and q["rookie"])   # average first-year VCT player
print("prior (first-year players' mean z)", round(PRIOR, 2))

def movers(tier, years=(2025, 2026)):
    """Players who had MOVER_ROUNDS at this tier in one year and MOVER_ROUNDS in VCT the next, without being VCT regulars
    the year before: [(pid, arrival year, tier rows, VCT rows, weight)]. Weight: harmonic mean of the two round counts."""
    out = []
    for t in years:
        for pid, vr in by.items():
            V = [r for r in vr if yr_of(r) == t]; nV = rounds_of(V)
            if nV < MOVER_ROUNDS or rounds_of([r for r in vr if yr_of(r) == t - 1]) >= MOVER_ROUNDS: continue
            Tr = [r for r in byT.get(pid, []) if r["tier"] == tier and yr_of(r) == t - 1]; nT = rounds_of(Tr)
            if nT >= MOVER_ROUNDS: out.append((pid, t, Tr, V, 2 * nT * nV / (nT + nV)))
    return out
def fit_factors(pairs):
    """{stat: VCT value / value the year before}, round-weighted over the movers."""
    num = collections.defaultdict(float); den = collections.defaultdict(float)
    for pid, t, Tr, V, w in pairs:
        ST, _ = line(Tr); SV, _ = line(V)
        for k in ST:
            if k in SV: num[k] += w * SV[k]; den[k] += w * ST[k]
    return {k: num[k] / den[k] for k in num}
def vct_z(pid, t, V):
    """A mover's VCT score in his arrival year: the 2026 model's own score when he has one, else the event-row score."""
    q = P26.get(pid)
    if t == 2026 and q and q["rounds"] >= MOVER_ROUNDS: return q["zs"], q["natural_role"]
    role = role_of(V, lambda r: r["rounds"]); return z_of(V, role)[0], role
def fit_reliability(pairs):
    """Correlation between the translated line of the year before and the VCT score that followed."""
    xs, ys = [], []
    for pid, t, Tr, V, w in pairs:
        zv, role = vct_z(pid, t, V); xs.append(z_of(Tr, role)[0]); ys.append(zv)
    return (max(0.0, float(np.corrcoef(xs, ys)[0, 1])) if len(xs) > 20 else None), len(xs)
# The movers give corr(line below VCT in year t-1, VCT score in year t): a tier gap and a year gap in one number. Every
# other card on the site shows last season's level without pulling it in for the year gap (a 2026 VCT season counts in
# full), so the year gap is taken out again: tier reliability = that correlation / the VCT year-to-year correlation.
relT, corrT = {}, {}
for tier in ("T2", "T3"):
    ps = movers(tier)
    assert not TF.get(tier)
    f = fit_factors(ps); TF[tier] = f                      # the factors apply from here on
    c, n = fit_reliability(ps)
    corrT[tier] = c or 0.0                                 # too few movers to say anything from this tier: the prior alone
    relT[tier] = min(1.0, corrT[tier] / rel[2025]) if rel[2025] else 0.0
    print(f"{tier} -> VCT from {len(ps)} movers:", {k: round(v, 3) for k, v in f.items()}, "| next-season correlation", round(corrT[tier], 2), "from", n, "-> tier reliability", round(relT[tier], 2))

# The leagues below VCT differ in strength just as the VCT leagues do, and players nearly always move up in their own region:
# what arrivals did beyond (or short of) their translated line, by the league they joined, pulled to zero by 10 players.
# Tested on the 2026 arrivals with everything fitted on 2025: correlation 0.47 -> 0.56, average miss 5.6 -> 5.2 OVR.
def joined(V):
    c = collections.Counter()
    for r in V:
        if r["_reg"]: c[r["_reg"]] += r["rounds"]
    return c.most_common(1)[0][0] if c else None
def league_shift(pairs, k, prior):
    e = collections.defaultdict(list)
    for pid, t, Tr, V, w in pairs:
        zv, role = vct_z(pid, t, V); e[joined(V)].append(zv - (prior + k * (z_of(Tr, role)[0] - prior)))
    return {l: sum(v) / (len(v) + 10) for l, v in e.items() if l}
SHIFT = league_shift(movers("T2"), corrT["T2"], PRIOR); print("arrivals by league joined, beyond their translated line (z):", {l: round(v, 2) for l, v in SHIFT.items()})

def rel_of(r):
    """How much a row says about next season: the season's own reliability, times the tier's for rows below VCT."""
    return rel[yr_of(r)] * (relT[r["tier"]] if r.get("tier") else 1.0)

def rows_for(pid):
    """A player's rows since FIRST_YEAR. Tier 3 only when there are fewer than MIN_T2 rounds anywhere else."""
    V = by.get(pid, []); t2 = [r for r in byT.get(pid, []) if r["tier"] == "T2"]; t3 = [r for r in byT.get(pid, []) if r["tier"] == "T3"]
    return V + t2 + (t3 if rounds_of(V) + rounds_of(t2) < MIN_T2 else [])
def rate(rs, league=None):
    """(z, role, face stats, face attrs, reliability) for a set of rows. league: where he plays now, for rows below VCT."""
    w = lambda r: (stats3.INTL if not r.get("tier") and not r["_reg"] else 1.0) * rel_of(r) * r["rounds"]
    if not sum(w(r) for r in rs):                                    # his rows say nothing about VCT (a tier with too few movers): the average first-year player
        role = role_of(rs, lambda r: r["rounds"]); S = FACE.shrink({}, {}, FACE.target(role)); return PRIOR, role, S, FACE.attrs(S, role), 0.0
    role = role_of(rs, w)
    z_all, S, a = z_of(rs, role, rel_of)
    # reliability of the pooled line: the average over what went into it (same weights). A 100-round cameo in VCT does not
    # make 2,000 Challengers rounds count in full, and it is not thrown away either.
    k = sum(w(r) * rel_of(r) for r in rs) / sum(w(r) for r in rs)
    low = sum(w(r) for r in rs if r.get("tier")) / sum(w(r) for r in rs)
    return PRIOR + k * (z_all - PRIOR) + low * SHIFT.get(league, 0.0), role, S, a, k      # carry the score, not the raw stats, toward a first-year prior

if __name__ == "__main__":
    c27 = json.load(open("cards2027.json")); start27 = {}
    for c in c27["cards"]:
        if not c["unrated"]: continue
        rs = sorted(rows_for(str(c["pid"])), key=lambda r: (yr_of(r), int(r["eid"])))
        if not rs: continue
        z, role, S, a, k = rate(rs, c.get("region"))
        ovr = b.regular(z); start27[str(c["pid"])] = dict(z=round(float(z), 4), rel=round(float(k), 4), role=role, face={s: round(float(v), 6) for s, v in S.items()})
        rounds = rounds_of(rs)
        shown = lambda r, key: None if key in r.get("est", ()) and key != "R" else r.get(key)       # estimated ADR / KAST feed the rating but are not printed as if recorded
        def wavg(key, f=shown):
            q = [r for r in rs if f(r, key) is not None]
            return sum(f(r, key) * r["rounds"] for r in q) / rounds_of(q) if q else None
        rd = lambda v, d=None: None if v is None else (round(v) if d is None else round(v, d))
        s = {key: wavg(key) for key in ["R", "ACS", "KD", "KAST", "ADR", "KPR", "APR", "CL"]}
        s["FK"] = wavg("fkpr"); s["FD"] = wavg("fdpr")                  # shown per 100 rounds, like every other card
        s["FK"] = None if s["FK"] is None else 100 * s["FK"]; s["FD"] = None if s["FD"] is None else 100 * s["FD"]
        r_est = rounds_of([r for r in rs if "R" in r.get("est", ())]) >= 0.5 * rounds   # most of the rating line is estimated: the site prints it with a "~"
        years = sorted({yr_of(r) for r in rs})
        ev = []
        for r in rs:
            yr, code, name, reg = info(meta[r["eid"]])
            ev.append(dict(code="T2" if r.get("tier") else code, event=f"{name} '{str(yr)[2:]}", team=r["team"], placement=None, maps=int(r["maps"] or 0), rounds=int(r["rounds"]),
                           R=r["R"], R_est="R" in r.get("est", ()), ACS=r["ACS"], KD=r["KD"], KAST=shown(r, "KAST"), ADR=shown(r, "ADR"), KPR=r["KPR"], APR=r["APR"],
                           FK=None if r["fkpr"] is None else round(100 * r["fkpr"]), FD=None if r["fdpr"] is None else round(100 * r["fdpr"]),
                           HS=r["HS"], CL=r["CL"], clw=None, cla=None, agents=r["agents"][:3]))
        ev = ev[-6:]
        below = all(r.get("tier") for r in rs)                # no VCT game yet: a true newcomer
        kind = "Challengers" if all(re.search(r"Challengers|Ascension", meta[r["eid"]]) for r in rs) else "tier-2" if all(r.get("tier") == "T2" for r in rs) else "pre-VCT"
        span = "–".join(str(y) for y in ([years[0], years[-1]] if len(years) > 1 else years))
        c.update(unrated=False, historical=True, hist_years=years, nat=rs[-1]["nat"], role=role, pos=POS[role], ovr=ovr, tier=b.tier_for(ovr),
                 rookie=below, attrs=b.face(role, a, ovr), provisional=rounds < stats3.POOL_MIN, vlr=round(s["R"], 2), vlr_est=r_est, vlr_scope="career", events=ev,
                 season=dict(R=round(s["R"], 2), ACS=rd(s["ACS"]), KD=rd(s["KD"], 2), KAST=rd(s["KAST"]), ADR=rd(s["ADR"], 1), KPR=rd(s["KPR"], 2),
                             APR=rd(s["APR"], 2), FK=rd(s["FK"], 1), FD=rd(s["FD"], 1), CL=rd(s["CL"], 1), maps=int(sum(r["maps"] or 0 for r in rs)), rounds=int(rounds)),
                 model=dict(role_z=round(float(z), 2), base_ovr=ovr, reliability=round(float(k), 2)),
                 label=f"{span} {kind} stats" if below else f"{span} stats")
        print(c["ign"], c["team"], role, ovr, years, round(s["R"], 2), int(rounds), "below VCT" if below else "")
    left = [(c["ign"], c["team"]) for c in c27["cards"] if c["unrated"]]
    print(len(left), "still without a rating:", left)
    json.dump(c27, open("cards2027.json", "w"), ensure_ascii=False)
    json.dump(start27, open("start27.json", "w"))               # where these players' 2027 lines start (season27.py): the score, how much it says, the card's face
