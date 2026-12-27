"""The whole game with three accounts: packs, picks, trades, board, team, sign out, phones, the claude.ai copy.
Needs the local API (wrangler dev on 8787) and the lab build on 8792.  python3 site/src/tests/e2e.py   (MOTION=full|reduced, SHOTS=folder for screenshots)"""
import sys, secrets, json, re, os, urllib.request
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
SHOTS = os.environ.get("SHOTS", "/tmp/valcards-shots"); os.makedirs(SHOTS, exist_ok=True)
from playwright.sync_api import sync_playwright
U="http://127.0.0.1:8792/index.html"; API="http://127.0.0.1:8787"
sfx=secrets.token_hex(2)
NAMES={"A":"ana"+sfx,"B":"bo"+sfx,"C":"cy"+sfx}
errs=[]; results=[]
def ok(name,cond,extra=""):
    results.append((name,bool(cond))); print(("PASS " if cond else "FAIL ")+name,extra); 
def get(path):
    return json.load(urllib.request.urlopen(API+path))
def mk(b,who,w=1366,h=768,login=True):
    ctx=b.new_context(viewport={"width":w,"height":h})
    if login: ctx.add_init_script(f"window.__VALCARDS_DEV_LOGIN='{NAMES[who]}'")
    import os as _os
    if _os.environ.get("MOTION"): ctx.add_init_script("try{localStorage.setItem('vctcards.motion','%s')}catch(e){}" % _os.environ["MOTION"])
    pg=ctx.new_page()
    pg.on("console",lambda m:errs.append(f"{who}: {m.text}") if m.type=="error" and "status of 409" not in m.text and "status of 429" not in m.text else None)
    pg.on("pageerror",lambda e:errs.append(f"{who} PAGEERR {e}"))
    return pg
def load(pg,hash="#packs",signed=True):
    pg.goto(U+hash); 
    if signed: pg.wait_for_selector("#acctbtn")
    pg.wait_for_timeout(500)
def shot(pg,name,full=False):
    w=pg.viewport_size["width"]
    if not full: pg.evaluate("(()=>{const s=document.querySelector('#trseg');if(s&&!document.querySelector('dialog[open]')&&document.body.dataset.tab==='trade')window.scrollTo(0,s.getBoundingClientRect().top+scrollY-16)})()")
    pg.wait_for_timeout(600)
    pg.screenshot(path=f"{SHOTS}/{name}_{'1366' if w>1000 else '390'}.png",full_page=full)
def toast(pg): return pg.inner_text("#toast")
def finish_pack(pg,click_open=True):
    pg.wait_for_selector("dialog.pfx-dlg .pfx-adv")
    if click_open: pg.wait_for_timeout(400); pg.click(".pfx-adv")
    pg.wait_for_timeout(700); pg.click(".pfx-skipall"); pg.wait_for_timeout(800); pg.click(".pfx-done"); pg.wait_for_timeout(500)
def swapped(pg):          # an accepted swap plays its animation first; the toast and the new list come after it
    try: pg.wait_for_function("/Swap done/.test(document.querySelector('#toast').textContent)", timeout=8000)
    except Exception: pass
    pg.wait_for_timeout(700)
def handle(pg): return pg.inner_text("#acctbtn .acct-name")
def uid(h): return [u for u in get("/users?q="+h)["users"] if u["handle"]==h][0]["id"]
def owned(h): return get("/users/"+uid(h))["owned"]
def grays(pg): return pg.evaluate("[...document.querySelectorAll('#main .card > .face, #main .card > .cban')].filter(e => getComputedStyle(e).filter !== 'none').length")
def tab(pg,t): pg.click(f"#tabs [data-tab={t}]"); pg.wait_for_timeout(500)
def trv(pg,v): pg.click(f"#trseg [data-trv={v}]"); pg.wait_for_timeout(700)
def side(pg,i):          # on phones the two lists are tabs
    if pg.locator(".tr-side").is_visible(): pg.click(f"[data-tr-side='{i}']"); pg.wait_for_timeout(150)
def compose_offer(pg,to,note,give_id=None):
    tab(pg,"trade"); trv(pg,"offer")
    if pg.locator("[data-tr-change]").count(): pg.click("[data-tr-back]"); pg.wait_for_timeout(300)
    pg.fill("#trwho",to[:5]); pg.wait_for_selector(f"#trusers [data-handle='{to}']"); 
    pg.click(f"#trusers [data-handle='{to}']"); pg.wait_for_selector("[data-pkr=theirs] [data-pk-add]")
    get_id=pg.get_attribute("[data-pkr=theirs] [data-pk-add]","data-pk-add")
    pg.click(f"[data-pkr=theirs] [data-pk-add='{get_id}']")
    side(pg,1)
    if not give_id: give_id=pg.get_attribute("[data-pkr=mine] [data-pk-add]","data-pk-add")
    pg.click(f"[data-pkr=mine] [data-pk-add='{give_id}']")
    pg.fill("#trnote",note)
    return give_id,get_id
