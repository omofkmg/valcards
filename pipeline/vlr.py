"""vlr.gg fetching and parsing shared by the 2027 scraper (same parsing as scrape.py / parse_maps.py)."""
import re, os, time, subprocess, html as H

UA = "Mozilla/5.0 (valcards.app fan site; nightly stats update)"
def fetch(url, path=None, min_bytes=20000, tries=3, cache=True):
    """GET a page with curl (polite: one request at a time, short pause). Cached to path when given."""
    if path and cache and os.path.exists(path) and os.path.getsize(path) >= min_bytes:
        return open(path, errors="ignore").read()
    tmp = (path or "/tmp/vlr_page") + ".part"
    for k in range(tries):
        subprocess.run(["curl", "-s", "-L", "-A", UA, "--max-time", "40", "-o", tmp, url])
        time.sleep(0.6)
        if os.path.exists(tmp) and os.path.getsize(tmp) >= min_bytes: break
        time.sleep(3 * (k + 1))
    h = open(tmp, errors="ignore").read() if os.path.exists(tmp) else ""
    if path and len(h) >= min_bytes: os.replace(tmp, path)
    return h

def num(s):
    s = (s or "").strip().rstrip("%").replace("+", "")
    try: return float(s)
    except ValueError: return None

MONTHS = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}
def match_days(h):
    """Event matches page -> the ISO dates that have matches, in order (['2027-01-11', ...]); empty while nothing is scheduled."""
    out = []
    for m in re.finditer(r'<div class="wf-label mod-large"[^>]*>\s*[A-Z][a-z]{2}, ([A-Z][a-z]+) (\d{1,2}), (20\d\d)', h):
        if m.group(1) in MONTHS: out.append(f"{m.group(3)}-{MONTHS[m.group(1)]:02d}-{int(m.group(2)):02d}")
    return sorted(set(out))

def event_links(h):
    return sorted({(int(a), b) for a, b in re.findall(r'href="/event/(\d+)/([a-z0-9-]+)"', h)})

def match_ids(h):
    return sorted(set(re.findall(r'href="/(\d{5,8})/[a-z0-9-]+', h)))

STATS_URL = "https://www.vlr.gg/event/stats/{}/x?event_group_id=all&region=all&min_rounds=0&min_rating=0&agent=all&map_id=all&timespan=all"

# --- first kills / first deaths: the row files do not share a unit -----------------------------------------------------------
# vlr.gg's event stats table has both FK% / FD% (per 100 rounds, whole numbers) and the FK / FD counts. Files pulled with the
# first scraper kept the percent columns, later ones the counts. Every reader goes through fk_rates() with the file's unit.
FK_UNIT = {"old_rows.json": "pct", "rows.json": "pct", "icons/icon_rows.json": "pct",
           "rows23.json": "n", "rows27.json": "n", "t2_rows.json": "n"}
def fk_rates(r, unit):
    """(first kills per round, first deaths per round) of an event-level row, or (None, None)."""
    n = r.get("rounds") or 0
    if not n or r.get("FK") is None: return None, None
    d = 100.0 if unit == "pct" else float(n)
    return r["FK"] / d, (r.get("FD") or 0) / d
def check_fk(rows, unit, name):
    """Every round has exactly one first kill among ten players, so the round-weighted mean must sit near 0.10.
    Stops the build if a file is read in the wrong unit."""
    num = den = 0.0
    for r in rows:
        fk, _ = fk_rates(r, unit)
        if fk is not None and (r.get("rounds") or 0) >= 100: num += fk * r["rounds"]; den += r["rounds"]
    if den >= 20000:
        m = num / den
        assert 0.085 <= m <= 0.125, f"{name}: first kills per round average {m:.3f}, expected about 0.10 (wrong FK unit?)"

def player_events(h):
    """vlr.gg player page -> every event in 'Event Placements': [{eid, slug, name, year, team}] (newest first)."""
    i = h.find("Event Placements"); seg = h[i:] if i > 0 else ""
    t = lambda s: H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s))).strip()
    out = []
    for m in re.finditer(r'<a class="wf-module-item player-event-item[^"]*"\s+href="/event/(\d+)/([^"]+)">(.*?)</a>', seg, re.S):
        body = m.group(3)
        name = re.search(r'class="text-of"[^>]*>(.*?)</div>', body, re.S); yr = re.findall(r"<div>\s*(20\d\d)\s*</div>", body)
        team = re.search(r"</span>\s*<br>\s*(.*?)\s*</div>", body, re.S)
        out.append(dict(eid=m.group(1), slug=m.group(2), name=t(name.group(1)) if name else m.group(2), year=int(yr[-1]) if yr else None,
                        team=re.sub(r"^\$[\d,]+\s*", "", t(team.group(1))) if team else ""))
    return out

