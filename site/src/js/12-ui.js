/* ==== Navigation, the call to action in the hero, the next event, best squad, the guide and the card viewer ==== */
const uiSafe = (name, fn) => { try { return fn(); } catch(e){ try { console.warn("ui: " + name, e); } catch(_){} } };

/* ---------- the bar gets its backing once the page has moved ---------- */
uiSafe("bar", () => {
  const bar = $("#bar"); if (!bar) return;
  const sync = () => bar.classList.toggle("at-top", window.scrollY < 10);
  requestAnimationFrame(sync); window.addEventListener("scroll", sync, {passive: true});
  $("#brandhome").addEventListener("click", e => {
    e.preventDefault();
    const q = $("#q"); if (q) q.value = ""; hideToast();
    Object.assign(state, {tab: "cards", view: "region", region: "All", tier: "all", q: "", page: 1});
    renderFilters(); render(); window.scrollTo({top: 0, behavior: reduce.matches ? "auto" : "smooth"});
  });
});

/* ---------- next event: dates come from the match lists on vlr.gg (schedule in the nightly data) ---------- */
uiSafe("next event", () => {
  const chip = $("#nextev"), txt = $("#nexttxt"); if (!chip || !txt) return;
  const day = s => { const p = String(s).split("-").map(Number); return new Date(p[0], p[1] - 1, p[2]); };
  const now = new Date(); now.setHours(0, 0, 0, 0);
  const list = (LIVE.schedule || []).map(e => ({name: e.name, a: day(e.start), b: day(e.end)})).filter(e => !isNaN(e.a) && !isNaN(e.b));
  const live = list.filter(e => e.a <= now && now <= e.b), next = list.filter(e => e.a > now).sort((x, y) => x.a - y.a)[0];
  if (live.length){
    chip.classList.add("is-live"); txt.innerHTML = "On now: <b>" + esc(live.length > 1 ? live[0].name + " +" + (live.length - 1) : live[0].name) + "</b>";
    chip.title = live.map(e => e.name).join(", ");
  } else if (next){
    const n = Math.round((next.a - now) / 864e5), when = shortDate(next.a);
    txt.innerHTML = esc(next.name) + " <b>" + (n === 1 ? "tomorrow" : n < 46 ? "in " + n + " days" : when) + "</b>";
    chip.title = next.name + " starts " + when + ". Ratings start moving with its first matches.";
  }
});

/* ---------- hero: one useful next step for whoever is looking ---------- */
function heroCTA(){
  const box = $("#herocta"); if (!box) return;
  let h = "";
  const btn = (attr, label) => `<button type="button" class="tbtn hot lg" ${attr}>${label}</button>`;
  if (!ON_SITE) h = `<a class="tbtn hot lg" href="${SITE_URL}" target="_blank" rel="noopener">Play on valcards.app</a><span>Packs, your club and trading are there. Every card is here to browse.</span>`;
  else if (acct.booting) h = "";
  else if (!signedIn()) h = btn("data-signin", "Get your free starter pack") + `<span>Sign in with Google for <b>10 cards</b>, with a PRIME and an event card in them.</span>`;
  else if (!starterDone()) h = btn("data-gopacks", "Open your starter pack") + `<span><b>10 cards</b>, with a PRIME and an event card in them.</span>`;
  else {
    const p = packsOf(), n = acct.me.trades ? acct.me.trades.incoming : 0;
    if (p.monthly.ready) h = btn("data-gopacks", "Open your monthly ICON") + `<span><b>2 ICON cards</b> and an MVP.</span>`;
    else if (p.weekly.ready) h = btn("data-gopacks", "Open your weekly special") + `<span><b>2 PRIME cards</b> of players you own, plus an MVP, CHAMP or WINNER.</span>`;
    else if (p.daily.ready) h = btn("data-gopacks", "Open today's pack") + `<span><b>3 cards</b>, unlocked by your picks.</span>`;
    else if (n) h = btn('data-am="offers"', n === 1 ? "See your trade offer" : `See ${n} trade offers`) + `<span>Waiting for your answer.</span>`;
    else if (!p.daily.opened){ const left = Math.max(1, p.daily.need - p.daily.picks); h = btn("data-gopicks", left === 1 ? "One more pick" : `Make ${left} picks`) + `<span>Then <b>today's pack</b> opens by itself.</span>`; }
    else h = btn('data-am="club"', "See your club") + `<span><b>${club_count()}</b> of ${COLLECT.length} cards so far.</span>`;
  }
  if (box.dataset.h !== h){ box.dataset.h = h; box.innerHTML = h; }
}
uiSafe("hero cta", () => {
  const baseSub = setSub; setSub = function(){ baseSub.apply(this, arguments); uiSafe("cta", heroCTA); };
  const baseAcct = renderAcct; renderAcct = function(){ baseAcct.apply(this, arguments); uiSafe("cta", heroCTA); };
  /* data-signin, data-gopacks and data-am are handled for the whole page; this one also scrolls to the picks */
  $("#herocta").addEventListener("click", e => {
    if (!e.target.closest("[data-gopicks]")) return;
    goTab("packs"); const p = $("#picks-slot"); if (p) p.scrollIntoView({block: "center", behavior: "instant"});
  });
});

