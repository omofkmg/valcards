"""Per-year player scores from event-level stats (VCT 2023 to now), on the 2026 model's scale.

Same steps as hist.py, for every season the same way: opponent strength by league (Riot GPR league ratings),
each agent's average taken out of the role stats, every stat shrunk toward the role average by the 2026 per-stat
reliability k, then the 2026 role-relative score (stats3.Model.zscore). Event-level rows have no multi-kill,
clutch-round or plant data, so those parts sit at the role average for every year alike.
Used to find each player's best year for his PRIME card."""
import json, collections, os
import stats3, vlr
from model2 import ROLE, RW, LAYER, MODEL, FACE

HERE = os.path.dirname(os.path.abspath(__file__))
# evidence weight per round, as in the 2026 model: internationals 1.5, China league 0.5
EVID = stats3.EVID
SWT = {"KO": 1.0, "S1": 1.2, "S2": 1.4, "L": 1.3, "LCQ": 1.1, "M": 1.5, "CH": 1.75}
REGIONS = ("Americas", "EMEA", "Pacific", "China")
G = LAYER.gamma

def info(title):
    """(year, code, region or None, short name) from a vlr.gg event title."""
    yr = next(int(y) for y in ("2028", "2027", "2026", "2025", "2024", "2023") if y in title)
    reg = next((r for r in REGIONS if r in title), None)
    if "Last Chance" in title or "China Qualifier" in title: code = "LCQ"
    elif "Lock-In" in title or "LOCK//IN" in title or "Masters" in title: code, reg = "M", None
    elif "Valorant Champions 20" in title or title.startswith("Champions 20"): code, reg = "CH", None
    elif "Kickoff" in title: code = "KO"
    elif "Stage 1" in title: code = "S1"
    elif "Stage 2" in title: code = "S2"
    elif "League" in title: code = "L"
    else: code = "S1"
    short = title.split(": ", 1)[-1].replace("Valorant ", "").replace(f" {yr}", "")
    return yr, code, reg, short

def _load(path):
    p = os.path.join(HERE, path)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None

EV26 = {"KO": "Kickoff", "S1": "Stage 1", "S2": "Stage 2", "M1": "Valorant Masters Santiago 2026",
        "M2": "Valorant Masters London 2026", "CH": "Valorant Champions 2026"}
def all_rows():
    """Every VCT event-level row we have, keyed by player id, each with _yr/_code/_reg/_ev."""
    by = collections.defaultdict(list)
    def add(r, title):
        if not r.get("rounds") or r.get("R") is None: return
        yr, code, reg, short = info(title)
        by[str(r["pid"])].append(dict(r, _yr=yr, _code=code, _reg=reg, _ev=f"{short} '{str(yr)[2:]}"))
    def rates(r, f):   # first kills / deaths per round: the files do not share a unit (see vlr.FK_UNIT)
        fk, fd = vlr.fk_rates(r, vlr.FK_UNIT[f]); return dict(r, _fkpr=fk or 0.0, _fdpr=fd or 0.0)
    for f in ("rows23.json", "old_rows.json", "rows27.json"):
        d = _load(f)
        if not d: continue
        vlr.check_fk(d["rows"], vlr.FK_UNIT[f], f)
        for r in d["rows"]: add(rates(r, f), d["meta"][str(r["eid"])])
    for r in _load("rows.json") or []:
        t = EV26[r["ev"]] if r["ev"] in ("M1", "M2", "CH") else f"VCT 2026: {r['region']} {EV26[r['ev']]}"
        add(rates(r, "rows.json"), t)
    return by

def row_factor(r, k):
    d = (stats3.LEAGUE_ELO[r["_reg"]] - LAYER.eref) / 100 if r["_reg"] in stats3.LEAGUE_ELO else 0.0
    return 1 / (1 + G[k] * d)

def agent_norm(r, v, k):
    tot = sum(p for _, p in r["agents"]) or 1
    m = sum(p * LAYER.agent_mean[k].get(a, LAYER.agent_mean[k]["_all"]) for a, p in r["agents"]) / tot
    return v - m + LAYER.agent_mean[k]["_all"]

