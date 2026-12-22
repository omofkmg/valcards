/* ---------- rarity ---------- */
const RARITY = ["coach", "bronze", "silver", "gold", "diamond", "emerald", "prime", "masters", "champions", "icon", "mvp"];
const rarityOf = c => c.coach ? "coach" : c.kind === "prime" ? "prime" : c._sp ? c.kind : c.tier;
const rrank = c => RARITY.indexOf(rarityOf(c));
const rnd = n => Math.floor(Math.random() * n);
const raritySort = (a, b) => rrank(b) - rrank(a) || (b.ovr || 0) - (a.ovr || 0) || a.ign.localeCompare(b.ign);

/* ---------- when each pack is ready ---------- */
const PICKS_NEEDED = 5, PICKS_MAX = 15;
function syncPackDot(){
  const p = packsOf(), d = $("#packdot");
  const any = !ON_SITE ? false : !p ? !acct.booting : p.starter.ready || p.daily.ready || p.weekly.ready || p.monthly.ready || (!p.daily.opened && p.daily.picks < p.daily.need);
  if (d) d.hidden = !any;
  syncTradeBadges();
}
function untilText(ms){
  const s = Math.max(0, Math.ceil(ms / 1000)), d = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), m = Math.floor(s % 3600 / 60);
  return d ? `${d} ${d === 1 ? "day" : "days"} ${h}h` : h ? `${h}h ${m}m` : m ? `${m}m ${pad2(s % 60)}s` : `${s}s`;
}
const cdHTML = next => `<b class="cd" data-until="${+next}">${esc(untilText(next - srvNow()))}</b>`;
const cdBar = (next, span) => `<span class="pk-cdm" aria-hidden="true"><i data-bar="${+next}" data-span="${+span}" style="width:${Math.max(0, Math.min(100, 100 - (next - srvNow()) / span * 100)).toFixed(1)}%"></i></span>`;
let cdDue = 0;
setInterval(() => {
  const els = $$("[data-until]"); if (!els.length) return;
  const now = srvNow(); let over = false;
  els.forEach(el => { const left = +el.dataset.until - now; el.textContent = untilText(left); if (left <= 0) over = true; });
  $$("[data-bar]").forEach(el => { el.style.width = Math.max(0, Math.min(100, 100 - (+el.dataset.bar - now) / +el.dataset.span * 100)).toFixed(1) + "%"; });
  if (over && Date.now() > cdDue){ cdDue = Date.now() + 5000; refreshMe().then(() => { if (state.tab === "packs") render(); }); }   /* a timer ran out: ask the server, which decides */
}, 1000);