/* ---------- before signing in: a finished squad on the My Team board, and the five sets on the Club page ---------- */
let demoSq = null;
/* the latest event winners that fill all five roles, with that org's head coach */
function demoSquad(){
  if (demoSq !== null) return demoSq;
  for (const e of EVS){
    const s = {name: e.name, slots: {}, igl: null, ev: e};
    e.cards.map(id => cardById.get(id)).filter(c => rated(c) && c.kind !== "icon" && c.team === e.winner).sort((a, b) => b.ovr - a.ovr)
      .forEach(c => { if (SLOTS.includes(c.pos) && !s.slots[c.pos]){ s.slots[c.pos] = c.id; s.full = c.team_full || c.team; if (c.igl) s.igl = c.pos; } });
    if (!SLOTS.every(k => s.slots[k])) continue;
    const co = COACHES.find(c => c.team === e.winner); if (co) s.slots.COACH = co.id;
    return demoSq = s;
  }
  return demoSq = false;
}
function demoTeamHTML(){
  const s = demoSquad(); if (!s) return "";
  const st = squadStats(s, true);
  return `<div class="ex-h"><h3>Example squad</h3><span>${esc(s.full)}'s ${esc(s.ev.name)} roster. Five teammates and their coach: the most chemistry a squad can have.</span></div>
    <div class="tb-body is-demo">
      <div class="form" id="form"><svg class="links" id="links" aria-hidden="true"></svg>${VIEWSLOTS.filter(k => s.slots[k]).map(k => `<div class="slot s-${k}" data-slot="${k}"><div class="s-lab"><b>${k}</b><span>Chem ${st.per[k] || 0}</span></div>${cardHTML(cardById.get(s.slots[k]))}</div>`).join("")}</div>
      <aside class="tb-sum">
        <div class="tb-rate"><b>${st.rating.toFixed(1)}</b><span>Team rating</span></div>
        <dl><dt>Average OVR</dt><dd>${st.avg.toFixed(1)}</dd><dt>Chemistry</dt><dd>${st.chem} of 45 <i>+${(st.chem / 5).toFixed(1)}</i></dd>${st.cap ? `<dt>Shotcaller</dt><dd>${esc(st.cap.ign)} <i>+1.0</i></dd>` : ""}${st.coach ? `<dt>Head coach</dt><dd>${esc(st.coach.ign)}</dd>` : ""}</dl>
        <p class="tb-how">Every pair links up: same team +3, same country +2, same region +1, at most 3 per pair. The coach links with each player the same way. Team rating = average OVR + chemistry ÷ 5, + 1 with an IGL on the squad. It tops out at 99.</p>
        <ul class="tb-key"><li class="l-team">Team</li><li class="l-nat">Country</li><li class="l-region">Region</li></ul>
      </aside>
    </div>`;
}
/* ---------- My Team: fill the board with the best squad the club can field ---------- */
/* Rating = average OVR + chemistry / 5 + 1 for a real IGL, so this weighs links as well as numbers. Starts from the highest OVRs and
   from every team, country and region core, then swaps single players in and out while the rating still goes up. */
