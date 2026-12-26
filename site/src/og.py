"""Redraws og.jpg, the picture a link to valcards.app shows (1200x630), from the page's own cards, fonts and colours.
Run it after a change to the card looks, with the built page on a local server:
    python3 -m http.server 8765 &        (in the repo)
    U=http://127.0.0.1:8765/ python3 site/src/og.py [left middle right]        three card ids; needs playwright"""
import os, sys
from playwright.sync_api import sync_playwright
U = os.environ.get("U", "http://127.0.0.1:8765/"); OUT = os.environ.get("OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "og.jpg"))
IDS = sys.argv[1:4] or ["icon-champions2024-5022", "ev-masterssantiago2026-31827", "s-15500"]
CSS = """
html,body{margin:0;background:#080c12!important;overflow:hidden}
#og{position:relative;width:1200px;height:630px;overflow:hidden;color:var(--bone);background:repeating-linear-gradient(0deg,transparent 0 69px,rgba(236,232,225,.03) 69px 70px),repeating-linear-gradient(90deg,transparent 0 69px,rgba(236,232,225,.03) 69px 70px),radial-gradient(60% 80% at 4% 0%,#173a45,transparent 72%),#080c12}
#og .r{position:absolute;inset:0;clip-path:polygon(748px 0,100% 0,100% 58%,1060px 100%,590px 100%);background:linear-gradient(200deg,#d5303f,#a81e30 55%,#7d1524)}
#og .r2{position:absolute;inset:0;clip-path:polygon(718px 0,727px 0,569px 100%,560px 100%);background:#8f2434}
#og .r3{position:absolute;inset:0;clip-path:polygon(736px 0,741px 0,583px 100%,578px 100%);background:#d5303f}
#og .t{position:absolute;left:64px;top:0}
#og .dash{position:absolute;left:0;top:70px;width:92px;height:6px;background:var(--crimson);clip-path:polygon(6px 0,100% 0,calc(100% - 6px) 100%,0 100%)}
#og .brand-mark{position:absolute;left:0;top:104px;width:30px;height:44px}
#og .k{position:absolute;left:46px;top:113px;color:#a3adb8;font:700 23px/1 var(--cond);letter-spacing:.24em;white-space:nowrap;text-transform:uppercase}
#og .n{position:absolute;left:-3px;top:170px;font:900 168px/.8 var(--display);letter-spacing:0;text-transform:uppercase}
#og .n span{display:block}
#og .n b{color:var(--crimson);font-weight:900}
#og .s{position:absolute;left:0;top:476px;font:700 37px/1 var(--cond);white-space:nowrap}
#og .u{position:absolute;left:0;top:525px;padding:12px 20px 9px;background:var(--bone);color:var(--ink);font:800 27px/1 var(--cond);letter-spacing:.1em;clip-path:polygon(12px 0,100% 0,100% calc(100% - 12px),calc(100% - 12px) 100%,0 100%,0 12px)}
#og .c{position:absolute;filter:drop-shadow(0 18px 26px rgba(0,0,0,.55))}
#og .card{max-width:none;margin:0}
#og .sheen{animation:none!important}
#og .t-mvp .sheen{background-position:0 0,4% 22%!important}      /* a still picture: halfway, the foil would lie across his face */
"""
with sync_playwright() as p:
    b = p.chromium.launch(); g = b.new_context(viewport=dict(width=1200, height=900), device_scale_factor=2).new_page()
    g.add_init_script("try{localStorage.setItem('vctcards.motion','reduced')}catch(e){}"); g.goto(U + "index.html", wait_until="load"); g.wait_for_timeout(1200)
    html = []
    for i in IDS:      # every card can be found with the search box, by its player's name
        name = g.evaluate("i => { const c = [...JSON.parse(document.getElementById('live-data').textContent).cards].find(c => c.id === i); return c && c.ign; }", i); assert name, f"no card {i}"
        g.fill("#q", name); g.wait_for_selector(f"#main .card[data-id='{i}']"); html.append(g.evaluate("i => document.querySelector(`#main .card[data-id='${i}']`).outerHTML", i))
    g.evaluate("""([css, h]) => {
      document.body.className = "offsite"; document.body.innerHTML = `<div id="og"><div class="r"></div><div class="r2"></div><div class="r3"></div>
        <div class="t"><i class="dash"></i><i class="brand-mark"></i><div class="k">Fan-made VCT player cards</div><div class="n"><span>Val</span><span><b>cards</b></span></div><div class="s">Open packs. Collect every pro.</div><div class="u">VALCARDS.APP</div></div>
        <div class="c" style="left:560px;top:184px;width:232px;rotate:-7deg">${h[0]}</div><div class="c" style="left:948px;top:172px;width:232px;rotate:7deg">${h[2]}</div><div class="c" style="left:722px;top:116px;width:290px">${h[1]}</div></div>`;
      const s = document.createElement("style"); s.textContent = css; document.head.append(s); document.querySelectorAll("#og img").forEach(i => { i.loading = "eager"; }); window.scrollTo(0, 0); }""", [CSS, html])
    g.wait_for_timeout(1500); png = g.locator("#og").screenshot(type="png"); b.close()
import io
from PIL import Image
Image.open(io.BytesIO(png)).convert("RGB").resize((1200, 630), Image.LANCZOS).save(OUT, quality=90, optimize=True, progressive=True); print(OUT, os.path.getsize(OUT))
