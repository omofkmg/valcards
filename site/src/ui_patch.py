"""UI layer build step (after ratings_patch.py, before fx_patch.py):  python3 ui_patch.py template.html
Moves the tabs into one bar, keeps the big hero for the Cards landing, turns "How ratings work" into a sheet, adds the hero's
call to action, the next-event chip, previous / next / share in the card viewer, and the link-preview tags. Inlines ui.css and ui.js.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
path = sys.argv[1]
s = open(path, encoding="utf-8").read()
n = 0
def rep(a, b, count=1):
    global s, n
    assert s.count(a) == count, (s.count(a), a[:110])
    s = s.replace(a, b); n += 1

# ------------------------------------------------------------------ head: link preview, icons, safe areas
DESC = "FIFA-style cards for every VCT pro, rated from vlr.gg match stats and team results. Open packs, build a team, trade cards."
rep('<meta name="viewport" content="width=device-width, initial-scale=1">\n', '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n')
rep("<title>VCT 2027 · Player Cards</title>", "<title>VALCARDS · VCT 2027 Player Cards</title>")
rep('<link rel="preconnect" href="https://fonts.googleapis.com">', f'''<meta name="description" content="{DESC}">
<meta name="theme-color" content="#080b10">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="icon" href="icon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="icon-180.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="VALCARDS">
<meta property="og:title" content="VCT 2027 Player Cards">
<meta property="og:description" content="{DESC}">
<meta property="og:url" content="https://valcards.app/">
<meta property="og:image" content="https://valcards.app/og.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="VALCARDS: VCT player cards with ratings">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">''')

# fonts come from the site itself: no stylesheet on another server to wait for before the first paint
def face(fam, wght, name, rng): return "@font-face{font-family:%s;font-style:normal;font-display:swap;font-weight:%s;src:url(fonts/%s.woff2) format('woff2');unicode-range:%s}" % (repr(fam), wght, name, rng)
LATIN = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
EXT = "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF"
FACES = [("Big Shoulders Display", "100 900", "big-shoulders"), ("Sofia Sans", "1 1000", "sofia-sans"), ("Sofia Sans Condensed", "1 1000", "sofia-condensed")]
rep('<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n<link href="https://fonts.googleapis.com/css2?family=Big+Shoulders+Display:wght@600;800;900&family=Sofia+Sans:wght@400;600;700&family=Sofia+Sans+Condensed:wght@500;700;800&display=swap" rel="stylesheet">\n',
    "".join('<link rel="preload" href="fonts/%s.woff2" as="font" type="font/woff2" crossorigin>\n' % n for _, _, n in FACES)
    + "<style>" + "\n".join(face(f, w, n + x, r) for f, w, n in FACES for x, r in (("", LATIN), ("-ext", EXT))) + "</style><!-- fonts -->\n")
# the card data sits in its own JSON block: the browser reads that several times faster than the same data written as script
rep("<script>\nconst LIVE = /*__LIVE__*/;\n", '<script type="application/json" id="live-data">/*__LIVE__*/</script>\n<script>\nconst LIVE = JSON.parse(document.getElementById("live-data").textContent);\n')

# ------------------------------------------------------------------ one bar: brand, tabs, next event, account
IC = {   # 24 x 24, 2px square strokes, for the phone tab bar
    "cards": "M6.5 3H19v14l-6.3 4L6 17V5.5z",
    "events": "M7 4h10v6a5 5 0 0 1-10 0zM7 6H3.5c0 3.2 1.4 5 4 5.3M17 6h3.5c0 3.2-1.4 5-4 5.3M12 15v4M8 20h8",
    "packs": "M6 3.5h12v17H6zM6 8l2 1.6L10 8l2 1.6L14 8l2 1.6L18 8",
    "club": "M4 4h6.5v6.5H4zM13.5 4H20v6.5h-6.5zM4 13.5h6.5V20H4zM13.5 13.5H20V20h-6.5z",
    "trade": "M4 8h15M15 4l4 4-4 4M20 16H5M9 12l-4 4 4 4",
    "team": "M12 3l8 3v6c0 4.8-3.3 7.6-8 9-4.7-1.4-8-4.2-8-9V6z",
}
def tab(key, label, extra=""):
    return (f'<button type="button" data-tab="{key}" aria-pressed="{"true" if key == "cards" else "false"}">'
            f'<svg class="ti" viewBox="0 0 24 24" aria-hidden="true"><path d="{IC[key]}"/></svg><span>{label}</span>{extra}</button>')
TABS = '''<div class="seg yr" role="group" aria-label="Sections" id="tabs">
    ''' + "\n    ".join([tab("cards", "Cards"), tab("events", "Events"), tab("packs", "Packs", '<i id="packdot" hidden></i>'), tab("club", "Club"),
                          tab("trade", "Trade", '<i id="tradedot" hidden></i>'), tab("team", '<span class="w">My </span>Team')]) + '''
  </div>'''
# the tab in the address decides whether the hero belongs on the first paint, before the card data is read
rep("<body>\n", """<body data-tab="cards">
<script>(function(){var h=location.hash.slice(1).toLowerCase(),t={myteam:"team",packs:"packs",picks:"packs",club:"club",trade:"trade",trades:"trade",legacy:"events",icons:"events"}[h]||(/^events/.test(h)?"events":"");if(t)document.body.setAttribute("data-tab",t)})()</script>
""")
rep('''<div class="wrap">
  <div class="brand">
    <span class="brand-mark" aria-hidden="true"></span>
    <span class="brand-name">Val<b>cards</b></span>
    <span class="brand-tag">Fan-made VCT player cards</span>
    <span class="brand-src"><i aria-hidden="true"></i>vlr.gg match data</span>
    <div class="acct" id="acct"></div>
  </div>
''', f'''<div class="bar at-top" id="bar"><div class="bar-in">
  <a class="brand-home" id="brandhome" href="#cards" aria-label="Valcards, all cards"><span class="brand-mark" aria-hidden="true"></span><span class="brand-name" aria-hidden="true">Val<b>cards</b></span></a>
  {TABS}
  <span class="brand-src" id="nextev"><i aria-hidden="true"></i><span id="nexttxt">Data from vlr.gg</span></span>
  <div class="acct" id="acct"></div>
</div></div>
<div class="wrap">
''')
rep('''    <div class="controls">
      <div class="seg yr" role="group" aria-label="Sections" id="tabs">
        <button type="button" data-tab="cards" aria-pressed="true">Cards</button>
        <button type="button" data-tab="events" aria-pressed="false">Events</button>
        <button type="button" data-tab="packs" aria-pressed="false">Packs<i id="packdot" hidden></i></button>
        <button type="button" data-tab="club" aria-pressed="false">Club</button>
        <button type="button" data-tab="trade" aria-pressed="false">Trade<i id="tradedot" hidden></i></button>
        <button type="button" data-tab="team" aria-pressed="false">My Team</button>
      </div>
    </div>
''', "")
rep('''      <p class="sub" id="sub"></p>
''', '''      <p class="sub" id="sub"></p>
      <div class="hero-cta" id="herocta"></div>
''')

# ------------------------------------------------------------------ how ratings work: a sheet, opened from the rosters line
rep('''  <details class="how">
    <summary>How ratings work</summary>
    <div class="how-body">''', '''  <dialog class="dlg how-dlg" id="how" aria-labelledby="howtitle"><div class="p-box">
    <div class="p-head"><h2 id="howtitle">How ratings work</h2><button type="button" id="howclose">Close</button></div>
    <div class="how-body">''')
rep('''    </div>
  </details>

  <p class="banner" id="banner" hidden></p>
''', '''    </div>
  </div></dialog>

  <div class="asof"><p class="banner" id="banner">Rosters as of today. Ratings update nightly from vlr.gg. Rumored moves are marked.</p><button type="button" class="lnk" data-how>How ratings work</button></div>
''')
a = s.index('  $("#banner").textContent = `${SEASON_NAME} rosters as of'); z = s.index("\n", a)
s = s[:a] + '  $("#banner").textContent = `Rosters as of ${fmt(d) || LIVE.as_of || ""}${chk}. Ratings update nightly from vlr.gg. Rumored moves are marked.`;' + s[z:]; n += 1

# ------------------------------------------------------------------ hero blurb: shorter, the numbers are in the filters below it
rep('''cards: `${RATED.length} rated players on ${T27.length} teams and in free agency, ${PRIMES.length} PRIME cards, ${COACHES.length} coaches. Ratings start from 2026 and move with ${SEASON_NAME} stats as matches are played. Gray cards aren't in your club yet.`''',
    '''cards: `${RATED.length} pros on ${T27.length} teams, rated from their vlr.gg stats and their team's results. Ratings move as ${SEASON_NAME} matches are played. Gray cards aren't in your club yet.`''')
rep('''if (tab === "cards") return dflt.replace("Gray cards aren't in your club yet.", "Sign in to start collecting them.");''', '''if (tab === "cards") return dflt.replace(" Gray cards aren't in your club yet.", "");''')

# ------------------------------------------------------------------ switching tabs: each tab remembers where it was left; pressing the open tab goes to its top
rep('''  const b = e.target.closest("button[data-tab]"); if (!b || b.dataset.tab === state.tab) return;
  state.tab = b.dataset.tab; state.page = 1;
  renderFilters(); render(); window.scrollTo(0, Math.min(window.scrollY, $("header.top").offsetTop));
});''', '''  const b = e.target.closest("button[data-tab]"); if (!b) return;
  if (b.dataset.tab === state.tab){ window.scrollTo({top: 0, behavior: reduce.matches ? "auto" : "smooth"}); return; }
  tabSpot[state.tab] = {y: window.scrollY, page: state.page};
  const was = tabSpot[b.dataset.tab];
  state.tab = b.dataset.tab; state.page = was ? was.page : 1;
  renderFilters(); render(); window.scrollTo({top: was ? was.y : 0, behavior: "instant"});
});''')
rep('''$("#tabs").addEventListener("click", e => {''', '''const tabSpot = {};
$("#tabs").addEventListener("click", e => {''')
rep('''  window.scrollTo(0, Math.min(window.scrollY, $("header.top").offsetTop));
}''', '''  window.scrollTo({top: 0, behavior: "instant"});
}''')
rep('''state.tab = "packs"; state.page = 1; renderFilters(); render(); window.scrollTo(0, Math.min(window.scrollY, $("header.top").offsetTop));''',
    '''state.tab = "packs"; state.page = 1; renderFilters(); render(); window.scrollTo({top: 0, behavior: "instant"});''')
# a new page of cards starts at the top of the list (the sticky row reports itself as "already in view", so measure the list)
rep('''function toTop(el){ (el || $("#jump").hidden ? (el || main) : $("#jump")).scrollIntoView({behavior: "auto", block: "start"}); }''',
    '''function toTop(el){
  const j = $("#jump"), bar = $("#bar"), pad = (bar && getComputedStyle(bar).position === "sticky" ? bar.offsetHeight : 0) + (j.hidden ? 0 : j.offsetHeight);
  window.scrollTo({top: Math.max(0, (el || main).getBoundingClientRect().top + window.scrollY - pad), behavior: "instant"});
}''')

# ------------------------------------------------------------------ card viewer
rep('''<button type="button" id="dtrade" hidden>Trade</button><button type="button" id="dflip">Show front</button><button type="button" id="dclose">Close</button></div>
  <div class="stage">''', '''<button type="button" id="dtrade" hidden>Trade</button><button type="button" id="dshare" class="d-ico" aria-label="Share this card"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 10V1.8M4.8 4.6 8 1.6l3.2 3M3 7.5v6.7h10V7.5"/></svg><span>Share</span></button><button type="button" id="dflip">Show front</button><button type="button" id="dclose">Close</button></div>
  <button type="button" class="d-nav d-prev" id="dprev" aria-label="Previous card" hidden><svg viewBox="0 0 20 30" aria-hidden="true"><path d="M14 4 5 15l9 11"/></svg></button>
  <button type="button" class="d-nav d-next" id="dnext" aria-label="Next card" hidden><svg viewBox="0 0 20 30" aria-hidden="true"><path d="M6 4l9 11-9 11"/></svg></button>
  <div class="stage">''')
rep('''<span class="dlock" id="dlock" hidden>Not in your club yet: pull it from a pack</span>''', '''<span class="d-pos" id="dpos"></span><span class="dlock" id="dlock" hidden>Not in your club yet: pull it from a pack</span>''')
rep('''function setBack(on){
  flipper.classList.toggle("is-back", on);''', '''function setBack(on){
  const both = typeof wideView !== "undefined" && wideView.matches;      /* side by side: nothing to flip */
  if (both){ flipper.classList.remove("is-back"); $("#mf").inert = false; $("#mb").inert = false; return; }
  flipper.classList.toggle("is-back", on);''')
rep('''  flipper.style.transition = "none"; setBack(false);   /* opens on the big card front; "Show stats" or a tap flips it */
  dlg.showModal();
  requestAnimationFrame(() => { flipper.style.transition = ""; });
  $("#dclose").focus();''', '''  const was = dlg.open;                                 /* stepping to the next card keeps the side you were looking at, and the focus */
  flipper.style.transition = "none"; setBack(was && flipper.classList.contains("is-back"));   /* opens on the big card front; "Show stats" or a tap flips it */
  if (!was) dlg.showModal();
  requestAnimationFrame(() => { flipper.style.transition = ""; });
  if (!was) $("#dclose").focus();''')

# ------------------------------------------------------------------ rankings: gold, silver and bronze for the first three
rep('<div class="rk"><div class="rk-n"><b>#${start + i + 1}</b>', '<div class="rk${start + i < 3 && !rk.asc ? " rk-top rk-" + (start + i + 1) : ""}"><div class="rk-n"><b>#${start + i + 1}</b>')
# ------------------------------------------------------------------ My Team: best squad in one press; on phones the squad codes fold away
rep("""      <button type="button" class="tbtn" data-tb="clear">Clear</button>
""", """      <button type="button" class="tbtn" data-tb="best">Best squad</button>
      <button type="button" class="tbtn" data-tb="clear">Clear</button>
      <button type="button" class="tbtn tb-share" data-tb="codes" aria-expanded="false">Squad code</button>