function bestSquad(){
  const one = new Map();                                                  /* one card per player: his highest */
  PICK_POOL().filter(rated).sort((x, y) => y.ovr - x.ovr).forEach(c => { if (!one.has(c.pid)) one.set(c.pid, c); });
  const pool = [...one.values()].slice(0, 80), P = pool.length, n = Math.min(5, P); if (!P) return null;
  const coaches = COACH_POOL(), L = pool.map(x => pool.map(y => pairLink(x, y).score)), K = coaches.map(k => pool.map(y => pairLink(k, y).score));      /* links worked out once */
  const coachOf = f => { let b = -1, v = -1; for (let k = 0; k < K.length; k++){ let s = 0; for (const i of f) s += K[k][i]; if (s > v){ v = s; b = k; } } return {k: b, s: Math.max(0, v)}; };
  const score = f => {
    let ch = coachOf(f).s, o = 0, igl = 0;
    for (let a = 0; a < f.length; a++){ o += pool[f[a]].ovr; if (pool[f[a]].igl) igl = 1; for (let b = a + 1; b < f.length; b++) ch += L[f[a]][f[b]]; }
    return o / f.length + ch / 5 + igl + o / 1e4;                        /* the last term: higher OVRs win a tie */
  };
  const all = pool.map((_, i) => i), seeds = [all.slice(0, n)];
  const core = f => { const g = {}; all.forEach(i => { const k = f(pool[i]); if (k) (g[k] = g[k] || []).push(i); }); Object.values(g).filter(l => l.length > 1).sort((x, y) => y.length - x.length).slice(0, 10).forEach(l => seeds.push(l.concat(all.filter(i => !l.includes(i))).slice(0, n))); };
  core(c => c.team !== "FA" && c.team); core(c => c.nat); core(c => c.region);
  let best = seeds[0], bv = -1;
  seeds.forEach(s => {
    let cur = s.slice(), v = score(cur);
    for (let guard = 0; guard < 40; guard++){
      let at = -1, who = -1, bb = v;
      for (let i = 0; i < n; i++){ const keep = cur[i]; for (const c of all){ if (cur.includes(c)) continue; cur[i] = c; const t = score(cur); if (t > bb + 1e-9){ bb = t; at = i; who = c; } cur[i] = keep; } }
      if (at < 0) break;
      cur[at] = who; v = bb;
    }
    if (v > bv){ bv = v; best = cur; }
  });
  /* own role first, then whatever is left */
  const out = {slots: {}, igl: null}, left = best.map(i => pool[i]).sort((x, y) => y.ovr - x.ovr);
  SLOTS.forEach(k => { const i = left.findIndex(c => c.pos === k); if (i >= 0) out.slots[k] = left.splice(i, 1)[0].id; });
  SLOTS.forEach(k => { if (!out.slots[k] && left.length) out.slots[k] = left.shift().id; });
  const co = coaches[coachOf(best).k]; if (co) out.slots.COACH = co.id;
  out.igl = SLOTS.find(k => (cardById.get(out.slots[k]) || {}).igl) || null;
  return out;
}
uiSafe("best squad", () => main.addEventListener("click", e => {
  const b = e.target.closest('[data-tb="best"],[data-tb="codes"]'); if (!b) return;
  if (b.dataset.tb === "codes"){ const bar = b.closest(".tb-bar"), on = bar.classList.toggle("show-codes"); b.setAttribute("aria-expanded", on ? "true" : "false"); return; }
  const r = bestSquad(); if (!r){ toast("Your club has no rated players yet. Open a pack first."); return; }
  const s = squad(), same = JSON.stringify([s.slots, s.igl]) === JSON.stringify([r.slots, r.igl]);
  if (same){ toast("This is already the best squad in your club."); return; }
  s.slots = r.slots; s.igl = r.igl; teamChanged(`Best squad from your club: ${squadStats(s).rating.toFixed(1)}.`, true);
}));

