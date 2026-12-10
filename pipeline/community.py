"""Fan picks -> a small, capped OVR correction per player (Bradley-Terry with a prior on the model).

Each pick says "w is better than l" for two players of the same role, shown without ratings. Model:
    P(w beats l) = 1 / (1 + exp(-B * ((ovr_w + d_w) - (ovr_l + d_l))))
B = 0.2 per OVR point (a 4-point gap is about a 69/31 pick). d is the fans' correction to the model's OVR, with a
normal prior of SD 2 OVR, so a few picks barely move anyone and only steady, one-sided picks across many
voters add up. Each device counts once per pair (repeat votes on later days don't stack). The applied shift is
d rounded to 0.1 and kept within +-3 OVR, and it only reaches the card once a player has 10+ picks.
Players nobody has picked keep d = 0.

usage: python3 community.py [URL or file]   -> community.json"""
import json, math, sys, os, urllib.request
import numpy as np

B, PRIOR_SD, CAP = 0.2, 2.0, 3.0

def load_pairs(src):
    if src.startswith("http"):
        req = urllib.request.Request(src.rstrip("/") + "/pairs", headers={"User-Agent": "valcards-build"})
        return json.load(urllib.request.urlopen(req, timeout=30))["pairs"]
    return json.load(open(src))["pairs"]

def fit(pairs, ovr):
    """pairs: [w, l, votes, voters]; ovr: {pid: season OVR}. Returns {pid: (d, wins, losses, voters)}."""
    rows = [(str(w), str(l), int(c)) for w, l, n, c in pairs if str(w) in ovr and str(l) in ovr and w != l and c]
    ids = sorted({p for w, l, _ in rows for p in (w, l)})
    if not ids: return {}
    ix = {p: i for i, p in enumerate(ids)}; n = len(ids)
    W = np.array([ix[w] for w, _, _ in rows]); L = np.array([ix[l] for _, l, _ in rows]); C = np.array([c for _, _, c in rows], float)
    base = np.array([ovr[p] for p in ids], float)
    d = np.zeros(n); lam = 1 / PRIOR_SD ** 2
    for _ in range(50):                                   # Newton steps on the penalized log-likelihood
        z = B * ((base[W] + d[W]) - (base[L] + d[L])); p = 1 / (1 + np.exp(-z))
        g = -lam * d; H = np.zeros((n, n)) - lam * np.eye(n)
        r = C * (1 - p) * B                                # d/d(d_w) of log p
        np.add.at(g, W, r); np.add.at(g, L, -r)
        h = C * p * (1 - p) * B * B
        np.add.at(H, (W, W), -h); np.add.at(H, (L, L), -h); np.add.at(H, (W, L), h); np.add.at(H, (L, W), h)
        step = np.linalg.solve(H, g); d -= step
        if np.max(np.abs(step)) < 1e-6: break
    out = {}
    for p in ids:
        i = ix[p]
        wins = int(sum(c for w, l, c in rows if w == p)); losses = int(sum(c for w, l, c in rows if l == p))
        out[p] = (float(d[i]), wins, losses)
    return out

if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("VALCARDS_VOTE_URL", "")
    live = json.load(open("cards2027.json", encoding="utf-8"))
    try: upd = json.load(open("season_update.json", encoding="utf-8")).get("cards", {})
    except (OSError, ValueError): upd = {}
    ovr = {}
    for c in live["cards"]:
        u = upd.get(str(c["pid"])) or {}
        o = u.get("ovr", c.get("ovr")); un = u.get("unrated", c.get("unrated"))
        if not un and o is not None: ovr[str(c["pid"])] = o
    try:
        pairs = load_pairs(src) if src else []
    except Exception as e:
        print("could not load picks:", e); pairs = None
    if pairs is None and os.path.exists("community.json"):
        print("keeping the previous community.json"); sys.exit(0)
    res = fit(pairs or [], ovr)
    out = {p: dict(d=round(max(-CAP, min(CAP, d)), 1), wins=w, losses=l) for p, (d, w, l) in res.items()}
    json.dump(dict(players=out, picks=int(sum(x[2] for x in (pairs or []))), B=B, prior_sd=PRIOR_SD, cap=CAP), open("community.json", "w"))
    moved = sorted(out.items(), key=lambda kv: -abs(kv[1]["d"]))[:10]
    print("players with picks", len(out), "| biggest shifts", [(p, v["d"], f'{v["wins"]}-{v["losses"]}') for p, v in moved])
