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
from model2 import RW, ROLE, TEAMS, MODEL, FACE, LAYER, players as P26
import stats3, numpy as np, statistics as st, vlr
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
for r in _r26:
    if r["rounds"]:
        eid = "9" + str(r["eid"])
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

# vlr.gg has only the scoreboard basics (K:D, kills and assists per round, usually ACS) for most events played in China:
# all of its tier 2, and VCT China before mid-2025. Rating, ADR and KAST of those rows are estimated from the columns they
# do have, by least squares on every row that has them all (round-weighted). First kills stay unknown (role average).
_all = [r for rs in list(by.values()) + list(byT.values()) for r in rs]
def _x(r, acs):
    if None in (r.get("KPR"), r.get("KD"), r.get("APR")) or not r["KD"] or (acs and not r.get("ACS")): return None
    return [1.0, r["KPR"], r["KPR"] / r["KD"], r["APR"]] + ([r["ACS"] / 100] if acs else [])
def impute(target, digits):
    fits = {}
    for acs in (True, False):
        have = [(x, r) for r in _all if r.get(target) is not None and r["rounds"] >= 60 for x in [_x(r, acs)] if x]
        X = np.array([x for x, _ in have]); y = np.array([r[target] for _, r in have]); sw = np.sqrt(np.array([r["rounds"] for _, r in have]))
        beta = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)[0]
        fits[acs] = (beta, float(np.sqrt(np.average((X @ beta - y) ** 2, weights=sw ** 2))), len(have))
    n = 0
    for r in [r for r in _all if r.get(target) is None]:
        acs = bool(r.get("ACS")); x = _x(r, acs)
        if x: r[target] = round(float(np.dot(fits[acs][0], x)), digits); r.setdefault("est", []).append(target); n += 1
    print(f"{target} estimated for {n} rows without one (fit on {fits[True][2]} rows; typical error {fits[True][1]:.3g} with ACS, {fits[False][1]:.3g} without)")
for _t, _d in (("ADR", 1), ("KAST", 1), ("R", 2)): impute(_t, _d)
for d in (by, byT):
    for pid in list(d): d[pid] = [r for r in d[pid] if r["R"] is not None]

SWT = {"KO": 1.0, "S1": 1.2, "S2": 1.4, "M": 1.5, "CH": 1.75, "T2": 1.0, "T3": 1.0}
G = LAYER.gamma
TF = {}                                   # tier -> {stat: factor}; filled by the fit below
def yr_of(r): return info(meta[r["eid"]])[0]
def rounds_of(rs): return sum(r["rounds"] for r in rs)
def row_factor(r, k):
    """Brings a row to one scale. VCT rows: domestic rows face their league's average (Riot GPR), internationals the global
    average. Rows below VCT: the fitted translation to VCT level."""
    if r.get("tier"): return TF.get(r["tier"], {}).get(k, 1.0)
    yr, code, _, reg = info(meta[r["eid"]])
    d = (stats3.LEAGUE_ELO[reg] - LAYER.eref) / 100 if reg else 0.0
    return 1 / (1 + G[k] * d)
def agent_norm(r, v, k):
    tot = sum(p for _, p in r["agents"]) or 1
    m = sum(p * LAYER.agent_mean[k].get(a, LAYER.agent_mean[k]["_all"]) for a, p in r["agents"]) / tot
    return v - m + LAYER.agent_mean[k]["_all"]
def fallback(rs, relf=None):
    """Season-style stats from event totals (no map data): missing pieces fall back to the role mean via shrinkage."""
    acc = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in rs:
        yr, code, _, _ = info(meta[r["eid"]]); n = r["rounds"]; w = SWT[code] * n * (relf(r) if relf else 1)
        kpr = r["KPR"]; kd = r["KD"] or 1; vals = dict(R=r["R"], kpr=kpr, dpr=kpr / kd if kd else None, apr_n=agent_norm(r, r["APR"] or 0, "apr"),
            fkpr_n=None if r["fkpr"] is None else agent_norm(r, r["fkpr"], "fkpr"), fdpr_n=None if r["fdpr"] is None else agent_norm(r, r["fdpr"], "fdpr"),
            adr=r["ADR"], kast=r["KAST"])
        for k, v in vals.items():
            if v is None: continue
            base = k[:-2] if k.endswith("_n") else k
            v = v * row_factor(r, base) if base in G else v
            acc[k][0] += w * v; acc[k][1] += w; acc[k][2] += n
    S = {k: a / b for k, (a, b, _) in acc.items() if b}; n = {k: c for k, (_, _, c) in acc.items()}
    return S, n
