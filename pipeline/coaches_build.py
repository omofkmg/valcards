import json, statistics as st
import build_cards2 as b
from model2 import players, TEAMS, ORDER, place_of, W
co = json.load(open("coaches.json")); ov = json.load(open("team_overperf.json"))
d2 = json.load(open("cards2.json")); d7 = json.load(open("cards2027.json"))
EVN = {"KO": "Kickoff", "M1": "Santiago", "S1": "Stage 1", "M2": "London", "S2": "Stage 2", "CH": "Shanghai"}
PTS = {1: 10, 2: 7, 3: 5, 4: 4}
def pts(p):
    if not p: return 0.5
    n = int(p.split("–")[0].rstrip("stndrdth")); return PTS.get(n, 3 if n <= 6 else 2 if n <= 8 else 1 if n <= 12 else 0.5)
team = {}
for tag, (name, reg) in TEAMS.items():
    res = d2["teams"][tag]["results"]
    played = {c: res[EVN[c]] for c in ORDER if res.get(EVN[c]) is not None}
    if not played: continue
    pl = {c: (None if v == "Group stage" else v) for c, v in played.items()}
    tot = sum(W[c] * pts(v) for c, v in pl.items()) / (sum(W[c] for c in pl) + sum(W[c] * .5 for c in ("M1", "M2", "CH") if c not in pl))
    intl = [pts(pl[c]) for c in ("M1", "M2", "CH") if c in pl]
    lg = [pts(pl[c]) for c in ("KO", "S1", "S2") if c in pl]
    titles = [EVN[c] for c, v in pl.items() if v and v.startswith("1st")]
    last = [c for c in ORDER if c in pl][-1]
    team[tag] = dict(score=tot, intl=sum(intl) / 3, league=st.mean(lg) if lg else 0, over=ov.get(tag, 0.0), titles=titles, last=pts(pl[last]), results=played)
mu = st.mean(t["score"] for t in team.values()); sd = st.pstdev(t["score"] for t in team.values())
def zz(x, k): v = [t[k] for t in team.values()]; return (x - st.mean(v)) / (st.pstdev(v) or 1)
def coach_ovr(tag):
    t = team[tag]
    z = 0.65 * (t["score"] - mu) / sd + 0.35 * t["over"]
    # trophies: winning an event is the coach's job; international titles count most
    z += sum({"Shanghai": 0.6, "Santiago": 0.45, "London": 0.45}.get(x, 0.15) for x in t["titles"])
    return max(60, min(96, round(77 + 8 * z)))
def attrs(tag, ovr):
    t = team[tag]
    raw = dict(RESULTS=zz(t["score"], "score"), INTL=zz(t["intl"], "intl"), LEAGUE=zz(t["league"], "league"),
               MACRO=t["over"], TITLES=zz(len(t["titles"]), "score") * 0 + (len(t["titles"]) - 0.4) * 1.2, FORM=zz(t["last"], "last"))
    m = st.mean(raw.values())
    return {k: max(35, min(99, round(ovr + (v - m) * 7))) for k, v in raw.items()}
def coach_card(tag, c, season, src_tag=None):
    src = src_tag or tag
    if src not in team:
        return dict(id=f"coach-{tag.lower()}-{season}", kind="coach", ign=c["ign"], pid=f"c{c.get('pid') or c['ign']}", nat=c.get("nat"),
                    team=tag, pos="COACH", ovr=None, tier="unrated", unrated=True, attrs=None, titles=[], rumored=c.get("status") == "rumored",
                    note="No 2026 VCT head-coach record")
    o = coach_ovr(src); t = team[src]
    return dict(id=f"coach-{tag.lower()}-{season}", kind="coach", ign=c["ign"], pid=f"c{c.get('pid') or c['ign']}", nat=c.get("nat"), team=tag,
                pos="COACH", ovr=o, tier=b.tier_for(o), unrated=False, attrs=attrs(src, o), rumored=c.get("status") == "rumored",
                titles=[dict(kind={"Kickoff": "kickoff", "Stage 1": "stage", "Stage 2": "stage", "Santiago": "masters", "London": "masters", "Shanghai": "champions"}[x],
                             name=x, code=x) for x in t["titles"]],
                coach_of=src, moved_from=(src if src != tag else None), results=t["results"],
                model=dict(team_score=round(t["score"], 2), overperf=round(t["over"], 2)), note=c.get("note") or "")
# 2026
c26 = {}
for tag, c in co["2026"].items():
    if c and tag in team: c26[tag] = coach_card(tag, c, "26")
# 2027: find where each coach worked in 2026 (by pid, else name)
where = {}
for tag, c in co["2026"].items():
    if c: where[str(c.get("pid") or c["ign"]).lower()] = tag; where[c["ign"].lower()] = tag
c27 = {}
for tag, c in co["2027"].items():
    if not c: continue
    src = where.get(str(c.get("pid") or "").lower()) or where.get(c["ign"].lower())
    c27[tag] = coach_card(tag, c, "27", src)
    c27[tag]["titles"] = []   # 2026 awards stay on 2026 cards
for k, v in c27.items():
    if v.get("unrated"): v["ovr"] = None
# Coaches are not rated: there is no coach-level data, only team results.
for cc in list(c26.values()) + list(c27.values()):
    cc.update(ovr=None, tier="staff", attrs=None, unrated=False, model=None)
d2["coaches"] = c26; d7["coaches"] = c27
# sort 2027 team cards by OVR (unrated last), after historical ratings are in
_ov = {c["id"]: (c.get("ovr") or 0) for c in d7["cards"]}
for t in d7["teams"]: t["cards"].sort(key=lambda i: -_ov.get(i, 0))
json.dump(d2, open("cards2.json", "w"), ensure_ascii=False); json.dump(d7, open("cards2027.json", "w"), ensure_ascii=False)
print(len(c26), len(c27), sum(v["unrated"] for v in c27.values()))
print(sorted([(v["ovr"], v["ign"], k) for k, v in c26.items()], reverse=True)[:10])
print(sorted([(v["ovr"], v["ign"], k) for k, v in c26.items()])[:6])
print([(k, v["ign"], v["ovr"], v.get("moved_from")) for k, v in c27.items() if v.get("moved_from") or v["unrated"]][:20])
