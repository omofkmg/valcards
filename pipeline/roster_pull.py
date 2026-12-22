"""Re-pull every 2027 roster from its vlr.gg team page: players, subs and the head coach.

Updates rosters_2027_*.json (players in VLR order, subs last, inactive players left off) and
coaches.json["2027"] head coaches, then prints what changed. Rules:
- a team whose page can't be read keeps its previous roster; if many pages read empty, nothing is written (vlr.gg layout change);
- teams emptied on purpose (no players in the file) stay empty;
- rumored / reported players not on the VLR page are kept only while the VLR roster has fewer than 5 players;
- players who left the VLR page are moved to "departed" with the date.
"""
import datetime, json, os, re, unicodedata, urllib.parse, time
import vlr

TODAY = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
MD = TODAY[5:7] + "/" + TODAY[8:10]
CACHE = os.path.join("cache_rosters", TODAY); os.makedirs(CACHE, exist_ok=True)
for _f in os.listdir(CACHE):          # a page from this morning can miss a signing from this afternoon: only the last hour is reused
    if time.time() - os.path.getmtime(os.path.join(CACHE, _f)) > 3600: os.remove(os.path.join(CACHE, _f))
IDS_PATH = "vlr_team_ids.json"
ids = json.load(open(IDS_PATH, encoding="utf-8")) if os.path.exists(IDS_PATH) else {}
norm = lambda s: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())
txt = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()
STAFF_KEEP = ("head coach",)

def roster(h):
    """vlr.gg team page -> {'players': [...], 'staff': [...]}, each {pid, ign, role, captain}."""
    out = {"players": [], "staff": []}
    labels = [(m.start(), txt(m.group(1)).lower()) for m in re.finditer(r'wf-module-label"[^>]*>(.*?)</div>', h, re.S)]
    for m in re.finditer(r'class="team-roster-item"', h):
        it = h[m.end():m.end() + 2500]
        nxt = it.find('class="team-roster-item"'); it = it[:nxt] if nxt > 0 else it
        pid = re.search(r'href="/player/(\d+)/', it)
        alias = re.search(r'team-roster-item-name-alias">(.*?)</div>', it, re.S)
        role = re.search(r'team-roster-item-name-role[^"]*"[^>]*>(.*?)</div>', it, re.S)
        flag = re.search(r'flag mod-([a-z]{2})', it)
        sec = [l for p, l in labels if p < m.start()]
        d = {"pid": pid.group(1) if pid else None, "ign": txt(alias.group(1)) if alias else "", "role": txt(role.group(1)).lower() if role else "",
             "captain": "Team Captain" in it, "nat": flag.group(1) if flag else None}
        out["staff" if sec and "staff" in sec[-1] else "players"].append(d)
    return out

def team_name_of_page(h):
    m = re.search(r'<h1 class="wf-title"[^>]*>(.*?)</h1>', h, re.S)
    return txt(m.group(1)) if m else ""

def find_id(name, players):
    """vlr.gg team id: cached, else the vlr.gg search, else a rostered player's "Current Teams"."""
    if name in ids: return ids[name]
    h = vlr.fetch("https://www.vlr.gg/search/?q=" + urllib.parse.quote(name) + "&type=teams", min_bytes=3000, cache=False)
    best = None
    for m in re.finditer(r'href="/team/(\d+)/[^"]*"(.*?)</a>', h, re.S):
        t = re.search(r'search-item-title[^>]*>(.*?)</div>', m.group(2), re.S)
        title = txt(t.group(1)) if t else txt(m.group(2))
        if norm(title) == norm(name): best = m.group(1); break
    if not best:
        for p in players[:3]:
            if not p.get("pid"): continue
            ph = vlr.fetch(f"https://www.vlr.gg/player/{p['pid']}", min_bytes=20000, cache=False)
            a = ph.find("Current Teams"); sec = ph[a:a + 6000] if a > 0 else ""
            for m in re.finditer(r'href="/team/(\d+)/[^"]*".*?font-weight: 500;">\s*(.*?)\s*</div>', sec, re.S):
                if norm(m.group(2)) == norm(name): best = m.group(1); break
            if best: break
    if best: ids[name] = best
    return best