const SETS_OUT = [
  ["season", "Season", "var(--b-diamond,#5fd0e8)", "Every pro's current card. It moves as matches are played.", "In starter and daily packs"],
  ["prime", "PRIME", "#3fd99a", "The same player in his best VCT year.", "Two in every weekly special"],
  ["event", "Event", "#ff4655", "MVP, CHAMP and WINNER cards: the rosters that won an international, 2021 to now.", "One in every starter and weekly pack"],
  ["icon", "ICON", "#e2bd5c", "The five best-rated players of every international.", "Two in every monthly pack"],
  ["coach", "Coaches", "#9aa4b0", "One head coach goes on your squad, for chemistry.", "One in every starter pack"]];
function setsHTML(){
  const all = COLLECT;
  return `<div class="ex-h"><h3>${all.length} cards to collect</h3><span>${signedIn() ? "Five sets. Your packs draw from all of them." : ON_SITE ? "Five sets. Browse them all now, own them once you sign in." : "Five sets. Browse them all here, own them on valcards.app."}</span></div><div class="sets">` + SETS_OUT.map(([k, name, col, text, where]) => {
    const list = all.filter(c => setOf(c) === k).sort((a, b) => (b.ovr || 0) - (a.ovr || 0) || (b.year || 0) - (a.year || 0) || a.ign.localeCompare(b.ign)), seen = new Set(), top = [];
    for (const c of list){ if (seen.has(c.pid) || (k === "event" && top.some(t => t.kind === c.kind))) continue; seen.add(c.pid); top.push(c); if (top.length === 3) break; }
    if (top.length < 3) return "";
    return `<article class="set" style="--sc:${col}"><div class="set-fan">${[top[1], top[2], top[0]].map(c => cardHTML(c)).join("")}</div><h3>${name}<i>${list.length}</i></h3><p>${text}</p><p class="set-in">${where}</p><button type="button" class="tbtn" data-setgo="${k}">Browse</button></article>`;
  }).join("") + "</div>";
}
uiSafe("set links", () => main.addEventListener("click", e => {
  const b = e.target.closest("[data-setgo]"); if (!b) return;
  const k = b.dataset.setgo;
  state.q = ""; const q = $("#q"); if (q) q.value = "";
  if (k === "event" || k === "icon"){ if (k === "icon"){ const y = EVS.find(x => x.cards.some(id => (cardById.get(id) || {}).kind === "icon")); if (y) state.year = String(y.year); } goTab("events"); }
  else { state.view = "region"; state.region = "All"; state.tier = k === "season" ? "all" : k; goTab("cards"); const s = $("#main .sec"); if (s) toTop(s); }
}));