/* ---------- opening ---------- */
const staticCard = c => `<article class="card${c.coach ? " is-coach" : ""}" inert data-id="${esc(c.id)}">${faceHTML(c, false)}</article>`;
function clipOf(c){
  if (!c._sp && c.kind !== "prime") return null;
  /* only the player's own highlight from that tournament; no event fallback */
  const k = c.clip;
  return k && k.yt && k.end > k.start ? {yt: String(k.yt), start: k.start || 0, end: k.end} : null;
}
function packLog(){ const l = signedIn() ? lsJSON(LOG_KEY + myId()) : null; return Array.isArray(l) ? l : []; }
let packBusy = false;
async function openPack(kind, auto){
  if (packBusy || !PACK_META[kind]) return;
  if (!signedIn()){ openSignIn(); return; }
  packBusy = true;
  $$(`[data-open-pack="${kind}"]`).forEach(b => { b.disabled = true; b.textContent = "Opening…"; });
  let d;
  try { d = await api("/packs/open", {body: {kind}}); }
  catch(e){
    packBusy = false;
    if (e.data && e.data.me) setMe(e.data.me); else if (e.status === 409) await refreshMe();
    toast(errText(e)); if (acct.token) render();
    return;
  }
  setMe(d.me);
  const res = (d.cards || []).map(x => ({c: byId(x.id), dupe: !!x.dupe})).filter(x => x.c).sort((a, b) => rrank(a.c) - rrank(b.c) || (a.c.ovr || 0) - (b.c.ovr || 0));
  const log = packLog(); log.unshift({t: Date.now(), k: kind, ids: res.map(x => x.c.id)}); lsSet(LOG_KEY + myId(), JSON.stringify(log.slice(0, 30)));
  if (state.tab === "packs") render();   /* the tiles behind the animation already show the new state */
  try { if (res.length) await showPack(kind, res, auto); else toast("That pack had no cards this site knows. Reload the page."); } catch(e){}
  packBusy = false; syncPackDot(); render();
}
function showPack(kind, res, auto){
  const meta = PACK_META[kind];
  const cards = res.map(({c, dupe}) => ({
    html: staticCard(c), rarity: rarityOf(c), special: !!(c._sp || c.kind === "prime"), ign: c.ign, team: c.team, teamFull: c.team_full || "",
    pos: c.coach ? "COACH" : c.pos, ovr: c.coach ? "" : c.ovr, label: c.coach ? "Head coach" : kindOf(c),
    flagHTML: c.nat ? flag(c.nat) : "", logoHTML: logoImg(c.team, "lg"), dupe, clip: clipOf(c)
  }));
  if (window.PackFX && typeof window.PackFX.open === "function"){
    const p = window.PackFX.open({pack: Object.assign({kind}, meta), cards, clips: ON_SITE});
    /* the daily pack that a fifth pick unlocked tears itself open: no button to press */
    if (auto) setTimeout(() => { const b = $("dialog.pfx-dlg .pfx-adv.pfx-go"); if (b) b.click(); }, reduce.matches ? 300 : 900);
    return p;
  }
  return simplePack(meta, res);
}
/* fallback when the animation module is missing: the pulled cards in a plain dialog */
function simplePack(meta, res){
  return new Promise(resolve => {
    const d = document.createElement("dialog"); d.className = "dlg pkd";
    d.innerHTML = `<div class="pkd-box"><h2>${esc(meta.title)}</h2><div class="pkd-grid">${res.map(({c, dupe}) => `<div class="pkd-c${dupe ? " dupe" : ""}">${staticCard(c)}</div>`).join("")}</div><button type="button" class="tbtn" data-done>Done</button></div>`;
    document.body.appendChild(d);
    const done = () => { try { d.close(); } catch(e){} };
    d.addEventListener("close", () => { d.remove(); resolve(); });
    d.querySelector("[data-done]").addEventListener("click", done);
    d.showModal(); d.querySelector("[data-done]").focus();
  });
}

