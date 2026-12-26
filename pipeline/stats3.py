"""Map-level stat layer (2026 VCT partner events, scraped per map from vlr.gg).

One model per stat, fitted on every map of the season at once (a ridge regression, i.e. a mixed model):

    stat on a map = average + player's league + player + league faced + team faced + agent played

Every effect starts at zero and is believed in proportion to its evidence, counted in rounds. That gives each player's
line against average opposition, with the agent he played taken out, and pulls short records toward his league's average.

Are the league and agent corrections too strong? bench.py --check fits the model without an event and looks at what really
happened there: all of the expected gap between the leagues showed up (100%, range 62 to 138%), and so did the change when a
player picks another agent than usual (105%, 87 to 123%). Weaker corrections (half, three quarters, none) did worse or the same.

Why this and not a correction by team Elo (the model until December 2026): bench.py rates players from the maps before an
event and checks the ratings on the event. Of two opponents on a later map the higher-rated one did better in 56.6% of
cases (Elo version 55.2%, plain VLR rating 54.6%), of two teammates in 54.8% (53.8%, 54.2%), and the stronger line-up won
58.2% of maps (56.4%, 55.6%). Rated on every other map of the year, later ones included, it gets to 57.1, 56.3 and 58.9%.

Rating score: 70% VLR rating, 10% each for deaths, damage and KAST. Assists, first kills, clutches and multi-kills did not
help to predict anything, so they stay on the card's face and out of the OVR.
"""
import json, collections, datetime, statistics as st
import numpy as np

LEAGUES = ["Americas", "EMEA", "Pacific", "China"]
LEAGUE_ELO = {"Americas": 1523, "EMEA": 1430, "Pacific": 1428, "China": 1219}   # Riot GPR league ratings, end of 2026 (team Elo only)
ELO_K = 24
HALF_LIFE = 240          # days after which a map counts half (from the season's last map)
INTL = 1.5               # Masters and Champions maps count one and a half times
EVID = dict(league=1500, team=800, agent=1500)      # rounds before a league, team or agent effect is half believed
EVIDENCE = dict(R=219, kpr=170, dpr=175, apr=112, fkpr=114, fdpr=225, adr=176, kast=338, mk=171, clp=1626, kastnk=219, bad=640)     # the same for a player's own line, per stat (measured on 2026: _evidence)
CLUTCH_W = {"c1": 1, "c2": 2, "c3": 3.5, "c4": 5, "c5": 7}
BAD = 0.75               # a map with a rating under this is a bad map: one in five
STATS = ["R", "kpr", "dpr", "apr", "fkpr", "fdpr", "adr", "kast", "mk", "clp", "kastnk", "bad"]
ROLES = ["Duelist", "Initiator", "Controller", "Sentinel", "Flex"]
ATTRS = ["FIREPOWER", "ENTRY", "IMPACT", "CLUTCH", "UTILITY", "CONSIST"]
SCORE = {"R": .70, "dpr": -.10, "adr": .10, "kast": .10}     # the rating score, per standard deviation of each stat
POOL_MIN = 300

rows = json.load(open("maprows.json"))

# ---------------------------------------------------------------- one map
def _lin(target, feats, data):
    X = np.array([feats(r) for r in data]); y = np.array([target(r) for r in data]); w = np.sqrt(np.array([r["rounds"] for r in data], float))
    return np.linalg.lstsq(X * w[:, None], y * w, rcond=None)[0]
_kda = lambda r: [1.0, r["K"] / r["rounds"], r["D"] / r["rounds"], (r["A"] or 0) / r["rounds"], (r["ACS"] or 0) / 100]
_full = lambda r: _kda(r) + [r["ADR"] / 100, r["KAST"] / 100]
# vlr.gg lacks the rating (and for some maps damage and KAST) of 73 maps played in China: estimated from the rest of the line.
# Checked by hiding known ratings: off by 0.08 a map, next to 0.32 between one player's own maps, so they count in full.
def fill_from(data):
    ok = [r for r in data if r["R"] is not None and r["ADR"] and r["KAST"] and r["ACS"]]
    return dict(R=_lin(lambda r: r["R"], _full, ok), R0=_lin(lambda r: r["R"], _kda, ok), ADR=_lin(lambda r: r["ADR"], _kda, ok), KAST=_lin(lambda r: r["KAST"], _kda, ok))
FILL = fill_from(rows)

