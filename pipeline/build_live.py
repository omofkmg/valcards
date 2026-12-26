"""One live card set for the site, replacing the 2026/2027 split.

- Season card: one per player on a current roster (plus free agents). Ratings start from the 2026 model; the
  season update (season27.py) moves them as 2027 maps come in.
- PRIME: the player's best VCT year (primes.py), same card with upgraded numbers. First-year players get one once
  they have a season of data.
- Event cards: MVP, CHAMP (Champions winners) and WINNER (Masters winners, LOCK//IN counts as a Masters) for every
  international since 2021, plus the ICON cards (each event's top 5 by rating). Two cards of one player from
  one event show the same numbers.
- Head coaches (unrated).

Ids are stable and keyed by player id, so cards people pull and squads they build survive nightly rebuilds.
`alias` maps every older id (2026 and 2027 builder ids) to its current card.
"""
import json, re, unicodedata, os

c26 = json.load(open("cards2.json", encoding="utf-8"))
c27 = json.load(open("cards2027.json", encoding="utf-8"))
ic = json.load(open("icons.json", encoding="utf-8"))
upd = json.load(open("season_update.json", encoding="utf-8")) if os.path.exists("season_update.json") else {}
clips = json.load(open("clips.json", encoding="utf-8")) if os.path.exists("clips.json") else {}
comm = (json.load(open("community.json", encoding="utf-8")) if os.path.exists("community.json") else {}).get("players", {})

def slugify(s):
    return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower())
def sid(pid):
    pid = str(pid); return "s-" + (pid if pid.isdigit() else slugify(pid))

alias, cards = {}, []

# ---------------- season cards ----------------
season = {}
for c in c27["cards"]:
    pid = str(c["pid"]); nid = sid(pid)
    alias[c["id"]] = nid
    c = dict(c, id=nid, kind="season"); c.pop("season27", None)
    u = upd.get("cards", {}).get(pid)
    if u: c.update(u)            # 2027 stats folded in (season27.py)
    k = comm.get(pid)
    if k and k["wins"] + k["losses"] >= 10 and not c.get("unrated") and c.get("ovr") is not None:   # fan picks: capped correction (community.py), 10+ picks first
        o = max(60, c["ovr"] - 3, min(c["ovr"] + 3, 97, round(c["ovr"] + k["d"])))
        c["model"] = dict(c.get("model") or {}, comm=dict(wins=k["wins"], losses=k["losses"], ovr=k["d"]))
        if o != c["ovr"]:
            c["ovr"] = o; c["tier"] = "emerald" if o >= 90 else "diamond" if o >= 80 else "gold" if o >= 70 else "silver" if o >= 60 else "bronze"
    season[pid] = c; cards.append(c)
# players who turned up in 2027 matches without being on an announced roster
for c in upd.get("new_cards", []):
    pid = str(c["pid"]); c = dict(c, id=sid(pid), kind="season")
    if pid not in season: season[pid] = c; cards.append(c)
# ---------------- cards that must not disappear ----------------
# A rated card can be pulled, owned and traded, so a player who drops off every roster keeps his last card (and PRIME) as a free agent.
KEPT_PATH = "kept_cards.json"
kept = {}
if os.path.exists(KEPT_PATH):
    for line in open(KEPT_PATH, encoding="utf-8"):
        if line.strip(): k = json.loads(line); kept[k["pid"]] = k
for pid, k in kept.items():
    if pid in season or not k.get("season"): continue
    c = dict(k["season"], team="FA", team_full="Free agent", free_agent=True, rumored=False,
             moved_from=(k["season"]["team"] if k["season"].get("team") not in (None, "FA") else k["season"].get("moved_from")))
    for x in ("signed", "signed_with", "clip"): c.pop(x, None)
    season[pid] = c; cards.append(c)
for pid, c in season.items():   # a free agent's "from" chip names the 2027 team he left, when he was on one
    if c.get("team") == "FA" and (kept.get(pid) or {}).get("left"): c["moved_from"] = kept[pid]["left"]
for c in c26["cards"]:
    if c["tier"] in ("emerald", "diamond", "gold", "silver", "bronze") and not c.get("prime") and str(c["pid"]) in season:
        alias[c["id"]] = season[str(c["pid"])]["id"]

