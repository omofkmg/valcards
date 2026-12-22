"""Checks for the UI layer (navigation, viewer, links, example pages, best squad, next event, phones).  python3 tests/ui.py [engine]"""
import itertools, json, os, random, re, secrets, sys
from playwright.sync_api import sync_playwright
U = "http://127.0.0.1:8792/index.html"; PAGE = os.environ.get("VALCARDS_PAGE", "/home/claude/fxlab/site/index.html"); ENG = sys.argv[1] if len(sys.argv) > 1 else "chromium"
res, errs = [], []
def ok(name, cond, extra=""): res.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name, extra)
def mk(b, w=1366, h=768, login=None, motion="full", clock=None, **kw):
    ctx = b.new_context(viewport={"width": w, "height": h}, **kw)
    if login: ctx.add_init_script(f"window.__VALCARDS_DEV_LOGIN='{login}'")
    ctx.add_init_script("try{localStorage.setItem('vctcards.motion','%s')}catch(e){}" % motion)
    if clock: ctx.add_init_script("(()=>{const D=Date,t=new D(%s).getTime(),o=t-D.now();window.Date=class extends D{constructor(...a){a.length?super(...a):super(D.now()+o)}static now(){return D.now()+o}}})()" % json.dumps(clock))
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") and "status of" not in m.text and "ERR_" not in m.text else None)
    return pg
