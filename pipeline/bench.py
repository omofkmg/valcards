"""Does the rating say anything about the next event?   python3 bench.py [--no-past | --check]

For each of the five events after Kickoff 2026, players are rated from the maps before it (this pipeline's own code) and the
ratings are checked on its maps:
  opponents     of two opposing players on a map, how often the higher-rated one gets the better vlr.gg rating
  score out     the same with the map's score taken out of the ratings, so a 13-3 doesn't hand five wins to one side
  teammates     the same inside a team, where team strength cancels
  map winner    how often the line-up with the higher average rating wins, and its log-loss (slope fitted on the other events)
Everything a rating uses comes from the maps before the event: missing ratings are filled from those maps, roles are read off
them. Only two things about the yardstick itself are fitted on the whole season, how much a one-sided score moves a rating
and the log-loss slope. Ranges: 95%, from a bootstrap over whole matches, against the plain vlr.gg rating. December 2026:
                      opponents   score out   teammates   map winner   log-loss
  plain VLR rating        54.6%       54.5%       54.2%        55.6%      0.686
  Elo-based formula       55.2%       54.0%       53.8%        56.4%      0.683     (the site until December 2026)
  this formula            56.6%       55.1%       54.8%        58.2%      0.679
  ceiling                 57.1%       55.8%       56.3%        58.9%      0.674     (rated on every other map of the year, later ones too)
Checked and left out, no gain: assists, first kills, clutches and multi-kills; team placements (they pick map winners, not
players); a correction for strong teammates (251 line-up changes 2023-2026: -0.16 per +1.00, range -0.46 to +0.13); a bonus
for leaders whose team beat its players' numbers (does not last: 0.08 per point, range -0.60 to +0.75); half or three
quarters of the league and agent corrections (never better, league at half: 57.2% instead of 58.1% of opponents from another
league); starting a season from the full old line instead of 70% of its edge (56.7%, no difference).

--check: are the corrections too strong? The model is fitted without an event, and what it expects there is split into parts:
the player's league, the player inside it, the league and team he faces, his usual agents, and playing something else than
usual. 1.00 means all of a part shows up in how players really did, 0 none of it."""
import collections, contextlib, io, sys
import numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import stats3, past, model2
from model2 import TEAMS, ROLE

ORDER = ["KO", "M1", "S1", "M2", "S2", "CH"]; EVS = ORDER[1:]; ALL = stats3.rows
for r in ALL: r["_R"] = stats3.per_map(r)["R"]; r["_sh"] = (r["won"] - r["lost"]) / (r["won"] + r["lost"])
_ok = [r for r in ALL if r["_R"] is not None]; _b = np.polyfit([r["_sh"] for r in _ok], [r["_R"] for r in _ok], 1)[0]
for r in _ok: r["_Rm"] = r["_R"] - _b * r["_sh"]
before = lambda ev: [r for r in ALL if ORDER.index(r["ev"]) < ORDER.index(ev)]
LOB = {}
for ev in EVS:
    G = collections.defaultdict(list)
    for r in _ok:
        if r["ev"] == ev: G[r["gid"]].append(r)
    LOB[ev] = [g for g in G.values() if sorted(collections.Counter(r["team"] for r in g).values()) == [5, 5]]

def role(rs):
    c = collections.Counter()
    for r in rs:
        if r["agent"] == "chamber": c["Duelist"] += r["rounds"] * .5; c["Sentinel"] += r["rounds"] * .5
        elif r["agent"] in ROLE: c[ROLE[r["agent"]]] += r["rounds"]
    if not c: return "Flex"
    t, n = c.most_common(1)[0]; return t if n / sum(c.values()) >= .6 else "Flex"
def fitted(tr, pool, use_past=True):
    """The whole model on some of the season's maps."""
    by = collections.defaultdict(list)
    for r in tr: by[r["pid"]].append(r)
    pl = {p: dict(rounds=sum(r["rounds"] for r in rs), natural_role=role(rs), region=stats3.region_of(rs[-1]["team"], rs[-1]["region"], TEAMS)) for p, rs in by.items()}
    keep = stats3.POOL_MIN; stats3.POOL_MIN = pool
    try: L = stats3.Layer(TEAMS, tr); return L, stats3.Model(L, pl, field="_n", past=past.Past(L, now=False) if use_past else None)
    finally: stats3.POOL_MIN = keep
def rate(ev, use_past=True):
    """{pid: score} from the maps before ev."""
    return dict(fitted(before(ev), min(300, 60 * ORDER.index(ev) + 90), use_past)[1].z)
def plain(ev):
    d = collections.defaultdict(lambda: [0.0, 0.0])
    for r in before(ev):
        if r["_R"] is not None: d[r["pid"]][0] += r["_R"] * r["rounds"]; d[r["pid"]][1] += r["rounds"]
    return {p: a / b for p, (a, b) in d.items()}

half = lambda d: 1.0 if d > 0 else 0.5 if d == 0 else 0.0            # two equal ratings are a coin flip
def score(preds):
    out = []
    for ev in EVS:
        s = preds[ev]; low = float(np.percentile(list(s.values()), 25))
        for g in LOB[ev]:
            v = [(r, s[r["pid"]]) for r in g if r["pid"] in s]; c = [0] * 6
            for i, (r, x) in enumerate(v):
                for q, z in v[i + 1:]:
                    d = (x - z) * (r["_R"] - q["_R"])
                    if r["team"] != q["team"]:
                        if r["_R"] != q["_R"]: c[1] += 1; c[0] += half(d)
                        c[3] += 1; c[2] += half((x - z) * (r["_Rm"] - q["_Rm"]))
                    elif r["_R"] != q["_R"]: c[5] += 1; c[4] += half(d)
            t = collections.defaultdict(list)
            for r in g: t[r["team"]].append(s.get(r["pid"], low))
            (a, xa), (_, xb) = sorted(t.items()); out.append((ev, g[0]["mid"], c, float(np.mean(xa) - np.mean(xb)), next(r["_sh"] for r in g if r["team"] == a)))
    return out
