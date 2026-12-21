"""Pre-VCT record of newcomers, from vlr.gg.

For every 2027 card that has no VCT rating yet (after build_2027.py) this reads the player's vlr.gg page once, lists his
events since 2024 and stores the event stats rows of
  - tier 2: Challengers leagues, Ascension, China Evolution Series / Threshold;
  - tier 3 (qualifiers, third-party cups): only for players with fewer than MIN_T2 rounds in VCT and tier 2 together.
hist.py turns those rows into a rating. A player who is already in t2_rows.json is not fetched again, so a normal night
costs no requests (players vlr.gg lists no events for are re-checked: two or three pages).

`python3 t2_pull.py --fit` also pulls the players who reached VCT in 2025 or 2026 after a year outside it. That is the
sample hist.py fits the tier-2 -> VCT translation on; it is run by hand, once a season.
`python3 t2_pull.py --pids 36560,55082` pulls the listed players.
"""
import collections, json, os, sys
import vlr

OUT = "t2_rows.json"; CACHE = "cache_t2"
COLS = ["pid", "ign", "nat", "team", "agents", "maps", "rounds", "R", "ACS", "KD", "KAST", "ADR", "KPR", "APR", "FK", "FD", "HS", "CL"]
FIRST_YEAR = 2024          # same three-season window as the VCT history
MIN_T2 = 100               # the site's "rated after 100 rounds" rule: below this, tier-3 events are read too
T3_PER_PLAYER = 30         # newest tier-3 events read for such a player
FIT_T3_EVENTS = 120        # --fit: tier-3 events with the most movers
MOVER_ROUNDS = 150         # --fit: VCT rounds in the arrival year, and fewer than this the year before

def load():
    if os.path.exists(OUT):
        d = json.load(open(OUT, encoding="utf-8"))
        if d.get("v") == 2: return d
    return {"v": 2, "cols": COLS, "events": {}, "players": {}, "rows": {}}

def save(d):
    keep = set(d["players"])                      # only the players this file is about; the rest of each stats page is dropped
    d["rows"] = {k: [r for r in v if r[0] in keep] for k, v in d["rows"].items()}
    used = set(d["rows"]) | {e for v in d["players"].values() for e in v}
    d["events"] = {k: v for k, v in d["events"].items() if k in used}
    d["events"] = {k: d["events"][k] for k in sorted(d["events"], key=int)}
    d["players"] = {k: d["players"][k] for k in sorted(d["players"], key=int)}
    d["rows"] = {k: d["rows"][k] for k in sorted(d["rows"], key=int)}
    s = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    if not os.path.exists(OUT) or open(OUT, encoding="utf-8").read() != s:
        open(OUT, "w", encoding="utf-8").write(s)
        return True
    return False