/* ---------- daily picks: the better of two players in the same role ---------- */
const PICKABLE = RATED.filter(c => c.team !== "FA" && !c.provisional);
let pair = null, pickLock = false;
function pickStore(){ const s = lsJSON(PICKS_KEY); return s && s.day === today() && Array.isArray(s.pairs) ? s : {day: today(), n: 0, pairs: []}; }
const picksMade = () => signedIn() ? acct.me.packs.daily.picks : pickStore().n;
function newPair(){
  const done = new Set(pickStore().pairs);
  for (let tries = 0; tries < 60; tries++){
    const a = PICKABLE[rnd(PICKABLE.length)];
    if (!a) return null;
    let pool = PICKABLE.filter(b => b.pos === a.pos && b.pid !== a.pid && Math.abs(b.ovr - a.ovr) <= 4 && !done.has([a.pid, b.pid].sort().join("|")));
    if (!pool.length) pool = PICKABLE.filter(b => b.pos === a.pos && b.pid !== a.pid && Math.abs(b.ovr - a.ovr) <= 8 && !done.has([a.pid, b.pid].sort().join("|")));
    if (!pool.length) continue;
    const b = pool[rnd(pool.length)];
    return Math.random() < .5 ? [a, b] : [b, a];
  }
  return null;
}
const blindCard = c => `<article class="card blind" inert data-id="${esc(c.id)}">${faceHTML(Object.assign({}, c, {tier: "pick", label: "", titles: [], igl: false, rookie: false, provisional: false, rumored: false, moved_from: null}), false)}</article>`;
const POS_NAME = {DUEL: "duelists", INIT: "initiators", CTRL: "controllers", SENTI: "sentinels", FLEX: "flex players"};
function picksHTML(){
  const p = packsOf(), n = picksMade(), need = Math.max(0, PICKS_NEEDED - n);
  if (!pair) pair = newPair();
  const dots = p ? `<div class="pk-dots" role="img" aria-label="${Math.min(n, PICKS_NEEDED)} of ${PICKS_NEEDED} picks">${Array.from({length: PICKS_NEEDED}, (_, i) => `<i class="${i < n ? "on" : ""}"></i>`).join("")}</div>` : "";
  if (n >= PICKS_MAX || !pair) return `<div class="picks done">${dots}<p>That's all the picks for today. Thanks: they count toward the fan rating.</p></div>`;
  const [a, b] = pair;
  const line = !p ? "Your pick feeds the fan rating, which can move a player's OVR. Sign in and five picks a day also open a daily pack."
    : !starterDone() ? "Picks count now. Open your starter pack to start earning daily packs."
    : p.daily.opened ? "Today's pack is open. Extra picks still count toward the fan rating."
    : need ? `${need} more ${need === 1 ? "pick" : "picks"} and today's pack opens by itself.`
    : "Daily pack unlocked. Extra picks still count toward the fan rating.";
  return `<div class="picks" id="picks">
    <div class="pk-head">${dots}
      <h3>Who's better? <span>Tap one. Two ${esc(POS_NAME[a.pos] || "players")}, ratings hidden</span></h3>
      <p>${esc(line)}</p></div>
    <div class="pk-pair">
      <div class="pk-choice" data-pick="0"><button type="button" class="open" aria-label="Pick ${esc(a.ign)}, ${esc(a.team_full)}"></button>${blindCard(a)}<span class="pk-who" aria-hidden="true"><b>${esc(a.ign)}</b>${esc(a.team_full)}</span></div>
      <span class="pk-vs" aria-hidden="true">VS</span>
      <div class="pk-choice" data-pick="1"><button type="button" class="open" aria-label="Pick ${esc(b.ign)}, ${esc(b.team_full)}"></button>${blindCard(b)}<span class="pk-who" aria-hidden="true"><b>${esc(b.ign)}</b>${esc(b.team_full)}</span></div>
    </div>
    <div class="pk-foot"><button type="button" class="tbtn" data-skip>Skip this pair</button>${p && p.daily.ready ? `<button type="button" class="tbtn hot" data-open-pack="daily">Open daily pack</button>` : !p ? `<button type="button" class="tbtn hot" data-signin>Sign in for daily packs</button>` : ""}</div>
  </div>`;
}
function sendVote(w, l){
  if (!API || !ON_SITE) return Promise.resolve(null);
  const body = {w: String(w.pid), l: String(l.pid), pos: w.pos, day: today(), v: String(LIVE.updated || LIVE.as_of || "")};
  if (!acct.token) body.cid = CID;
  return api("/vote", {body, keepalive: true});
}
async function choose(i){
  if (pickLock || !pair) return;
  pickLock = true;
  const w = pair[i], l = pair[1 - i], was = !!(packsOf() && packsOf().daily.ready);
  const box = $("#picks");
  if (box){ const bs = $$(".pk-choice", box); bs[i].classList.add("won"); bs[1 - i].classList.add("lost"); }
  const s = pickStore(); s.pairs.push([w.pid, l.pid].sort().join("|")); s.pairs = s.pairs.slice(-60);
  let res = null, err = null;
  try { [res] = await Promise.all([sendVote(w, l), wait(reduce.matches ? 60 : 420)]); } catch(e){ err = e; }
  if (!err && !signedIn()) s.n = Math.min(PICKS_MAX, (s.n || 0) + 1);
  lsSet(PICKS_KEY, JSON.stringify(s));
  if (res && res.me && acct.token) setMe(res.me);
  pickLock = false; pair = null; syncPackDot();
  if (err){ toast(err.message === "limit" ? "That's the pick limit for today." : err.message === "sign in" ? ERR["sign in"] : "That pick didn't save. " + ERR.network); }
  const p = packsOf(), unlocked = !!(p && p.daily.ready && !was);
  if (state.tab === "packs"){
    const slot = $("#picks-slot"); if (slot) slot.innerHTML = picksHTML();
    refreshTiles(); setSub();
    if (!unlocked){ const nb = $("#picks .open"); if (nb) nb.focus({preventScroll: true}); }
  }
  if (unlocked){ toast("Five picks. Here's your daily pack."); openPack("daily", true); }
}

