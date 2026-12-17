import json, copy, os
d = json.load(open("cards2.json"))
base = {c["pid"]: c for c in d["cards"] if c["tier"] in ("emerald", "diamond", "gold", "silver", "bronze") and not c.get("prime")}
TAGS = {v["name"]: k for k, v in d["teams"].items()}
TAGS.update({"G2 Esports": "G2", "LEVIATÁN": "LEV", "Weibo Gaming": "WBG", "Crazy Raccoon": "CR", "GAM Esports": "GAM", "BOOM Team Secret": "BTS", "Aurora Gaming": "AUR"})
PARTNERS = {"Americas": ["100T", "G2", "KRÜ", "LEV", "LOUD", "MIBR", "NRG", "SEN"],
            "EMEA": ["TH", "BBL", "VIT", "TL", "M8", "KC", "FUT", "FNC"],
            "Pacific": ["PRX", "T1", "GEN", "RRQ", "ZETA", "FS", "GAM", "CR"],
            "China": ["EDG", "JDG", "BLG", "TYL", "AG", "TE", "XLG", "WBG"]}
VISITOR = {"DRG", "NOVA"}
# a player listed on two teams goes to the reported destination
PREFER = {"8447": "MIBR", "58959": "EDG", "55085": "WBG", "6022": "EDG"}
MAXP = 6
# not on an active 2027 roster (sub / content creator)
EXCLUDE = {"729"}  # Zellsis
teams, cards, seen = [], [], set()
_rows26 = json.load(open("rows.json")); _byname = {}
for _r in _rows26: _byname.setdefault(_r["ign"].lower(), set()).add(_r["pid"])
def fill_pid(p):
    if p.get("pid"): return str(p["pid"])
    s = _byname.get(p["ign"].lower(), set())
    return list(s)[0] if len(s) == 1 else None
# PREFER only decides when a player really is listed on more than one team
_count, _pulled = {}, []
for f in ("americas", "emea", "pacific", "china"):
    _j = json.load(open(f"rosters_2027_{f}.json"))
    if _j.get("_pulled"): _pulled.append(_j["_pulled"])
    for _t in list(_j["teams"].values()) + list(_j.get("extra_teams_not_requested", {}).values()):
        for _p in _t.get("players", []):
            if _p.get("status") != "unclear" and _p.get("pid"): _count[str(_p["pid"])] = _count.get(str(_p["pid"]), 0) + 1
PREFER = {k: v for k, v in PREFER.items() if _count.get(k, 0) > 1}
AS_OF = max(_pulled) if _pulled else "2026-12-08"
for reg, f in [("Americas", "americas"), ("EMEA", "emea"), ("Pacific", "pacific"), ("China", "china")]:
    j = json.load(open(f"rosters_2027_{f}.json"))
    allt = dict(j["teams"]); allt.update(j.get("extra_teams_not_requested", {}))
    for name, t in allt.items():
        tag = TAGS.get(name)
        if not tag: print("no tag", name); continue
        partner = tag in PARTNERS[reg]
        ps = [p for p in t.get("players", []) if p.get("status") != "unclear" and PREFER.get(str(p.get("pid")), tag) == tag
              and str(p.get("pid")) not in EXCLUDE]
        ps = ps[:MAXP]
        if not partner and len(ps) < 3: continue
        ids = []
        for p in ps:
            pid = fill_pid(p)
            key = pid or f"{tag}-{p['ign']}"
            if key in seen: continue
            seen.add(key)
            rum = p.get("status") == "rumored"
            if pid in base:
                c = copy.deepcopy(base[pid])
                moved = c["team"] != tag
                c.update(id=f"{c['ign'].lower()}-27", team=tag, team_full=name, region=reg, dropped=False, sub=False,
                         rumored=rum, moved_from=(base[pid]["team"] if moved else None), unrated=False, rookie=False,
                         titles=[], label=None, trophy=None)  # 2026 awards stay on 2026 cards
                c["season27"] = True
            else:
                c = dict(id=f"{p['ign'].lower()}-27", pid=pid or key, ign=p["ign"], team=tag, team_full=name, region=reg, nat=None,
                         role=None, pos="NEW", igl=False, rookie=False, dropped=False, sub=False, ovr=None, tier="unrated", label=None,
                         trophy=None, titles=[], attrs=None, events=[], season=None, model=None, vlr=None, vlr_scope=None,
                         rumored=rum, moved_from=None, unrated=True, season27=True, note="")
            cards.append(c); ids.append(c["id"])
        teams.append(dict(tag=tag, name=name, region=reg, partner=partner, visitor=tag in VISITOR, cards=ids,
                          note=("Partner team" if partner else "Visitor team" if tag in VISITOR else "Non-partner") ))
# free agents: 2026 players with no 2027 roster spot (usable in My Team, listed on their own)
placed = {c["pid"] for c in cards}
# once a player has had a rated 2027 card it can be owned and traded, so he stays as a free agent when he leaves a roster
EVER = set(json.load(open("ever_2027.json"))) if os.path.exists("ever_2027.json") else set()
fa = []
for pid, c0 in base.items():
    if pid in placed or (c0["season"]["rounds"] < 200 and str(pid) not in EVER): continue
    c = copy.deepcopy(c0)
    c.update(id=f"{c['ign'].lower()}-27", team="FA", team_full="Free agent", dropped=False, sub=False, rumored=False,
             moved_from=c0["team"], unrated=False, rookie=False, titles=[], label=None, trophy=None, season27=True, free_agent=True)
    cards.append(c); fa.append(c["id"])
fa.sort(key=lambda i: -next(c["ovr"] for c in cards if c["id"] == i))
# 2027 IGL tag: from igl_2027.json (2027 report, same-team 2026 IGL staying, or the only former IGL on the roster)
import os
_ig27 = json.load(open("igl_2027.json")) if os.path.exists("igl_2027.json") else {}
for c in cards:
    v = (_ig27.get(c["team"]) or {}).get("igl") or []
    c["igl"] = c["ign"].lower() in {n.lower() for n in v} if c["team"] != "FA" else False
json.dump(dict(cards=cards, teams=teams, free_agents=fa, as_of=AS_OF), open("cards2027.json", "w"), ensure_ascii=False)
EVER |= {str(c["pid"]) for c in cards if not c.get("unrated") and c.get("attrs")}
json.dump(sorted(EVER), open("ever_2027.json", "w"), indent=0)
import collections
print(len(cards), len(teams), collections.Counter(t["region"] for t in teams), sum(c["unrated"] for c in cards), sum(c["rumored"] for c in cards))
for t in teams: print(t["region"][:3], t["tag"], "P" if t["partner"] else "-", len(t["cards"]))