def per_map(r, FILL=FILL):
    """Every stat of one player on one map, per round. None where vlr.gg has nothing."""
    rd = r["rounds"]; a = r["adv"]; kda = _kda(r) if r["ACS"] else None
    adr = r["ADR"] or (float(np.dot(FILL["ADR"], kda)) if kda else None); kast = r["KAST"] or (float(np.dot(FILL["KAST"], kda)) if kda else None)
    R = r["R"]
    if R is None and kda: R = float(np.dot(FILL["R"], _full(r))) if r["ADR"] and r["KAST"] else float(np.dot(FILL["R0"], kda))
    d = dict(R=R, kpr=r["K"] / rd, dpr=r["D"] / rd, apr=None if r["A"] is None else r["A"] / rd,
             fkpr=None if r["FK"] is None or not r["KAST"] else r["FK"] / rd, fdpr=None if r["FD"] is None or not r["KAST"] else r["FD"] / rd, adr=adr, kast=kast, bad=None if R is None else float(R < BAD))
    if a:
        d["mk"] = (a["k2"] + 2 * a["k3"] + 3 * a["k4"] + 4 * a["k5"]) / rd
        d["clp"] = sum(CLUTCH_W[c] * a[c] for c in CLUTCH_W) / rd
        d["kastnk"] = kast / 100 - (r["K"] - a["k2"] - 2 * a["k3"] - 3 * a["k4"] - 4 * a["k5"]) / rd if kast else None     # KAST rounds without a kill
    else: d.update(mk=None, clp=None, kastnk=None)
    return d

def day(r): return datetime.date.fromisoformat(r["date"][:10]).toordinal()

# ---------------------------------------------------------------- team Elo: run dominance of winning teams only
def region_of(tag, row_region, TEAMS):
    if tag in TEAMS: return TEAMS[tag][1]
    return row_region if row_region in LEAGUE_ELO else "Americas"
def build(TEAMS, data=None):
    maps = {}
    for r in data or rows:
        g = maps.setdefault(r["gid"], dict(date=r["date"], gid=r["gid"], teams={}, region=r["region"])); g["teams"][r["team"]] = r["won"]
    elo = {}
    for g in sorted(maps.values(), key=lambda g: (g["date"], g["gid"])):
        if len(g["teams"]) != 2: continue
        (a, wa), (b, wb) = g["teams"].items()
        for t in (a, b): elo.setdefault(t, LEAGUE_ELO[region_of(t, g["region"], TEAMS)])
        ea = 1 / (1 + 10 ** ((elo[b] - elo[a]) / 400)); sa = 1.0 if wa > wb else 0.0
        elo[a] += ELO_K * (sa - ea); elo[b] -= ELO_K * (sa - ea)
    return elo

# ---------------------------------------------------------------- the joint fit
class Fit:
    """y = mean + own league + player + league faced + team faced + agent, weighted by rounds, each effect with a ridge
    penalty in rounds. evidence: rounds before a player's own line outweighs his league's average (the stat's reliability)."""
    def __init__(s, data, stat, evidence):
        rs = [r for r in data if r["_m"][stat] is not None]; s.stat = stat
        P = sorted({r["pid"] for r in rs}); T = sorted({r["opp"] for r in rs}); A = sorted({r["agent"] for r in rs}); L = LEAGUES
        ip = {p: i for i, p in enumerate(P)}; it = {t: i for i, t in enumerate(T)}; ia = {a: i for i, a in enumerate(A)}
        o_p, o_f, o_t, o_a, n = 4, 4 + len(P), 8 + len(P), 8 + len(P) + len(T), 8 + len(P) + len(T) + len(A)
        idx = np.array([[L.index(r["_lg"]), o_p + ip[r["pid"]], o_f + L.index(r["_olg"]), o_t + it[r["opp"]], o_a + ia[r["agent"]]] for r in rs])
        w = np.array([r["_w"] for r in rs]); y = np.array([r["_m"][stat] for r in rs], float)
        s.mu = float(w @ y / w.sum()); y = y - s.mu
        H = np.zeros((n, n)); g = np.zeros(n)
        for a in range(5):
            np.add.at(g, idx[:, a], w * y)
            for b in range(5): np.add.at(H, (idx[:, a], idx[:, b]), w)
        pen = np.concatenate([np.full(4, EVID["league"]), np.full(len(P), evidence), np.full(4, EVID["league"]), np.full(len(T), EVID["team"]), np.full(len(A), EVID["agent"])])
        b = np.linalg.solve(H + np.diag(pen.astype(float)), g)
        s.own = {l: float(b[i]) for i, l in enumerate(L)}; s.faced = {l: float(b[o_f + i]) for i, l in enumerate(L)}
        s.team = {t: float(b[o_t + i]) for t, i in it.items()}; s.agent = {a: float(b[o_a + i]) for a, i in ia.items()}; s.dev = {p: float(b[o_p + i]) for p, i in ip.items()}