/* ---------- how ratings work: a sheet, not a block that pushes the cards down ---------- */
uiSafe("how", () => {
  const d = $("#how"); if (!d) return;
  const TIER_WORD = {emerald: "Radiant", diamond: "Diamond", gold: "Gold", silver: "Silver", bronze: "Bronze"};
  function facts(){            /* counted from the cards on the site */
    const o = RATED.map(c => c.ovr), avg = o.reduce((a, b) => a + b, 0) / o.length, share = o.filter(x => Math.abs(x - avg) <= 8).length / o.length;
    $("#howavg").innerHTML = `The average pro is a <b>${Math.round(avg)}</b>. About ${Math.round(share * 20) * 5}% of them are within 8 points of that.`;
    $("#howtiers").innerHTML = Object.keys(TIER_WORD).filter(t => t !== "bronze" || tierCards(t).length).map(t => { const n = tierCards(t).length; return `<li class="t-${t}"><b>${TIER_NAME[t]}</b><span>${TIER_WORD[t]}</span><i>${n || "none yet"}</i></li>`; }).join("");
  }
  document.addEventListener("click", e => { const b = e.target.closest("[data-how]"); if (b){ facts(); d.showModal(); d.focus({preventScroll: true}); $(".p-scroll", d).scrollTop = 0; } });
  $("#howclose").addEventListener("click", () => d.close());
  d.addEventListener("click", e => { if (e.target === d) d.close(); });
});