def report(name, rows, ref=None):
    a = np.array([x[2] for x in rows], float); p = a.sum(0); D = {}
    for e in EVS: q = [(x[3], x[4]) for x in rows if x[0] == e]; u = np.array([k[0] for k in q]); D[e] = (u / u.std(), np.array([k[1] for k in q]) > 0)
    ll = n = w = 0
    for e in EVS:
        xo = np.concatenate([D[k][0] for k in EVS if k != e]); yo = np.concatenate([D[k][1] for k in EVS if k != e]); k = 0.0
        for _ in range(40): z = 1 / (1 + np.exp(-k * xo)); k += np.sum((yo - z) * xo) / (np.sum(z * (1 - z) * xo * xo) + 1e-9)
        x, y = D[e]; z = np.clip(1 / (1 + np.exp(-k * x)), 1e-6, 1 - 1e-6); ll -= np.sum(np.where(y, np.log(z), np.log(1 - z))); n += len(y); w += np.sum((x > 0) == y)
    line = f"{name:18} opponents {p[0] / p[1]:.1%}  score out {p[2] / p[3]:.1%}  teammates {p[4] / p[5]:.1%}  map winner {w / n:.1%}  log-loss {ll / n:.3f}"
    if ref:
        M = collections.defaultdict(list); b = np.array([x[2] for x in ref], float); rng = np.random.default_rng(0); d = []
        for i, x in enumerate(rows): M[x[1]].append(i)
        ks = list(M)
        for _ in range(500):
            i = np.concatenate([M[k] for k in rng.choice(ks, len(ks))]); u, v = a[i].sum(0), b[i].sum(0); d.append([u[j] / u[j + 1] - v[j] / v[j + 1] for j in (0, 2, 4)])
        q = np.percentile(np.array(d) * 100, [2.5, 97.5], axis=0); line += "\n" + " " * 19 + "against the VLR rating: " + ", ".join(f"{t} {q[0][j]:+.1f} to {q[1][j]:+.1f}" for j, t in enumerate(("opponents", "score out", "teammates")))
    print(line)
PARTS = ("own league", "player in it", "league faced", "team faced", "usual agents", "other agents")
def parts(ev):
    """What the model fitted on the other five events expects on this one, part by part, next to the rating on every map."""
    L, M = fitted([r for r in ALL if r["ev"] != ev], 300); f = L.fit["R"]; mu = M.all_mean["R"]; out = []
    usual = {p: np.average([f.agent.get(r["agent"], 0.0) for r in rs], weights=[r["rounds"] for r in rs]) for p, rs in L.by.items()}
    for r in _ok:
        if r["ev"] != ev or r["pid"] not in M.S: continue
        own = M.league_mean[M.players[r["pid"]]["region"]]["R"] - mu; a = f.agent.get(r["agent"], 0.0); u = usual[r["pid"]]
        out.append((r["mid"], [own, M.S[r["pid"]]["R"] - mu - own, f.faced[stats3.region_of(r["opp"], r["region"], TEAMS)], f.team.get(r["opp"], 0.0), u, a - u, 1.0], r["_R"], r["rounds"], M.players[r["pid"]]["region"]))
    return out
def check():
    D = {ev: parts(ev) for ev in ORDER}
    def run(rows, use, label):
        X = np.array([r[1] for r in rows])[:, list(use) + [6]]; y = np.array([r[2] for r in rows]); w = np.sqrt([float(r[3]) for r in rows]); G = collections.defaultdict(list)
        for i, r in enumerate(rows): G[r[0]].append(i)
        ks, rng = list(G), np.random.default_rng(0); one = lambda i: np.linalg.lstsq(X[i] * w[i][:, None], y[i] * w[i], rcond=None)[0]
        b = one(np.arange(len(y))); lo, hi = np.percentile([one(np.concatenate([G[k] for k in rng.choice(ks, len(ks))])) for _ in range(400)], [2.5, 97.5], axis=0)
        print(f"{label} ({len(rows)} player maps)"); [print(f"   {PARTS[c]:14} {b[i]:.2f}   ({lo[i]:.2f} to {hi[i]:.2f})") for i, c in enumerate(use)]
    I = D["M1"] + D["M2"] + D["CH"]; run(I, range(6), "Masters and Champions"); run(D["KO"] + D["S1"] + D["S2"], (1, 3, 4, 5), "inside the leagues"); run(sum(D.values(), []), range(6), "all six events")
    print("rating at the internationals beyond what the model expects, by league:")
    for l in stats3.LEAGUES: q = [(r[2] - sum(r[1][:6]), r[3]) for r in I if r[4] == l]; m = sum(a * b for a, b in q) / sum(b for _, b in q); print(f"   {l:9} {m - np.average([r[2] - sum(r[1][:6]) for r in I], weights=[r[3] for r in I]):+.3f}")
if __name__ == "__main__":
    if "--check" in sys.argv: check(); raise SystemExit
    base = score({ev: plain(ev) for ev in EVS}); report("plain VLR rating", base)
    report("this formula", score({ev: rate(ev, "--no-past" not in sys.argv) for ev in EVS}), base)