def role_of(rs, w):
    rc = collections.Counter()
    for r in rs:
        for a, p in r["agents"]:
            if a == "chamber": rc["Duelist"] += w(r) * p * .5; rc["Sentinel"] += w(r) * p * .5
            elif a in ROLE and ROLE[a] in RW: rc[ROLE[a]] += w(r) * p
    if not rc: return "Flex"
    tot = sum(rc.values()) or 1; top, share = rc.most_common(1)[0]
    return top if share / tot >= 0.6 else "Flex"
FXMAP = {"R": "R", "kpr": "kpr", "dpr": "dpr", "adr": "adr", "kast": "kast", "apr_n": "apr", "fkpr_n": "fkpr", "fdpr_n": "fdpr"}
def z_of(rs, role, relf=None):
    S, n = fallback(rs, relf)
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
        ST, _ = fallback(Tr); SV, _ = fallback(V)
        for k in ST:
            if k in SV: num[k] += w * SV[k]; den[k] += w * ST[k]
    return {(k[:-2] if k.endswith("_n") else k): num[k] / den[k] for k in num}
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

def rel_of(r):
    """How much a row says about next season: the season's own reliability, times the tier's for rows below VCT."""
    return rel[yr_of(r)] * (relT[r["tier"]] if r.get("tier") else 1.0)

def rows_for(pid):
    """A player's rows since FIRST_YEAR. Tier 3 only when there are fewer than MIN_T2 rounds anywhere else."""
    V = by.get(pid, []); t2 = [r for r in byT.get(pid, []) if r["tier"] == "T2"]; t3 = [r for r in byT.get(pid, []) if r["tier"] == "T3"]
    return V + t2 + (t3 if rounds_of(V) + rounds_of(t2) < MIN_T2 else [])
def rate(rs):
    """(z, role, face stats, face attrs, reliability) for a set of rows."""
    w = lambda r: SWT[info(meta[r["eid"]])[1]] * rel_of(r) * r["rounds"]
    role = role_of(rs, w)
    z_all, S, a = z_of(rs, role, rel_of)
    # reliability of the pooled line: the average over what went into it (same weights). A 100-round cameo in VCT does not
    # make 2,000 Challengers rounds count in full, and it is not thrown away either.
    k = sum(w(r) * rel_of(r) for r in rs) / sum(w(r) for r in rs)
    return PRIOR + k * (z_all - PRIOR), role, S, a, k      # carry the score, not the raw stats, toward a first-year prior

if __name__ == "__main__":
    c27 = json.load(open("cards2027.json"))
    for c in c27["cards"]:
        if not c["unrated"]: continue
        rs = sorted(rows_for(str(c["pid"])), key=lambda r: (yr_of(r), int(r["eid"])))
        if not rs: continue
        z, role, S, a, k = rate(rs)
        ovr = round(b.soft(b.ovr_from(z, b._tmu)))   # neutral team-results score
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
                 model=dict(role_z=round(float(z), 2), team_score=round(b._tmu, 2), base_ovr=ovr, igl_bonus=0, scout_adj=0, reliability=round(float(k), 2)),
                 label=f"{span} {kind} stats" if below else f"{span} stats")
        print(c["ign"], c["team"], role, ovr, years, round(s["R"], 2), int(rounds), "below VCT" if below else "")
    left = [(c["ign"], c["team"]) for c in c27["cards"] if c["unrated"]]
    print(len(left), "still without a rating:", left)
    json.dump(c27, open("cards2027.json", "w"), ensure_ascii=False)