def player_recent(h):
    """vlr.gg player page -> 'Recent Results': [(match id, event label, year)] (newest first). Covers events that are not
    in 'Event Placements' yet, e.g. one still being played."""
    a = h.find("Recent Results"); b = h.find("Current Teams", a)
    seg = h[a:b] if 0 < a < b else ""
    t = lambda s: H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s))).strip()
    out = []
    for m in re.finditer(r'<a href="/(\d+)/[^"]*" class="wf-card fc-flex m-item">(.*?)</a>', seg, re.S):
        lab = re.search(r'class="text-of">\s*(.*?)\s*</div>', m.group(2), re.S); d = re.search(r"(20\d\d)/\d\d/\d\d", m.group(2))
        if lab and d: out.append((m.group(1), t(lab.group(1)), int(d.group(1))))
    return out

def match_event(h):
    """Match page -> (event id, slug, event name) from the match header."""
    m = re.search(r'<a href="/event/(\d+)/([^"]+)"[^>]*class="match-header-event', h) or re.search(r'class="match-header-event[^"]*"[^>]*href="/event/(\d+)/([^"]+)"', h)
    if not m: return None
    k = h.find("match-header-event"); n = re.search(r'<div style="font-weight: 700;">\s*(.*?)\s*</div>', h[k:k + 1500], re.S)
    return m.group(1), m.group(2).split("/")[0], H.unescape(re.sub(r"\s+", " ", n.group(1))).strip() if n else m.group(2)

def tier_of(slug, name=""):
    """VCT = the partner leagues and internationals; T2 = the official path below them (Challengers leagues, Ascension,
    China Evolution Series / Threshold); GC = Game Changers; T3 = everything else (qualifiers, third-party cups, off-season)."""
    s = (slug + " " + name).lower()
    if "game-changers" in s or "game changers" in s: return "GC"
    q = "qualifier" in s
    if re.search(r"ascension|china[- ]evolution[- ]series|threshold|challengers", s) and not q: return "T2"
    if re.match(r"(champions-tour-20\d\d|vct-20\d\d|valorant-champions|valorant-masters)", slug) and not q: return "VCT"
    return "T3"

def stats_rows(h, eid):
    """Event stats page -> one row per player (FK / FD are counts here; see FK_UNIT)."""
    rows = []
    body = h[h.find("<tbody"):h.find("</tbody>")]
    for tr in body.split("<tr>")[1:]:
        m = re.search(r'href="/player/(\d+)/([^"]+)"', tr)
        if not m: continue
        flag = re.search(r"flag mod-(\w+)", tr); name = re.search(r"st-pl-name[^>]*>([^<]*)", tr); team = re.search(r'st-pl-country">([^<]*)', tr)
        agents = re.findall(r'agents/(\w+)\.png">\s*<span class="st-agent-n">(\d+)%', tr)
        def col(c):
            mm = re.search(rf'data-col="{c}"[^>]*>([^<]*)<', tr)
            return num(mm.group(1)) if mm else None
        rows.append(dict(eid=str(eid), pid=m.group(1), ign=H.unescape(name.group(1).strip()) if name else m.group(2),
                         nat=flag.group(1) if flag else None, team=H.unescape(team.group(1).strip()) if team else None,
                         agents=[[a, int(p)] for a, p in agents], maps=col("maps"), rounds=col("rnd"), R=col("rating"), ACS=col("acs"),
                         KD=col("kd"), KAST=col("kast"), ADR=col("adr"), KPR=col("kpr"), APR=col("apr"), FK=col("fk"), FD=col("fd"),
                         HS=col("hsp"), CL=col("clp")))
    return rows

def placements(h):
    """Event page 'Prize Distribution' -> [(place, team_id, team_name)]; empty until teams are placed."""
    i = h.find("Prize Distribution")
    if i < 0: return []
    s = h[i:]; res = []
    for row in re.split(r'<div class="row\s*[^"]*" role="row">', s)[2:]:
        pm = re.search(r'role="cell"[^>]*>(.*?)</div>', row, re.S); tm = re.search(r'href="/team/(\d+)/([^"]+)"', row)
        nm = re.search(r'class="text-of">\s*([^<]+?)\s*<div', row)
        if not (pm and tm): break
        res.append((re.sub(r"<[^>]+>", "", pm.group(1)).strip().replace(" ", ""), tm.group(1), H.unescape(nm.group(1).strip()) if nm else tm.group(2)))
    return res

def _both(cell):
    m = re.search(r'class="side mod-both[^"]*">\s*([^<]*)<', cell); return num(m.group(1)) if m else None
def _segs(h):
    pos = [(m.start(), m.group(1)) for m in re.finditer(r'<div class="vm-stats-game[^"]*" data-game-id="([^"]+)"', h)]
    return {g: h[s:(pos[i + 1][0] if i + 1 < len(pos) else len(h))] for i, (s, g) in enumerate(pos) if g != "all"}