c2 = json.load(open("cards2.json", encoding="utf-8"))
base_team = {c["pid"]: c["team"] for c in c2["cards"] if not c.get("prime")}
TAGS = {v["name"]: k for k, v in c2["teams"].items()}
TAGS.update({"G2 Esports": "G2", "LEVIATÁN": "LEV", "Weibo Gaming": "WBG", "Crazy Raccoon": "CR", "GAM Esports": "GAM", "BOOM Team Secret": "BTS", "Aurora Gaming": "AUR"})
coaches = json.load(open("coaches.json", encoding="utf-8"))
pending = []
report, unread, kept_empty, empty_on_vlr = [], [], [], []
PAGE_TITLE = {"BOOM Team Secret": "Team Secret x BOOM"}   # our name -> the name on its vlr.gg page
for f in ["americas", "emea", "pacific", "china"]:
    path = f"rosters_2027_{f}.json"
    j = json.load(open(path, encoding="utf-8"))
    for group in ("teams", "extra_teams_not_requested"):
        for name, t in (j.get(group) or {}).items():
            old = t.get("players", [])
            if not old: kept_empty.append(name); continue
            tid = find_id(name, old)
            if not tid: unread.append(name + " (no vlr id)"); continue
            h = vlr.fetch(f"https://www.vlr.gg/team/{tid}", os.path.join(CACHE, f"{tid}.html"), min_bytes=20000)
            title = team_name_of_page(h)
            if not h or "team-roster-item" not in h or norm(title) not in (norm(name), norm(PAGE_TITLE.get(name, ""))):
                unread.append(f"{name} (page {tid} reads '{title}')"); continue
            r = roster(h)
            act = [p for p in r["players"] if p["pid"] and "inactive" not in p["role"]]
            if not act: empty_on_vlr.append(name)
            byold = {str(p.get("pid")): p for p in old if p.get("pid")}
            main = [p for p in act if p["role"] not in ("sub", "stand-in")]
            subs = [p for p in act if p["role"] in ("sub", "stand-in")]
            new = []
            for p in main + subs:
                o = byold.get(p["pid"], {})
                new.append({"ign": p["ign"], "pid": p["pid"], "status": "confirmed",
                            "from_2026_team": o.get("from_2026_team", base_team.get(p["pid"])),
                            "new_to_vct": o.get("new_to_vct", p["pid"] not in base_team),
                            "note": f"vlr team page {MD}" + (" (" + p["role"] + ")" if p["role"] else ""), "sub": p["role"] in ("sub", "stand-in")})
            onvlr = {p["pid"] for p in act}
            if len(main) < 5:   # VLR roster not complete yet: keep reported / rumored names that aren't on it
                for o in old:
                    if str(o.get("pid")) not in onvlr and o.get("status") in ("reported", "rumored", "unclear"): new.append(o)
            gone = [o for o in old if str(o.get("pid")) not in onvlr and o not in new]
            added = [p for p in new if p.get("pid") and p["pid"] not in byold and p.get("status") == "confirmed" and str(p.get("note", "")).startswith("vlr team page " + MD)]
            subchg = [p["ign"] for p in new if p.get("pid") in byold and bool(byold[p["pid"]].get("sub")) != bool(p.get("sub"))]
            stchg = [p["ign"] for p in new if p.get("pid") in byold and byold[p["pid"]].get("status") != p.get("status")]
            if gone: t.setdefault("departed", []).extend(f"{o['ign']} (not on vlr team page {MD})" for o in gone)
            t["players"] = new
            t["complete"] = len(main) >= 5
            line = []
            if added: line.append("in: " + ", ".join(p["ign"] + (" (sub)" if p.get("sub") else "") for p in added))
            if gone: line.append("out: " + ", ".join(o["ign"] for o in gone))
            if subchg: line.append("sub status: " + ", ".join(subchg))
            if stchg: line.append("now confirmed: " + ", ".join(stchg))
            # head coach
            tag = TAGS.get(name)
            hc = next((s for s in r["staff"] if s["role"] == "head coach" and s["pid"]), None)
            if tag and hc:
                prev = (coaches.get("2027") or {}).get(tag) or {}
                if str(prev.get("pid")) != hc["pid"]:
                    coaches.setdefault("2027", {})[tag] = {"ign": hc["ign"], "pid": hc["pid"], "nat": hc["nat"] or prev.get("nat"), "status": "confirmed", "note": f"vlr roster HC {MD}"}
                    line.append(f"head coach: {prev.get('ign') or 'none'} -> {hc['ign']}")
            if line: report.append(f"{name}: " + "; ".join(line))
    j["_pulled"] = TODAY
    pending.append((path, j))