def go(pg, h="", wait=1900): pg.goto(U + h); pg.wait_for_timeout(wait)
def tab(pg, t, w=700): pg.click(f"#tabs [data-tab={t}]"); pg.wait_for_timeout(w)
Y = "Math.round(window.scrollY)"
with sync_playwright() as p:
    b = getattr(p, ENG).launch()
    # ------------------------------------------------ navigation
    pg = mk(b); go(pg)
    ok("six tabs, one active", pg.locator("#tabs button").count() == 6 and pg.locator("#tabs [aria-pressed=true]").count() == 1)
    ok("bar sticks to the top", (pg.evaluate("window.scrollTo({top:1500,behavior:'instant'})"), pg.wait_for_timeout(300), pg.evaluate("Math.round(document.querySelector('#bar').getBoundingClientRect().top)"))[-1] == 0)
    y0 = pg.evaluate(Y); tab(pg, "events"); ok("a new tab starts at its top", pg.evaluate(Y) == 0, pg.evaluate(Y))
    ok("hero only on Cards", not pg.locator(".hero").is_visible())
    tab(pg, "cards"); ok("going back returns to the old place", abs(pg.evaluate(Y) - y0) < 5, f"{y0} -> {pg.evaluate(Y)}")
    pg.click("#tabs [data-tab=cards]"); pg.wait_for_timeout(1500); ok("pressing the open tab goes to the top", pg.evaluate(Y) == 0, pg.evaluate(Y))
    pg.locator("#main > .sec > .pager [data-page='3'], #main .sec > .pager [data-page='3']").last.scroll_into_view_if_needed(); pg.locator("#main .sec > .pager").last.locator("[data-page='3']").click(); pg.wait_for_timeout(900)
    top = pg.evaluate("Math.round(document.querySelector('#main').getBoundingClientRect().top - document.querySelector('#bar').offsetHeight - document.querySelector('#jump').offsetHeight)")
    ok("a new page starts at the top of the list, below the bars", -2 <= top <= 2 and "page" or False, top)
    pg.click("[data-how]"); pg.wait_for_timeout(500); ok("how ratings work opens as a sheet", pg.locator("#how[open]").count() == 1 and pg.locator("#how h2").inner_text().lower() == "how ratings work"); pg.click("#howclose"); pg.wait_for_timeout(200); ok("and closes", pg.locator("#how[open]").count() == 0)
    # ------------------------------------------------ viewer, side by side
    go(pg, "#cards"); pg.locator("#main .card .photo").nth(1).click(); pg.wait_for_timeout(1100)
    bx = lambda s: pg.locator(s).bounding_box()
    f, k = bx("#mf .card"), bx("#mb"); ign = lambda q=pg: q.locator("#mf .card").first.inner_text().split("\n")
    ok("card and stats side by side", f and k and f["x"] + f["width"] < k["x"], f"card ends {f['x']+f['width']:.0f}, sheet starts {k['x']:.0f}")
    ok("both fit on the screen", f["y"] >= 0 and f["y"] + f["height"] <= 768 and k["x"] + k["width"] <= 1366)
    ok("position shown", pg.inner_text("#dpos") == "2 of 21", pg.inner_text("#dpos")); h1 = pg.evaluate("location.hash"); ok("address names the card", h1.startswith("#card-"), h1)
    pg.click("#dnext"); pg.wait_for_timeout(600); h2 = pg.evaluate("location.hash"); ok("next button", pg.inner_text("#dpos") == "3 of 21" and h2 != h1, h2)
    pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(500); pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(500); ok("arrow keys", pg.inner_text("#dpos") == "3 of 21" and pg.evaluate("location.hash") == h2)
    for _ in range(3): pg.click("#dprev") if pg.locator("#dprev:not([disabled])").count() else None; pg.wait_for_timeout(350)
    ok("stops at the first card", pg.inner_text("#dpos") == "1 of 21" and pg.locator("#dprev[disabled]").count() == 1)
    pg.keyboard.press("Escape")
    try: pg.wait_for_function("!document.querySelector('#dlg[open]') && !/card-/.test(location.hash)", timeout=5000)
    except Exception: pass
    pg.wait_for_timeout(200)
    ok("closing: dialog gone, address restored, no card left hidden", pg.locator("#dlg[open]").count() == 0 and "card-" not in pg.evaluate("location.hash") and pg.locator(".fx-src").count() == 0, pg.evaluate("location.hash"))
    # ------------------------------------------------ links to one card
    cid = h1[len("#card-"):]; q = mk(b); go(q, "#card-" + cid, 2400); ok("card link opens that card", q.locator("#dlg[open]").count() == 1 and q.evaluate("document.querySelector('#mf .card').dataset.id || ''") in ("", cid)); q.click("#dclose"); q.wait_for_timeout(700); ok("and closes onto the page", q.locator("#main .card").count() > 5)
    go(q, "#card-nope-1", 2000); ok("a dead card link just shows the page", q.locator("#dlg[open]").count() == 0 and q.locator("#main .card").count() > 5)
    if ENG == "chromium":
        q.context.grant_permissions(["clipboard-read", "clipboard-write"]); q.locator("#main .card .photo").nth(0).click(); q.wait_for_timeout(900); q.click("#dshare"); q.wait_for_timeout(400)
        t = q.evaluate("navigator.clipboard.readText()"); ok("share copies the link", re.fullmatch(r"https://valcards\.app/#card-[\w-]+", t), t)
    # ------------------------------------------------ narrow window: one card that flips
    n = mk(b, 900, 900); go(n); n.locator("#main .card .photo").nth(1).click(); n.wait_for_timeout(1000)
    vis = lambda: n.evaluate("[...document.querySelectorAll('#mf,#mb')].map(e => getComputedStyle(e).visibility).join()")
    ok("narrow: front first", vis() == "visible,hidden", vis()); n.click("#dflip"); n.wait_for_timeout(1600); ok("narrow: flips to the stats and lies flat", vis() == "hidden,visible" and n.locator("#flipper.is-back.is-rest").count() == 1, vis())
    ok("flat stats text is not mirrored", n.evaluate("getComputedStyle(document.querySelector('#mb')).transform") == "none" and n.evaluate("getComputedStyle(document.querySelector('#flipper')).transform") == "none")
    n.keyboard.press("ArrowRight"); n.wait_for_timeout(900); ok("stepping keeps the stats side", vis() == "hidden,visible", vis()); n.click("#dflip"); n.wait_for_timeout(1600); ok("flips back", vis() == "visible,hidden", vis())
    # ------------------------------------------------ before signing in
    tab(pg, "club", 1200); ok("club: five sets", pg.locator(".set").count() == 5 and pg.locator(".set-fan .card").count() == 15)
    want = {"season": ("cards", "all"), "prime": ("cards", "prime"), "event": ("events", None), "icon": ("events", None), "coach": ("cards", "coach")}
    for key, (tb, tier) in want.items():
        tab(pg, "club", 700); pg.click(f"[data-setgo={key}]"); pg.wait_for_timeout(700)
        good = pg.evaluate("document.body.dataset.tab") == tb and (tier is None or pg.locator(f"#filters [data-tier='{tier}'][aria-pressed=true]").count() == 1)
        if key == "icon": good = good and pg.locator("#main .t-icon").count() > 0
        ok(f"browse {key}", good and pg.locator("#main .card").count() > 0)
    tab(pg, "team", 1200); ok("team: example squad with its links", pg.locator(".is-demo .slot .card").count() == 6 and pg.locator("#links line").count() == 15 and pg.inner_text(".is-demo .tb-rate b") == "99.0", f"{pg.locator('#links line').count()} links, rating {pg.inner_text('.is-demo .tb-rate b')}")
    demo_ids = pg.evaluate("[...document.querySelectorAll('.is-demo .slot .card')].map(c => c.dataset.id)"); demo_shown = float(pg.inner_text(".is-demo .tb-rate b"))
    # ------------------------------------------------ next event
    L = json.loads(re.search(r'<script type="application/json" id="live-data">(.*?)</script>', open(PAGE, encoding="utf-8").read(), re.S).group(1)); sc = L["schedule"]; first = sc[0]["start"]
    import datetime as dt
    def chip(day): c = mk(b, clock=day + "T12:00:00"); go(c, "", 1200); t = c.inner_text("#nexttxt"); c.context.close(); return t.lower()
    d0 = dt.date.fromisoformat(first)
    t = chip((d0 - dt.timedelta(days=9)).isoformat()); ok("chip: days to go", "in 9 days" in t and sc[0]["name"].lower() in t, t)
    t = chip((d0 - dt.timedelta(days=1)).isoformat()); ok("chip: tomorrow", "tomorrow" in t, t)
    t = chip(first); ok("chip: on now", t.startswith("on now") and sc[0]["name"].lower() in t, t)
    t = chip("2028-06-01"); ok("chip: nothing scheduled", t == "data from vlr.gg", t)
    # ------------------------------------------------ best squad
    me = "bs" + secrets.token_hex(3); s = mk(b, login=me); go(s, "#packs"); s.wait_for_selector("[data-open-pack=starter]"); s.click("[data-open-pack=starter]"); s.wait_for_selector("dialog.pfx-dlg .pfx-adv"); s.wait_for_timeout(1000)
    ok("pack landed, scene normal", s.locator(".fx-fly").count() == 0); s.click(".pfx-adv"); s.wait_for_timeout(700); s.click(".pfx-skipall"); s.wait_for_timeout(1200)
    cells = s.evaluate("[...document.querySelectorAll('.pfx-sum-cell')].map(c => c.getAttribute('aria-label'))"); ok("summary: ten cards, best one leads", len(cells) == 10 and s.locator(".pfx-sum-cell.pfx-top1").count() == 1 and re.search(r"MVP|WINNER|CHAMP|Winner|Champ|winner", cells[0]), cells[0])
    r = s.evaluate("(() => { const a = [...document.querySelectorAll('.pfx-sum-cell')].map(c => c.getBoundingClientRect()); return [Math.min(...a.map(r => r.left)), Math.min(...a.map(r => r.top)), Math.max(...a.map(r => r.right)), Math.max(...a.map(r => r.bottom))].map(Math.round) })()"); ok("summary fits the screen", r[0] >= 0 and r[1] >= 0 and r[2] <= 1366 and r[3] <= 768, r)
    s.click(".pfx-done"); s.wait_for_timeout(900); ok("shelf restored", s.locator(".fx-gone").count() == 0); tab(s, "team", 900); s.click("[data-tb=best]"); s.wait_for_timeout(900)
    got = float(s.inner_text(".tb-rate b")); own = s.evaluate("[...document.querySelectorAll('.slot .card')].length"); ok("best squad fills five players and the coach", own == 6, own)
    s2 = s; tab(s2, "club", 900); shown = s2.evaluate("[...document.querySelectorAll('.cl-c .card')].map(c => [c.dataset.id, (c.querySelector('.ovr') || {}).textContent || ''])"); ids = [i for i, _ in shown]
    by = {c["id"]: dict(c) for c in L["cards"] + L["coaches"]}; [by[i].update(ovr=int(o)) for i, o in shown if o.strip().isdigit()]      # OVRs as shown: fan picks can move them by up to 3
    reg = {**{k: v.get("region") for k, v in L["teams26"].items()}, **{x["tag"]: x.get("region") for x in L["teams"]}}; [by[c["id"]].update(region=reg.get(c["team"])) for c in L["coaches"]]      # the page gives a coach his team's region
    pl = [by[i] for i in ids if by[i].get("attrs")]; co = [by[i] for i in ids if by[i].get("kind") == "coach"]
    flags = set(json.loads(re.search(r"FLAG_CODES = new Set\((\[.*?\])\)", open(PAGE, encoding="utf-8").read()).group(1)))
    def link(a, c): return min(3, (3 if a["team"] == c["team"] != "FA" else 0) + (2 if a.get("nat") == c.get("nat") and str(a.get("nat")).lower() in flags else 0) + (1 if a.get("region") == c.get("region") else 0))
    def rate(five, k): ch = sum(link(x, y) for x, y in itertools.combinations(five, 2)) + (sum(link(k, x) for x in five) if k else 0); return min(99, sum(x["ovr"] for x in five) / 5 + ch / 5 + (1 if any(x.get("igl") for x in five) else 0))
    dm = [by[i] for i in demo_ids]; dr = rate([c for c in dm if c.get("attrs")], next((c for c in dm if c.get("kind") == "coach"), None)); ok("example squad's rating is computed right", abs(dr - demo_shown) < .051, f"page {demo_shown}, own sum {dr:.2f}")
    best = max(rate(f, k) for f in itertools.combinations(pl, 5) if len({x["pid"] for x in f}) == 5 for k in (co or [None])); ok("best squad is the true optimum (all combinations tried)", abs(best - got) < .051, f"page {got}, brute force {best:.2f} over {len(pl)} cards")
    # ------------------------------------------------ phones
    for w in (320, 360, 393, 430, 768):
        m = mk(b, w, 780, login="ph" + secrets.token_hex(2) if w == 393 else None, **({"is_mobile": True} if ENG != "firefox" else {}), has_touch=True); go(m, "", 1700); bad = []
        for t in ("cards", "events", "packs", "club", "trade", "team"):
            tab(m, t, 700); sw = m.evaluate("document.documentElement.scrollWidth")
            if sw > w: bad.append((t, sw))
        r = m.evaluate("(() => { const r = document.querySelector('#tabs').getBoundingClientRect(); return [Math.round(r.left), Math.round(innerHeight - r.bottom), Math.round(r.width), Math.round(r.height)] })()")
        ok(f"{w}px: tab bar at the bottom, nothing wider than the screen", r[:3] == [0, 0, w] and not bad, f"{r} {bad}")
        if w == 393:
            tab(m, "cards", 900); m.locator("#main .card .photo").nth(1).scroll_into_view_if_needed(); m.wait_for_timeout(500); m.locator("#main .card .photo").nth(1).click(); m.wait_for_timeout(1900); was = m.inner_text("#dpos")
            m.evaluate("""async () => { const st = document.querySelector('#dlg .stage'), r = st.getBoundingClientRect(), y = r.top + r.height / 2, ev = (t, x) => st.dispatchEvent(new PointerEvent(t, {pointerId: 7, pointerType: 'touch', clientX: x, clientY: y, bubbles: true, cancelable: true}));
                ev('pointerdown', 300); for (let x = 290; x >= 120; x -= 17) { ev('pointermove', x); await new Promise(f => setTimeout(f, 16)); } ev('pointerup', 118); }""")
            try: m.wait_for_function("document.querySelector('#dpos').textContent.startsWith('3 ')", timeout=6000)
            except Exception: pass
            m.wait_for_timeout(700); now = m.inner_text("#dpos"); ok("swipe left: next card", now.startswith("3 "), f"{was} -> {now}")
            over = m.evaluate("(() => { const b = [...document.querySelectorAll('#dlg .d-bar > *')].filter(e => e.offsetWidth).map(e => e.getBoundingClientRect()); let n = 0; b.forEach((a, i) => b.slice(i + 1).forEach(c => { if (a.left < c.right - 1 && c.left < a.right - 1 && a.top < c.bottom - 1 && c.top < a.bottom - 1) n++; })); return [n, Math.max(...b.map(r => Math.round(r.right)))] })()"); ok("viewer buttons do not overlap or run off", over[0] == 0 and over[1] <= 393, over)
        m.context.close()
    # ------------------------------------------------ animations off
    z = mk(b, motion="reduced"); go(z); tab(z, "packs"); tab(z, "cards"); z.locator("#main .card .photo").nth(1).click(); z.wait_for_timeout(400); z.click("#dnext"); z.wait_for_timeout(250); ok("animations off: viewer still works", z.inner_text("#dpos") == "3 of 21"); z.keyboard.press("Escape"); z.wait_for_timeout(200); ok("animations off: nothing running", z.evaluate("document.getAnimations().length") == 0, z.evaluate("document.getAnimations().length"))
    b.close()
print("\nerrors:", errs[:8]); n = sum(1 for _, c in res if c); print(f"{ENG}: {n}/{len(res)} passed", [a for a, c in res if not c] or "")
