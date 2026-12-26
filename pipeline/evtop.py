"""Which players of an international get an ICON: its five best VLR ratings, weighted by how much they played."""
import statistics as st
TOP_N, K_EVENT = 5, 300      # five a event; every rating starts with 300 rounds (~13 maps) of the event's average, so five good maps don't beat a full deep run
BOOST = {"champions": 5, "masters": 3, "lockin": 3}

def ranked(P):
    """Players with at least the event's median rounds (100 at most, ~4 maps, for knockout events), best first. Adds Rs (the
    weighted rating) and zR (Rs in standard deviations among them)."""
    med = min(st.median(r["rounds"] for r in P), 100); q = [r for r in P if r["rounds"] >= med]
    m0 = sum(r["R"] * r["rounds"] for r in q) / sum(r["rounds"] for r in q)
    for r in q: r["Rs"] = (r["rounds"] * r["R"] + K_EVENT * m0) / (r["rounds"] + K_EVENT)
    mu, sd = st.mean(r["Rs"] for r in q), st.pstdev(r["Rs"] for r in q) or 1
    for r in q: r["zR"] = (r["Rs"] - mu) / sd
    return sorted(q, key=lambda r: -r["Rs"]), med
def note(i, r, n, med): return f"#{i} at the event by VLR rating weighted for rounds played ({r['R']:.2f} over {r['maps']:.0f} maps), among {n} players with {med:.0f}+ rounds"
def raw(r, kind): return 85 + 5 * r["zR"] + BOOST[kind]
MEAN, SD = 97.85, 2.79        # of all ICONs' raw scores 2021-2026 (icons_build.py prints them); 2027 cards use the same scale
def ovr(x, mean=MEAN, sd=SD): return int(min(99, max(95, 97 + 1.5 * (x - mean) / sd)) + 0.5)
