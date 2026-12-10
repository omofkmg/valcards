"""Map-level stat layer (2026 VCT partner events, scraped per map from vlr.gg).

Pipeline:
  1. Team Elo from every 2026 map result, starting from Riot's Global Power Rankings league values.
  2. Opponent adjustment: each per-map rate is divided by (1 + g_s * (opp Elo - avg opp Elo) / 100),
     with g_s fitted per stat from within-player variation. Replaces the old region discount.
  3. Stat event weights are flatter than the team-score weights (prestige lives in the team score).
  4. Assists, plants+defuses and non-kill KAST are measured against the average for the agent played.
  5. Every stat is shrunk toward its role mean by n / (n + k_s), with k_s from split-half reliability.
"""
import json, math, collections, statistics as st
import numpy as np

SW = {"KO": 1.0, "S1": 1.2, "S2": 1.4, "M1": 2.5, "M2": 2.5, "CH": 3.0}       # internationals count more: same field for every region
LEAGUE_ELO = {"Americas": 1523, "EMEA": 1430, "Pacific": 1428, "China": 1219}   # Riot GPR league ratings, end of 2026
ELO_K = 24
# How much a map counts as evidence (for shrinking toward the role average): internationals are the cleanest
# test, China league maps the weakest one (China won 22% of 2026 international maps).
EVID = {"Intl": 1.5, "Americas": 1.0, "EMEA": 1.0, "Pacific": 1.0, "China": 0.5}
CLUTCH_W = {"c1": 1, "c2": 2, "c3": 3.5, "c4": 5, "c5": 7}
STATS = ["R", "kpr", "dpr", "apr", "fkpr", "fdpr", "adr", "kast", "mk", "clp", "plde", "rwk"]
AGENT_NORM = ["apr", "plde", "kastnk", "fkpr", "fdpr"]
ADV = {"mk", "clp", "plde", "rwk"}

rows = json.load(open("maprows.json"))

def per_map(r):
    rd = r["rounds"]; a = r["adv"]
    d = dict(R=r["R"], kpr=r["K"] / rd, dpr=r["D"] / rd, apr=r["A"] / rd,
             fkpr=None if r["FK"] is None else r["FK"] / rd, fdpr=None if r["FD"] is None else r["FD"] / rd,
             adr=r["ADR"], kast=r["KAST"])
    if a:
        d["mk"] = (a["k2"] + 2 * a["k3"] + 3 * a["k4"] + 4 * a["k5"]) / rd
        d["clp"] = sum(CLUTCH_W[c] * a[c] for c in CLUTCH_W) / rd
        d["plde"] = (a["pl"] + a["de"]) / rd
        d["rwk"] = (r["K"] - a["k2"] - 2 * a["k3"] - 3 * a["k4"] - 4 * a["k5"]) / rd
    else:
        for k in ADV: d[k] = None
    return d

# ---------- 1. team Elo ----------
def region_of(tag, row_region, TEAMS):
    if tag in TEAMS: return TEAMS[tag][1]
    return row_region if row_region in LEAGUE_ELO else "Americas"

def build(TEAMS):
    maps = {}
    for r in rows:
        g = maps.setdefault(r["gid"], dict(date=r["date"], gid=r["gid"], teams={}, region=r["region"]))
        g["teams"][r["team"]] = r["won"]
    elo = {}
    for g in sorted(maps.values(), key=lambda g: (g["date"], g["gid"])):
        if len(g["teams"]) != 2: continue
        (a, wa), (b, wb) = g["teams"].items()
        for t in (a, b): elo.setdefault(t, LEAGUE_ELO[region_of(t, g["region"], TEAMS)])
        ea = 1 / (1 + 10 ** ((elo[b] - elo[a]) / 400)); sa = 1.0 if wa > wb else 0.0
        elo[a] += ELO_K * (sa - ea); elo[b] -= ELO_K * (sa - ea)
    return elo