/* ---------- Packs tab ---------- */
/* one .pk-tile per pack; data-state: ready | wait | progress | opened | locked */
const PACK_FACT = {
  starter: "10 cards: a PRIME, an event card, a head coach and seven more.",
  daily: "3 cards after five picks.",
  weekly: "2 PRIME cards of players you own, plus an MVP, CHAMP or WINNER.",
  monthly: "2 ICON cards and an MVP."
};
const PACK_EVERY = {starter: "Free with sign-in", daily: "Every day", weekly: "Every 7 days", monthly: "Every 30 days"};
function tileHTML(kind){
  const p = packsOf(), meta = PACK_META[kind];
  let st = "locked", tag = "Locked", body = `<p>${PACK_FACT[kind]}</p>`, btn = "", ready = false;
  const open = `<button type="button" class="tbtn hot" data-open-pack="${kind}">Open</button>`;
  const day = t => { const d = new Date(t); return DAYS[d.getDay()] + ", " + shortDate(d); };
  const timer = (lead, t, span, note) => `<p class="pk-next"><span>${lead} </span>${cdHTML(t)}</p>${cdBar(t, span)}<span class="pk-when">${note}</span>`;
  if (!p){ tag = PACK_EVERY[kind]; }
  else if (kind === "starter"){
    ready = p.starter.ready;
    if (ready){ st = "ready"; tag = "Ready, free"; btn = open; }
    else { st = "opened"; tag = "Opened"; body = `<p>Opened.</p>`; }
  }
  else if (!starterDone()){ tag = "After the starter"; }
  else if (kind === "daily"){
    const d = p.daily, n = Math.min(d.picks, d.need); ready = d.ready;
    if (d.opened){ st = "opened"; tag = "Opened"; body = timer("Opened today. Next one in", d.next, DAY_MS, "New pack at your midnight"); }
    else if (ready){ st = "ready"; tag = "Ready"; body = `<p>3 cards. Your five picks are in.</p>`; btn = open; }
    else {
      st = "progress"; tag = "In progress";
      body = `<p class="pk-prog"><b>${n} of ${d.need}</b> picks</p><div class="pk-pips" aria-hidden="true">${Array.from({length: d.need}, (_, i) => `<i${i < n ? ' class="on"' : ""}></i>`).join("")}</div><span class="pk-when">Opens by itself after pick ${d.need}</span>`;
      btn = `<button type="button" class="tbtn" data-goto-picks>Make your picks</button>`;
    }
  } else {
    const t = p[kind], week = kind === "weekly"; ready = t.ready;
    if (ready){ st = "ready"; tag = "Ready"; btn = open; }
    else { st = "wait"; tag = "Opened"; body = timer("Next one in", t.next, week ? WEEK_MS : MONTH_MS, `Opens ${day(t.next)}, ${week ? "7" : "30"} days after your last one`); }
  }
  return `<div class="pk-tile${ready ? " ready" : ""}${p ? "" : " is-locked"}" data-tile="${kind}" data-state="${st}">${PACK_ART(kind)}<div class="pk-body"><span class="pk-tag">${esc(tag)}</span><h3>${esc(meta.title)}</h3>${body}${btn}</div></div>`;
}
function refreshTiles(){ $$(".pk-tile[data-tile]").forEach(t => { t.outerHTML = tileHTML(t.dataset.tile); }); }
const KIND_NAME = {starter: "Starter pack", daily: "Daily pack", weekly: "Weekly special", monthly: "Monthly ICON"};
function oddsHTML(){
  return `<details class="odds"><summary>What's in each pack</summary><div class="odds-b">
      <p><b>Starter</b> (once, when you first sign in): one event card (WINNER 60%, CHAMP 30%, MVP 10%); one player's season card together with his PRIME (70–79 45%, 80–89 40%, 90+ 15%); six season cards; a head coach.</p>
      <p><b>Daily</b> (3 cards, after ${PICKS_NEEDED} picks; resets at your midnight): each card is a season card 85%, a PRIME 8%, a head coach 5%, an MVP, CHAMP or WINNER 2%. Season cards: 50–59 16%, 60–69 30%, 70–79 33%, 80–89 16%, 90+ 5%. It opens by itself after your fifth pick.</p>
      <p><b>Weekly special</b> (every 7 days after you open one): 2 PRIME cards and 1 MVP, CHAMP or WINNER (WINNER 55%, CHAMP 30%, MVP 15%).</p>
      <p><b>Monthly ICON</b> (every 30 days after you open one): 2 ICON cards and 1 MVP.</p>
      <p>A PRIME only drops for a player whose season card is already in your club; if you have none to upgrade, you get a season card instead. Cards you don't own come first; you only get a duplicate once a pool is used up. Free agents turn up less often. Duplicates are yours to trade.</p>
      <p>You need to sign in to open packs. Packs are rolled on the server, and your club is saved to your Google account, so it's the same on every device.</p>
      <p><b>Picks</b> show two players of the same role with ratings hidden. Every pick feeds a fan rating that can move a player's OVR by up to 3. Picks work without an account; only signed-in picks count toward the daily pack.</p>
    </div></details>`;
}
function packGateHTML(){
  if (acct.booting) return `<div class="pk-gate"><p class="tr-wait" role="status">Loading your account…</p></div>`;
  return `<div class="pk-gate"><span class="pk-kick">Free starter pack</span><b>Sign in to open packs</b>
    <span class="pk-gate-t">Your first sign-in comes with a starter pack of 10 cards. Your club is saved to your Google account, so it is the same on every device.</span>
    <button type="button" class="tbtn hot lg" data-signin>Sign in with Google</button></div>`;
}
function packShelfHTML(){
  const p = packsOf();
  const kinds = starterDone() ? ["daily", "weekly", "monthly"] : ["starter", "daily", "weekly", "monthly"];
  return `<div class="pk-shelf pk-n${kinds.length}${p ? "" : ON_SITE ? " is-out" : " is-off"}"><div class="pk-scene">${p || !ON_SITE ? "" : packGateHTML()}<div class="pk-grid">${kinds.map(tileHTML).join("")}</div></div></div>`;
}
function packsHTML(){
  if (!ON_SITE) return `<section class="sec packs"><h2>Packs<small>On valcards.app</small></h2>${offsiteHTML()}${packShelfHTML()}${oddsHTML()}</section>`;
  const p = packsOf();
  const log = packLog().slice(0, 8).map(x => {
    const d = new Date(x.t), cs = (x.ids || []).map(byId).filter(Boolean).sort((a, b) => rrank(b) - rrank(a));
    return `<li><b>${esc(KIND_NAME[x.k] || x.k)}</b><span>${shortDate(d)}</span><span class="pl-cards">${cs.map(c => `<i class="r-${esc(rarityOf(c))}">${esc(c.ign)}${c.coach ? "" : " " + esc(c.ovr)}</i>`).join("")}</span></li>`;
  }).join("");
  return `<section class="sec packs"><h2>Packs<small>${!p ? "Sign in to open them" : starterDone() ? "Every card you pull joins your club" : "Start with your free starter pack"}</small></h2>
    ${packShelfHTML()}
    <div id="picks-slot">${picksHTML()}</div>
    ${oddsHTML()}
    ${log ? `<div class="pk-log"><h3>Recent packs on this device</h3><ul>${log}</ul></div>` : ""}
  </section>`;
}
function afterPacks(){ syncPackDot(); }
function clubHTML(){
  if (!signedIn()) return `<section class="sec club"><h2>Your club<small>${ON_SITE ? "The cards you own" : "On valcards.app"}</small></h2>${gateHTML("Sign in to start your club", "Your club is every card you own. It's saved to your Google account, so it's the same on your phone and your computer.")}${setsHTML()}</section>`;
  const all = COLLECT, own = all.filter(c => owns(c.id));
  const SETS = [["all", "All"], ["season", "Season"], ["prime", "PRIME"], ["event", "Event"], ["icon", "ICON"], ["coach", "Coaches"], ["dupes", "Duplicates"]];
  const of = (list, k) => list.filter(c => k === "all" || (k === "dupes" ? ownedN(c.id) > 1 : setOf(c) === k));
  let cs = of(own, state.club);
  if (state.q) cs = cs.filter(c => c._q.indexOf(state.q) >= 0);
  cs.sort(raritySort);
  const pages = Math.max(1, Math.ceil(cs.length / PER_CARDS)); state.page = Math.min(Math.max(1, state.page), pages);
  const pg = pagerHTML(pages), page = cs.slice((state.page - 1) * PER_CARDS, state.page * PER_CARDS);
  const pctOwn = all.length ? Math.round(own.length / all.length * 1000) / 10 : 0;
  return `<section class="sec club"><h2>Your club<small>${own.length} of ${all.length} cards (${pctOwn}%)</small></h2>
    <div class="cl-meter" aria-hidden="true"><i style="width:${Math.min(100, pctOwn)}%"></i></div>
    <div class="cl-bar"><div class="seg" role="group" aria-label="Card set">${SETS.map(([k, lab]) => `<button type="button" data-club="${k}" aria-pressed="${state.club === k}">${esc(lab)}<i>${k === "dupes" ? of(own, k).length : of(own, k).length + "/" + of(all, k).length}</i></button>`).join("")}</div></div>
    ${cs.length ? pg + `<div class="grid">${page.map(c => `<div class="cl-c"${ownedN(c.id) > 1 ? ` data-n="×${ownedN(c.id)}"` : ""}>${cardHTML(c)}</div>`).join("")}</div>` + pagerEnd(pg)
      : !own.length ? `<div class="none"><b>Your club is empty</b><span>${starterDone() ? "Open a pack and its cards land here." : "Your free starter pack has 10 cards in it."}</span><button type="button" class="tbtn hot lg" data-gopacks>${starterDone() ? "Go to packs" : "Open your starter pack"}</button></div>${setsHTML()}`
      : `<div class="none"><b>${state.q ? "No cards match" : state.club === "dupes" ? "No duplicates yet" : "None of these yet"}</b><span>${state.q ? "Nothing in your club by that name." : state.club === "dupes" ? "Spare copies show up here, ready to trade." : "Open packs or trade for them."}</span>${state.q ? `<button type="button" class="tbtn" data-clearq>Clear search</button>` : ""}</div>`}
  </section>`;
}

