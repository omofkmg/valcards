"""Players' lines in earlier VCT seasons (2023 on), from vlr.gg event totals, on the scale of the 2026 map model (stats3).

Used for two things: where a season card starts from (a player's own last two years instead of the league average) and which
year was a player's best (PRIME). Every row gets what the model does to a map: the level of the league he faced and the
agents he played are taken out. League levels are measured per year, from players who played both at home and at an
international that year, starting from the 2026 levels. vlr.gg's own averages drift a little from year to year, so each
stat is also set to the 2026 average."""
import collections, json, os
import numpy as np
import stats3, vlr

HERE = os.path.dirname(os.path.abspath(__file__))
REGIONS = stats3.LEAGUES
BASE = ("R", "kpr", "dpr", "apr", "fkpr", "fdpr", "adr", "kast")       # what an event total has; the rest stays at the average
EV26 = {"KO": "Kickoff", "S1": "Stage 1", "S2": "Stage 2", "M1": "Valorant Masters Santiago 2026", "M2": "Valorant Masters London 2026", "CH": "Valorant Champions 2026"}

def info(title):
    """(year, code, region or None, short name) from a vlr.gg event title."""
    yr = next(int(y) for y in ("2028", "2027", "2026", "2025", "2024", "2023") if y in title)
    reg = next((r for r in REGIONS if r in title), None)
    if "Last Chance" in title: code = "LCQ"
    elif "Lock-In" in title or "LOCK//IN" in title or "Masters" in title: code, reg = "M", None
    elif "Valorant Champions 20" in title or title.startswith("Champions 20"): code, reg = "CH", None
    elif "Kickoff" in title: code = "KO"
    elif "Stage 1" in title: code = "S1"
    elif "Stage 2" in title: code = "S2"
    elif "League" in title: code = "L"
    else: code = "S1"
    return yr, code, reg, title.split(": ", 1)[-1].replace("Valorant ", "").replace(f" {yr}", "")

def _load(path):
    p = os.path.join(HERE, path)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None

def _x(r, acs):
    if None in (r.get("KPR"), r.get("KD"), r.get("APR")) or not r["KD"] or (acs and not r.get("ACS")): return None
    return [1.0, r["KPR"], r["KPR"] / r["KD"], r["APR"]] + ([r["ACS"] / 100] if acs else [])
def impute(rows):
    """vlr.gg has only the scoreboard basics (K:D, kills and assists per round, usually ACS) for most events played in China:
    all of its tier 2, Masters Shanghai 2024 and VCT China before mid-2025. ADR, KAST and rating of those rows are estimated
    from the columns they do have, by least squares on every row that has them all; "est" on a row names what was estimated."""
    note = []
    for target, digits in (("ADR", 1), ("KAST", 1), ("R", 2)):
        fits = {}
        for acs in (True, False):
            have = [(x, r) for r in rows if r.get(target) is not None and target not in r.get("est", ()) and r["rounds"] >= 60 for x in [_x(r, acs)] if x]
            X = np.array([x for x, _ in have]); y = np.array([r[target] for _, r in have]); w = np.sqrt(np.array([r["rounds"] for _, r in have], float))
            beta = np.linalg.lstsq(X * w[:, None], y * w, rcond=None)[0]; fits[acs] = (beta, float(np.sqrt(np.average((X @ beta - y) ** 2, weights=w ** 2))), len(have))
        n = 0
        for r in rows:
            if r.get(target) is not None: continue
            acs = bool(r.get("ACS")); x = _x(r, acs)
            if x: r[target] = round(float(np.dot(fits[acs][0], x)), digits); r.setdefault("est", []).append(target); n += 1
        note.append(f"{target} estimated for {n} rows without one (fit on {fits[True][2]} rows; typical error {fits[True][1]:.3g} with ACS, {fits[False][1]:.3g} without)")
    return note

def all_rows(now=True):
    """Every VCT event-level row we have, keyed by player id, each with _yr/_code/_reg/_ev and its stats per round in _v."""
    by = collections.defaultdict(list); todo = []
    def add(r, title, unit):
        if r.get("rounds") and "China Qualifier" not in title: todo.append((dict(r), title, unit))      # 2023, before China had a VCT league: open qualifiers, not a VCT season
    for f in ("rows23.json", "old_rows.json") + (("rows27.json",) if now else ()):
        d = _load(f)
        if not d: continue
        vlr.check_fk(d["rows"], vlr.FK_UNIT[f], f)
        for r in d["rows"]: add(r, d["meta"][str(r["eid"])], vlr.FK_UNIT[f])
    if now:
        for r in _load("rows.json") or []: add(r, EV26[r["ev"]] if r["ev"] in ("M1", "M2", "CH") else f"VCT 2026: {r['region']} {EV26[r['ev']]}", vlr.FK_UNIT["rows.json"])
    impute([r for r, _, _ in todo])
    for r, title, unit in todo:
        if r.get("R") is None: continue
        yr, code, reg, short = info(title); fk, fd = vlr.fk_rates(r, unit); kpr = r["KPR"]
        if "KAST" in r.get("est", ()) and not r.get("FK") and not r.get("FD"): fk = fd = None      # a scoreboard-only event: first kills are not recorded there, a 0 is a blank
        r["_v"] = dict(R=r["R"], kpr=kpr, dpr=None if kpr is None else kpr / (r["KD"] or 1), apr=r["APR"], fkpr=fk, fdpr=fd, adr=r["ADR"], kast=r["KAST"])
        by[str(r["pid"])].append(dict(r, _yr=yr, _code=code, _reg=reg, _ev=f"{short} '{str(yr)[2:]}", _title=title, _fkpr=fk, _fdpr=fd))
    return by

