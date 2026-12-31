"""Fills site/template.html with the card data and writes the site's built files (never edited by hand):
  index.html     the page, with what the cards show on their faces
  details.json   what is behind them: season lines, event tables, model lines, clip notes. The page fetches it when it is idle
  pool.json      the card list the accounts Worker draws packs from
Reads pipeline/live.json, photos/manifest.json, logos/manifest.json and site/flags.json. Run it again after any of those change.
Needs nothing but Python, so the nightly job can run it."""
import glob, hashlib, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..")
DATA = os.environ.get("VALCARDS_DATA") or os.path.join(ROOT, "pipeline") + os.sep
OUT = os.environ.get("VALCARDS_OUT") or os.path.join(ROOT, "index.html")
SITE = os.path.dirname(OUT)
load = lambda *p: json.load(open(os.path.join(*p), encoding="utf-8"))
dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
def setting(env, name, default=""):
    v = os.environ.get(env, "")
    try: return v or open(os.path.join(HERE, name), encoding="utf-8").read().strip()
    except OSError: return default
def write(name, text):
    os.makedirs(SITE, exist_ok=True); open(os.path.join(SITE, name), "w", encoding="utf-8").write(text); return len(text.encode())

data = load(DATA, "live.json"); tpl = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
VOTE_URL = setting("VALCARDS_VOTE_URL", "vote_url.txt"); GOOGLE_CLIENT_ID = setting("VALCARDS_GOOGLE_CLIENT_ID", "google_client_id.txt")

# ---------------------------------------------------------------- details.json: rows in a fixed order, the names once
EV = ["code", "event", "team", "placement", "maps", "rounds", "R", "ACS", "KD", "KAST", "ADR", "KPR", "APR", "FK", "FD", "HS", "CL", "clw", "cla", "agents", "R_est"]
SE = ["R", "ACS", "KD", "KAST", "ADR", "KPR", "APR", "FK", "FD", "CL", "maps", "rounds"]
MODEL = ("role_z", "base_ovr", "why", "was", "comm", "mvp_basis", "mvp_note", "r_estimated")       # the ones the sheet prints
SHORT = "https://www.youtube.com/shorts/"
def row(o, keys):
    extra = set(o or {}) - set(keys); assert not extra, "a stat the page does not know: %s" % extra
    r = [int(v) if isinstance(v, float) and v == int(v) else v for v in ((o or {}).get(k) for k in keys)]
    while r and r[-1] in (None, False): r.pop()
    return r
details, cards = {}, []
for c in data["cards"]:
    clip = c.get("clip") or {}
    if c.get("season"):
        d = [row(c["season"], SE), {k: v for k, v in (c.get("model") or {}).items() if k in MODEL and v is not None}, [row(e, EV) for e in c.get("events") or []]]
        notes = {k: clip[k] for k in ("what", "agent", "src", "borrowed") if clip.get(k)}
        details[c["id"]] = d + [notes] if notes else d
    # the face: no empty fields, nothing only the pipeline uses
    f = {k: v for k, v in c.items() if k not in ("season", "events", "model", "clip", "featured_code", "hist_years", "prime_team", "free_agent", "event") and v not in (None, False, "", [])}
    if clip.get("yt"):
        f["clip"] = {k: clip[k] for k in ("yt", "start", "end") if k in clip}
        if clip.get("url") and clip["url"] != SHORT + clip["yt"]: f["clip"]["url"] = clip["url"]
    cards.append(f)
det = dump({"s": SE, "e": EV, "c": details}); det_v = hashlib.md5(det.encode()).hexdigest()[:8]; n_det = write("details.json", det)

# ---------------------------------------------------------------- photos: "name" for photos/name.webp, "name+" when photos/s/ has the small copy
man = {k: v for k, v in load(ROOT, "photos", "manifest.json").items() if isinstance(v, str) and v}; small = set() if os.environ.get("VALCARDS_SMALL") == "0" else set(os.listdir(os.path.join(ROOT, "photos", "s")))
def short(v):
    m = re.fullmatch(r"photos/([^/]+)\.webp", v)
    return m.group(1) + ("+" if m.group(1) + ".webp" in small else "") if m else v