""")
# ------------------------------------------------------------------ an accepted swap plays before the list reloads
rep("""    if (d.me) setMe(d.me);
    toast(act === "accept" """, """    if (act === "accept" || act === "take") await swapFx(id);
    if (d.me) setMe(d.me);
    toast(act === "accept" """)
# two free agents are not teammates (both carry the team code FA)
rep('const t = a.team === b.team ? 3 : 0,', 'const t = a.team === b.team && a.team !== "FA" ? 3 : 0,')
# ------------------------------------------------------------------ before signing in: an example squad and the five sets
rep('function squadStats(s){\n  const cs = squadCards(s),', 'function squadStats(s, any){          /* any: count cards that are not owned (the example squad) */\n  const cs = any ? SLOTS.map(k => cardById.get(s.slots[k]) || null) : squadCards(s),')
rep('coach = coach0 && owns(coach0.id) ? coach0 : null;\n  if (coach) for', 'coach = coach0 && (any || owns(coach0.id)) ? coach0 : null;\n  if (coach) for')
rep('const st = squadStats(squad()), fr = form.getBoundingClientRect(), pt = {};', 'const dm = signedIn() ? null : demoSquad(), st = dm ? squadStats(dm, true) : squadStats(squad()), fr = form.getBoundingClientRect(), pt = {};')
rep("""Your squads are saved to your account.")}</section>`;
  return true;""", """Your squads are saved to your account.")}${demoTeamHTML()}</section>`;
  drawLinks();
  return true;""")
rep("""so it's the same on your phone and your computer.")}</section>`;""", """so it's the same on your phone and your computer.")}${setsHTML()}</section>`;""")

# an account whose starter is still closed sees the sets too, not one line on an empty page
rep("""`Your club is empty. <a href="#packs" data-gopacks>Open your starter pack</a>.`}</p>`}""", """`Your club is empty. <a href="#packs" data-gopacks>Open your starter pack</a>.`}</p>${own.length ? "" : setsHTML()}`}""")

# ------------------------------------------------------------------ inline the layer
css = open(os.path.join(HERE, "ui.css"), encoding="utf-8").read(); js = open(os.path.join(HERE, "ui.js"), encoding="utf-8").read()
assert "</style" not in css and "</script" not in js
rep("</head>", '<style id="ui-css">\n' + css + "\n</style>\n</head>")
ANCHOR = "\nreadHash(); renderFilters(); render();\n})();\n</script>"
rep(ANCHOR, "\n" + js + ANCHOR)
open(path, "w", encoding="utf-8").write(s)
print("ui layer applied: %d changes, ui.css %d bytes, ui.js %d bytes" % (n, len(css), len(js)))