class Past:
    def __init__(self, layer, now=True):
        self.L = L = layer; self.by = all_rows(now); rows = [r for v in self.by.values() for r in v]
        self.home = {}                                            # (team, year) -> league, from the team's own league events
        for r in rows:
            if r["_reg"]: self.home[(r["team"], r["_yr"])] = r["_reg"]
        mean = {}                                                 # each year's average of a stat next to 2026's
        for y in {r["_yr"] for r in rows}:
            for s in BASE:
                v = [(r["_v"][s], r["rounds"]) for r in rows if r["_yr"] == y and r["_v"][s] is not None]; mean[(y, s)] = sum(a * b for a, b in v) / sum(b for _, b in v)
        ref = {s: mean.get((2026, s), L.fit[s].mu) for s in BASE}; self.drift = {k: v - ref[k[1]] for k, v in mean.items()}
        self.level = {}; self._levels(rows)

    def league_of(self, r): return r["_reg"] or self.home.get((r["team"], r["_yr"])) or self.home.get((r["team"], r["_yr"] + 1)) or self.home.get((r["team"], r["_yr"] - 1)) or "China"
    def _agents(self, r, s):
        t = sum(p for _, p in r["agents"]) or 1; return sum(p / t * self.L.agent(s, a) for a, p in r["agents"])

    def _levels(self, rows):
        """How strong each league was each year, in rating: player + own league - leagues faced, on that year's events."""
        f = self.L.fit["R"]; now = {l: (f.own[l] - f.faced[l]) / 2 for l in REGIONS}; m = np.mean(list(now.values())); now = {l: v - m for l, v in now.items()}
        self.scale = {s: (lambda a, b: float(a @ b / (a @ a)))(np.array([now[l] for l in REGIONS]), np.array([(self.L.fit[s].own[l] - self.L.fit[s].faced[l]) / 2 for l in REGIONS]) - np.mean([(self.L.fit[s].own[l] - self.L.fit[s].faced[l]) / 2 for l in REGIONS])) for s in BASE}
        for y in sorted({r["_yr"] for r in rows}):
            if y >= 2026: self.level[y] = now; continue
            Y = [r for r in rows if r["_yr"] == y]; field = collections.defaultdict(collections.Counter)
            for r in Y:
                if not r["_reg"]: field[r["_title"]][self.league_of(r)] += r["rounds"]
            P = sorted({r["pid"] for r in Y}); ip = {p: i for i, p in enumerate(P)}; n = len(P) + 4; H = np.zeros((n, n)); g = np.zeros(n)
            for r in Y:
                x = np.zeros(n); x[4 + ip[r["pid"]]] = 1.0; off = 0.0
                if not r["_reg"]:
                    c = field[r["_title"]]; t = sum(c.values()); own = self.league_of(r); x[REGIONS.index(own)] += 1.0
                    for l, k in c.items(): x[REGIONS.index(l)] -= k / t
                    off = sum(x[i] * now[l] for i, l in enumerate(REGIONS))
                v = r["_v"]["R"] - self.drift[(y, "R")] - self.L.fit["R"].mu - self._agents(r, "R") - off; w = r["rounds"]
                g += w * v * x; H += w * np.outer(x, x)
            H += np.diag(np.concatenate([np.full(4, float(stats3.EVID["league"])), np.full(len(P), float(self.L.k["R"]["k"]))])); b = np.linalg.solve(H, g)
            lv = {l: now[l] + float(b[i]) for i, l in enumerate(REGIONS)}; k = np.mean(list(lv.values())); self.level[y] = {l: v - k for l, v in lv.items()}
        self.field = {}
        for r in rows:
            if not r["_reg"]: self.field.setdefault(r["_title"], collections.Counter())[self.league_of(r)] += r["rounds"]

    def faced(self, r, s):
        """What the opposition took off (or added to) a stat in this row: minus the level of the leagues he met."""
        lv = self.level.get(r["_yr"]) or self.level[2026]
        if r["_reg"]: return -self.scale[s] * lv[r["_reg"]]
        c = self.field[r["_title"]]; t = sum(c.values()); return -self.scale[s] * sum(k / t * lv[l] for l, k in c.items())
    def value(self, r, s, agents=True):
        v = r["_v"][s]
        if v is None: return None
        return v - self.drift[(r["_yr"], s)] - self.faced(r, s) - (self._agents(r, s) if agents else 0.0)
    def line(self, rs, agents=True, weight=None):
        """(averages, evidence) over event rows. weight: extra factor per row."""
        S, n = {}, {}
        for s in BASE:
            v = [(self.value(r, s, agents), r["rounds"] * (1.0 if r["_reg"] else stats3.INTL) * (weight(r) if weight else 1.0)) for r in rs]; v = [x for x in v if x[0] is not None and x[1]]
            t = sum(w for _, w in v)
            if t: S[s] = sum(a * w for a, w in v) / t; n[s] = t
        return S, n
    def start(self, pid, agents=True):
        """The last two seasons before 2026 as one line: 2025 in full, 2024 at half weight. None if he wasn't in VCT."""
        rs = [r for r in self.by.get(str(pid), []) if r["_yr"] in (2024, 2025)]
        return self.line(rs, agents, lambda r: 1.0 if r["_yr"] == 2025 else 0.5) if rs else None