# ---------------- PRIME (primes.py: best year) ----------------
primes = json.load(open("primes.json", encoding="utf-8"))
for pid, s in season.items():
    v = primes.get(pid)
    if not v and not s.get("unrated") and (kept.get(pid) or {}).get("prime"):     # kept free agent: his last PRIME
        pc = dict(kept[pid]["prime"], team=s["team"], team_full=s["team_full"], moved_from=s.get("moved_from"), free_agent=s.get("free_agent", False))
        pc.pop("clip", None); cards.append(pc); continue
    if not v or s.get("unrated"): continue
    u = upd.get("primes", {}).get(pid)
    pc = dict(s, id="pr-" + s["id"][2:], kind="prime", rookie=False, titles=[], **{k: x for k, x in v.items()})
    if u: pc.update(u)
    if pc["ovr"] <= s["ovr"]: pc["ovr"] = s["ovr"] + 1          # a PRIME is always an upgrade on the live season card
    alias[s["ign"].lower() + "-prime"] = pc["id"]; cards.append(pc)
# ---------------- events ----------------
def short_ev(name):
    yy = "'" + name[-2:]
    if name.startswith("Champions"): return "Champions " + yy
    if name.startswith("LOCK"): return "LOCK//IN " + yy
    return re.sub(r" 20\d\d$", "", name) + " " + yy
events = {}
for e in ic["events"]:
    events[slugify(e["name"])] = dict(slug=slugify(e["name"]), name=e["name"], short=short_ev(e["name"]), year=e["year"],
                                      kind=e["kind"], winner=e["winner"], cards=[], mvp=None)
EV26 = {"M1": ("Masters Santiago 2026", "masters"), "M2": ("Masters London 2026", "masters"), "CH": ("Champions 2026", "champions")}
WIN26 = {"M1": "NS", "M2": "LEV", "CH": "LOUD"}
for code, (name, kind) in EV26.items():
    events[slugify(name)] = dict(slug=slugify(name), name=name, short=short_ev(name), year=2026, kind=kind, winner=WIN26[code], cards=[], mvp=None)

def add_event_card(c, slug, kind, photo_keys):
    c = dict(c, kind=kind, event=slug, pk=photo_keys)
    c.pop("season27", None)
    ev = events[slug]; ev["cards"].append(c["id"])
    if kind == "mvp": ev["mvp"] = c["id"]
    cards.append(c)

# 2026 MVP / CHAMP / WINNER
for c in c26["cards"]:
    if c["tier"] not in ("mvp", "champions", "masters"): continue
    slug = slugify(EV26[c["featured_code"]][0]); nid = f"ev-{slug}-{c['pid']}"
    alias[c["id"]] = nid
    add_event_card(dict(c, id=nid, year=2026), slug, c["tier"], [c["id"], str(c["pid"])])
# 2027 internationals, as they finish (season27.py)
for e in upd.get("events", []):
    events.setdefault(e["slug"], dict(slug=e["slug"], name=e["name"], short=short_ev(e["name"]), year=e["year"], kind=e["kind"],
                                      winner=e["winner"], cards=[], mvp=None))
for c in upd.get("special_cards", []):
    add_event_card(c, c["event"], c["kind"], c.get("pk") or [c["id"], str(c["pid"])])
# 2021-2025 MVPs and every event's ICON cards
for c in ic["cards"]:
    slug = slugify(c["featured_event"])
    if c["icon_kind"] == "mvp":
        add_event_card(dict(c, tier="mvp", icon=False), slug, "mvp", [c["id"]])
    else:        # his own photo from the event, else the one on his winner's card from it, his PRIME of that year, or his nearest event photo
        near = sorted((x for x in ic["cards"] + ic["winners"] if x["pid"] == c["pid"] and x["id"] != c["id"]), key=lambda x: (abs(x["year"] - c["year"]), x["id"]))
        v = primes.get(str(c["pid"])) or {}
        won26 = [x["id"] for x in c26["cards"] if c["year"] == 2026 and x["tier"] in ("mvp", "champions", "masters") and str(x["pid"]) == str(c["pid"]) and slugify(EV26[x["featured_code"]][0]) == slug]
        add_event_card(c, slug, "icon", [c["id"], f"ev-{slug}-{c['pid']}"] + won26 + ([f"pr-{c['pid']}"] if v.get("prime_year") == c["year"] else []) + [x["id"] for x in near] + [str(c["pid"])])