missing = sorted({v for v in man.values() if not v.startswith("http") and not os.path.exists(os.path.join(ROOT, v))}); assert not missing, "photos in the manifest but not in the folder: %s" % missing[:5]
# which photo a card may ask for, best first: the same order as pkeys() in site/src/js/02-photos.js. The rest of the manifest is for players who left.
special = {}
for c in data["cards"]:
    if c.get("kind") in ("mvp", "champions", "masters", "icon"): special.setdefault(c["pid"], []).append(c)
def asks(c):
    if c.get("pk"): return [str(k) for k in c["pk"]]
    if c.get("kind") != "prime": return [str(c["id"] if c.get("kind") != "season" else c["pid"])]
    own = sorted(special.get(c["pid"], []), key=lambda e: (-(e.get("year") == c.get("prime_year")), -(e.get("year") or 0)))
    return [c["id"]] + [(e.get("pk") or [e["id"]])[0] for e in own] + [str(c["pid"])]
wanted = {k for c in data["cards"] for k in asks(c)} | {str(k) for c in data.get("coaches", []) for k in (c.get("pk") or [c.get("pid"), c.get("id")]) if k}
man = {k: v for k, v in man.items() if k in wanted}
most = int(os.environ.get("VALCARDS_PHOTOS") or 0)      # a copy that may only hold so many files: the lowest-rated PRIME cards fall back to the player's portrait
if most and len(set(man.values())) > most:
    for c in sorted((c for c in data["cards"] if c.get("kind") == "prime" and c["id"] in man and str(c["pid"]) in man), key=lambda c: c.get("ovr") or 0):
        if len(set(man.values())) <= most: break
        man.pop(c["id"])
page = {k: v for k, v in data.items() if k not in ("cards", "icon_rule")}
if os.environ.get("VALCARDS_PACKS"):                    # the claude.ai copy: VALCARDS_PACKS is a JSON list of the photos it needs. They are joined into packs in the order the page shows them (02-photos.js opens them)
    need = set(load(os.environ["VALCARDS_PACKS"])); order = []
    teams = {t["tag"]: i for i, t in enumerate(data["teams"])}      # season cards team by team, PRIME by rating, event cards event by event
    rank = lambda c: ({"season": 0, "prime": 1}.get(c.get("kind"), 2), teams.get(c.get("team"), 99) if c.get("kind") == "season" else 0 if c.get("kind") == "prime" else -(c.get("year") or 0), c.get("featured_code") or "", -(c.get("ovr") or 0))
    for c in sorted(data["cards"], key=rank) + data.get("coaches", []):
        for k in (asks(c) if "ovr" in c or c.get("kind") else [str(k) for k in (c.get("pk") or [c.get("pid"), c.get("id")]) if k]):
            if man.get(k) in need and man[k] not in order: order.append(man[k])
    order += sorted(need - set(order)); packs = []; os.makedirs(os.path.join(SITE, "photos"), exist_ok=True)
    for f in glob.glob(os.path.join(SITE, "photos", "pack-*")): os.remove(f)
    read = lambda v: open(os.path.join(ROOT, v), "rb").read(); old = os.environ.get("VALCARDS_PACKOLD")
    def close(group, name=None):
        blob = b"".join(b for _, b in group); name = name or "photos/pack-" + hashlib.md5(blob).hexdigest()[:10] + ".webp"
        open(os.path.join(SITE, name), "wb").write(blob); packs.append([name, [x for v, b in group for x in (v[7:-5], len(b))]])
    for name, l in (load(old) if old and os.path.exists(old) else []):      # a pack that is up there already stays as it is while all its photos are still needed and unchanged, so a few new photos mean a few new packs
        g = [("photos/" + x + ".webp") for x in l[::2]]
        if all(v in need and v in order for v in g):
            g = [(v, read(v)) for v in g]
            if hashlib.md5(b"".join(b for _, b in g)).hexdigest()[:6] == re.split(r"[-.]", name)[-2][:6]: close(g, name); order = [v for v in order if v not in {q for q, _ in g}]
    group = []
    for v in order:
        b = read(v)
        if group and (len(group) == 10 or sum(len(x) for _, x in group) + len(b) > 600000): close(group); group = []
        group.append((v, b))
    if group: close(group)
    page["packs"] = packs
    if os.environ.get("VALCARDS_OVER"): page["over"] = load(os.environ["VALCARDS_OVER"])        # photo key -> id of the owner's older upload that this photo replaces there