def send(pg): pg.click("#trsend"); pg.wait_for_timeout(900)

with sync_playwright() as p:
    b=p.chromium.launch()
    try:
      # ---------- signed out ----------
      o=mk(b,"out",login=False); load(o,"#cards",False)
      ok("signed out: sign-in chip", o.locator("#acct [data-signin]").count()==1)
      ok("signed out: every card in color, no marks, no slider", grays(o)==0 and o.locator("#main .card").count()>10 and o.locator("#main .card.owned").count()==0 and o.locator("#ownsw").is_hidden())
      shot(o,"01_signed_out_cards")
      o.click("#main .card > .face"); o.wait_for_timeout(500)
      ok("signed out: card opens, lock text", o.locator("#dlg[open]").count()==1 and "Sign in" in o.inner_text("#dlock"))
      shot(o,"02_signed_out_card"); o.click("#dclose")
      tab(o,"packs"); shot(o,"03_signed_out_packs",True)
      o.click("#picks [data-pick='0']"); o.wait_for_timeout(900)
      ok("signed out: anonymous pick sent, no error", toast(o)=="" , toast(o))
      tab(o,"team"); ok("signed out: team gate", o.locator(".tb .gate [data-signin]").count()==1); shot(o,"04_signed_out_team")
      tab(o,"trade"); o.wait_for_timeout(600); shot(o,"05_signed_out_trade")
      o.click("#acct [data-signin]"); o.wait_for_timeout(400); ok("sign-in dialog with Google area", o.locator("#signin[open] #gbtn").count()==1); shot(o,"06_sign_in_dialog")
      o.keyboard.press("Escape")

      # ---------- A: sign in, starter ----------
      A=mk(b,"A"); load(A); hA=handle(A)
      ok("A signed in via dev hook", hA.startswith(NAMES["A"]), hA)
      ok("starter tile ready", A.locator("[data-open-pack=starter]").count()==1)
      shot(A,"10_packs_new_account",True)
      A.click("[data-open-pack=starter]"); A.wait_for_selector("dialog.pfx-dlg"); shot(A,"11_starter_pack_fx")
      A.wait_for_timeout(300); A.click(".pfx-adv"); A.wait_for_timeout(700); A.click(".pfx-skipall"); A.wait_for_timeout(900); shot(A,"12_starter_summary"); A.click(".pfx-done"); A.wait_for_timeout(500)
      oa=owned(hA); ok("starter gave 10 cards (server)", sum(oa.values())==10, sum(oa.values()))
      ok("starter tile gone, no second open", A.locator("[data-tile=starter]").count()==0)
      # ---------- picks, auto daily ----------
      limited=False
      for i in range(5):
          A.click("#picks [data-pick='0']"); A.wait_for_timeout(1000 if i<4 else 300)
          if "pick limit" in toast(A): limited=True; break
          if i==2: shot(A,"13_picks_progress",True)
      if limited:
          print("SKIP daily auto-open: the local API's 60 votes a day per network were used up by earlier runs; the page showed:", toast(A)); ok("pick limit (429) shown as a toast", True)
      else:
          A.wait_for_selector("dialog.pfx-dlg", timeout=5000)
          ok("daily pack dialog opened by itself on 5th pick", True)
          A.wait_for_function("document.querySelector('dialog.pfx-dlg .pfx-adv') && document.querySelector('dialog.pfx-dlg .pfx-adv').textContent!=='Open pack'", timeout=4000)
          ok("daily pack tore open with no button press", True); shot(A,"14_daily_auto_open")
          A.click(".pfx-skipall"); A.wait_for_timeout(800); A.click(".pfx-done"); A.wait_for_timeout(500)
          oa=owned(hA); ok("daily gave 3 more cards", sum(oa.values())==13, sum(oa.values()))
          t=A.inner_text("[data-tile=daily] p"); ok("daily tile: opened, countdown to midnight", "Opened today" in t and re.search(r"\d+h \d+m|\d+m \d+s",t), t)
      # ---------- weekly / monthly ----------
      for k in ("weekly","monthly"):
          A.click(f"[data-open-pack={k}]"); finish_pack(A)
      tw=A.inner_text("[data-tile=weekly] p"); tm=A.inner_text("[data-tile=monthly] p")
      ok("weekly countdown", re.search(r"Next one in (7 days 0h|6 days 23h)",tw), tw)
      ok("monthly countdown", re.search(r"Next one in (30 days 0h|29 days 23h)",tm), tm)
      A.evaluate("document.querySelector('[data-tile=weekly] .cd').dataset.until=Date.now()+125000"); A.wait_for_timeout(1100); c1=A.inner_text("[data-tile=weekly] .cd"); A.wait_for_timeout(1100); c2=A.inner_text("[data-tile=weekly] .cd"); tab(A,"cards"); tab(A,"packs"); ok("countdown is live", c1!=c2, f"{c1} -> {c2}")
      shot(A,"15_packs_countdowns",True)
      A.click("details.odds summary"); shot(A,"16_whats_in_each_pack",True)
      r=A.evaluate("""async()=>{const t=localStorage.getItem('vctcards.session1');const r=await fetch('http://127.0.0.1:8787/packs/open',{method:'POST',headers:{'content-type':'application/json',Authorization:'Bearer '+t},body:JSON.stringify({kind:'weekly'})});return [r.status,(await r.json()).error]}""")
      ok("server refuses a second weekly", r==[409,"not ready"], r)
      tab(A,"team"); ok("my cards: all of them, under the line-up", A.locator("#mycards .cl-c").count()==min(24,len(owned(hA)))); shot(A,"17_my_cards")
      # ---------- B and C ----------
      B=mk(b,"B"); load(B); hB=handle(B); B.click("[data-open-pack=starter]"); finish_pack(B)
      C=mk(b,"C"); load(C); hC=handle(C); C.click("[data-open-pack=starter]"); finish_pack(C)
      # ---------- direct offer A -> B, accepted ----------
      tab(A,"trade"); trv(A,"offer"); A.fill("#trwho",hB[:4]); A.wait_for_selector(f"#trusers [data-handle='{hB}']"); shot(A,"20_offer_find_player")
      # the builder on a laptop: lists and offer fit one screen, nothing covers the cards that are in sight
      A.click(f"#trusers [data-handle='{hB}']"); A.wait_for_selector("[data-pkr=theirs] [data-pk-add]"); A.wait_for_timeout(900)
      bl=A.evaluate("(()=>{const t=document.querySelector('.tr-to').getBoundingClientRect(),g=document.querySelector('[data-pkr=theirs] .pkr-grid').getBoundingClientRect(),s=document.querySelector('#trsum').getBoundingClientRect(),b=document.querySelector('#bar').getBoundingClientRect();return [t.top-b.bottom,s.top-g.bottom,innerHeight-s.bottom,s.height].map(Math.round)})()")
      ok("trade builder: starts under the bar, lists end above the offer, offer at the bottom", 0<=bl[0]<=24 and bl[1]>=-4 and 0<=bl[2]<=2 and bl[3]<=70, bl); A.click("[data-tr-back]"); A.wait_for_timeout(400)
      g1,t1=compose_offer(A,hB,"Fair swap?"); shot(A,"21_offer_builder",True); shot(A,"21b_offer_builder_view")
      send(A); ok("offer sent toast", f"Offer sent to {hB}" in toast(A), toast(A)); shot(A,"22_offers_outgoing")
      B.reload(); B.wait_for_selector("#acctbtn .acct-n"); ok("B sees badge for incoming offer", B.inner_text("#acctbtn .acct-n")=="1" and B.locator("#tradedot:not([hidden])").count()==1)
      B.click("#acctbtn"); B.wait_for_timeout(200); shot(B,"23_account_menu_badge"); B.click("[data-am=offers]"); B.wait_for_selector(".deal [data-tr-act=accept]"); shot(B,"24_offers_incoming")
      B.click(".deal [data-tr-act=accept]"); B.wait_for_selector("#confirmdlg[open]"); shot(B,"25_confirm_swap"); B.click("#confirmdlg [data-ok]"); swapped(B)
      ok("accept toast", "Swap done" in toast(B), toast(B))
      oa,ob=owned(hA),owned(hB)
      ok("swap: A has B's card and lost own", oa.get(t1,0)>=1 and (g1 not in oa or oa[g1]<1 or g1==t1) , f"{g1}<->{t1}")
      ok("swap: B has A's card and lost own", ob.get(g1,0)>=1 and t1 not in ob)
      ok("B history shows Swapped", B.locator(".deal-st.st-accepted").count()>=1); shot(B,"26_offers_history",True)
      ok("B badge cleared", B.locator("#acctbtn .acct-n").count()==0)
      # ---------- decline ----------
      g2,t2=compose_offer(A,hB,"One more"); send(A)
      tab(B,"cards"); tab(B,"trade"); trv(B,"offers"); B.wait_for_selector("[data-tr-act=decline]"); B.click("[data-tr-act=decline]"); B.wait_for_timeout(800)
      ok("decline toast", "Offer declined" in toast(B), toast(B)); ok("declined: nothing moved", owned(hB)==ob)
      # ---------- cancel ----------
      compose_offer(A,hB,"Will cancel"); send(A); A.wait_for_selector("[data-tr-act=cancel]"); A.click("[data-tr-act=cancel]"); A.wait_for_timeout(800)
      ok("cancel toast", "Offer cancelled" in toast(A), toast(A))
      trv(B,"board"); trv(B,"offers"); ok("B no longer sees cancelled offer", B.locator("[data-tr-act=accept]").count()==0)
      # ---------- stale offer ----------
      gs,_=compose_offer(A,hB,"same card twice"); send(A)
      compose_offer(A,hC,"same card twice",give_id=gs); send(A)
      C.reload(); C.wait_for_selector("#acctbtn .acct-n"); tab(C,"trade"); trv(C,"offers"); C.click("[data-tr-act=accept]"); C.click("#confirmdlg [data-ok]"); swapped(C)
      ok("C accepted first", "Swap done" in toast(C), toast(C))
      trv(B,"board"); trv(B,"offers"); B.wait_for_selector("[data-tr-act=accept]"); bb=owned(hB); B.click("[data-tr-act=accept]"); B.click("#confirmdlg [data-ok]"); B.wait_for_timeout(1200)
      ok("stale offer fails cleanly", "They no longer have those cards" in toast(B), toast(B)); shot(B,"27_stale_offer_failed")
      ok("stale: B's cards unchanged", owned(hB)==bb)
      ok("stale: offer closed in history, no accept left", B.locator("[data-tr-act=accept]").count()==0 and B.locator(".deal-st.st-failed").count()>=1)
      # ---------- board: listing by A wanting a card B owns ----------
      ob=owned(hB); oa=owned(hA); want=[k for k in ob if k not in oa][0]
      ign=B.evaluate("id=>{const a=document.createElement('div');return null}",want)
      tab(A,"trade"); trv(A,"mine"); A.click("[data-tr-new]"); A.wait_for_selector("[data-pkr=lgive] [data-pk-add]"); A.wait_for_timeout(1200)      # the cards are read again here: a card swapped away in another window leaves the list
      lg=A.get_attribute("[data-pkr=lgive] [data-pk-add]","data-pk-add"); A.click(f"[data-pkr=lgive] [data-pk-add='{lg}']")
      pid=want.split("-")[1]
      name=json.load(open("pipeline/live.json")); nm=[c for c in name["cards"]+name["coaches"] if c["id"]==want][0]["ign"]
      A.fill("[data-pkr=lwant] [data-pkr-q]",nm); A.wait_for_selector(f"[data-pkr=lwant] [data-pk-add='{want}']"); A.click(f"[data-pkr=lwant] [data-pk-add='{want}']")
      A.fill("#trnote","Looking for this one"); shot(A,"30_new_listing",True)
      A.click("#trsend"); A.wait_for_timeout(900); ok("listing posted toast", "Listing posted" in toast(A), toast(A)); shot(A,"31_my_listings")
      # B finds it by filter and takes it
      trv(B,"board"); B.fill("#bdq",nm); B.click("[data-bd-side=want]"); B.wait_for_timeout(1200)
      ok("B finds listing by player + 'They want'", B.locator(".deal [data-tr-act=take]").count()>=1, nm); shot(B,"32_board_filtered")
      B.click("[data-bd-side=give]"); B.wait_for_timeout(1000); n_give=B.locator(".deal [data-tr-act=take]").count()
      ok("side filter 'They give' hides it", n_give==0)
      B.click("[data-bd-side=want]"); B.wait_for_selector(".deal [data-tr-act=take]"); B.click(".deal [data-tr-act=take]"); B.click("#confirmdlg [data-ok]"); swapped(B)
      ok("take toast", "Swap done" in toast(B), toast(B))
      oa2,ob2=owned(hA),owned(hB)
      ok("board swap: A got wanted card, B got listed card", oa2.get(want,0)>=1 and ob2.get(lg,0)>=1 and ob2.get(want,0)==ob.get(want,0)-1)
      # C (doesn't own wanted) sees a listing it can't take; A's own listing cancel
      oc=owned(hC); allc=[c["id"] for c in name["cards"] if c.get("attrs") and not c.get("unrated")]; w2=[k for k in allc if k not in oc and k not in owned(hA)][0]
      A.click("[data-tr-new]"); A.wait_for_selector("[data-pkr=lgive] [data-pk-add]"); A.click("[data-pkr=lgive] [data-pk-add]")
      nm2=[c for c in name["cards"] if c["id"]==w2][0]["ign"]; A.fill("[data-pkr=lwant] [data-pkr-q]",nm2); A.click(f"[data-pkr=lwant] [data-pk-add='{w2}']"); A.click("#trsend"); A.wait_for_timeout(900)
      tab(C,"trade"); trv(C,"offers"); trv(C,"board"); C.wait_for_selector(".deal"); ok("C can't take what it doesn't own", C.locator(".deal .deal-need").count()>=1 and C.locator(".deal [data-tr-act=take]").count()==0); shot(C,"33_board_cant_take")
      trv(A,"board"); A.wait_for_selector(".deal.is-mine"); shot(A,"34_board_own_listing")
      # keyboard: tab to a pick in the want picker handled by buttons; cancel listing
      trv(A,"mine"); A.wait_for_selector("[data-tr-act=cancel]"); A.click("[data-tr-act=cancel]"); A.wait_for_timeout(800); ok("listing cancelled toast", "Listing cancelled" in toast(A), toast(A))
      ok("board empty after cancel", get("/board")["listings"]==[] or all(l["from"]["handle"]!=hA for l in get("/board")["listings"]))
      # ---------- card dialog hooks ----------
      tab(A,"team"); A.click("#mycards .card > .face"); A.wait_for_selector("#dlg[open] #dtrade:not([hidden])"); A.click("#dtrade"); A.wait_for_selector("#cardmenu"); shot(A,"40_card_trade_menu")
      A.keyboard.press("ArrowDown"); A.keyboard.press("Escape"); ok("card menu: Esc closes menu, keeps dialog", A.locator("#cardmenu").count()==0 and A.locator("#dlg[open]").count()==1)
      A.click("#dtrade"); A.click("#cardmenu [data-cm=list]"); A.wait_for_selector("#trsum"); ok("List on board from card prefilled", A.locator("#trsum-give .tr-chip").count()==1 and A.evaluate("location.hash")=="#trade")
      tab(A,"team"); A.click("#mycards .card > .face"); A.click("#dtrade"); A.click("#cardmenu [data-cm=offer]"); A.wait_for_selector("#trwho"); ok("Offer from card: asks for player, keeps card", "offering" in A.inner_text("#trwho-h"))
      A.fill("#trwho",hC[:4]); A.click(f"#trusers [data-handle='{hC}']"); A.wait_for_selector("#trsum-give .tr-chip"); ok("card carried into offer", A.locator("#trsum-give .tr-chip").count()==1)
      tab(A,"cards"); A.click("#main .card:not(.owned) > .face"); A.wait_for_selector("#dlg[open]"); ok("unowned card: Find on board, no add button", A.inner_text("#dtrade")=="FIND ON BOARD" or A.inner_text("#dtrade").lower()=="find on board"); shot(A,"41_card_unowned")
      A.click("#dtrade"); A.wait_for_selector("#bdchip .tr-chip"); ok("jump to board listings that give the card", "you get" in A.inner_text("#bdchip").lower() and A.get_attribute("[data-bd-side=give]","aria-pressed")=="true"); shot(A,"42_board_card_filter")
      # ---------- full color, a check on what is yours, and the Owned only slider ----------
      tab(A,"cards"); A.click("#brandhome"); A.wait_for_timeout(500); mine={k for k,n in owned(hA).items() if n>0}
      ids=lambda pg: pg.evaluate("[...document.querySelectorAll('#main .card[data-id]')].map(e => e.dataset.id)"); marks=lambda pg: set(pg.evaluate("[...document.querySelectorAll('#main .card.owned')].filter(e => getComputedStyle(e, '::before').content !== 'none').map(e => e.dataset.id)"))
      ok("signed in: cards that aren't yours are in color too", grays(A)==0 and len(ids(A))>10)
      def every(pg):            # all pages of the list that is open
          out=[]; n=pg.locator("#main .pager").first.locator("button[data-page]").count()-2 if pg.locator("#main .pager").count() else 1
          for i in range(1,max(1,n)+1):
              if i>1: pg.locator(f"#main .pager >> nth=0").locator(f"button[data-page='{i}']").nth(0).evaluate("e => e.click()"); pg.wait_for_timeout(120)
              out+=ids(pg)
          return out
      seen=set(); right=True
      for t in ("all","prime","emerald","diamond","gold","silver","coach"):
          if not A.locator(f"#filters [data-tier={t}]").count(): continue
          A.click(f"#filters [data-tier={t}]"); A.wait_for_timeout(250)
          m=marks(A); right=right and m=={i for i in ids(A) if i in mine}; seen|=m
      ok("the check is on your cards and on no others", right, len(seen))
      sw=A.locator("#ownsw"); A.click("#filters [data-tier=all]"); A.wait_for_timeout(200); sw.click(); A.wait_for_timeout(350); shot(A,"45_owned_only")
      ok("slider on: a switch that says so, and the hero steps aside", sw.get_attribute("aria-checked")=="true" and not A.locator(".hero").is_visible())
      got={}; chip={}
      for t in ("all","prime","emerald","diamond","gold","silver","coach"):
          chipb=A.locator(f"#filters [data-tier={t}]")
          if not chipb.count(): continue
          chipb.click(); A.wait_for_timeout(200); got[t]=every(A); right=right and A.locator("#main .team").count()==0; chip[t]=int(A.inner_text(f"#filters [data-tier={t}] i"))
      season=[i for i in mine if i.startswith("s-")]; ok("owned only: every tier, PRIME and coach list shows your cards and nothing else", right and all(set(v)<=mine for v in got.values()) and set(season)<=set(got["all"]) and set(got["prime"])=={i for i in mine if i.startswith("pr-")} and set(sum((got.get(t,[]) for t in ("emerald","diamond","gold","silver")),[]))==set(season), {k:len(v) for k,v in got.items()})
      ok("owned only: the counts on the chips are yours", all(chip[t]==len(got[t]) for t in got if t!="all") and chip["all"]==len(season), chip)
      A.click("#views [data-view=rank]"); A.wait_for_timeout(300); r=every(A); n0=[int(x[1:]) for x in A.eval_on_selector_all("#main .rk-n b","l => l.map(e => e.textContent)")]; ok("owned only: rankings keep the real places", set(r)<=mine and set(r)<=set(season) and n0==sorted(n0) and (not n0 or n0[-1]>len(n0)), n0[:6])
      A.click("#views [data-view=top]"); A.wait_for_timeout(300); ok("owned only: top 30", set(ids(A))<=set(season))
      A.click("#views [data-view=region]"); A.wait_for_timeout(200)
      A.fill("#q","a"); A.wait_for_timeout(400); ok("owned only: search", set(every(A))<=mine); A.fill("#q","zzzz"); A.wait_for_timeout(400); ok("owned only: nothing found says so and offers every card", "none of your cards match" in A.inner_text("#main").lower() and A.locator("#main [data-ownoff]").count()==1); A.fill("#q",""); A.wait_for_timeout(400)
      tab(A,"events"); evs=ids(A); ok("owned only: Events shows your event cards of every year at once", set(evs)=={i for i in mine if i.startswith(("ev-","icon-"))} and A.locator("#jump").is_hidden(), len(evs)); shot(A,"46_owned_events")
      if A.locator("#main [data-ownoff]").count(): A.click("#main [data-ownoff]")
      else: sw.click()
      A.wait_for_timeout(300); ok("slider off: everything is back", sw.get_attribute("aria-checked")=="false" and len(ids(A))>10)
      # turning a season card into its PRIME card moves the check with it
      tab(A,"cards"); A.click("#filters [data-tier=gold]"); A.wait_for_timeout(300); flip=A.evaluate("(() => { const out = []; document.querySelectorAll('#main .card .prime-sw').forEach(b => { const a = b.closest('.card'); b.click(); out.push([a.dataset.id, a.classList.contains('owned')]); }); return out; })()"); ok("PRIME button: the check follows the card that is showing", len(flip)>3 and all(o==(i in mine) for i,o in flip), len(flip)); A.click("#filters [data-tier=all]"); A.wait_for_timeout(200)
      # ---------- handle + team in account ----------
      A.click("#acctbtn"); A.click("[data-am=name]"); A.fill("#handlein","x"); A.click("#handleform [type=submit]"); ok("bad name refused inline", "3 to 16" in A.inner_text("#handleerr"))
      A.fill("#handlein",hB); A.click("#handleform [type=submit]"); A.wait_for_timeout(600); ok("taken name: 409 shown", "taken" in A.inner_text("#handleerr"), A.inner_text("#handleerr")); shot(A,"43_change_name")
      new="Ace_"+sfx; A.fill("#handlein",new); A.click("#handleform [type=submit]"); A.wait_for_timeout(700); ok("name changed", handle(A)==new, handle(A)); hA=new
      tab(A,"team"); A.click("#mycards .card:not(.is-coach) > .face"); A.click("#dadd"); A.wait_for_timeout(300); A.click("#dclose"); A.wait_for_timeout(300); ok("add to team from the card viewer", A.locator(".form .card.mini").count()==1 and A.locator("#mclist .cl-add[aria-pressed=true]").count()==1); shot(A,"44_my_team",True)
      A.wait_for_timeout(1500); A.evaluate("localStorage.removeItem('vctcards.squads27')"); A.reload(); A.wait_for_selector("#acctbtn"); A.wait_for_timeout(900); tab(A,"team")
      ok("My Team restored from the account", A.locator(".form .card.mini").count()==1)
      # leave open state for the phone screenshots: an offer A->B and a listing by A
      compose_offer(A,hB,"For the phone shots"); send(A)
      trv(A,"mine"); A.click("[data-tr-new]"); A.wait_for_selector("[data-pkr=lgive] [data-pk-add]"); A.click("[data-pkr=lgive] [data-pk-add]"); A.fill("[data-pkr=lwant] [data-pkr-q]",nm2); A.click(f"[data-pkr=lwant] [data-pk-add='{w2}']"); A.fill("#trnote","Open to other offers too"); A.click("#trsend"); A.wait_for_timeout(800)
      trv(A,"board"); A.wait_for_selector(".deal"); shot(A,"35_board")
      # ---------- sign out ----------
      C.click("#acctbtn"); C.click("[data-am=out]"); C.wait_for_timeout(800)
      ok("sign out: chip back to Sign in, token gone", C.locator("#acct [data-signin]").count()==1 and C.evaluate("localStorage.getItem('vctcards.session1')") is None, toast(C))
      tab(C,"cards"); ok("after sign out: every card again, in color, no slider", C.locator("#ownsw").is_hidden() and C.locator("#main .card.owned").count()==0 and C.locator("#main .card").count()>10 and grays(C)==0)
      # ---------- phone screenshots with the same accounts ----------
      mA=mk(b,"A",390,844); load(mA); shot(mA,"15_packs_countdowns",True)
      tab(mA,"team"); mA.locator("#mycards").scroll_into_view_if_needed(); shot(mA,"17_my_cards"); mA.click("#mycards .card > .face"); mA.wait_for_selector("#dtrade:not([hidden])"); mA.click("#dtrade"); shot(mA,"40_card_trade_menu"); mA.keyboard.press("Escape"); mA.click("#dclose")
      tab(mA,"cards"); mA.click("#main .card:not(.owned) > .face"); shot(mA,"41_card_unowned"); mA.click("#dclose")
      tab(mA,"trade"); mA.wait_for_selector(".deal"); shot(mA,"35_board",True); trv(mA,"offers"); mA.wait_for_selector(".deal"); shot(mA,"22_offers_outgoing",True)
      trv(mA,"mine"); mA.wait_for_selector(".deal"); shot(mA,"31_my_listings"); 
      compose_offer(mA,hB,"Phone offer"); shot(mA,"21_offer_builder",True); mA.locator("#trsum").scroll_into_view_if_needed(); shot(mA,"21b_offer_builder_view")
      # the line that follows the cards on a phone: what is picked, what is next, and the way to the offer
      mA.click("[data-tr-back]"); mA.fill("#trwho",hB[:4]); mA.click(f"#trusers [data-handle='{hB}']"); mA.wait_for_selector("[data-pkr=theirs] [data-pk-add]"); mA.wait_for_timeout(300)
      m0=mA.locator("#trmini").is_visible(); mA.locator("[data-pkr=theirs] [data-pk-add]").first.click(); mA.wait_for_timeout(200); m1=(mA.inner_text("#trmini span"),mA.inner_text("#trmini button")); mA.click("#trmini button"); mA.wait_for_timeout(300); m2=mA.get_attribute(".tr-two","data-side"); h2=mA.locator("#trmini button").is_hidden()
      mA.locator("[data-pkr=mine] [data-pk-add]").first.click(); mA.wait_for_timeout(200); m3=(mA.inner_text("#trmini span"),mA.inner_text("#trmini button")); mA.click("#trmini button"); mA.wait_for_timeout(1500)
      vis=mA.evaluate("(()=>{const r=document.querySelector('#trsend').getBoundingClientRect(),t=document.querySelector('#tabs').getBoundingClientRect();return r.top>0&&r.bottom<=t.top&&getComputedStyle(document.querySelector('#trmini')).visibility==='hidden'})()")
      ok("phone trade line: hidden, then the next step, then the offer", not m0 and m1[0]=="You give 0 and get 1" and m1[1].lower()=="pick yours" and m2=="1" and h2 and m3[0]=="You give 1 and get 1" and m3[1].lower()=="review offer" and vis and mA.locator("#trsend").is_enabled(), (m0,m1,m2,h2,m3,vis))
      mA.click("[data-tr-back]"); mA.fill("#trwho",hB[:4]); mA.wait_for_selector("#trusers .u-row"); shot(mA,"20_offer_find_player")
      trv(mA,"mine"); mA.click("[data-tr-new]"); mA.wait_for_selector("[data-pkr=lgive] [data-pk-add]"); mA.click("[data-pkr=lgive] [data-pk-add]"); shot(mA,"30_new_listing",True)
      tab(mA,"team"); mA.click("[data-tb=best]"); mA.wait_for_timeout(500); ok("best team: told to screen readers, nothing over the cards", "Best team from your cards" in mA.inner_text("#toast") and "sr" in mA.get_attribute("#toast","class").split(), mA.inner_text("#toast")); shot(mA,"44_my_team",True); mA.click("#acctbtn"); shot(mA,"23_account_menu_badge"); mA.click("[data-am=name]"); shot(mA,"43_change_name"); mA.keyboard.press("Escape")
      mB=mk(b,"B",390,844); load(mB,"#trade"); trv(mB,"offers"); mB.wait_for_selector("[data-tr-act=accept]"); shot(mB,"24_offers_incoming",True); mB.click("[data-tr-act=accept]"); mB.wait_for_selector("#confirmdlg[open]"); shot(mB,"25_confirm_swap"); mB.click("#confirmdlg [data-close]")
      trv(mB,"board"); mB.wait_for_selector(".deal"); shot(mB,"33_board_cant_take",True)
      mo=mk(b,"out",390,844,login=False); load(mo,"#cards",False); shot(mo,"01_signed_out_cards"); tab(mo,"packs"); shot(mo,"03_signed_out_packs",True); tab(mo,"team"); shot(mo,"04_signed_out_team"); tab(mo,"trade"); mo.wait_for_timeout(600); shot(mo,"05_signed_out_trade",True); mo.click("#acct [data-signin]"); shot(mo,"06_sign_in_dialog")
      mN=mk(b,"C",390,844); NAMES["C"]="nw"+sfx; mN=mk(b,"C",390,844); load(mN); shot(mN,"10_packs_new_account",True)
      # ---------- the claude.ai copy (not on the site) ----------
      html=open("index.html","rb").read()
      for (w,h) in ((1366,768),(390,844)):
          ctx=b.new_context(viewport={"width":w,"height":h}); pg=ctx.new_page(); calls=[]
          pg.on("console",lambda m:errs.append(f"offsite: {m.text}") if m.type=="error" else None); pg.on("pageerror",lambda e:errs.append(f"offsite PAGEERR {e}"))
          def handle(r):
              u=r.request.url
              if u.startswith("http://copy.example/index.html"): return r.fulfill(body=html,content_type="text/html")
              if u.startswith("http://copy.example/"):
                  try: return r.fulfill(body=open(u.replace("http://copy.example/","")[:200].split("?")[0],"rb").read())
                  except Exception: return r.fulfill(status=404,body="")
              if "8787" in u or "accounts.google" in u or "valcards.app" in u: calls.append(u)
              return r.fulfill(status=200,body="",content_type="text/css")
          pg.route("**/*",handle)
          pg.goto("http://copy.example/index.html#packs"); pg.wait_for_timeout(900)
          if w>1000:
              ok("off-site: message with link to valcards.app", pg.locator(".packs .gate.is-off a[href='https://valcards.app/']").count()==1 and "are on valcards.app" in pg.inner_text(".gate.is-off").lower())
              ok("off-site: no sign-in, chip links to site", pg.locator("[data-signin]").count()==0 and pg.locator("#acct a[href='https://valcards.app/']").count()==1)
          shot(pg,"50_not_on_site_packs",True)
          for t in ("trade","team"):
              pg.click(f"#tabs [data-tab={t}]"); pg.wait_for_timeout(300)
              if w>1000: ok(f"off-site: {t} shows the message", pg.locator("#main .gate.is-off").count()==1)
          shot(pg,"51_not_on_site_team")
          pg.click("#tabs [data-tab=cards]"); pg.wait_for_timeout(500); shot(pg,"52_not_on_site_cards")
          if w>1000: ok("off-site: no API or Google requests", calls==[], calls[:3])
    except Exception as e:
      import traceback; traceback.print_exc()
      for i,c in enumerate(b.contexts):
        for pg in c.pages: pg.screenshot(path=f"/tmp/fail_{i}.png"); print(i, pg.url, pg.viewport_size, pg.evaluate("[...document.querySelectorAll('.card')].filter(c=>c.getBoundingClientRect().width>400).map(c=>{let o=[],e=c;while(e&&e!==document.body){o.push(e.tagName+'.'+e.className+'#'+e.id+'['+getComputedStyle(e).width+']');e=e.parentNode}return o.join(' < ')})"), pg.evaluate("[document.querySelector('#trview')?.dataset.view, document.querySelectorAll('.deal').length, document.querySelector('#trview')?.innerHTML.slice(0,300)]"))
    finally:
      b.close()
print("\nconsole errors:",len(errs)); [print("  ",e) for e in errs[:20]]
bad=[n for n,c in results if not c]; print(f"{len(results)-len(bad)}/{len(results)} passed"); print("FAILED:",bad) if bad else None