# reported / rumored players without a vlr.gg id: look the handle up, and accept a player only if his page ties him to this
# organisation (a current or past team that carries its name, e.g. its academy). That gives the card his record to rate.
def resolve_pid(ign, team):
    h = vlr.fetch("https://www.vlr.gg/search/?q=" + urllib.parse.quote(ign) + "&type=players", min_bytes=3000, cache=False)
    hits = [m.group(1) for m in re.finditer(r'href="/player/(\d+)/([^"]+)"', h) if norm(m.group(2)) == norm(ign)]
    ok = []
    for pid in list(dict.fromkeys(hits))[:4]:
        ph = vlr.fetch(f"https://www.vlr.gg/player/{pid}", min_bytes=8000, cache=False)
        a = ph.find("Current Teams"); z = ph.find("Event Placements"); sec = ph[a:z if z > a else a + 12000] if a > 0 else ""
        names = [norm(txt(x)) for x in re.findall(r'font-weight: 500;">\s*(.*?)\s*</div>', sec, re.S)]
        org = norm(team)
        if org and any(n.startswith(org) or org.startswith(n) for n in names if len(n) >= 3): ok.append(pid)
    return ok[0] if len(ok) == 1 else None
for path, j in pending:
    for g in ("teams", "extra_teams_not_requested"):
        for name, t in (j.get(g) or {}).items():
            for p in t.get("players", []):
                if not p.get("pid") and p.get("ign") and p.get("status") in ("reported", "rumored", "unclear"):
                    pid = resolve_pid(p["ign"], name)
                    if pid:
                        p["pid"] = pid; p["note"] = (p.get("note") or "") + f"; vlr id matched by handle and team history {MD}"
                        report.append(f"{name}: vlr id found for {p['ign']} ({pid})")
# a player confirmed on one team's vlr page wins over a reported / rumored listing on another team
conf = {}
for path, j in pending:
    for g in ("teams", "extra_teams_not_requested"):
        for name, t in (j.get(g) or {}).items():
            for p in t.get("players", []):
                if p.get("pid") and p.get("status") == "confirmed": conf[str(p["pid"])] = name
for path, j in pending:
    for g in ("teams", "extra_teams_not_requested"):
        for name, t in (j.get(g) or {}).items():
            keep = []
            for p in t.get("players", []):
                other = conf.get(str(p.get("pid")))
                if p.get("status") in ("reported", "rumored", "unclear") and other and other != name:
                    t.setdefault("departed", []).append(f"{p['ign']} (confirmed on {other}'s vlr page {MD})")
                    report.append(f"{name}: out: {p['ign']} (confirmed on {other} instead)")
                else: keep.append(p)
            t["players"] = keep
if len(empty_on_vlr) > 6 or len(unread) > 12:   # vlr.gg layout change or outage: change nothing
    raise SystemExit(f"roster pull looks wrong ({len(empty_on_vlr)} teams empty on vlr, {len(unread)} unreadable); nothing written")
for path, j in pending: json.dump(j, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(coaches, open("coaches.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(ids, open(IDS_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
print("\n".join(report) or "no changes")
if unread: print("kept as before (couldn't read): " + "; ".join(unread))
if empty_on_vlr: print("no active players on vlr (confirmed players moved out, reported ones kept): " + ", ".join(empty_on_vlr))
print(f"rosters pulled {TODAY}: {len(report)} teams changed, {len(unread)} kept as before, {len(kept_empty)} empty on purpose")
