"""PRIME cards: every player's best VCT year (2023 on), shown as his current card with upgraded numbers.

Year score: yearz.year_scores (event-level stats, the same steps for every season). A year counts with 300+ rounds;
a player with no such year uses his most-played year if it has 100+ rounds. Best year = highest year score; in that choice
only, an international title or MVP adds 0.25, long international runs up to 0.15, and years within 0.05 go to the one with
more rounds.
PRIME OVR = the OVR formula on that year's score (plus a leader's point), floored at
season + 2, eased hard into the cap (94; 97 for a 90+ season card; 98 for a 97), and at least +1 over the season card.
Face attributes: that year's, +2, never below the season card's. 2026 counts as a year, so a 2026 rookie has one; a newcomer
without a VCT year has no PRIME yet."""
import json
import build_cards2 as b
from model2 import players as P26
import yearz

MIN_ROUNDS, FALLBACK_ROUNDS = 300, 100
_ic = json.load(open("icons.json", encoding="utf-8"))
BIG = {(str(c["pid"]), c["year"]) for c in _ic["winners"] + [c for c in _ic["cards"] if c["icon_kind"] == "mvp"]} | {(str(c["pid"]), 2026) for c in b.cards if c["tier"] in ("mvp", "champions", "masters")}
def pick(pid, qual, rs):
    intl = {y: sum(r["rounds"] for r in rs if r["_yr"] == y and r["_code"] in ("M", "CH")) for y in qual}
    v = {y: q["z"] + 0.25 * ((pid, y) in BIG) + 0.15 * min(1.0, intl[y] / 400) for y, q in qual.items()}; top = max(v.values())
    return max((y for y in v if v[y] >= top - 0.05), key=lambda y: qual[y]["rounds"])
c27 = json.load(open("cards2027.json", encoding="utf-8"))
try: _upd = json.load(open("season_update.json", encoding="utf-8")).get("cards", {})
except (OSError, ValueError): _upd = {}
for c in c27["cards"]:                       # the live season card (2027 matches folded in) is the one PRIME upgrades
    u = _upd.get(str(c["pid"]))
    if u: c.update({k: u[k] for k in ("ovr", "attrs", "unrated", "role") if k in u})
rows = yearz.all_rows()
out = {}
for c in c27["cards"]:
    if c.get("unrated") or not c.get("attrs"): continue
    pid = str(c["pid"]); rs = rows.get(pid)
    if not rs: continue
    ys = yearz.year_scores(rs)
    qual = {y: v for y, v in ys.items() if v["rounds"] >= MIN_ROUNDS}
    if not qual:
        y0 = max(ys, key=lambda y: ys[y]["rounds"])
        if ys[y0]["rounds"] >= FALLBACK_ROUNDS: qual = {y0: ys[y0]}
    if not qual: continue
    yr = pick(pid, qual, rs); v = qual[yr]
    p = P26.get(pid); base = c["ovr"]
    igl = b.igl_bonus(p) if p else 0
    year_ovr = b.ovr_from(v["z"], igl)
    po = min(b.prime_cap(base), max(round(b.prime_ease(max(year_ovr, base + b.PRIME_FLOOR_LIFT), base)), base + 1))
    role = (p or {}).get("natural_role") or c["role"]
    attrs = b.face(role, v["AF"], po, boost=2)
    attrs = {k: max(x, c["attrs"][k]) for k, x in attrs.items()}
    out[pid] = dict(ovr=po, tier=b.tier_for(po), prime=True, attrs=attrs, prime_year=yr, prime_team=v["team"],
                    label=f"PRIME · {yr} · {v['team']}", featured_event=f"{yr} season, {v['team']}",
                    vlr=round(v["R"], 2), vlr_est=v["est"], vlr_scope=f"{yr} season", season=v["stats"], events=v["events"],
                    model=dict(year_z=round(v["z"], 2), year_ovr=round(year_ovr), year_role=v["role"], base_ovr=base,
                               years={str(y): dict(z=round(w["z"], 2), rounds=int(w["rounds"])) for y, w in ys.items()}))
json.dump(out, open("primes.json", "w", encoding="utf-8"), ensure_ascii=False)

if __name__ == "__main__":
    import collections
    print("primes", len(out), "of", sum(1 for c in c27["cards"] if not c.get("unrated")), "rated cards")
    print("best year", collections.Counter(v["prime_year"] for v in out.values()))
    lift = collections.Counter(v["ovr"] - v["model"]["base_ovr"] for v in out.values()); print("lift", sorted(lift.items()))
    print("ovr", sorted(collections.Counter(v["ovr"] for v in out.values()).items()))
    names = {str(c["pid"]): c["ign"] for c in c27["cards"]}
    for pid, v in sorted(out.items(), key=lambda kv: -kv[1]["ovr"])[:25]:
        print(f"{names[pid]:12} {v['model']['base_ovr']} -> {v['ovr']}  {v['label']:24} yz {v['model']['year_z']:5}  years {v['model']['years']}")