class Layer:
    def __init__(self, TEAMS):
        self.elo = build(TEAMS)
        for r in rows:
            r["_m"] = per_map(r)
            r["_oppelo"] = self.elo.get(r["opp"], LEAGUE_ELO.get(r["region"], 1450))
        tot = sum(r["rounds"] for r in rows)
        self.eref = sum(r["_oppelo"] * r["rounds"] for r in rows) / tot
        for r in rows: r["_d"] = (r["_oppelo"] - self.eref) / 100
        # ---------- 2. opponent slopes ----------
        by = collections.defaultdict(list)
        for r in rows: by[r["pid"]].append(r)
        self.gamma = {}
        for s in STATS:
            X, Y, Wt = [], [], []
            for pid, rs in by.items():
                v = [(r["_m"][s], r["_d"], r["rounds"]) for r in rs if r["_m"][s] is not None]
                if len(v) < 10: continue
                mu = sum(x * w for x, _, w in v) / sum(w for *_, w in v)
                if mu <= 0: continue
                for x, d, w in v: X.append(d); Y.append(x / mu - 1); Wt.append(w)
            X, Y, Wt = map(np.array, (X, Y, Wt))
            self.gamma[s] = float(np.sum(Wt * X * Y) / np.sum(Wt * X * X))
        # Elo is a noisy measure of strength, which flattens the per-map slopes. Correct them with the
        # slope of rating change between league play and internationals for the same players.
        self.gamma_raw = dict(self.gamma); xs, ys, ws = [], [], []
        for pid, rs in by.items():
            dom = [r for r in rs if r["ev"] in ("KO", "S1", "S2") and r["R"] is not None]
            intl = [r for r in rs if r["ev"] in ("M1", "M2", "CH") and r["R"] is not None]
            nd, ni = sum(r["rounds"] for r in dom), sum(r["rounds"] for r in intl)
            if nd < 200 or ni < 150: continue
            f = lambda S, k: sum(r[k] * r["rounds"] for r in S) / sum(r["rounds"] for r in S)
            xs.append(f(intl, "_d") - f(dom, "_d")); ys.append(f(intl, "R") / f(dom, "R") - 1); ws.append(ni)
        xs, ys, ws = map(np.array, (xs, ys, ws))
        A = np.vstack([np.ones_like(xs), xs]).T * np.sqrt(ws)[:, None]
        self.cross_slope = float(np.linalg.lstsq(A, ys * np.sqrt(ws), rcond=None)[0][1])
        self.atten = max(1.0, self.cross_slope / self.gamma["R"])
        self.gamma = {k: v * self.atten for k, v in self.gamma.items()}
        for r in rows:
            r["_a"] = {s: (None if r["_m"][s] is None else r["_m"][s] / (1 + self.gamma[s] * r["_d"])) for s in STATS}
            a = r["_a"]
            a["kastnk"] = None if (a["kast"] is None or a["rwk"] is None) else a["kast"] / 100 - a["rwk"]
            a["opk"] = r["opk"]
        # ---------- 4. agent means ----------
        self.agent_mean = {}
        for s in AGENT_NORM:
            acc = collections.defaultdict(lambda: [0.0, 0.0])
            for r in rows:
                v = r["_a"][s]
                if v is None: continue
                acc[r["agent"]][0] += v * r["rounds"]; acc[r["agent"]][1] += r["rounds"]
            g = sum(x for x, _ in acc.values()) / sum(n for _, n in acc.values())
            # agents with few rounds are shrunk toward the overall mean
            self.agent_mean[s] = {ag: (x + 200 * g) / (n + 200) for ag, (x, n) in acc.items()}
            self.agent_mean[s]["_all"] = g
        for r in rows:
            for s in AGENT_NORM:
                v = r["_a"][s]
                r["_a"][s + "_n"] = None if v is None else v - self.agent_mean[s].get(r["agent"], self.agent_mean[s]["_all"]) + self.agent_mean[s]["_all"]
        self.by = by
        self._within_player_effects()

    FX_STATS = ["R", "kpr", "dpr", "adr", "kast", "mk", "clp", "apr", "fkpr", "fdpr", "plde", "kastnk"]
    FX_RIDGE = 2000   # rounds of evidence before an agent effect is fully believed

    def _within_player_effects(self):
        """How much each agent (and Operator use) moves a stat for the SAME player, from players who switch.
        Fitted on player-demeaned map values; removed from the stats used for the rating."""
        agents = sorted({r["agent"] for r in rows})
        ai = {a: k for k, a in enumerate(agents)}
        opsh = lambda r: (r["opk"] / r["K"]) if (r["opk"] is not None and r["K"]) else None
        self.fx = {}
        for s in self.FX_STATS:
            Xs, ys, ws = [], [], []
            for pid, rs in self.by.items():
                v = [r for r in rs if r["_a"].get(s) is not None]
                if len(v) < 6: continue
                w = np.array([r["rounds"] for r in v], float)
                D = np.zeros((len(v), len(agents) + 1))
                for k, r in enumerate(v):
                    D[k, ai[r["agent"]]] = 1; o = opsh(r); D[k, -1] = o if o is not None else np.nan
                om = np.nanmean(D[:, -1]) if not np.all(np.isnan(D[:, -1])) else 0.0
                D[:, -1] = np.where(np.isnan(D[:, -1]), om, D[:, -1])
                y = np.array([r["_a"][s] for r in v])
                D = D - (w @ D) / w.sum(); y = y - (w @ y) / w.sum()
                Xs.append(D); ys.append(y); ws.append(w)
            X = np.vstack(Xs); y = np.concatenate(ys); w = np.concatenate(ws)
            XtW = X.T * w
            ridge = np.eye(X.shape[1]) * self.FX_RIDGE; ridge[-1, -1] = 1e-6
            beta = np.linalg.solve(XtW @ X + ridge, XtW @ y)
            ag = beta[:-1]; ag = ag - np.average(ag, weights=[sum(r["rounds"] for r in rows if r["agent"] == a) for a in agents])
            self.fx[s] = dict(agent=dict(zip(agents, ag)), op=float(beta[-1]))
        self.op_mean = float(np.mean([opsh(r) for r in rows if opsh(r) is not None]))
        for r in rows:
            o = opsh(r); n = {}
            for s in self.FX_STATS:
                v = r["_a"].get(s)
                if v is None: n[s] = None; continue
                f = self.fx[s]; n[s] = v - f["agent"].get(r["agent"], 0) - f["op"] * ((o if o is not None else self.op_mean) - self.op_mean)
            r["_n"] = {"R": n["R"], "kpr": n["kpr"], "dpr": n["dpr"], "adr": n["adr"], "kast": n["kast"], "mk": n["mk"], "clp": n["clp"],
                       "apr_n": n["apr"], "fkpr_n": n["fkpr"], "fdpr_n": n["fdpr"], "plde_n": n["plde"], "kastnk_n": n["kastnk"], "opk": r["opk"]}

    KEYS = ["R", "kpr", "dpr", "apr_n", "fkpr_n", "fdpr_n", "adr", "kast", "mk", "clp", "plde_n", "kastnk_n"]

    def agg(self, rs, field="_a"):
        """Weighted, opponent-adjusted rates for a set of map rows. Returns stats and rounds behind each.
        field "_a": as played (card faces); "_n": agent and Operator effects removed (rating)."""
        out, n = {}, {}
        for s in self.KEYS:
            num = den = cnt = 0.0
            for r in rs:
                v = r[field][s]
                if v is None: continue
                w = SW[r["ev"]] * r["rounds"]; num += w * v; den += w; cnt += r["rounds"] * EVID.get(r["region"], 1.0)
            out[s] = num / den if den else None; n[s] = cnt
        ok = [r for r in rs if r["opk"] is not None]
        k = sum(r["K"] for r in ok); out["op"] = sum(r["opk"] for r in ok) / k if k else None; n["op"] = sum(r["rounds"] for r in ok)
        out["rounds"] = sum(r["rounds"] for r in rs)
        return out, n

    def split_half_k(self, min_maps=16, field="_a"):
        """k_s = n(1 - r)/r from odd/even map halves (Carleton/Tango stabilisation)."""
        ks = {}
        for s in self.KEYS + ["op"]:
            a, b, ns = [], [], []
            for pid, rs in self.by.items():
                rs = [r for r in sorted(rs, key=lambda r: (r["date"], r["gid"]))]
                if len(rs) < min_maps: continue
                h1, n1 = self.agg(rs[0::2], field); h2, n2 = self.agg(rs[1::2], field)
                if h1[s] is None or h2[s] is None or n1[s] < 150 or n2[s] < 150: continue
                a.append(h1[s]); b.append(h2[s]); ns.append((n1[s] + n2[s]) / 2)
            r = float(np.corrcoef(a, b)[0, 1]) if len(a) > 20 else 0.3
            r = min(0.98, max(0.03, r)); nbar = float(np.mean(ns)) if ns else 500
            ks[s] = dict(k=nbar * (1 - r) / r, r=r, n=nbar, players=len(a))
        return ks


