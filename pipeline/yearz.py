"""Per-year player scores (VCT 2023 to now), on the 2026 model's scale: every season the same way, from past.py's event
rows. League faced (at that year's strength), agents and the year's average are taken out, the line is pulled toward the
league's average by each stat's evidence, then scored like a season card. Used to find a player's best year for PRIME."""
import collections
import stats3
from model2 import ROLE, LAYER, MODEL, FACE, PAST, TEAMS, place_of

def all_rows(): return PAST.by

def role_of(rs):
    rc = collections.Counter()
    for r in rs:
        w = r["rounds"] * (1.0 if r["_reg"] else stats3.INTL)
        for a, p in r["agents"]:
            if a == "chamber": rc["Duelist"] += w * p * .5; rc["Sentinel"] += w * p * .5
            elif a in ROLE: rc[ROLE[a]] += w * p
    if not rc: return "Flex"
    tot = sum(rc.values()); top, share = rc.most_common(1)[0]
    return top if share / tot >= 0.6 else "Flex"

def target(model, role, league, year):
    """What a year's line is pulled toward: the league's average that year."""
    t = model.target(role, league); a, b = PAST.level.get(year), PAST.level[2026]
    if a and league in a:
        for s, k in PAST.scale.items(): t[s] += k * (a[league] - b[league])
    return t
def z_of(rs, role, year):
    lg = collections.Counter()
    for r in rs: lg[PAST.league_of(r)] += r["rounds"]
    lg = lg.most_common(1)[0][0]
    S = MODEL.shrink(*PAST.line(rs, True), target(MODEL, role, lg, year)); F = FACE.shrink(*PAST.line(rs, False), target(FACE, role, lg, year))
    return MODEL.zscore(S), FACE.attrs(F, role)

def shown(r, k): return None if k in r.get("est", ()) and k != "R" else r.get(k)      # an estimated ADR or KAST feeds the score but is not printed as if recorded
def wavg(rs, k):
    v = [(shown(r, k), r["rounds"]) for r in rs if shown(r, k) is not None]
    t = sum(w for _, w in v); return sum(x * w for x, w in v) / t if t else None

def year_scores(rs):
    """{year: dict(z, AF, role, rounds, maps, team, R, stats, events)} for one player's rows."""
    out = {}
    for yr in sorted({r["_yr"] for r in rs}):
        yrs = [r for r in rs if r["_yr"] == yr]
        role = role_of(yrs); z, AF = z_of(yrs, role, yr)
        tm = collections.Counter()
        for r in yrs: tm[r["team"]] += r["rounds"]
        rounds = sum(r["rounds"] for r in yrs); maps = sum(r["maps"] or 0 for r in yrs)
        stats = {k: wavg(yrs, k) for k in ("R", "ACS", "KD", "KAST", "ADR", "KPR", "APR")}
        kd = [(r["KPR"] * r["rounds"], r["KD"]) for r in yrs if r["KPR"] and r["KD"]]                    # the year's kills over its deaths, not an average of event ratios
        if kd: stats["KD"] = sum(k for k, _ in kd) / sum(k / d for k, d in kd)
        fk, fd = wavg(yrs, "_fkpr"), wavg(yrs, "_fdpr")                  # first kills / deaths per round
        rd = lambda v, d=None: None if v is None else round(v) if d is None else round(v, d); pc = lambda v, d=None: rd(None if v is None else 100 * v, d)
        out[yr] = dict(z=z, AF=AF, role=role, rounds=rounds, maps=maps, team=tm.most_common(1)[0][0], R=stats["R"],
                       est=sum(r["rounds"] for r in yrs if "R" in r.get("est", ())) >= 0.5 * rounds,         # most of the rating line is estimated: printed with a "~"
                       stats=dict(R=rd(stats["R"], 2), ACS=rd(stats["ACS"]), KD=rd(stats["KD"], 2), KAST=rd(stats["KAST"]), ADR=rd(stats["ADR"], 1), KPR=rd(stats["KPR"], 2),
                                  APR=rd(stats["APR"], 2), FK=pc(fk, 1), FD=pc(fd, 1), CL=rd(wavg(yrs, "CL"), 1), maps=int(maps), rounds=int(rounds)),
                       events=[dict(code=r["_code"], event=r["_ev"], team=r["team"], placement=place_of(r["ev"], TEAMS[r["team"]][1], r["team"]) or "Group stage" if yr == 2026 and r.get("ev") and r["team"] in TEAMS else None, maps=int(r["maps"] or 0),
                                    rounds=int(r["rounds"]), R=r["R"], R_est="R" in r.get("est", ()), ACS=r["ACS"], KD=r["KD"], KAST=shown(r, "KAST"), ADR=shown(r, "ADR"),
                                    KPR=r["KPR"], APR=r["APR"], FK=pc(r["_fkpr"]), FD=pc(r["_fdpr"]), HS=r.get("HS"), CL=r.get("CL"),
                                    clw=None, cla=None, agents=[list(a) for a in r["agents"][:3]]) for r in yrs])
    return out