coaches = [{k: v for k, v in c.items() if k != "note" and v not in (None, False, "", [])} for c in data.get("coaches", [])]      # note: where the signing was read, for the pipeline only
page.update(cards=cards, coaches=coaches, photos={k: short(v) for k, v in man.items()}, logos={k: v for k, v in load(ROOT, "logos", "manifest.json").items() if isinstance(v, str) and v})

# ---------------------------------------------------------------- flags: one sheet for the usual countries, a small file each for the rest of the world
F = load(HERE, "flags.json"); w, h = F["tile"]; g = F["gap"]; cw, ch = w + 2 * g, h + 2 * g; pc = lambda x: ("%.3f" % x).rstrip("0").rstrip(".") + "%"
used = {(c.get("nat") or "").lower() for c in data["cards"] + data.get("coaches", [])} - {"", "un"}
css = [".flag{background-image:url(flags/%s);background-size:%s %s}" % (F["sheet"], pc(F["cols"] * cw / w * 100), pc(F["rows"] * ch / h * 100))]
codes, lost = [], []
for code in sorted(used):
    if code in F["codes"]:
        i = F["codes"].index(code)
        css.append(".fl-%s{background-position:%s %s}" % (code, pc(((i % F["cols"]) * cw + g) / (F["cols"] * cw - w) * 100), pc(((i // F["cols"]) * ch + g) / (F["rows"] * ch - h) * 100)))
    elif code in F["single"]: css.append(".fl-%s{background:url(flags/%s.webp) center/cover}" % (code, code))
    else: lost.append(code); continue
    codes.append(code)

# ---------------------------------------------------------------- index.html
fills = {"/*__FLAGS_CSS__*/": "".join(css), "__FLAG_CODES__": dump(codes), "__VOTE_URL__": dump(VOTE_URL), "__GOOGLE_CLIENT_ID__": dump(GOOGLE_CLIENT_ID),
         "__DETAILS_URL__": dump("details.json?v=" + det_v), "__LIVE__": dump(page).replace("</", "<\\/")}
out = tpl
for mark, text in fills.items():
    assert out.count(mark) == 1, (mark, out.count(mark)); out = out.replace(mark, text)
n_out = write("index.html" if OUT.endswith("index.html") else os.path.basename(OUT), out)

# ---------------------------------------------------------------- pool.json
def pool_card(c):
    d = {"id": c["id"], "pid": str(c.get("pid") or ""), "k": c.get("kind") or "season", "t": c.get("tier") or "", "o": c.get("ovr") or 0, "pos": c.get("pos") or ""}
    if c.get("team") == "FA": d["fa"] = 1
    if c.get("provisional"): d["pv"] = 1
    if c.get("kind") == "season" and not c.get("unrated") and c.get("attrs"): d["r"] = 1
    return d
pool = {"v": data.get("updated") or data.get("as_of") or "", "cards": [pool_card(c) for c in data["cards"]], "coaches": [{"id": c["id"], "k": "coach"} for c in data.get("coaches", [])], "alias": data.get("alias", {})}
write("pool.json", dump(pool))
print("ok index.html %d bytes, details.json %d; %d cards, %d coaches, %d teams, %d events, %d flags%s" % (n_out, n_det, len(cards), len(data["coaches"]), len(data["teams"]), len(data["events"]), len(codes), "; no flag for: " + ", ".join(lost) if lost else ""))
print("accounts API:", VOTE_URL or "(none)")