# ---------------- attributes and role-relative performance ----------------
ATTRS = ["FIREPOWER", "ENTRY", "IMPACT", "CLUTCH", "UTILITY", "CONSIST"]
# CLUTCH capped at 0.05 for every role (clutch% is the noisiest input); freed weight split between IMPACT and CONSIST
RW = {
 "Duelist":   dict(FIREPOWER=.30, ENTRY=.30, IMPACT=.20,  CLUTCH=.05, UTILITY=.03, CONSIST=.12),
 "Initiator": dict(FIREPOWER=.15, ENTRY=.05, IMPACT=.175, CLUTCH=.05, UTILITY=.35, CONSIST=.225),
 "Controller":dict(FIREPOWER=.15, ENTRY=.03, IMPACT=.185, CLUTCH=.05, UTILITY=.35, CONSIST=.235),
 "Sentinel":  dict(FIREPOWER=.30, ENTRY=.10, IMPACT=.25,  CLUTCH=.05, UTILITY=.10, CONSIST=.20),
 "Flex":      dict(FIREPOWER=.22, ENTRY=.15, IMPACT=.205, CLUTCH=.05, UTILITY=.15, CONSIST=.225),
}
ROLE_BLEND = 0.65
VLR_SHARE = 0.75    # rating leads (was 0.40): a sub-1.0 rating should not read as elite because of role attributes
FRAG_W = 0.10       # small cross-role credit for kill output (cut from 0.25: it acted as a duelist bonus)
POOL_MIN = 300