class Puller:
    def __init__(self, d):
        self.d = d; self.asked = 0; self.failed = 0; self.read = set()
        self.vct = collections.Counter()                      # VCT rounds 2024-2026 per player
        for yr, m in vct_rounds().items():
            for pid, n in m.items(): self.vct[pid] += n
        os.makedirs(CACHE, exist_ok=True)

    def player(self, pid):
        """Read the player's page and remember his non-VCT events since FIRST_YEAR. False if the page can't be read."""
        self.asked += 1
        h = vlr.fetch(f"https://www.vlr.gg/player/{pid}", os.path.join(CACHE, f"p_{pid}.html"), min_bytes=8000)
        if "player-header" not in h:
            self.failed += 1; return False
        evs = []
        for e in vlr.player_events(h):
            tier = vlr.tier_of(e["slug"], e["name"])
            if tier == "VCT" or not e["year"] or e["year"] < FIRST_YEAR: continue
            self.d["events"].setdefault(e["eid"], dict(name=e["name"], slug=e["slug"], year=e["year"], tier=tier))
            evs.append(e["eid"])
        if not evs:   # nothing in "Event Placements": an event he is playing right now shows up only in his recent matches
            seen = {}
            for mid, label, year in vlr.player_recent(h):
                if year >= FIRST_YEAR: seen.setdefault(label, (mid, year))
            for label, (mid, year) in list(seen.items())[:3]:
                self.asked += 1
                e = vlr.match_event(vlr.fetch(f"https://www.vlr.gg/{mid}", os.path.join(CACHE, f"m_{mid}.html"), min_bytes=20000))
                if not e: self.failed += 1; continue
                eid, slug, name = e; tier = vlr.tier_of(slug, name)
                if tier == "VCT": continue
                self.d["events"].setdefault(eid, dict(name=name, slug=slug, year=year, tier=tier)); evs.append(eid)
        self.d["players"][pid] = sorted(set(evs), key=int)
        return True

    def event(self, eid, fresh=False):
        """Store the event's stats rows. Stored events keep only the rows of known players (see save), so a new player's
        events are read again (fresh=True). False if the page can't be read."""
        if eid in self.read or (eid in self.d["rows"] and not fresh): return True
        self.asked += 1
        h = vlr.fetch(vlr.STATS_URL.format(eid), os.path.join(CACHE, f"s_{eid}.html"), min_bytes=15000)
        if "<tbody" not in h and "wf-table" not in h:
            self.failed += 1; return False
        self.d["rows"][eid] = [[r[c] for c in COLS] for r in vlr.stats_rows(h, eid) if r["rounds"]]
        self.read.add(eid)
        return True

    def rounds(self, pid, tier):
        n = 0
        for eid in self.d["players"].get(pid, []):
            if self.d["events"][eid]["tier"] != tier: continue
            n += sum(r[6] for r in self.d["rows"].get(eid, []) if r[0] == pid)
        return n

    def pull(self, pids, label):
        """Players already on file are complete (their pre-2027 record cannot change) and cost nothing."""
        new = [p for p in pids if not self.d["players"].get(p)]
        for pid in new:
            if not self.player(pid): continue
            for eid in self.d["players"][pid]:
                if self.d["events"][eid]["tier"] == "T2": self.event(eid, fresh=True)
            if self.rounds(pid, "T2") + self.vct.get(pid, 0) < MIN_T2:     # nothing else to go on: read tier 3 too
                t3 = [e for e in self.d["players"][pid] if self.d["events"][e]["tier"] == "T3"]
                for eid in sorted(t3, key=int)[-T3_PER_PLAYER:]: self.event(eid, fresh=True)
        print(f"{label}: {len(pids)} players, {len(new)} new, {self.asked} requests so far, {self.failed} failed")

def vct_rounds():
    """{year: {pid: VCT rounds}} from the committed VCT row files (2024-2026)."""
    by = collections.defaultdict(lambda: collections.defaultdict(float))
    o = json.load(open("old_rows.json", encoding="utf-8"))
    for r in o["rows"]:
        t = o["meta"][r["eid"]]; yr = 2025 if "2025" in t else 2024
        by[yr][r["pid"]] += r["rounds"] or 0
    for r in json.load(open("rows.json", encoding="utf-8")): by[2026][r["pid"]] += r["rounds"] or 0
    return by

def movers():
    """Players with MOVER_ROUNDS VCT rounds in 2025 or 2026 and fewer than that the year before: {pid: arrival year}."""
    by = vct_rounds(); out = {}
    for yr in (2025, 2026):
        for pid, n in by[yr].items():
            if n >= MOVER_ROUNDS and by[yr - 1].get(pid, 0) < MOVER_ROUNDS: out.setdefault(pid, yr)
    return out

if __name__ == "__main__":
    d = load(); P = Puller(d)
    if "--pids" in sys.argv:
        P.pull(sys.argv[sys.argv.index("--pids") + 1].split(","), "listed players")
    else:
        c27 = json.load(open("cards2027.json", encoding="utf-8"))
        P.pull(sorted({str(c["pid"]) for c in c27["cards"] if c.get("unrated") and str(c["pid"]).isdigit()}, key=int), "unrated 2027 cards")
    if "--fit" in sys.argv:
        mv = movers()
        P.pull(sorted(mv, key=int), "movers into VCT 2025/2026")
        # tier-3 events of the year before arrival, most movers first
        cnt = collections.Counter()
        for pid, yr in mv.items():
            for eid in d["players"].get(pid, []):
                e = d["events"][eid]
                if e["tier"] == "T3" and e["year"] == yr - 1: cnt[eid] += 1
        for eid, n in sorted(cnt.items(), key=lambda kv: (-kv[1], int(kv[0])))[:FIT_T3_EVENTS]:
            if n >= 2: P.event(eid, fresh=bool(P.read))    # a run that added players reads these again to pick up their rows
        print(f"fit sample: {len(mv)} movers, {P.asked} requests, {P.failed} failed")
    if P.asked and P.failed > max(3, 0.3 * P.asked):
        print("too many unreadable pages (vlr.gg down or changed): nothing written"); sys.exit(0)
    print("t2_rows.json", "updated" if save(d) else "unchanged", f"- {len(d['players'])} players, {len(d['rows'])} events, {sum(len(v) for v in d['rows'].values())} rows")
