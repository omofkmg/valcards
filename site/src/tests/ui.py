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
Y = "Math.round(window.scrollY)"; ANIM = "document.getAnimations().filter(a => !(a.effect && a.effect.target && a.effect.target.tagName === 'IMG')).length"      # photos may still fade in
with sync_playwright() as p:
    b = getattr(p, ENG).launch()
    # ------------------------------------------------ navigation
    pg = mk(b); go(pg)
    ok("five tabs, one active", pg.locator("#tabs button").count() == 5 and pg.locator("#tabs [aria-pressed=true]").count() == 1)
    ok("bar sticks to the top", (pg.evaluate("window.scrollTo({top:1500,behavior:'instant'})"), pg.wait_for_timeout(300), pg.evaluate("Math.round(document.querySelector('#bar').getBoundingClientRect().top)"))[-1] == 0)
    y0 = pg.evaluate(Y); tab(pg, "events"); ok("a new tab starts at its top", pg.evaluate(Y) == 0, pg.evaluate(Y))
    ok("hero only on Cards", not pg.locator(".hero").is_visible())
    tab(pg, "cards"); ok("going back returns to the old place", abs(pg.evaluate(Y) - y0) < 5, f"{y0} -> {pg.evaluate(Y)}")
    pg.click("#tabs [data-tab=cards]"); pg.wait_for_function("window.scrollY < 1", timeout=6000); ok("pressing the open tab goes to the top", pg.evaluate(Y) == 0, pg.evaluate(Y))
    pg.locator("#main > .sec > .pager [data-page='3'], #main .sec > .pager [data-page='3']").last.scroll_into_view_if_needed(); pg.locator("#main .sec > .pager").last.locator("[data-page='3']").click(); pg.wait_for_timeout(900)
    top = pg.evaluate("Math.round(document.querySelector('#main').getBoundingClientRect().top - document.querySelector('#bar').offsetHeight - document.querySelector('#jump').offsetHeight)")
    ok("a new page starts at the top of the list, below the bars", -2 <= top <= 2 and "page" or False, top)
    pg.click("[data-how]"); pg.wait_for_timeout(500); ok("how ratings work opens as a sheet", pg.locator("#how[open]").count() == 1 and pg.locator("#how h2").inner_text().lower() == "how ratings work"); pg.click("#howclose"); pg.wait_for_timeout(200); ok("and closes", pg.locator("#how[open]").count() == 0)
    # ------------------------------------------------ the hero belongs to the landing view
    go(pg); hero = lambda: pg.locator(".hero").is_visible()
    ok("landing: hero shown", hero()); pg.evaluate("window.scrollTo({top:700,behavior:'instant'})"); pg.click("#views [data-view=top]"); pg.wait_for_timeout(700); ok("Top 30: no hero, list starts at the top", not hero() and pg.evaluate(Y) == 0 and pg.locator("#main .card").count() == 30, pg.evaluate(Y))
    pg.click("#views [data-view=rank]"); pg.wait_for_timeout(500); pg.click('[data-rk=by][data-v=ENTRY]'); pg.wait_for_timeout(500); pg.click('[data-rk=role][data-v=CTRL]'); pg.wait_for_timeout(500)
    v = pg.evaluate("[...document.querySelectorAll('.rk:has(> .rk-n)')].map(r => [+r.querySelector('.rk-n span').textContent.match(/(\\d+)$/)[1], r.querySelector('.attrs [data-k=ENTRY] b, .attrs div:nth-child(2) b').textContent, r.querySelector('.pos, .rate').textContent])"); ok("rankings: sorted by the chosen stat, one role", len(v) > 20 and [x[0] for x in v] == sorted((x[0] for x in v), reverse=True) and all("CTRL" in x[2] for x in v), v[:2])
    pg.fill("#q", "sentinels"); pg.wait_for_timeout(700); ok("search: no hero, a count, a way out", not hero() and re.search(r"\d+ cards for", pg.inner_text("#main .sec > h2")) and pg.locator("[data-clearq]").count() == 1); pg.locator("[data-clearq]").first.click(); pg.wait_for_timeout(500); ok("clear search empties the field", pg.input_value("#q") == "")
    pg.fill("#q", "zzzz"); pg.wait_for_timeout(600); ok("search: nothing found says so", "no cards match" in pg.inner_text("#main .none").lower()); pg.fill("#q", ""); pg.wait_for_timeout(500); pg.click("#views [data-view=region]"); pg.wait_for_timeout(500); ok("back on the landing view: hero again", hero())
    # ------------------------------------------------ a coach and his players
    pg.click("#filters [data-tier=coach]"); pg.wait_for_timeout(500); pg.locator("#main .card .photo").nth(1).click(); pg.wait_for_timeout(1000); k5 = pg.locator("#mb [data-tocard]").count(); ok("coach: his players are listed", 4 <= k5 <= 8, k5)
    nm = pg.locator("#mb [data-tocard] .p-n").first.inner_text(); pg.locator("#mb [data-tocard]").first.click(); pg.wait_for_timeout(900); ok("a press opens the player, the arrows walk the squad", pg.inner_text("#mb .b-head .n b").lower() == nm.lower() and pg.inner_text("#dpos") == f"2 of {k5 + 1}", pg.inner_text("#dpos"))
    pg.click("#dprev"); pg.wait_for_timeout(600); ok("and lead back to the coach", pg.locator("#mb [data-tocard]").count() == k5); pg.keyboard.press("Escape"); pg.wait_for_timeout(900); pg.click("#filters [data-tier=all]"); pg.wait_for_timeout(400)
    # ------------------------------------------------ the stats file is late or missing
    x = mk(b); st = {"n": 0}; x.route("**/details.json*", lambda r: (st.update(n=st["n"] + 1), r.abort())[1] if st["n"] < 2 else r.continue_()); go(x); x.locator("#main .card .photo").nth(1).click(); x.wait_for_timeout(1500)
    ok("stats fail to load: the card still opens and offers another try", x.locator("#mf .card").count() == 1 and x.locator("#mb [data-details]").count() == 1, x.inner_text("#mb .b-wait") if x.locator("#mb .b-wait").count() else ""); st["n"] = 9
    if x.locator("#mb [data-details]").count(): x.click("#mb [data-details]"); x.wait_for_timeout(1500)
    ok("trying again brings the stats", x.locator("#mb table.ev").count() == 1); x.context.close()
    # ------------------------------------------------ keyboard: one stop per card, plus its small buttons
    go(pg, "#cards"); pg.locator("#main .open").first.focus(); ok("a card is one real button with a full name", re.match(r"\S.*\d+ overall, .+ Open stats\.$", pg.evaluate("document.activeElement.getAttribute('aria-label')") or ""), pg.evaluate("document.activeElement.getAttribute('aria-label')"))
    pg.keyboard.press("Enter"); pg.wait_for_timeout(900); ok("Enter opens it", pg.locator("#dlg[open]").count() == 1); pg.keyboard.press("Escape"); pg.wait_for_timeout(900); ok("closing puts the focus back on the card", pg.evaluate("document.activeElement.className") == "open")
    pg.keyboard.press("Tab"); t1 = pg.evaluate("document.activeElement.className"); ok("Tab goes to its PRIME switch", t1.startswith("prime-sw"), t1); a0 = pg.locator("#main .card").first.get_attribute("data-id"); pg.keyboard.press("Enter"); pg.wait_for_timeout(500); a1 = pg.locator("#main .card").first.get_attribute("data-id"); ok("which flips the card to PRIME and keeps the focus", a1 != a0 and a1.startswith("pr-") and "prime-sw" in pg.evaluate("document.activeElement.className"), f"{a0} -> {a1}"); pg.keyboard.press("Enter"); pg.wait_for_timeout(400)
    r2 = pg.evaluate("[...document.querySelectorAll('#main .prime-sw, #main .clip-btn')].slice(0, 40).map(b => { const r = b.getBoundingClientRect(); return [Math.round(r.width * 10) / 10, Math.round(r.height * 10) / 10]; })"); ok("small buttons are 24px or more to press", r2 and min(min(x) for x in r2) >= 24, min(r2, key=min) if r2 else "none")
    # ------------------------------------------------ the trade board does not load
    x = mk(b); st = {"off": True}; x.route("**/board*", lambda r: r.abort() if st["off"] else r.continue_()); go(x); tab(x, "trade", 1200); ok("board down: says so, with a retry", x.locator("#bdlist [data-tr-reload]").count() == 1); st["off"] = False; x.click("#bdlist [data-tr-reload]"); x.wait_for_timeout(1200); ok("the retry brings the board", x.locator("#bdlist [data-tr-reload]").count() == 0 and x.locator("#bdlist .deal, #bdlist .none").count() > 0); x.context.close()
    # ------------------------------------------------ viewer, side by side
    go(pg, "#cards"); N = pg.locator("#main .card[data-id]").count(); pg.locator("#main .card .photo").nth(1).click(); pg.wait_for_timeout(1100)
    bx = lambda s: pg.locator(s).bounding_box()
    f, k = bx("#mf .card"), bx("#mb"); ign = lambda q=pg: q.locator("#mf .card").first.inner_text().split("\n")
    ok("card and stats side by side", f and k and f["x"] + f["width"] < k["x"], f"card ends {f['x']+f['width']:.0f}, sheet starts {k['x']:.0f}")
    ok("both fit on the screen", f["y"] >= 0 and f["y"] + f["height"] <= 768 and k["x"] + k["width"] <= 1366)
    ok("position shown", pg.inner_text("#dpos") == f"2 of {N}", pg.inner_text("#dpos")); h1 = pg.evaluate("location.hash"); ok("address names the card", h1.startswith("#card-"), h1)
    pg.click("#dnext"); pg.wait_for_timeout(600); h2 = pg.evaluate("location.hash"); ok("next button", pg.inner_text("#dpos") == f"3 of {N}" and h2 != h1, h2)
    pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(500); pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(500); ok("arrow keys", pg.inner_text("#dpos") == f"3 of {N}" and pg.evaluate("location.hash") == h2)
    for _ in range(3): pg.click("#dprev") if pg.locator("#dprev:not([disabled])").count() else None; pg.wait_for_timeout(350)
    ok("stops at the first card", pg.inner_text("#dpos") == f"1 of {N}" and pg.locator("#dprev[disabled]").count() == 1)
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
    tab(pg, "team", 1200); ok("before signing in: five sets", pg.locator(".set").count() == 5 and pg.locator(".set-fan .card").count() == 15)
    want = {"season": ("cards", "all"), "prime": ("cards", "prime"), "event": ("events", None), "icon": ("events", None), "coach": ("cards", "coach")}
    for key, (tb, tier) in want.items():
        tab(pg, "team", 700); pg.click(f"[data-setgo={key}]"); pg.wait_for_timeout(700)
        good = pg.evaluate("document.body.dataset.tab") == tb and (tier is None or pg.locator(f"#filters [data-tier='{tier}'][aria-pressed=true]").count() == 1)
        if key == "icon": good = good and pg.locator("#main .t-icon").count() > 0
        ok(f"browse {key}", good and pg.locator("#main .card").count() > 0)
    tab(pg, "team", 1200); ok("team: example team with its links", pg.locator(".is-demo .slot .card").count() == 6 and pg.locator("#links line").count() == 15 and pg.inner_text(".is-demo .tb-rate b") == "99.0", f"{pg.locator('#links line').count()} links, rating {pg.inner_text('.is-demo .tb-rate b')}")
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
    got = float(s.inner_text(".tb-rate b")); own = s.evaluate("[...document.querySelectorAll('.slot .card')].length"); ok("best team fills five players and the coach", own == 6, own)
    s2 = s; shown = s2.evaluate("[...document.querySelectorAll('.cl-c .card')].map(c => [c.dataset.id, (c.querySelector('.ovr') || {}).textContent || ''])"); ids = [i for i, _ in shown]
    by = {c["id"]: dict(c) for c in L["cards"] + L["coaches"]}; [by[i].update(ovr=int(o)) for i, o in shown if o.strip().isdigit()]      # OVRs as shown: fan picks can move them by up to 3
    reg = {**{k: v.get("region") for k, v in L["teams26"].items()}, **{x["tag"]: x.get("region") for x in L["teams"]}}; [by[c["id"]].update(region=reg.get(c["team"])) for c in L["coaches"]]      # the page gives a coach his team's region
    pl = [by[i] for i in ids if by[i].get("attrs")]; co = [by[i] for i in ids if by[i].get("kind") == "coach"]
    F = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "flags.json"))); flags = set(F["codes"]) | set(F["single"])
    def link(a, c): return min(3, (3 if a["team"] == c["team"] != "FA" else 0) + (2 if a.get("nat") == c.get("nat") and str(a.get("nat")).lower() in flags else 0) + (1 if a.get("region") == c.get("region") else 0))
    def rate(five, k): ch = sum(link(x, y) for x, y in itertools.combinations(five, 2)) + (sum(link(k, x) for x in five) if k else 0); return min(99, sum(x["ovr"] for x in five) / 5 + ch / 5 + (1 if any(x.get("igl") for x in five) else 0))
    dm = [by[i] for i in demo_ids]; dr = rate([c for c in dm if c.get("attrs")], next((c for c in dm if c.get("kind") == "coach"), None)); ok("example team's rating is computed right", abs(dr - demo_shown) < .051, f"page {demo_shown}, own sum {dr:.2f}")
    best = max(rate(f, k) for f in itertools.combinations(pl, 5) if len({x["pid"] for x in f}) == 5 for k in (co or [None])); ok("best team is the true optimum (all combinations tried)", abs(best - got) < .051, f"page {got}, brute force {best:.2f} over {len(pl)} cards")
    # ------------------------------------------------ My Team: the shape, the cards under it, and every way to change it
    C = {c["id"]: c for c in L["cards"] + L["coaches"]}
    ids = lambda q=s: q.evaluate("Object.fromEntries([...document.querySelectorAll('.form .slot')].map(e => [e.dataset.slot, (e.querySelector('.card') || {dataset: {}}).dataset.id || '']))")
    SHAPE = "(() => { const c = {}; document.querySelectorAll('.form .slot').forEach(e => { const r = (e.querySelector('.card, .s-empty')).getBoundingClientRect(); c[e.dataset.slot] = [r.left + r.width / 2, r.top + r.height / 2]; }); const f = document.querySelector('.form').getBoundingClientRect(); return [c, Math.round(f.bottom), innerHeight, Math.round(document.querySelector('#mycards').getBoundingClientRect().top - f.bottom)]; })()"
    def shape(q, name, side):
        c, bottom, h, gap = q.evaluate(SHAPE); near = lambda a, b: abs(c[a][1] - c[b][1]) < 3
        ok(f"{name}: INIT DUEL FLEX on top, SENTI CTRL below, coach on the side", near("INIT", "DUEL") and near("DUEL", "FLEX") and c["INIT"][0] < c["DUEL"][0] < c["FLEX"][0] and near("SENTI", "CTRL") and c["SENTI"][0] < c["CTRL"][0] and c["SENTI"][1] > c["INIT"][1] + 80 and c["COACH"][0] > max(c["CTRL"][0], c["FLEX"][0] if side else 0), c)
        ok(f"{name}: the line-up fits on the screen, my cards follow", bottom < h and gap >= 0, (bottom, h, gap))
    s.evaluate("window.scrollTo({top:0,behavior:'instant'})"); shape(s, "desktop", True); a = ids()
    ok("spots are named by the shape, whoever stands there", s.locator(".form .s-lab b").all_inner_texts() == ["INIT", "DUEL", "FLEX", "SENTI", "CTRL", "COACH"])
    ok("under every card: in your team or add", s.locator("#mclist .cl-add").count() == 10 and s.locator("#mclist .cl-add[aria-pressed=true]").count() == 6)
    s.click(".s-DUEL .s-hit"); s.wait_for_timeout(500); s.locator("#picklist .p-row:has-text('now at SENTI')").click(); s.wait_for_timeout(500); z = ids(); ok("picking a team-mate swaps the two", z["DUEL"] == a["SENTI"] and z["SENTI"] == a["DUEL"] and s.evaluate("document.activeElement.className") == "s-hit")
    mine = s.evaluate("[...document.querySelectorAll('#mclist [data-addteam]')].map(b => b.dataset.addteam)"); six = next(i for i in mine if C[i].get("attrs") and C[i]["pid"] not in {C[x]["pid"] for x in z.values()})
    s.click(f"[data-addteam='{six}']"); s.wait_for_timeout(500); ok("a sixth player: asks who makes way", s.locator(".tb-place").count() == 1 and C[six]["ign"].lower() in s.inner_text(".tb-place").lower()); s.click(".s-FLEX .s-hit"); s.wait_for_timeout(500); y = ids(); ok("and takes the pressed spot, nobody else moves", y["FLEX"] == six and all(y[k] == z[k] for k in y if k != "FLEX") and s.locator(".tb-place").count() == 0)
    six2 = next(i for i in mine if C[i].get("attrs") and C[i]["pid"] not in {C[x]["pid"] for x in y.values()}); s.locator(f"[data-addteam='{six2}']").focus(); s.keyboard.press("Enter"); s.wait_for_timeout(500); ok("with the keyboard: the first spot gets the focus", s.evaluate("document.activeElement.closest('.slot') ? document.activeElement.closest('.slot').dataset.slot : ''") == "INIT")
    s.click("[data-tb=noplace]"); s.wait_for_timeout(700); ok("cancel goes back to the card it came from", s.evaluate("document.activeElement.dataset.addteam") == six2 and ids() == y)
    s.click(f"[data-addteam='{six2}']"); s.wait_for_timeout(300); tab(s, "cards", 500); tab(s, "team", 500); ok("leaving the page forgets the waiting card", s.locator(".tb-place").count() == 0 and ids() == y)
    ts = s.evaluate("[...document.querySelectorAll('#tstrip [data-tspot]')].map(i => [i.dataset.tspot, i.querySelector('b').textContent, i.classList.contains('on')])"); ok("the strip over my cards shows the same six", all(on and (k == "COACH" or t == str(C[y[k]]["ovr"])) for k, t, on in ts) and [k for k, *_ in ts] == ["INIT", "DUEL", "FLEX", "SENTI", "CTRL", "COACH"], ts)
    s.set_viewport_size(dict(width=1366, height=520)); st = [0, 99]
    for _ in range(8):      # the page may still be settling after the tab change
        s.evaluate("window.scrollTo({top: document.querySelector('#mclist').getBoundingClientRect().top + scrollY + 200, behavior: 'instant'})"); s.wait_for_timeout(300); st = s.evaluate("(() => { const t = document.querySelector('#tstrip').getBoundingClientRect(), b = document.querySelector('#bar').getBoundingClientRect(); return [Math.round(t.top), Math.round(b.bottom)]; })()")
        if abs(st[0] - st[1]) <= 1: break
    ok("it stays under the top bar while my cards scroll", abs(st[0] - st[1]) <= 1, st); s.set_viewport_size(dict(width=1366, height=860)); s.wait_for_timeout(200)
    s.set_viewport_size(dict(width=1366, height=560)); s.evaluate("window.scrollTo({top: 99999, behavior: 'instant'})"); s.wait_for_timeout(200); y0 = s.evaluate("scrollY"); s.click("#tstrip [data-tspot=DUEL]"); s.wait_for_timeout(400); t = s.inner_text("#picktitle"); s.locator("#picklist .p-row:has-text('now at CTRL')").click(); s.wait_for_timeout(500); d = ids(); ok("a box in the strip changes that spot, and the page stays where it is", t.lower() == "duelist spot" and d["DUEL"] == y["CTRL"] and d["CTRL"] == y["DUEL"] and s.evaluate("document.activeElement.dataset.tspot") == "DUEL" and abs(s.evaluate("scrollY") - y0) < 3, (t, d))
    s.click("#tstrip [data-tspot=DUEL]"); s.wait_for_timeout(300); s.click("#picknow [data-pn=view]"); s.wait_for_timeout(900); seen = s.locator("#dlg[open]").count(); s.click("#dclose"); s.wait_for_timeout(700); ok("see card from the strip, close it, and the box has the focus again", seen == 1 and s.evaluate("document.activeElement.dataset.tspot") == "DUEL")
    s.click("#tstrip [data-tspot=DUEL]"); s.wait_for_timeout(300); s.locator("#picklist .p-row:has-text('now at CTRL')").click(); s.wait_for_timeout(400); s.set_viewport_size(dict(width=1366, height=860)); s.wait_for_timeout(200)
    s.click("#tstrip [data-tsup]"); s.wait_for_timeout(400); ok("pressing the rating goes up to the line-up", s.evaluate("(() => { const r = document.querySelector('#form').getBoundingClientRect(); return r.top > 0 && r.bottom < innerHeight + 1; })()"))
    s.click(".s-FLEX .s-hit"); s.wait_for_timeout(300); s.click("#picknow [data-pn=rm]"); s.wait_for_timeout(400); ok("remove empties the spot and stays there", ids()["FLEX"] == "" and s.evaluate("document.activeElement.className") == "s-empty")
    s.fill("#mcq", "zzzz"); s.wait_for_timeout(300); ok("search in my cards: only the list changes", s.locator("#mclist .none").count() == 1 and s.evaluate("document.activeElement.id") == "mcq" and s.locator(".form .card.mini").count() == 5); s.fill("#mcq", ""); s.wait_for_timeout(300)
    code = s.evaluate("(() => { const o = ['DUEL','INIT','CTRL','SENTI','FLEX','COACH']; return o.map(k => (document.querySelector('.s-' + k + ' .card') || {dataset: {}}).dataset.id || '').join(','); })()"); s.wait_for_timeout(1200); s.click("[data-sq='1']"); s.wait_for_timeout(400); s.fill("#sqcode", code); s.click("[data-tb=load]"); s.wait_for_timeout(500); ok("a team code in the old order still loads", ids() == {**y, "FLEX": ""}, code); s.click("[data-sq='0']"); s.wait_for_timeout(1300)
    me = next(i for i in mine if C[i].get("attrs")); other = next((c["id"] for c in L["cards"] if c["pid"] == C[me]["pid"] and c["id"] not in mine and c.get("attrs")), None)
    if other:
        s.click("[data-sq='2']"); s.wait_for_timeout(300); s.fill("#sqcode", other + ",,,,,"); s.click("[data-tb=load]"); s.wait_for_timeout(400); lock = s.locator(".s-DUEL .card.unowned").count() + s.locator("#tstrip [data-tspot=DUEL].off").count() - 1; s.click(".s-INIT .s-empty"); s.wait_for_timeout(400); s.click(f"#picklist .p-row[data-id='{me}']"); s.wait_for_timeout(400); d = ids()
        ok("a player can't stand in two spots: the card that isn't yours makes way", lock == 1 and d["INIT"] == me and d["DUEL"] == "", d); s.click("[data-tb=clear]"); s.wait_for_timeout(300); s.click("[data-sq='0']"); s.wait_for_timeout(1300)
    for w, h in ((1100, 1100), (1181, 768), (1200, 1000), (1280, 720), (1920, 1080), (1024, 768), (820, 1180), (320, 640)):
        s.set_viewport_size(dict(width=w, height=h)); s.wait_for_timeout(300); r = s.evaluate("(() => { const R = e => e.getBoundingClientRect(), f = R(document.querySelector('#form')), t = R(document.querySelector('.tb-sum')), c = [...document.querySelectorAll('.form .slot')].map(R); let n = 0; c.forEach((a, i) => c.forEach((b, j) => { if (j > i && a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) n++; })); return [n, c.filter(r => r.right > f.right + 1 || r.left < f.left - 1).length, t.top < f.bottom - 5 && t.left < f.right - 1 && t.left > f.left + 50, document.documentElement.scrollWidth - innerWidth]; })()"); ok(f"{w}x{h}: nothing in the line-up overlaps or sticks out", r[0] == 0 and r[1] == 0 and not r[2] and r[3] <= 0, r)
    s.set_viewport_size(dict(width=1366, height=860)); s.wait_for_timeout(300)
    s.goto(U + "#club"); s.reload(); s.wait_for_selector("#mycards"); s.wait_for_timeout(1500); top = s.evaluate("Math.round(document.querySelector('#mycards').getBoundingClientRect().top)"); ok("an old #club link lands on my cards", s.evaluate("document.body.dataset.tab") == "team" and -5 < top < 200 and ids()["DUEL"] == z["DUEL"], top)
    # ------------------------------------------------ one event, one set of numbers; one look for every PRIME
    ev = {}; [ev.setdefault((e["slug"], C[i]["pid"]), []).append(C[i]) for e in L["events"] for i in e["cards"]]; two = [v for v in ev.values() if len(v) > 1]
    ok("two cards from one event show the same numbers", len(two) >= 17 and all(v[0]["ovr"] == v[1]["ovr"] and v[0]["attrs"] == v[1]["attrs"] and v[0]["pos"] == v[1]["pos"] and v[0]["vlr"] == v[1]["vlr"] for v in two), f"{len(two)} pairs")
    go(pg, "#cards"); pg.click("#filters [data-tier=prime]"); pg.wait_for_timeout(700); ok("PRIME cards have the color of their rating, tab and all", *pg.evaluate("(() => { const t = o => o >= 90 ? 'emerald' : o >= 80 ? 'diamond' : o >= 70 ? 'gold' : o >= 60 ? 'silver' : 'bronze', c = [...document.querySelectorAll('#main .card')].map(e => [t(+e.querySelector('.ovr').textContent), e.querySelector('.face').className, e.querySelector('.cban').className]); return [c.length > 10 && c.every(([k, f, b]) => f.includes('t-' + k) && b.includes('cb-' + k)), [c.length, [...new Set(c.map(x => x[0]))]]]; })()"))
    # ------------------------------------------------ phones
    for w in (320, 360, 393, 430, 768):
        m = mk(b, w, 780, login="ph" + secrets.token_hex(2) if w == 393 else None, **({"is_mobile": True} if ENG != "firefox" else {}), has_touch=True); go(m, "", 1700); bad = []
        for t in ("cards", "events", "packs", "team", "trade"):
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
        if w == 393:          # phones: names short enough to fit, faded edges where there is more, no hover look that sticks after a tap
            m.keyboard.press("Escape"); m.wait_for_timeout(900); tab(m, "cards", 700); m.evaluate("window.scrollTo({top:0,behavior:'instant'})")
            def soon(js):
                try: m.wait_for_function(js, timeout=4000); return True
                except Exception: return False
            e0 = soon("document.querySelector('#jump').classList.contains('more')"); m.evaluate("document.querySelector('#jump').scrollLeft = 99999"); e1 = soon("!document.querySelector('#jump').classList.contains('more')"); ok("the strip fades while there is more, and stops at its end", e0 and e1, (e0, e1))
            tab(m, "events", 700); ev = m.locator(".ev-go button"); y = m.evaluate("document.querySelector('.ev-grp:nth-of-type(2)') ? 1 : 0"); n = ev.count(); ev.nth(1).click(); m.wait_for_function("(() => { const g = document.querySelectorAll('.ev-grp')[1].getBoundingClientRect().top; return g > -5 && g < 140; })()", timeout=6000); ok("events of the year under its title, and they lead there", n >= 3 and m.locator("#jteams").is_hidden(), ev.all_inner_texts())
            m.evaluate("window.scrollTo({top:0,behavior:'instant'})"); tab(m, "cards", 700); m.click("#filters [data-tier=prime]"); m.wait_for_timeout(600); m.locator("#main .card .photo").first.click(); m.wait_for_timeout(1200); m.click("#dflip"); m.wait_for_timeout(1200)
            th = m.locator("#mb table.ev thead th").all_inner_texts()[1:]; ok("PRIME sheet: the columns leave out the year the head names", th and not any(re.search(r"'\d\d$", x) for x in th) and re.search(r"PRIME · 20\d\d", m.inner_text("#mb .b-head")), th)
            ok("a tapped button does not keep the hover look", m.evaluate("getComputedStyle(document.querySelector('#dflip')).backgroundColor") != "rgb(236, 232, 225)", m.evaluate("getComputedStyle(document.querySelector('#dflip')).backgroundColor"))
        m.context.close()
    # ------------------------------------------------ filters say what they hold
    x = mk(b); go(x); fl = x.evaluate("[...document.querySelectorAll('#filters button')].map(b => [b.dataset.tier, b.firstChild.textContent, +b.querySelector('i').textContent])"); rng = {"emerald": (90, 99), "diamond": (80, 89), "gold": (70, 79), "silver": (60, 69), "bronze": (50, 59)}
    bad = []
    for t, lab, n in fl:
        if t not in rng: continue
        x.click(f"#filters [data-tier={t}]"); x.wait_for_timeout(350); o = x.evaluate("[...document.querySelectorAll('#main .card .ovr')].map(e => +e.textContent)"); lo, hi = rng[t]
        if lab not in (f"{lo}–{hi}", f"{lo}+") or min(o) < lo or max(o) > hi or (n < 25 and len(o) != n): bad.append((t, lab, n, min(o), max(o), len(o)))
    ok("rating filters: the range on the chip is the range in the list", not bad and sum(n for t, _, n in fl if t in rng) == dict((t, n) for t, _, n in fl)["all"], bad or [l for _, l, _ in fl]); x.context.close()
    # ------------------------------------------------ events: the winning five on one line
    x = mk(b, motion="reduced"); go(x); tab(x, "events", 800); r = x.evaluate("[...document.querySelectorAll('.ev-grp')].map(g => { const c = [...g.querySelectorAll('.grid > .card')].slice(0, 5).map(e => e.getBoundingClientRect()); return [c.length, new Set(c.map(q => Math.round(q.bottom))).size, Math.round(g.getBoundingClientRect().right - c[4].right)]; })")
    ok("events: the five winners share a row that fills the width", r and all(q[0] == 5 and q[1] == 1 and abs(q[2]) <= 2 for q in r), r); x.click("#jsec [data-sec='2024']"); x.wait_for_timeout(500); ok("a year pressed at the top stays at the top", x.evaluate(Y) == 0, x.evaluate(Y))
    x.locator("footer [data-how]").click(); x.wait_for_timeout(400); x.click(".hw-math summary"); x.wait_for_timeout(300); m = x.evaluate("[...document.querySelectorAll('.how-full section')].map(e => Math.round(e.getBoundingClientRect().height))"); ok("the math reads from top to bottom, one topic at a time", len(m) == 12 and max(m) < 700, m); x.context.close()
    # ------------------------------------------------ your own photo: on a card without one, then over one that has one
    import base64
    png = {"name": "me.png", "mimeType": "image/png", "buffer": base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAQAAAAECAIAAAAmkwkpAAAAEElEQVR4nGP4z8AARwzEcQCukw/x0F8jngAAAABJRU5ErkJggg==")}
    x = mk(b, motion="reduced"); go(x)
    x.fill("#q", "yoze"); x.wait_for_timeout(700); x.locator("#main .card .photo").first.click(); x.wait_for_timeout(700); n0 = x.locator("#mf .photo img").count(); t0 = x.inner_text("[data-ownphoto]")
    with x.expect_file_chooser() as fc: x.click("[data-ownphoto]")
    fc.value.set_files(png); x.wait_for_timeout(900); a1 = x.evaluate("(() => { const s = document.querySelector('#mf .photo'), i = s.querySelector('img'); return [s.className, !!i && i.src.startsWith('data:image/')]; })()")
    ok("a card without a photo has no empty picture, and takes your own", n0 == 0 and t0 == "Add a photo" and "has-img is-local can-rm" in a1[0].replace("  ", " ") and a1[1], (n0, t0, a1)); x.click("#mf .ph-remove"); x.wait_for_timeout(500)
    ok("removing it brings the silhouette back", x.locator("#mf .photo img").count() == 0 and "has-img" not in x.get_attribute("#mf .photo", "class")); x.keyboard.press("Escape"); x.wait_for_timeout(400)
    x.fill("#q", "marteen"); x.wait_for_timeout(700); x.locator("#main .card .photo").first.click(); x.wait_for_timeout(700); u0 = x.get_attribute("#mf .photo img", "src")
    with x.expect_file_chooser() as fc: x.click("[data-ownphoto]")
    fc.value.set_files(png); x.wait_for_timeout(900); u1 = x.get_attribute("#mf .photo img", "src"); x.click("#mf .ph-remove"); x.wait_for_timeout(500); ok("your photo goes over the site's, and removing it brings that one back", u0.startswith("photos/") and u1.startswith("data:image/") and x.get_attribute("#mf .photo img", "src") == u0, (u0, u1[:24])); x.context.close()
    # ------------------------------------------------ animations off
    z = mk(b, motion="reduced"); go(z); tab(z, "packs"); tab(z, "cards"); z.locator("#main .card .photo").nth(1).click(); z.wait_for_timeout(400); z.click("#dnext"); z.wait_for_timeout(250); ok("animations off: viewer still works", z.inner_text("#dpos") == f"3 of {N}"); z.keyboard.press("Escape"); z.wait_for_timeout(200); ok("animations off: nothing running", z.evaluate(ANIM) == 0, z.evaluate(ANIM))
    b.close()
print("\nerrors:", errs[:8]); n = sum(1 for _, c in res if c); print(f"{ENG}: {n}/{len(res)} passed", [a for a, c in res if not c] or "")