class Model:
    def __init__(self, layer, players, field="_a"):
        self.L = L = layer; self.field = field; self.ks = L.split_half_k(field=field)
        self.players = players
        self.raw = {pid: L.agg(L.by[pid], field) for pid in players if pid in L.by}
        pool = [pid for pid in self.raw if players[pid]["rounds"] >= POOL_MIN]
        self.pool = pool
        keys = L.KEYS + ["op"]
        # role means of unshrunk stats (shrinkage target)
        self.role_mean = {}
        for role in RW:
            ids = [pid for pid in pool if players[pid]["natural_role"] == role]
            self.role_mean[role] = {s: st.mean(self.raw[i][0][s] for i in ids if self.raw[i][0][s] is not None) for s in keys}
        self.S = {pid: self.shrink(self.raw[pid][0], self.raw[pid][1], self.role_mean[players[pid]["natural_role"]]) for pid in self.raw}
        # damage not already explained by kills (and by Operator share): ADRa = ADR - b*KPR - c*OP
        X = np.array([[1, self.S[i]["kpr"], self.S[i]["op"]] for i in pool]); y = np.array([self.S[i]["adr"] for i in pool])
        self.adr_coef = np.linalg.lstsq(X, y, rcond=None)[0]
        # Operator players get opening picks by holding angles: take that out of opening duels (fit across the pool)
        self.op_mu = st.mean(self.S[i]["op"] for i in pool)
        X = np.array([[1, self.S[i]["op"] - self.op_mu] for i in pool])
        self.op_fk = float(np.linalg.lstsq(X, np.array([self.S[i]["fkpr_n"] for i in pool]), rcond=None)[0][1])
        self.op_fd = float(np.linalg.lstsq(X, np.array([self.S[i]["fdpr_n"] for i in pool]), rcond=None)[0][1])
        self.fk_role = {role: st.mean(self.fk(self.S[i]) for i in pool if players[i]["natural_role"] == role) for role in RW}
        comp = lambda s: [self.S[i][s] for i in pool]
        self.cmu = {}; self.csd = {}
        for s in ["apr_n", "kastnk_n", "plde_n", "mk"]:
            self.cmu[s] = st.mean(comp(s)); self.csd[s] = st.pstdev(comp(s))
        ad = [self.adra(self.S[i]) for i in pool]; self.cmu["adra"] = st.mean(ad); self.csd["adra"] = st.pstdev(ad)
        self.A = {pid: self.attrs(self.S[pid], players[pid]["natural_role"]) for pid in self.S}
        self.amu = {a: st.mean(self.A[i][a] for i in pool) for a in ATTRS}
        self.asd = {a: st.pstdev(self.A[i][a] for i in pool) for a in ATTRS}
        self.rmu = st.mean(self.S[i]["R"] for i in pool); self.rsd = st.pstdev(self.S[i]["R"] for i in pool)
        perf = {pid: self.perf(self.S[pid], self.A[pid], players[pid]["natural_role"]) for pid in self.S}
        _pv = [perf[i] for i in pool]; self.pmu = st.mean(_pv); self.psd = st.pstdev(_pv)
        self.rolestat = {}
        for role in RW:
            v = [perf[i] for i in pool if players[i]["natural_role"] == role]
            self.rolestat[role] = (st.mean(v), st.pstdev(v), len(v))
        self.z = {pid: self.zscore(self.S[pid], self.A[pid], players[pid]["natural_role"]) for pid in self.S}

    def shrink(self, stats, n, target):
        out = {}
        for s, t in target.items():
            v = stats.get(s); k = self.ks[s]["k"]; m = n.get(s, 0)
            out[s] = t if v is None else (m * v + k * t) / (m + k)
        return out

    def adra(self, S): b0, b1, b2 = self.adr_coef; return S["adr"] - b1 * S["kpr"] - b2 * S["op"]
    def fk(self, S): return S["fkpr_n"] - self.op_fk * (S["op"] - self.op_mu)
    def fd(self, S): return S["fdpr_n"] - self.op_fd * (S["op"] - self.op_mu)
    def zc(self, s, v): return (v - self.cmu[s]) / self.csd[s]

    def attrs(self, S, role):
        kd = S["kpr"] / S["dpr"]
        return dict(
            FIREPOWER=50 * (kd - 0.7) + 60 * (S["kpr"] - 0.5),
            ENTRY=250 * (self.fk(S) - self.fd(S)) + 100 * (self.fk(S) - self.fk_role[role]),   # vs agent average, Operator effect removed
            IMPACT=0.5 * self.zc("adra", self.adra(S)) + 0.5 * self.zc("mk", S["mk"]),
            CLUTCH=100 * S["clp"],
            # plants/defuses mostly reflect who the team gives the spike to; counted only for sentinels and controllers
            UTILITY=(0.5 * self.zc("apr_n", S["apr_n"]) + 0.25 * self.zc("kastnk_n", S["kastnk_n"]) + 0.25 * self.zc("plde_n", S["plde_n"])) if role in ("Sentinel", "Controller")
                    else (0.5 * self.zc("apr_n", S["apr_n"]) + 0.25 * self.zc("kastnk_n", S["kastnk_n"])) / 0.75,
            CONSIST=S["kast"])

    def az(self, A): return {a: (A[a] - self.amu[a]) / self.asd[a] for a in ATTRS}
    def perf(self, S, A, role):
        z = self.az(A)
        return (1 - VLR_SHARE) * sum(RW[role][a] * z[a] for a in ATTRS) + VLR_SHARE * (S["R"] - self.rmu) / self.rsd
    def zscore(self, S, A, role):
        # half role-relative, half against everyone: role still matters, but a role's lower average
        # no longer turns a decent controller or sentinel into a star
        mu, sd, _ = self.rolestat[role]; p = self.perf(S, A, role)
        return ROLE_BLEND * (p - mu) / sd + (1 - ROLE_BLEND) * (p - self.pmu) / self.psd + FRAG_W * self.az(A)["FIREPOWER"]

    def event(self, pid, ev, nref=None):
        """Event stats shrunk toward the player's own season level, by the same per-stat k.
        nref: treat the run as this many rounds (winner cards: every winning run gets the same pull)."""
        rs = [r for r in self.L.by[pid] if r["ev"] == ev]
        st_, n = self.L.agg(rs, self.field)
        if nref:
            tot = sum(r["rounds"] for r in rs); n = {k: v * nref / tot for k, v in n.items()}
        S = self.shrink(st_, n, self.S[pid]); role = self.players[pid]["natural_role"]
        A = self.attrs(S, role)
        return S, A, self.zscore(S, A, role), sum(r["rounds"] for r in rs)
