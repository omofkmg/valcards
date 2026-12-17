# Free agents who have since signed: read each free agent's vlr.gg player page ("Current Teams")
# and, when the team is one of the site's teams, record the signing in signings.json.
# build_live.py applies signings.json (team, "from" chip, team rosters). Kept between runs; a failed
# fetch keeps the previous answer.
import json, os, re, unicodedata
import vlr

L = json.load(open("live.json", encoding="utf-8"))
cards = {c["id"]: c for c in L["cards"]}
norm = lambda s: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())
TEAMS = {}
for t in L["teams"]:
    TEAMS[norm(t["name"])] = t["tag"]
    TEAMS[norm(t["tag"])] = t["tag"]
ALIAS = {"100thieves": "100T", "edwardgaming": "EDG", "funplusphoenix": "FPX", "nongshimredforce": "NS", "paperrex": "PRX",
         "teamheretics": "TH", "teamliquid": "TL", "teamvitality": "VIT", "karminecorp": "KC", "giantsgaming": "GIA"}
for k, v in ALIAS.items():
    if v in {t["tag"] for t in L["teams"]}: TEAMS.setdefault(k, v)

MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
CUTOFF = (2026, 11)   # signings from this month on are newer than the hand-checked 2027 rosters
COUNTRIES = {"United States of America","Brazil","Korea","Japan","China","Turkey","France","Spain","Germany","Russia","Canada","Argentina","Chile","Philippines","Indonesia","Thailand","Singapore","Vietnam","India","Malaysia","Australia","Mexico","Ukraine","Poland","Sweden","Finland","Denmark","Norway","United Kingdom","Saudi Arabia","Portugal","Italy","Lithuania","Latvia","Belgium","Netherlands","Czech Republic","Hong Kong","Taiwan","Peru","Colombia"}
old = json.load(open("signings.json", encoding="utf-8")) if os.path.exists("signings.json") else {}
out, checked, unknown = {}, 0, []
fa_pids = [cards[i]["pid"] for i in L["free_agents"] if i in cards]
for pid in old:
    if pid not in fa_pids: fa_pids.append(pid)          # re-check earlier signings too (they may leave again)
for pid in fa_pids:
    h = vlr.fetch(f"https://www.vlr.gg/player/{pid}", min_bytes=20000)
    if not h:
        if pid in old: out[pid] = old[pid]
        continue
    checked += 1
    a = h.find("Current Teams")
    if a < 0: continue
    b = h.find("Past Teams", a)
    sec = h[a:b if b > 0 else a + 6000]
    for m in re.finditer(r'href="/team/(\d+)/[^"]*".*?font-weight: 500;">\s*(.*?)\s*</div>(.*?)</a>', sec, re.S):
        name, rest = m.group(2).strip(), re.sub(r"<[^>]+>", " ", m.group(3))
        if re.search(r"inactive|loan", rest, re.I): continue
        if re.search(r"national|^team (usa|brazil|korea|japan|china)", name, re.I) or re.fullmatch(r"[A-Z][a-z]+( [A-Z][a-z]+)*", name) and name in COUNTRIES: continue
        tag = TEAMS.get(norm(name))
        jm = re.search(r"joined in ([A-Za-z]+) (\d{4})", rest)
        ym = (int(jm.group(2)), MONTHS.index(jm.group(1)[:3]) + 1) if jm and jm.group(1)[:3] in MONTHS else (0, 0)
        if tag and ym < CUTOFF: continue
        if not tag and not jm: continue                     # mixes and stand-in rosters show no join date                    # older than the 2027 rosters: they were left off on purpose
        out[pid] = {"team": tag, "vlr_team": name.replace("&amp;", "&"), "joined": f"{jm.group(1)} {jm.group(2)}" if jm else ""}
        if not tag: unknown.append(name)
        break

json.dump(out, open("signings.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
if fa_pids and checked >= 0.9 * len(fa_pids):   # a full check counts as the roster date shown on the site
    import datetime
    json.dump({"at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"), "checked": checked, "of": len(fa_pids)},
              open("signings_checked.json", "w", encoding="utf-8"))
print(f"checked {checked} of {len(fa_pids)} free agents | site team: {sum(1 for v in out.values() if v['team'])} | other team: {sum(1 for v in out.values() if not v['team'])}")
for pid, s in sorted(out.items(), key=lambda x: (x[1]["team"] is None, x[1]["team"] or x[1]["vlr_team"])):
    c = next((c for c in L["cards"] if c["pid"] == pid and c["kind"] == "season"), None)
    print(f"  {c['ign'] if c else pid:<14} -> {s['team'] or s['vlr_team']} ({s['joined']})")
print("other current teams (not on the site):", sorted(set(unknown))[:40])