/* ---------- My Team: saved to the account ---------- */
let teamTimer = 0, teamLast = "";
function teamSync(){ if (!acct.token || !signedIn()) return; clearTimeout(teamTimer); teamTimer = setTimeout(() => { teamTimer = 0; pushTeam(false); }, 900); }
async function pushTeam(keepalive){
  if (!acct.token) return;
  const s = JSON.stringify(sq); if (s === teamLast) return;
  teamLast = s;
  try { await api("/me", {method: "PATCH", body: {team: JSON.parse(s)}, keepalive}); } catch(e){ teamLast = ""; }
}
function flushTeam(){ if (!teamTimer) return Promise.resolve(); clearTimeout(teamTimer); teamTimer = 0; return pushTeam(true); }
window.addEventListener("pagehide", () => { flushTeam(); });
function adoptTeam(m){
  if (m.team && Array.isArray(m.team.list)){
    loadSquads(m.team); teamLast = JSON.stringify(sq); lsSet(SQ_KEY, teamLast);
    if (state.tab === "team" && !acct.booting) render();
  } else if (sq.list.some(s => Object.keys(s.slots).length)) teamSync();   /* squads built before signing in move into the account */
}
function teamGate(){
  if (signedIn()) return false;
  main.innerHTML = `<section class="sec tb"><h2>My Team<small>${ON_SITE ? "Built from the cards you own" : "On valcards.app"}</small></h2>${gateHTML("Sign in to build your team", "Pick five players and a head coach from the cards in your club. Your squads are saved to your account.")}${demoTeamHTML()}</section>`;
  drawLinks();
  return true;
}

