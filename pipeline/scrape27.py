"""VCT 2027 data from vlr.gg, incrementally (run nightly).

1. Finds the season's main events on vlr.gg/vct-2027: each region's Kickoff, Stage 1 and Stage 2, the Masters events
   and Champions. Qualifiers, cups and last-chance events are left out.
2. For every finished match not parsed yet: overview + performance pages -> per-map player rows (maprows27.json).
3. Every event's stats page -> event-level rows (rows27.json), and its placements once teams are placed (places27.json).
4. First and last match day of every event that has matches on the calendar (schedule27.json), for the site's next-event chip.
State lives in scrape27_state.json, so a run only fetches what's new. Output files sit next to this script."""
import json, os, re, sys, time
import vlr

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda f: os.path.join(HERE, f)
CACHE = os.environ.get("VALCARDS_CACHE", P("cache27")); os.makedirs(CACHE, exist_ok=True)
SEASON = os.environ.get("VALCARDS_SEASON", "2027")
REG = {"americas": "Americas", "emea": "EMEA", "pacific": "Pacific", "china": "China"}
STAGE = {"kickoff": "KO", "stage-1": "S1", "stage-2": "S2"}

def load(f, d):
    try: return json.load(open(P(f), encoding="utf-8"))
    except (OSError, ValueError): return d
def save(f, x): json.dump(x, open(P(f) + ".tmp", "w", encoding="utf-8"), ensure_ascii=False); os.replace(P(f) + ".tmp", P(f))

def discover():
    h = vlr.fetch(f"https://www.vlr.gg/vct-{SEASON}", os.path.join(CACHE, f"vct{SEASON}.html"), min_bytes=5000, cache=False)
    evs, masters = {}, []
    for eid, slug in vlr.event_links(h):
        m = re.fullmatch(rf"vct-{SEASON}-(americas|emea|pacific|china)-(kickoff|stage-1|stage-2)", slug)
        if m:
            evs[str(eid)] = dict(eid=eid, slug=slug, ev=STAGE[m.group(2)], region=REG[m.group(1)],
                                 name=f"{REG[m.group(1)]} {m.group(2).replace('-', ' ').title()}")
            continue
        m = re.fullmatch(rf"valorant-masters-([a-z-]+)-{SEASON}", slug)
        if m: masters.append((eid, slug, m.group(1).replace("-", " ").title())); continue
        if slug == f"valorant-champions-{SEASON}":
            evs[str(eid)] = dict(eid=eid, slug=slug, ev="CH", region="Intl", name=f"Champions {SEASON}")
    for i, (eid, slug, city) in enumerate(sorted(masters)):     # first listed Masters is M1, the next M2
        evs[str(eid)] = dict(eid=eid, slug=slug, ev="M1" if i == 0 else "M2", region="Intl", name=f"Masters {city}")
    return evs

def run():
    st = load("scrape27_state.json", {"events": {}, "done": {}})
    rows = load("maprows27.json", [])
    evs = discover()
    if not evs:
        print("no events found on vlr.gg yet"); save("scrape27_state.json", st); return
    st["events"].update(evs)
    erows, places = [], load("places27.json", {})
    sched = {e["name"]: e for e in load("schedule27.json", [])}     # an event whose page can't be read tonight keeps its dates
    new = 0
    for eid, e in sorted(evs.items(), key=lambda kv: int(kv[0])):
        lst = vlr.fetch(f"https://www.vlr.gg/event/matches/{eid}/?series_id=all", os.path.join(CACHE, f"evm_{eid}.html"), min_bytes=5000, cache=False)
        mids = vlr.match_ids(lst)
        days = vlr.match_days(lst)
        if days: sched[e["name"]] = dict(name=e["name"], ev=e["ev"], region=e["region"], start=days[0], end=days[-1], matches=len(mids))
        for mid in mids:
            if st["done"].get(mid): continue
            ov = vlr.fetch(f"https://www.vlr.gg/{mid}/", os.path.join(CACHE, f"ov_{mid}.html"), cache=False)
            if "vm-stats-game" not in ov or not re.search(r'match-header-vs-note">\s*final\s*<', ov):
                continue                                    # not finished yet
            pf = vlr.fetch(f"https://www.vlr.gg/{mid}/?tab=performance", os.path.join(CACHE, f"pf_{mid}.html"), cache=False)
            rs = vlr.map_rows(ov, pf, eid, e["ev"], e["region"], mid)
            if not rs: continue
            rows = [r for r in rows if r["mid"] != str(mid)] + rs
            st["done"][mid] = int(time.time()); new += 1
        sh = vlr.fetch(f"https://www.vlr.gg/event/stats/{eid}/x?event_group_id=all&region=all&min_rounds=0&min_rating=0&agent=all&map_id=all&timespan=all",
                       os.path.join(CACHE, f"stats_{eid}.html"), min_bytes=5000, cache=False)
        erows += vlr.stats_rows(sh, eid)
        ph = vlr.fetch(f"https://www.vlr.gg/event/{eid}", os.path.join(CACHE, f"ev_{eid}.html"), min_bytes=5000, cache=False)
        pl = vlr.placements(ph)
        if pl: places[f"{e['ev']}-{e['region']}"] = pl
        print(f"{e['name']:22} {eid}: {len(mids)} matches listed, {sum(1 for m in mids if st['done'].get(m))} parsed, {len(pl)} placed")
    save("maprows27.json", rows); save("places27.json", places); save("scrape27_state.json", st)
    save("schedule27.json", sorted(sched.values(), key=lambda x: (x["start"], x["name"])))       # events with matches on the calendar
    title = lambda e: f"Valorant Champions {SEASON}" if e["ev"] == "CH" else f"Valorant {e['name']} {SEASON}" if e["region"] == "Intl" else f"VCT {SEASON}: {e['name']}"
    save("rows27.json", dict(meta={eid: title(e) for eid, e in evs.items()}, rows=erows, events=evs))
    print(f"{new} new matches, {len(rows)} map rows, {len({r['gid'] for r in rows})} maps")

if __name__ == "__main__":
    run()