/* ---------- card viewer: side by side on wide screens, previous / next, swipe, a link per card ---------- */
const wideView = window.matchMedia("(min-width:1060px) and (min-height:540px)");
const viewer = {list: [], i: -1};
/* the cards around the one that was pressed, in page order (elements), or a coach's squad (card ids) */
const viewerCard = x => x && cardById.get(typeof x === "string" ? x : x.dataset.id) || null;
function viewerList(from){
  const box = from && from.closest ? from.closest("#main, #herocards") : null; if (!box) return [];
  return $$(box.id === "herocards" ? ".hcard[data-id]" : ".card[data-id]", box).filter(el => !el.closest(".picks, .pk-tile, .mc") && cardById.has(el.dataset.id));
}
function viewerSync(){
  const p = $("#dprev"), n = $("#dnext"), many = viewer.list.length > 1 && viewer.i >= 0;
  p.hidden = n.hidden = !many;
  p.disabled = viewer.i <= 0; n.disabled = viewer.i >= viewer.list.length - 1;
  $("#dpos").textContent = many ? `${viewer.i + 1} of ${viewer.list.length}` : "";
  /* the neighbours' photos, so the next card is not empty for a moment */
  [viewer.i - 1, viewer.i + 1].forEach(k => { const c = viewerCard(viewer.list[k]), u = c && sharedOf(pkey(c)); if (u) preload(u); });
}
/* move to a neighbour. dir: -1 / 1. Returns false at either end */
function viewerStep(dir){
  const k = viewer.i + dir, el = viewer.list[k]; if (!el) return false;
  const c = viewerCard(el); if (!c) return false;
  viewer.i = k;
  if (el.nodeType){                           /* keep the grid behind in step, so closing lands on the card you ended on */
    const r = el.getBoundingClientRect();
    if (r.top < 0 || r.bottom > window.innerHeight) el.scrollIntoView({block: "center", behavior: "instant"});
  }
  openCard(c, el.nodeType ? el.querySelector(".face") || el : opener);
  viewerSync();
  return true;
}
const cardLink = c => SITE_URL + "#card-" + encodeURIComponent(c.id);
uiSafe("viewer", () => {
  const dlgEl = $("#dlg"), stage = $(".stage", dlgEl);
  const base = openCard;
  openCard = function(c, from){
    const stepping = dlgEl.open;
    const r = base.apply(this, arguments);
    if (!dlgEl.open || dlgCard !== c) return r;
    if (!stepping){ viewer.list = viewerList(from); viewer.i = viewer.list.findIndex(el => el === from || (from && el.contains(from))); viewerSync(); if (viewer.opened) viewer.opened(); }
    try { history.replaceState(null, "", "#card-" + encodeURIComponent(c.id)); } catch(e){}
    return r;
  };
  dlgEl.addEventListener("close", () => {
    viewer.list = []; viewer.i = -1;
    try { if (/^#card-/.test(location.hash)) history.replaceState(null, "", location.pathname + location.search); } catch(e){}
    syncHash();
  });
  /* once a flip is over the card lies flat again (.is-rest); it goes back into 3D just before the next one */
  const baseBack = setBack; let restT = 0;
  setBack = function(on){
    clearTimeout(restT);
    if (flipper.classList.contains("is-rest")){
      const t = flipper.style.transition; flipper.style.transition = "none"; flipper.classList.remove("is-rest"); void flipper.offsetWidth; flipper.style.transition = t;
      if (t !== "none") void flipper.offsetWidth;
    }
    baseBack(on);
    restT = setTimeout(() => flipper.classList.add("is-rest"), reduce.matches || flipper.style.transition === "none" ? 30 : 740);
  };
  const relayout = () => { if (dlgEl.open) setBack(flipper.classList.contains("is-back")); };
  if (wideView.addEventListener) wideView.addEventListener("change", relayout); else if (wideView.addListener) wideView.addListener(relayout);
  $("#dprev").addEventListener("click", () => slide(-1));
  $("#dnext").addEventListener("click", () => slide(1));
  dlgEl.addEventListener("keydown", e => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    if (e.altKey || e.ctrlKey || e.metaKey || /^(input|select|textarea)$/i.test(e.target.tagName)) return;
    e.preventDefault(); slide(e.key === "ArrowLeft" ? -1 : 1);
  });
  /* the new card slides in from the side you are heading to */
  let sliding = null;
  function slide(dir, fromX){
    if (!viewerStep(dir)) return false;
    if (reduce.matches || !stage.animate) return true;
    const mf = $("#mf"), mb = $("#mb"), ease = "cubic-bezier(.16,1,.3,1)";
    if (sliding) sliding.cancel();
    const mover = wideView.matches ? mf : stage;
    sliding = mover.animate([{transform: `translateX(${dir * (fromX || 90)}px) rotate(${dir * 2.2}deg)`, opacity: 0}, {transform: "none", opacity: 1}], {duration: fromX ? 300 : 340, easing: ease});
    if (wideView.matches) mb.animate([{transform: `translateX(${dir * 26}px)`, opacity: 0}, {transform: "none", opacity: 1}], {duration: 300, delay: 60, easing: ease, fill: "backwards"});
    return true;
  }
  /* phones: drag the card sideways. It follows the finger, then either flies off or springs back */
  let drag = null, justDragged = 0;
  stage.addEventListener("pointerdown", e => {
    if (e.pointerType === "mouse" || viewer.list.length < 2 || viewer.i < 0) return;
    const sc = e.target.closest(".b-scroll"); if (sc && sc.scrollWidth > sc.clientWidth + 2) return;      /* the stats table scrolls sideways itself */
    drag = {id: e.pointerId, x: e.clientX, y: e.clientY, dx: 0, on: false, t: performance.now()};
  });
  stage.addEventListener("pointermove", e => {
    if (!drag || e.pointerId !== drag.id) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.on){
      if (Math.abs(dx) < 10 && Math.abs(dy) < 10) return;
      if (Math.abs(dx) < Math.abs(dy) * 1.2){ drag = null; return; }
      drag.on = true; try { stage.setPointerCapture(e.pointerId); } catch(_){}
    }
    const end = (dx > 0 && viewer.i <= 0) || (dx < 0 && viewer.i >= viewer.list.length - 1);
    drag.dx = end ? dx * .28 : dx;
    if (!reduce.matches) stage.style.transform = `translateX(${drag.dx.toFixed(1)}px) rotate(${(drag.dx * .018).toFixed(2)}deg)`;
  });
  const drop = e => {
    if (!drag || (e && e.pointerId !== drag.id)) return;
    const d = drag; drag = null; if (!d.on) return;
    justDragged = performance.now();
    const dir = d.dx < 0 ? 1 : -1, fast = Math.abs(d.dx) / Math.max(1, performance.now() - d.t) > .45;
    const go = e && e.type === "pointerup" && viewer.list[viewer.i + dir] && (Math.abs(d.dx) > 84 || (fast && Math.abs(d.dx) > 26));
    const from = stage.style.transform; stage.style.transform = "";
    if (reduce.matches || !stage.animate){ if (go) viewerStep(dir); return; }
    if (go){
      const out = stage.animate([{transform: from, opacity: 1}, {transform: `translateX(${-dir * window.innerWidth}px) rotate(${-dir * 9}deg)`, opacity: .3}], {duration: 170, easing: "ease-in"});
      let done = false; const next = () => { if (done) return; done = true; if (dlgEl.open) slide(dir, 150); };
      out.finished.then(next, next); setTimeout(next, 260);
    } else stage.animate([{transform: from}, {transform: "none"}], {duration: 320, easing: "cubic-bezier(.34,1.45,.64,1)"});
  };
  stage.addEventListener("pointerup", drop); stage.addEventListener("pointercancel", drop);
  const nudge = () => {
    if (wideView.matches || reduce.matches || viewer.list.length < 2 || !window.matchMedia("(pointer:coarse)").matches || !stage.animate) return;
    try { if (localStorage.getItem("vctcards.swiped")) return; localStorage.setItem("vctcards.swiped", "1"); } catch(e){ return; }
    const d = viewer.i < viewer.list.length - 1 ? -1 : 1;
    stage.animate([{transform: "none"}, {transform: `translateX(${d * 34}px) rotate(${d * .8}deg)`, offset: .38, easing: "cubic-bezier(.5,0,.3,1)"}, {transform: "none"}], {duration: 720, delay: 620, easing: "ease-out"});
  };
  viewer.opened = nudge;
  /* a drag is not a tap: do not flip the card at the end of it */
  stage.addEventListener("click", e => { if (performance.now() - justDragged < 350){ e.stopPropagation(); e.preventDefault(); } }, true);

  /* share: the phone's own sheet where there is one, else the link goes to the clipboard */
  $("#dshare").addEventListener("click", async () => {
    const c = dlgCard; if (!c) return;
    const url = cardLink(c), text = `${c.ign}, ${c.ovr} ${c.pos || ""}`.trim() + " on VALCARDS";
    if (navigator.share && window.matchMedia("(pointer:coarse)").matches){
      try { await navigator.share({title: text, url}); return; } catch(e){ if (e && e.name === "AbortError") return; }
    }
    let ok = false;
    try { await navigator.clipboard.writeText(url); ok = true; } catch(e){
      const t = document.createElement("textarea"); t.value = url; t.style.cssText = "position:fixed;opacity:0"; dlgEl.appendChild(t); t.select();
      try { ok = document.execCommand("copy"); } catch(_){} t.remove();
    }
    toast(ok ? `Link to ${c.ign}'s card copied.` : url);
  });
});
/* a card link opens that card on top of the list */
const cardWanted = (() => { try { const m = /^#card-(.+)$/.exec(location.hash); return m ? decodeURIComponent(m[1]) : ""; } catch(e){ return ""; } })();
function openWanted(id){ const c = id && cardById.get(id); if (c) openCard(c, null); }
if (cardWanted) setTimeout(() => uiSafe("card link", () => openWanted(cardWanted)), 0);
window.addEventListener("hashchange", () => uiSafe("card link", () => { const m = /^#card-(.+)$/.exec(location.hash); if (m && !(dlgCard && dlgCard.id === decodeURIComponent(m[1]))) openWanted(decodeURIComponent(m[1])); }));

/* an accepted swap: the cards change sides before the list reloads (the motion layer fills this in) */
let swapFx = async () => {};

/* the numbers behind the cards: fetched when the page has settled, so the first card opens with them in place */
window.addEventListener("load", () => setTimeout(() => (window.requestIdleCallback || (f => setTimeout(f, 600)))(() => loadDetails().catch(() => {})), 900));
