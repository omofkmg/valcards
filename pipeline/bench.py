"""Does the rating say anything about the next event?   python3 bench.py [--no-past]

For each of the five events after Kickoff 2026, players are rated from the maps before it (this pipeline's own code) and the
ratings are checked on its maps:
  opponents     of two opposing players on a map, how often the higher-rated one gets the better vlr.gg rating
  score out     the same with the map's score taken out of the ratings, so a 13-3 doesn't hand five wins to one side
  teammates     the same inside a team, where team strength cancels
  map winner    how often the line-up with the higher average rating wins, and its log-loss (slope fitted on the other events)
Ranges: 95%, from a bootstrap over whole matches, against the plain vlr.gg rating. December 2026:
                      opponents   score out   teammates   map winner   log-loss
  plain VLR rating        54.6%       54.5%       54.2%        55.6%      0.686
  Elo-based formula       55.2%       54.0%       53.8%        56.4%      0.683     (the site until December 2026)
  this formula            56.6%       55.1%       54.8%        58.2%      0.679
  ceiling                 57.1%       55.8%       56.3%        58.9%      0.674     (rated on every other map of the year, later ones too)
Checked and left out, no gain: assists, first kills, clutches and multi-kills; team placements (they pick map winners, not
players); a correction for strong teammates (251 line-up changes 2023-2026: -0.16 per +1.00, range -0.46 to +0.13); a bonus
for leaders whose team beat its players' numbers (does not last: 0.08 per point, range -0.60 to +0.75)."""
import collections, contextlib, io, sys
import numpy as np
with contextlib.redirect_stdout(io.StringIO()):
    import stats3, past, model2
from model2 import TEAMS, ROLE, players as PL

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
    LOB[ev] = [g for g in G.values() if len({r["team"] for r in g}) == 2 and len(g) >= 8]

def role(rs):
    c = collections.Counter()
    for r in rs:
        if r["agent"] == "chamber": c["Duelist"] += r["rounds"] * .5; c["Sentinel"] += r["rounds"] * .5
        elif r["agent"] in ROLE: c[ROLE[r["agent"]]] += r["rounds"]
    if not c: return "Flex"
    t, n = c.most_common(1)[0]; return t if n / sum(c.values()) >= .6 else "Flex"
def rate(ev, use_past=True):
    """{pid: score} from the maps before ev."""
    tr = before(ev); by = collections.defaultdict(list)
    for r in tr: by[r["pid"]].append(r)
    pl = {p: dict(rounds=sum(r["rounds"] for r in rs), natural_role=(PL.get(p) or {}).get("natural_role") or role(rs), region=stats3.region_of(rs[-1]["team"], rs[-1]["region"], TEAMS)) for p, rs in by.items()}
    keep = stats3.POOL_MIN; stats3.POOL_MIN = min(300, 60 * ORDER.index(ev) + 90)
    try: L = stats3.Layer(TEAMS, tr); return dict(stats3.Model(L, pl, field="_n", past=past.Past(L, now=False) if use_past else None).z)
    finally: stats3.POOL_MIN = keep
def plain(ev):
    d = collections.defaultdict(lambda: [0.0, 0.0])
    for r in before(ev):
        if r["_R"] is not None: d[r["pid"]][0] += r["_R"] * r["rounds"]; d[r["pid"]][1] += r["rounds"]
    return {p: a / b for p, (a, b) in d.items()}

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
                        if r["_R"] != q["_R"]: c[1] += 1; c[0] += d > 0
                        c[3] += 1; c[2] += (x - z) * (r["_Rm"] - q["_Rm"]) > 0
                    elif r["_R"] != q["_R"]: c[5] += 1; c[4] += d > 0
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
if __name__ == "__main__":
    base = score({ev: plain(ev) for ev in EVS}); report("plain VLR rating", base)
    report("this formula", score({ev: rate(ev, "--no-past" not in sys.argv) for ev in EVS}), base)