def fallback(rs):
    acc = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    for r in rs:
        n = r["rounds"]; w = SWT[r["_code"]] * n
        kpr = r["KPR"]; kd = r["KD"] or 1
        vals = dict(R=r["R"], kpr=kpr, dpr=kpr / kd if kd else None, apr_n=agent_norm(r, r["APR"] or 0, "apr"),
                    fkpr_n=agent_norm(r, r["_fkpr"], "fkpr"), fdpr_n=agent_norm(r, r["_fdpr"], "fdpr"),
                    adr=r["ADR"], kast=r["KAST"])
        for k, v in vals.items():
            if v is None: continue
            base = k[:-2] if k.endswith("_n") else k
            if base in G: v = v * row_factor(r, base)
            acc[k][0] += w * v; acc[k][1] += w; acc[k][2] += n * EVID.get(r["_reg"] or "Intl", 1.0)
    return {k: a / b for k, (a, b, _) in acc.items() if b}, {k: c for k, (_, _, c) in acc.items()}

def role_of(rs):
    rc = collections.Counter()
    for r in rs:
        w = SWT[r["_code"]] * r["rounds"]
        for a, p in r["agents"]:
            if a == "chamber": rc["Duelist"] += w * p * .5; rc["Sentinel"] += w * p * .5
            elif a in ROLE and ROLE[a] in RW: rc[ROLE[a]] += w * p
    if not rc: return "Flex"
    tot = sum(rc.values()); top, share = rc.most_common(1)[0]
    return top if share / tot >= 0.6 else "Flex"

FXMAP = {"R": "R", "kpr": "kpr", "dpr": "dpr", "adr": "adr", "kast": "kast", "apr_n": "apr", "fkpr_n": "fkpr", "fdpr_n": "fdpr"}
def z_of(rs, role):
    S, n = fallback(rs)
    SF = FACE.shrink(S, n, FACE.role_mean[role]); AF = FACE.attrs(SF, role)
    mix = collections.Counter()
    for r in rs:
        for a, p in r["agents"]: mix[a] += r["rounds"] * p
    t = sum(mix.values()) or 1
    SR = dict(S)
    for k, base in FXMAP.items():
        if k in SR: SR[k] = SR[k] - sum(v / t * LAYER.fx[base]["agent"].get(a, 0) for a, v in mix.items())
    SR = MODEL.shrink(SR, n, MODEL.role_mean[role]); AR = MODEL.attrs(SR, role)
    return MODEL.zscore(SR, AR, role), AF

def wavg(rs, k):
    v = [(r[k], r["rounds"]) for r in rs if r.get(k) is not None]
    t = sum(w for _, w in v); return sum(x * w for x, w in v) / t if t else None

def year_scores(rs):
    """{year: dict(z, AF, role, rounds, maps, team, R, stats, events)} for one player's rows."""
    out = {}
    for yr in sorted({r["_yr"] for r in rs}):
        yrs = [r for r in rs if r["_yr"] == yr]
        role = role_of(yrs); z, AF = z_of(yrs, role)
        tm = collections.Counter()
        for r in yrs: tm[r["team"]] += r["rounds"]
        rounds = sum(r["rounds"] for r in yrs); maps = sum(r["maps"] or 0 for r in yrs)
        stats = {k: wavg(yrs, k) for k in ("R", "ACS", "KD", "KAST", "ADR", "KPR", "APR")}
        fk = sum(r["_fkpr"] * r["rounds"] for r in yrs); fd = sum(r["_fdpr"] * r["rounds"] for r in yrs)   # first kills / deaths in the year
        out[yr] = dict(z=z, AF=AF, role=role, rounds=rounds, maps=maps, team=tm.most_common(1)[0][0], R=stats["R"],
                       stats=dict(R=round(stats["R"], 2), ACS=round(stats["ACS"] or 0), KD=round(stats["KD"] or 0, 2),
                                  KAST=round(stats["KAST"] or 0), ADR=round(stats["ADR"] or 0, 1), KPR=round(stats["KPR"] or 0, 2),
                                  APR=round(stats["APR"] or 0, 2), FK=round(fk / rounds * 100, 1), FD=round(fd / rounds * 100, 1),
                                  CL=round(wavg(yrs, "CL") or 0, 1), maps=int(maps), rounds=int(rounds)),
                       events=[dict(code=r["_code"], event=r["_ev"], team=r["team"], placement=None, maps=int(r["maps"] or 0),
                                    rounds=int(r["rounds"]), R=r["R"], ACS=r["ACS"], KD=r["KD"], KAST=r["KAST"], ADR=r["ADR"],
                                    KPR=r["KPR"], APR=r["APR"], FK=round(100 * r["_fkpr"]), FD=round(100 * r["_fdpr"]), HS=r.get("HS"), CL=r.get("CL"),
                                    clw=None, cla=None, agents=[list(a) for a in r["agents"][:3]]) for r in yrs])
    return out