class Layer:
    def __init__(self, TEAMS, data=None):
        fill = FILL if data is None else fill_from(data)          # a part of the season (bench.py) fills its own gaps
        self.rows = data = rows if data is None else data; self.TEAMS = TEAMS
        self.elo = build(TEAMS, data); last = max(day(r) for r in data)
        for r in data:
            r["_m"] = per_map(r, fill); r["_lg"] = region_of(r["team"], r["region"], TEAMS); r["_olg"] = region_of(r["opp"], r["region"], TEAMS)
            r["_w"] = r["rounds"] * 0.5 ** ((last - day(r)) / HALF_LIFE) * (INTL if r["region"] == "Intl" else 1.0); r["_oppelo"] = self.elo.get(r["opp"], LEAGUE_ELO.get(r["region"], 1450))
        self.by = collections.defaultdict(list)
        for r in data: self.by[r["pid"]].append(r)
        self.k = self._evidence(data)
        self.fit = {s: Fit(data, s, self.k[s]["k"]) for s in STATS}
        for r in data: self.adjust(r)
        # how hard a line-up is to play against, from its players' own scores (used for 2027, when line-ups have changed)
        self.lineup = self._lineup_slopes()

    def _evidence(self, data):
        """Reliability of every stat: the same players' lines on odd and even maps. k = rounds at which half is signal."""
        gids = sorted({(r["date"], r["gid"]) for r in data}); half = {g: i % 2 for i, (_, g) in enumerate(gids)}; out = {}
        for s in STATS:
            f = [Fit([r for r in data if half[r["gid"]] == h], s, 1.0) for h in (0, 1)]; n = [collections.Counter(), collections.Counter()]
            for r in data:
                if r["_m"][s] is not None: n[half[r["gid"]]][r["pid"]] += r["_w"]
            ids = [p for p in f[0].dev if n[0][p] >= 250 and n[1][p] >= 250]
            if len(ids) < 60: out[s] = dict(k=EVIDENCE[s], r=None, players=len(ids)); continue      # early in a season: the full 2026 season's values
            c = float(np.corrcoef([f[0].dev[p] for p in ids], [f[1].dev[p] for p in ids])[0, 1]); c = min(.98, max(.05, c)); m = float(np.mean([(n[0][p] + n[1][p]) / 2 for p in ids]))
            out[s] = dict(k=m * (1 - c) / c, r=c, players=len(ids))
        return out

    # ---- what the opponent and the agent are worth on a stat
    def faced(self, stat, league, team=None):
        f = self.fit[stat]; return f.faced.get(league, 0.0) + f.team.get(team, 0.0)
    def agent(self, stat, name): return self.fit[stat].agent.get(name, 0.0)
    def adjust(self, r, faced=None):
        """_a: opponent taken out (card faces). _n: opponent and agent taken out (the rating)."""
        r["_f"] = {s: (faced[s] if faced else self.faced(s, r["_olg"], r["opp"])) for s in STATS}
        r["_g"] = {s: self.agent(s, r["agent"]) for s in STATS}
        r["_a"] = {s: None if r["_m"][s] is None else r["_m"][s] - r["_f"][s] for s in STATS}
        r["_n"] = {s: None if r["_m"][s] is None else r["_a"][s] - r["_g"][s] for s in STATS}

    def _lineup_slopes(self):
        lu = collections.defaultdict(collections.Counter); dev = self.fit["R"].dev
        for r in self.rows: lu[r["team"]][r["pid"]] += r["rounds"]
        T = [t for t, c in lu.items() if sum(c.values()) >= 1500 and t in self.fit["R"].team]
        x = {t: sum(dev.get(p, 0) * n for p, n in lu[t].items()) / sum(lu[t].values()) for t in T}; out = {}
        for s in STATS:
            t_ = [t for t in T if t in self.fit[s].team]; a = np.array([x[t] for t in t_]); out[s] = float(a @ np.array([self.fit[s].team[t] for t in t_]) / (a @ a))
        return out

    def agg(self, rs, field="_a"):
        """Weighted averages over some of a player's maps, and the evidence behind each (weighted rounds)."""
        out, n = {}, {}
        for s in STATS:
            v = [(r[field][s], r["_w"]) for r in rs if r[field][s] is not None]; t = sum(w for _, w in v)
            out[s] = sum(x * w for x, w in v) / t if t else None; n[s] = t
        ok = [r for r in rs if r.get("opk") is not None]; k = sum(r["K"] for r in ok)
        out["op"] = sum(r["opk"] for r in ok) / k if k else None; n["op"] = sum(r["_w"] for r in ok)
        out["rounds"] = sum(r["rounds"] for r in rs); return out, n