# 2021-2025 winners: their own photo if one is added, else the player's portrait
for c in ic["winners"]:
    add_event_card(c, slugify(c["featured_event"]), c["tier"], [c["id"], str(c["pid"])])

# ---------------- one event, one set of numbers ----------------
# A winner who is also one of the event's five best has two cards from it, an ICON and a CHAMP or WINNER. Both show the ICON's OVR,
# because the five are ranked by it. The six numbers come out the same (event_face in build_cards2.py, icons_build.py, season27.py); if one
# of those files was built from older data than the other, the ICON's go on both and the build says so.
_pairs = {}
for c in cards:
    if c["kind"] in ("icon", "mvp", "champions", "masters"): _pairs.setdefault((str(c["pid"]), c["event"]), []).append(c)
for g in _pairs.values():
    i = next((c for c in g if c["kind"] == "icon"), g[0])
    for c in g:
        if c is i: continue
        if i["kind"] == "icon" and c["kind"] != "mvp":
            if c["model"].get("why"): c["model"] = dict(c["model"], why=c["model"]["why"] + [i["ovr"] - c["ovr"]])
            c["ovr"] = i["ovr"]
        if c["attrs"] != i["attrs"]: print("WARNING two sets of numbers for one event, one set is used:", c["id"], c["attrs"], i["attrs"]); c["attrs"] = dict(i["attrs"])

# ---------------- coaches ----------------
coaches = []
for c in (c27.get("coaches") or {}).values():
    nid = "k-" + slugify(c.get("pid") or c["ign"]) + "-" + slugify(c["team"])
    alias[c["id"]] = nid
    coaches.append(dict(c, id=nid, kind="coach"))
for c in (c26.get("coaches") or {}).values():
    hit = next((k for k in coaches if k["ign"].lower() == c["ign"].lower()), None)
    if hit: alias[c["id"]] = hit["id"]

# ---------------- free agents who have signed since (fa_check.py -> signings.json) ----------------
signings = json.load(open("signings.json", encoding="utf-8")) if os.path.exists("signings.json") else {}
TNAME = {t["tag"]: t["name"] for t in c27["teams"]}
for c in cards:
    s = signings.get(str(c.get("pid")))
    if not s or c["kind"] not in ("season", "prime"): continue
    base = season.get(str(c["pid"])) if isinstance(season, dict) else None
    if c["kind"] == "season" and c["team"] != "FA": continue
    if c["kind"] == "prime" and base is not None and base.get("team") not in ("FA", s["team"]): continue
    if s["team"] and s["team"] in TNAME:
        c["team"], c["team_full"] = s["team"], TNAME[s["team"]]
        c["signed"] = s.get("joined") or True
    else:
        c["signed_with"] = s["vlr_team"]                 # still a free agent for the site, but shows where he went

# ---------------- teams ----------------
teams = []
for t in c27["teams"]:
    k = next((x for x in coaches if x["team"] == t["tag"]), None)
    listed = [alias.get(i, i) for i in t["cards"]]
    now = [c["id"] for c in season.values() if c["team"] == t["tag"]]          # roster as of the latest matches
    ids = [i for i in listed if i in now] + [i for i in now if i not in listed]
    teams.append(dict(t, cards=ids, coach=k["id"] if k else None, results26=(c26["teams"].get(t["tag"]) or {}).get("results")))
fa = [c["id"] for c in season.values() if c["team"] == "FA"]

ev_list = sorted(events.values(), key=lambda e: (-e["year"], {"champions": 0, "masters": 1, "lockin": 2}[e["kind"]], e["name"]), reverse=False)
# within a year: Champions last-played, so order by the real calendar: Champions, then the later Masters first
CAL = ["Champions 2026", "Masters London 2026", "Masters Santiago 2026", "Champions 2025", "Masters Toronto 2025", "Masters Bangkok 2025",
       "Champions 2024", "Masters Shanghai 2024", "Masters Madrid 2024", "Champions 2023", "Masters Tokyo 2023", "LOCK//IN São Paulo 2023",
       "Champions 2022", "Masters Copenhagen 2022", "Masters Reykjavík 2022", "Champions 2021", "Masters Berlin 2021", "Masters Reykjavík 2021"]