def map_rows(h, pf, eid, ev, region, mid):
    """Match overview + performance pages -> one row per player per map (maprows.json format).
    Returns [] for a match without finished maps."""
    if "vm-stats-game" not in h: return []
    date = re.search(r'data-utc-ts="([^"]+)"', h); date = date.group(1) if date else ""
    PS = _segs(pf) if pf else {}
    rows = []
    for gid, seg in _segs(h).items():
        x = re.sub(r"\s+", " ", seg)
        mp = re.search(r'class="map-name">\s*<span[^>]*>\s*([A-Za-z ]+?)\s*<', x)
        sc = re.findall(r'class="score[^"]*"[^>]*>\s*(\d+)\s*<', x)
        tags = re.findall(r'class="vlr-rounds-tag" title="([^"]+)"', x)
        if not mp or len(sc) < 2 or len(tags) < 2: continue
        s1, s2 = int(sc[0]), int(sc[1]); rounds = s1 + s2
        if rounds < 13: continue
        T = {tags[0]: (s1, s2), tags[1]: (s2, s1)}
        players = []
        for r in x.split('class="ovw-row"')[1:]:
            pid = re.search(r'href="/player/(\d+)/', r)
            if not pid: continue
            tag = re.search(r"ovw-player-tag[^>]*>([^<]*)<", r); tag = H.unescape(tag.group(1).strip()) if tag else None
            name = re.search(r"ovw-player-name[^>]*>([^<]*)<", r); ag = re.search(r"agents/(\w+)\.png", r)
            nat = re.search(r"flag mod-(\w+)", r)
            cells = {}
            for mm in re.finditer(r'data-col="([\w-]+)"', r):
                v0 = _both(r[mm.end():mm.end() + 400])
                if v0 is not None and mm.group(1) not in cells: cells[mm.group(1)] = v0
            players.append(dict(pid=pid.group(1), ign=H.unescape(name.group(1).strip()) if name else "", team=tag, agent=ag.group(1) if ag else None,
                                nat=nat.group(1) if nat else None,
                                R=cells.get("rating2"), ACS=cells.get("acs"), K=cells.get("kills"), D=cells.get("deaths"), A=cells.get("assists"),
                                KAST=cells.get("kast"), ADR=cells.get("adr"), HS=cells.get("hsp"), FK=cells.get("fb"), FD=cells.get("fd")))
        if len(players) < 8: continue
        adv, opk = {}, {}
        ps = PS.get(gid)
        if ps:
            y = re.sub(r"\s+", " ", ps)
            k = y.find("mod-adv-stats")
            if k > 0:
                tb = y[k:y.find("</table>", k)]
                for tr in tb.split("<tr>")[2:]:
                    nm = re.search(r'<div>\s*([^<]+?)\s*<div class="team-tag[^>]*>\s*([^<]+?)\s*<', tr)
                    if not nm: continue
                    vals = [num(v) for v in re.findall(r'<div class="stats-sq[^"]*"[^>]*>\s*([^<]*?)\s*<', tr)]
                    if len(vals) >= 12:
                        vals = [v or 0 for v in vals[-12:]]
                        adv[(H.unescape(nm.group(1)), H.unescape(nm.group(2)))] = dict(k2=vals[0], k3=vals[1], k4=vals[2], k5=vals[3], c1=vals[4], c2=vals[5],
                                                                                    c3=vals[6], c4=vals[7], c5=vals[8], econ=vals[9], pl=vals[10], de=vals[11])
            k = y.find("mod-matrix mod-op")
            if k > 0:
                tb = y[k:y.find("</table>", k)]
                trs = tb.split("<tr>")[1:]
                if trs:
                    cols = [(H.unescape(a), H.unescape(b)) for a, b in re.findall(r'<div>\s*([^<]+?)\s*<div class="team-tag[^>]*>\s*([^<]+?)\s*<', trs[0])]
                    for tr in trs[1:]:
                        nm = re.search(r'<div>\s*([^<]+?)\s*<div class="team-tag[^>]*>\s*([^<]+?)\s*<', tr)
                        if not nm: continue
                        rk = (H.unescape(nm.group(1)), H.unescape(nm.group(2)))
                        for ci, cell in enumerate(re.findall(r'<div style="display: flex;">(.*?)</div> </div>', tr)):
                            vv = [num(t) for t in re.findall(r'<div class="stats-sq[^"]*"[^>]*>\s*([^<]*?)\s*</div>', cell + "</div>")]
                            if len(vv) >= 2 and ci < len(cols):
                                opk[rk] = opk.get(rk, 0) + (vv[0] or 0); opk[cols[ci]] = opk.get(cols[ci], 0) + (vv[1] or 0)
        for p in players:
            if p["team"] not in T or p["R"] is None or p["K"] is None or p["D"] is None: continue
            opp = [t for t in T if t != p["team"]]; won, lost = T[p["team"]]
            rows.append(dict(eid=int(eid), ev=ev, region=region, mid=str(mid), gid=gid, date=date, map=mp.group(1).strip(), rounds=rounds,
                             team=p["team"], opp=opp[0] if opp else None, won=won, lost=lost,
                             **{k: p[k] for k in ("pid", "ign", "agent", "R", "ACS", "K", "D", "A", "KAST", "ADR", "HS", "FK", "FD", "nat")},
                             adv=adv.get((p["ign"], p["team"])), opk=opk.get((p["ign"], p["team"])) if opk else None))
    return rows