# ---------------------------------------------------------------- a player's line, its score and the card's six numbers
CARRY = 0.7              # how much of a player's edge in earlier years is still there a year later (0.4 to 0.8 all test well)
class Model:
    def __init__(self, layer, players, field="_a", past=None):
        self.past = past; self.L = L = layer; self.field = field; self.players = players; self.k = dict({s: L.k[s]["k"] for s in STATS}, op=150.0)
        self.raw = {pid: L.agg(L.by[pid], field) for pid in players if pid in L.by}
        self.pool = pool = [p for p in self.raw if players[p]["rounds"] >= POOL_MIN]
        keys = STATS + ["op"]; self.bad_fit = None
        def wm(ids, s, empty=None):
            v = [(self.raw[i][0][s], self.raw[i][1][s]) for i in ids if self.raw[i][0][s] is not None]; t = sum(n for _, n in v)
            return sum(x * n for x, n in v) / t if t else empty
        # what a short record is pulled toward: the league's average line; for the card's face, shifted to the role's average
        self.all_mean = {s: wm(pool, s) for s in keys}
        self.league_mean = {l: {s: wm([p for p in pool if players[p]["region"] == l], s, self.all_mean[s]) for s in keys} for l in LEAGUES}
        self.role_shift = {ro: {s: (wm([p for p in pool if players[p]["natural_role"] == ro], s, self.all_mean[s]) - self.all_mean[s]) if field == "_a" or s == "op" else 0.0 for s in keys} for ro in ROLES}
        # the share of bad maps to expect from a KAST: what a player's own share is pulled toward, and all there is for event totals
        q = [self.raw[p] for p in pool if self.raw[p][0]["bad"] is not None and self.raw[p][0]["kast"] is not None]; w = np.sqrt([n["bad"] for _, n in q])
        b = np.linalg.lstsq(np.array([[1, a["kast"]] for a, _ in q]) * w[:, None], np.array([a["bad"] for a, _ in q]) * w, rcond=None)[0]; self.bad_fit = (float(b[0]), float(b[1]))
        self.begin = {p: self._begin(p) for p in self.raw}
        self.S = {p: self.shrink(self.raw[p][0], self.raw[p][1], *self.begin[p]) for p in self.raw}
        # the score's scale
        self.smu = {s: st.mean(self.S[i][s] for i in pool) for s in SCORE}; self.ssd = {s: st.pstdev(self.S[i][s] for i in pool) for s in SCORE}
        v = [self.perf(self.S[i]) for i in pool]; self.pmu, self.psd = st.mean(v), st.pstdev(v)
        self.z = {p: self.zscore(self.S[p]) for p in self.S}
        # card face: damage not already explained by kills (and by Operator share), and opening duels without the Operator's free ones
        X = np.array([[1, self.S[i]["kpr"], self.S[i]["op"]] for i in pool]); self.adr_coef = np.linalg.lstsq(X, np.array([self.S[i]["adr"] for i in pool]), rcond=None)[0]
        self.op_mu = st.mean(self.S[i]["op"] for i in pool); X = np.array([[1, self.S[i]["op"] - self.op_mu] for i in pool])
        self.op_fk, self.op_fd = (float(np.linalg.lstsq(X, np.array([self.S[i][s] for i in pool]), rcond=None)[0][1]) for s in ("fkpr", "fdpr"))
        self.fk_role = {ro: st.mean(self.fk(self.S[i]) for i in pool if players[i]["natural_role"] == ro) for ro in ROLES}
        self.cmu, self.csd = {}, {}
        for s in ("apr", "kastnk", "mk", "kast", "bad"): c = [self.S[i][s] for i in pool]; self.cmu[s], self.csd[s] = st.mean(c), st.pstdev(c)
        c = [self.adra(self.S[i]) for i in pool]; self.cmu["adra"], self.csd["adra"] = st.mean(c), st.pstdev(c)
        self.A = {p: self.attrs(self.S[p], players[p]["natural_role"]) for p in self.S}
        self.amu = {a: st.mean(self.A[i][a] for i in pool) for a in ATTRS}; self.asd = {a: st.pstdev(self.A[i][a] for i in pool) for a in ATTRS}

    def target(self, role=None, league=None):
        """The average line of a league (and role). Its share of bad maps is left open: shrink() works that out from the KAST."""
        m = self.league_mean.get(league) or self.all_mean; d = self.role_shift.get(role) or {}
        return dict({s: v + d.get(s, 0.0) for s, v in m.items()}, bad=None)
    def _begin(self, pid):
        """Where a player's season line starts: his league's average, moved toward his own last two years. The more he played
        then, the further it moves and the more rounds of this season it takes to move away from it again."""
        p = self.players[pid]; t = self.target(p["natural_role"], p["region"]); k = dict(self.k); h = self.past.start(pid, self.field == "_n") if self.past else None
        if h:
            for s, v in h[0].items(): e = h[1][s] / (h[1][s] + self.k[s]); t[s] += CARRY * e * (v - t[s]); k[s] = self.k[s] / (1 - CARRY ** 2 * e)
        return t, k
    def shrink(self, stats, n, target, k=None):
        """A line pulled toward a target: an average, or the player's own line so far (his season, for one event of it)."""
        k = k or self.k; b0, b1 = self.bad_fit
        S = {s: t if stats.get(s) is None else (n.get(s, 0) * stats[s] + k[s] * t) / (n.get(s, 0) + k[s]) for s, t in target.items() if s != "bad"}
        t = b0 + b1 * S["kast"] if target["bad"] is None else target["bad"] + b1 * (S["kast"] - target["kast"])      # his own share, moved by as much as his KAST moved
        t = min(1.0, max(0.0, t))      # a share of maps
        S["bad"] = t if stats.get("bad") is None else (n["bad"] * stats["bad"] + k["bad"] * t) / (n["bad"] + k["bad"])
        return S

    # ---- the rating score
    def perf(self, S): return sum(c * (S[s] - self.smu[s]) / self.ssd[s] for s, c in SCORE.items())
    def zscore(self, S, A=None, role=None): return (self.perf(S) - self.pmu) / self.psd

    # ---- the six numbers
    def adra(self, S): b0, b1, b2 = self.adr_coef; return S["adr"] - b1 * S["kpr"] - b2 * S["op"]
    def fk(self, S): return S["fkpr"] - self.op_fk * (S["op"] - self.op_mu)
    def fd(self, S): return S["fdpr"] - self.op_fd * (S["op"] - self.op_mu)
    def zc(self, s, v): return (v - self.cmu[s]) / self.csd[s]
    def attrs(self, S, role):
        return dict(FIREPOWER=50 * (S["kpr"] / S["dpr"] - 0.7) + 60 * (S["kpr"] - 0.5),
                    ENTRY=250 * (self.fk(S) - self.fd(S)) + 100 * (self.fk(S) - self.fk_role[role]),
                    IMPACT=0.5 * self.zc("adra", self.adra(S)) + 0.5 * self.zc("mk", S["mk"]),
                    CLUTCH=100 * S["clp"],
                    UTILITY=(2 * self.zc("apr", S["apr"]) + self.zc("kastnk", S["kastnk"])) / 3,
                    CONSIST=0.5 * self.zc("kast", S["kast"]) - 0.5 * self.zc("bad", S["bad"]))     # half KAST, half how rarely he has a bad map. How much a rating swings from map to map is no trait (odd against even maps: 0.18)

    def event(self, pid, ev, nref=None):
        """One event's line pulled toward the player's own season line. nref: treat the run as this many rounds
        (winner cards: every winning run gets the same pull)."""
        rs = [r for r in self.L.by[pid] if r["ev"] == ev]; stN, n = self.L.agg(rs, self.field); rounds = sum(r["rounds"] for r in rs)
        if nref: n = {s: nref * (v / n["R"] if n["R"] else 1) for s, v in n.items()}
        S = self.shrink(stN, n, self.S[pid]); A = self.attrs(S, self.players[pid]["natural_role"])
        return S, A, self.zscore(S), rounds