ORDER27 = {"champions": 0, "masters": 1}
ev_list.sort(key=lambda e: (CAL.index(e["name"]) if e["name"] in CAL else -100 + (2030 - e["year"]) * 3 + ORDER27.get(e["kind"], 2) - (1 if "2" in e["slug"][-6:-4] else 0)))
for e in ev_list:
    e["clip"] = clips.get("events", {}).get(e["slug"])
for c in cards:
    k = clips.get("cards", {}).get(c["id"])
    if k: c["clip"] = dict(k, src=c.get("label") or "")
# season cards borrow the player's best clip for the play button: his PRIME-year clip, else his most recent special-card clip
import re as _re
def _yr(c):
    m = _re.search(r"(20\d\d)", c["id"]); return int(m.group(1)) if m else 0
by_pid = {}
for c in cards:
    if c.get("clip") and c.get("kind") != "season": by_pid.setdefault(c["pid"], []).append(c)
for c in cards:
    if c.get("kind") != "season" or c.get("clip"): continue
    cand = by_pid.get(c["pid"]) or []
    if not cand: continue
    best = sorted(cand, key=lambda x: (x.get("kind") == "prime", _yr(x) or x.get("prime_year") or 0), reverse=True)[0]
    c["clip"] = dict(best["clip"], src=best.get("label") or "", borrowed=True)

ids = [c["id"] for c in cards] + [c["id"] for c in coaches]
assert len(ids) == len(set(ids)), "duplicate ids"
# roster date stays the 2027 roster scrape; the nightly free-agent check date is shown next to it
import datetime as _dt
_chk = None
try: _chk = json.load(open("signings_checked.json", encoding="utf-8")).get("at")
except (OSError, ValueError): pass
_sched = []                                     # events with matches on the calendar (scrape27.py), for the next-event chip
try: _sched = [dict(name=e["name"], start=e["start"], end=e["end"]) for e in json.load(open("schedule27.json", encoding="utf-8"))]
except (OSError, ValueError, KeyError): pass
out = dict(as_of=upd.get("as_of") or c27.get("as_of"), signings_checked=_chk, season=upd.get("season", "2027"), schedule=_sched,
           updated=upd.get("updated") or _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           cards=cards, coaches=coaches, teams=teams, free_agents=fa, events=ev_list, alias=alias,
           teams26={k: dict(name=v["name"], region=v["region"]) for k, v in c26["teams"].items()},
           icon_rule=ic.get("rule"))
json.dump(out, open("live.json", "w", encoding="utf-8"), ensure_ascii=False)
# remember every rated card for next time (one line per player, so nightly diffs stay small)
for c in cards:
    if c.get("kind") == "season" and not c.get("unrated") and c.get("attrs"):
        k = kept.setdefault(str(c["pid"]), {"pid": str(c["pid"])})
        was = (k.get("season") or {}).get("team")
        if c.get("team") == "FA" and was and was != "FA": k["left"] = was
        elif c.get("team") != "FA": k.pop("left", None)
        k["season"] = {x: v for x, v in c.items() if x not in ("clip", "signed", "signed_with")}
    elif c.get("kind") == "prime":
        kept.setdefault(str(c["pid"]), {"pid": str(c["pid"])})["prime"] = {k: v for k, v in c.items() if k != "clip"}
with open(KEPT_PATH, "w", encoding="utf-8") as f:
    for pid in sorted(kept): f.write(json.dumps(kept[pid], ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")

if __name__ == "__main__":
    import collections
    print("cards", len(cards), collections.Counter(c["kind"] for c in cards), "coaches", len(coaches), "teams", len(teams), "FA", len(fa))
    print("events", [(e["short"], e["winner"], len(e["cards"]), e["mvp"]) for e in ev_list])
    print("unrated season cards", sum(1 for c in cards if c["kind"] == "season" and c.get("unrated")))
    print("aliases", len(alias))
