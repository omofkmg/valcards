/* ---------- trading ---------- */
const MAX_ITEMS = 6;
const tr = {};
function resetTrade(){
  Object.assign(tr, {
    view: "board", data: null, dataErr: "", loading: false, busy: false,
    board: {q: "", side: "", card: null, list: null, err: "", seq: 0},
    offer: {user: null, theirs: null, err: "", q: "", results: null, searching: false, give: {}, get: {}, note: "", seq: 0},
    listing: {give: {}, want: {}, note: ""},
    pk: {}
  });
}
resetTrade();
const capOf = c => c.coach ? "Head coach" : `${c.ovr} ${c._sp || c.kind === "prime" ? TIER_NAME[c.kind] : c.pos}`;
const nameOf = c => c.coach ? `${c.ign}, head coach` : `${c.ign} ${c.ovr}${c._sp || c.kind === "prime" ? " " + TIER_NAME[c.kind] : ""}`;
const sumN = o => Object.keys(o).reduce((s, k) => s + o[k], 0);
const hasAll = (owned, need) => Object.keys(need).every(id => (owned[id] || 0) >= need[id]);
const tradeCards = o => Object.keys(o).map(id => ({id, n: o[id], c: byId(id)})).sort((a, b) => (a.c && b.c ? raritySort(a.c, b.c) : a.c ? -1 : 1));
function ago(t){
  const s = Math.max(0, (srvNow() - t) / 1000);
  if (s < 90) return "just now";
  if (s < 3600) return Math.round(s / 60) + "m ago";
  if (s < 86400) return Math.round(s / 3600) + "h ago";
  if (s < 14 * 86400) return Math.round(s / 86400) + "d ago";
  return shortDate(new Date(t));
}
function miniHTML(x, o){
  o = o || {};
  if (!x.c) return `<div class="mc mc-x"><span class="mc-unk">Retired card</span></div>`;
  const c = x.c, lab = nameOf(c) + (x.n > 1 ? ", " + x.n + " copies" : "") + (o.lack ? ". You don't have this" : "");
  const cap = `<span class="mc-cap"><b>${esc(c.ign)}</b><i>${esc(capOf(c))}</i></span>`;
  /* the face can hold buttons of its own (photo tools), so the tile's button lies over it instead of around it */
  return `<div class="mc r-${esc(rarityOf(c))}${o.lack ? " lack" : ""}">${o.flat ? `<div class="mc-in" role="img" aria-label="${esc(lab)}">${staticCard(c)}${cap}</div>` : `<button type="button" class="mc-b" data-view-card="${esc(c.id)}" aria-label="${esc(lab)}. Open card."></button><div class="mc-in" aria-hidden="true">${staticCard(c)}${cap}</div>`}${x.n > 1 ? `<span class="mc-n" aria-hidden="true">×${x.n}</span>` : ""}</div>`;
}
const minisHTML = (o, opt) => `<div class="deal-cards">${tradeCards(o).map(x => miniHTML(x, Object.assign({}, opt, {lack: !!(opt && opt.lackOf) && (opt.lackOf[x.id] || 0) < x.n}))).join("")}</div>`;
const SWAP = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square" aria-hidden="true"><path d="M4 8h15M15 4l4 4-4 4M20 16H5M9 12l-4 4 4 4"/></svg>';
const userBtn = u => u && u.handle ? (u.id === myId() ? `<b class="u-me">you</b>` : `<button type="button" class="lnk" data-user="${esc(u.id)}" data-handle="${esc(u.handle)}" title="See ${esc(u.handle)}'s cards and send an offer">${esc(u.handle)}</button>`) : `<b>someone</b>`;
const ST_NAME = {accepted: "Swapped", declined: "Declined", cancelled: "Cancelled", failed: "Closed: cards were gone", open: "Open"};
/* one trade, seen from the viewer's side */
function dealHTML(t, mode){
  const mine = t.from.id === myId(), listing = t.kind === "listing";
  let head, left, right, foot = "";
  if (mode === "board"){
    const can = signedIn() && hasAll(acct.me.owned, t.get);
    head = `<span class="deal-who">${mine ? "Your listing" : `${userBtn(t.from)} is offering`}</span>`;
    left = `<div class="deal-side"><h3>${mine ? "You give" : "You get"}</h3>${minisHTML(t.give)}</div>`;
    right = `<div class="deal-side"><h3>${mine ? "You want" : "You give"}</h3>${minisHTML(t.get, mine || !signedIn() ? null : {lackOf: acct.me.owned})}</div>`;
    foot = mine ? `<button type="button" class="tbtn" data-tr-act="cancel" data-kind="board">Cancel listing</button>`
      : !signedIn() ? `<button type="button" class="tbtn hot" data-signin>Sign in to take it</button>`
      : can ? `<button type="button" class="tbtn hot" data-tr-act="take">Take this swap</button><button type="button" class="tbtn" data-user="${esc(t.from.id)}" data-handle="${esc(t.from.handle || "")}">Make another offer</button>`
      : `<span class="deal-need">You don't own what they want.</span><button type="button" class="tbtn" data-user="${esc(t.from.id)}" data-handle="${esc(t.from.handle || "")}">Offer something else</button>`;
  } else {
    const other = mine ? (t.to || t.taker) : t.from, done = t.status === "accepted", open = t.status === "open";
    const iGive = mine ? t.give : t.get, iGet = mine ? t.get : t.give;
    head = `<span class="deal-who">${listing ? (mine ? (other ? `Your listing, taken by ${userBtn(other)}` : "Your listing") : `Listing by ${userBtn(other)}`) : mine ? `To ${userBtn(other)}` : `From ${userBtn(other)}`}</span>`;
    left = `<div class="deal-side"><h3>${done ? "You got" : "You get"}</h3>${minisHTML(iGet)}</div>`;
    right = `<div class="deal-side"><h3>${done ? "You gave" : "You give"}</h3>${minisHTML(iGive, open && !mine ? {lackOf: acct.me ? acct.me.owned : {}} : null)}</div>`;
    if (open && !mine) foot = `<button type="button" class="tbtn hot" data-tr-act="accept">Accept</button><button type="button" class="tbtn" data-tr-act="decline">Decline</button>`;
    else if (open) foot = `<button type="button" class="tbtn" data-tr-act="cancel" data-kind="${listing ? "board" : "trades"}">${listing ? "Cancel listing" : "Cancel offer"}</button>`;
  }
  const st = mode !== "board" && t.status !== "open" ? `<span class="deal-st st-${esc(t.status)}">${esc(ST_NAME[t.status] || t.status)}</span>` : "";
  return `<article class="deal${mode === "board" && mine ? " is-mine" : ""}" data-trade="${esc(t.id)}">
    <header class="deal-h">${head}${st}<time datetime="${new Date(t.status === "open" ? t.created : t.updated).toISOString()}">${esc(ago(t.status === "open" ? t.created : t.updated))}</time></header>
    <div class="deal-b">${left}<span class="deal-x">${SWAP}</span>${right}</div>
    ${t.note ? `<p class="deal-note"><span class="sr">Note: </span>${esc(t.note)}</p>` : ""}
    ${foot ? `<footer class="deal-f">${foot}</footer>` : ""}
  </article>`;
}
function syncTradeBadges(){
  const n = acct.me ? acct.me.trades.incoming : 0, d = $("#tradedot"), b = $("#trseg [data-trv='offers'] i");
  if (d) d.hidden = !n;
  if (b){ b.textContent = n || ""; b.hidden = !n; }
}
async function loadTrades(){
  if (!signedIn()) return;
  tr.loading = true; tr.dataErr = "";
  try { const d = await api("/trades"); tr.data = d; if (acct.me && acct.me.trades.incoming !== d.incoming.length){ acct.me.trades.incoming = d.incoming.length; renderAcct(); syncTradeBadges(); } }
  catch(e){ tr.dataErr = errText(e); }
  tr.loading = false;
  if (state.tab === "trade" && (tr.view === "offers" || tr.view === "mine")) renderTrade();
}
/* something did not load: say what, and offer another try */
const failHTML = msg => `<div class="none" role="alert"><b>That didn't load</b><span>${esc(msg)}</span><button type="button" class="tbtn" data-tr-reload>Try again</button></div>`;
/* ----- board ----- */
const playersMatching = q => { const s = new Set(); ALL.concat(COACHES).forEach(c => { if (c._q.indexOf(q) >= 0) s.add(String(c.pid)); }); return [...s]; };
const listingMatches = (t, q, side) => { const hit = o => Object.keys(o).some(id => { const c = byId(id); return c && c._q.indexOf(q) >= 0; }); return side === "give" ? hit(t.give) : side === "want" ? hit(t.get) : hit(t.give) || hit(t.get); };
async function loadBoard(){
  const b = tr.board, seq = ++b.seq, q = norm(b.q.trim());
  b.err = "";
  const side = b.side ? "&side=" + b.side : "";
  try {
    let lists;
    if (b.card) lists = [await api("/board?card=" + encodeURIComponent(b.card) + side, {auth: false})];
    else {
      const pids = q ? playersMatching(q) : [];
      const calls = [api("/board", {auth: false})];
      if (q && pids.length && pids.length <= 6) pids.forEach(p => calls.push(api("/board?pid=" + encodeURIComponent(p) + side, {auth: false})));   /* a named player: ask for his listings, however old */
      lists = await Promise.all(calls);
    }
    if (seq !== b.seq) return;
    const seen = new Set(); let out = [];
    lists.forEach(d => (d.listings || []).forEach(t => { if (!seen.has(t.id)){ seen.add(t.id); out.push(t); } }));
    if (!b.card && q) out = out.filter(t => listingMatches(t, q, b.side));
    out.sort((x, y) => y.created - x.created);
    b.list = out;
  } catch(e){ if (seq !== b.seq) return; b.err = errText(e); b.list = b.list || []; }
  if (state.tab === "trade" && tr.view === "board") drawBoard();
}
function drawBoard(){
  const box = $("#bdlist"); if (!box) return;
  const b = tr.board, fc = b.card ? byId(b.card) : null;
  const chip = $("#bdchip"); if (chip) chip.innerHTML = fc ? `<span class="tr-chip">${b.side === "want" ? "You give" : b.side === "give" ? "You get" : "With"} <b>${esc(nameOf(fc))}</b><button type="button" data-bd-clear aria-label="Clear the card filter">×</button></span>` : "";
  if (b.list == null){ box.innerHTML = `<p class="tr-wait" role="status">Loading the board…</p>`; return; }
  const filtered = !!(b.card || b.q.trim());
  const n = b.list.length;
  box.innerHTML = b.err && !n ? failHTML(b.err) : (b.err ? `<p class="tr-err" role="alert">${esc(b.err)}</p>` : "") +
    `<p class="tr-count" role="status">${n ? plural(n, "open listing") + (filtered ? " match" + (n === 1 ? "es" : "") : "") : ""}</p>` +
    (n ? `<div class="deals">${b.list.map(t => dealHTML(t, "board")).join("")}</div>`
       : `<div class="none"><b>${filtered ? "No open listings match" : "The board is empty"}</b><span>${fc && b.side !== "want" ? `Nobody is giving ${esc(nameOf(fc))} right now. Post a listing that asks for it and wait for a taker.` : filtered ? "Try another name, or switch sides." : "Be the first: post a card you can spare and name what you want for it."}</span>${signedIn() ? `<button type="button" class="tbtn hot" data-tr-new${fc && b.side !== "want" ? ` data-want="${esc(fc.id)}"` : ""}>${fc && b.side !== "want" ? "Ask for this card" : "New listing"}</button>` : `<button type="button" class="tbtn hot" data-signin>Sign in to post</button>`}</div>`);
}
function boardHTML(){
  const b = tr.board;
  return `<div class="tr-bar">
      <input class="search" id="bdq" type="search" value="${esc(b.q)}" placeholder="Filter by player or card" aria-label="Filter listings by player or card" autocomplete="off" spellcheck="false">
      <div class="seg" role="group" aria-label="Which side of the listing" id="bdside">${[["", "Either side"], ["give", "You get"], ["want", "You give"]].map(([k, lab]) => `<button type="button" data-bd-side="${k}" aria-pressed="${b.side === k}">${lab}</button>`).join("")}</div>
      ${signedIn() ? `<button type="button" class="tbtn hot tr-new" data-tr-new>New listing</button>` : ""}
    </div>
    <div id="bdchip"></div>
    ${signedIn() ? "" : gateHTML("Sign in to trade", "Anyone can browse the board. Sign in to take a swap or post your own.")}
    <div id="bdlist"></div>`;
}
/* ----- offers and my listings ----- */
function offersHTML(){
  const d = tr.data;
  if (!d) return tr.dataErr ? failHTML(tr.dataErr) : `<p class="tr-wait" role="status">Loading your offers…</p>`;
  const grp = (title, list, empty, mode) => `<section class="tr-grp"><h3>${esc(title)}<i>${list.length}</i></h3>${list.length ? `<div class="deals">${list.map(t => dealHTML(t, mode)).join("")}</div>` : `<p class="tr-none">${empty}</p>`}</section>`;
  return (tr.dataErr ? `<p class="tr-err" role="alert">${esc(tr.dataErr)}</p>` : "") + `<div class="tr-grps${d.incoming.length + d.outgoing.length + d.history.length ? "" : " is-empty"}">` +
    grp("Incoming", d.incoming, "No offers waiting for you.", "offer") +
    grp("Outgoing", d.outgoing, `Nothing sent. <button type="button" class="lnk" data-trv="offer">Send an offer</button> to another collector.`, "offer") +
    grp("History", d.history, "Finished trades show up here.", "offer") + "</div>";
}
function mineHTML(){
  const d = tr.data;
  if (!d) return tr.dataErr ? failHTML(tr.dataErr) : `<p class="tr-wait" role="status">Loading your listings…</p>`;
  return `<div class="tr-bar"><p class="tr-lead">Your open listings on the public board. You can have 10 at a time. Cards stay yours until someone takes the swap.</p><button type="button" class="tbtn hot tr-new" data-tr-new>New listing</button></div>` +
    (d.listings.length ? `<div class="deals">${d.listings.map(t => dealHTML(t, "board")).join("")}</div>` : `<div class="none"><b>No open listings</b><span>Post a card you can spare and name what you want for it. Anyone who owns it can take the swap.</span></div>`);
}
/* ----- card pickers (used by offers and listings) ----- */
function pickerHTML(key, title, hint){
  return `<section class="pkr" data-pkr="${key}" aria-label="${esc(title)}"><div class="pkr-h"><h3>${esc(title)}</h3><span class="pkr-n" data-pkr-n></span></div>
    ${hint ? `<p class="pkr-hint">${esc(hint)}</p>` : ""}
    <div class="pkr-tools"><input class="search" type="search" data-pkr-q placeholder="Search player or team" aria-label="Search ${esc(title)}" autocomplete="off" spellcheck="false">${tr.pk[key] && tr.pk[key].dupes != null ? `<label class="tog pkr-d"><input type="checkbox" data-pkr-dupes${tr.pk[key].dupes ? " checked" : ""}><span>Duplicates only</span></label>` : ""}</div>
    <div class="pkr-grid" data-pkr-grid></div></section>`;
}
/* two lists side by side; on phones one at a time, with tabs that carry the number picked */
const twoHTML = (a, b) => `<div class="tr-side utabs" role="group" aria-label="Whose cards">${[a, b].map((x, i) => `<button type="button" data-tr-side="${i}" data-for="${x[0]}" aria-pressed="${i === 0}">${esc(x[1])}<i hidden></i></button>`).join("")}</div><div class="tr-two" data-side="0">${pickerHTML(...a)}${pickerHTML(...b)}</div>`;
function setPicker(key, pool, sel, o){ tr.pk[key] = Object.assign({pool, sel, q: "", shown: 24, dupes: null}, o || {}); }
function drawPicker(key){
  const p = tr.pk[key], box = $(`[data-pkr="${key}"]`); if (!p || !box) return;
  const q = norm(p.q.trim());
  let list = p.pool().filter(x => x.c && (!q || x.c._q.indexOf(q) >= 0) && (!p.dupes || x.max > 1 || p.sel[x.c.id]));
  list.sort((a, b) => raritySort(a.c, b.c));
  const total = list.length, kinds = Object.keys(p.sel).length;
  $("[data-pkr-n]", box).textContent = kinds ? `${plural(sumN(p.sel), "card")} picked` : "";
  const tab = $(`[data-tr-side][data-for="${key}"] i`); if (tab){ tab.textContent = sumN(p.sel) || ""; tab.hidden = !kinds; }
  $("[data-pkr-grid]", box).innerHTML = (total ? list.slice(0, p.shown).map(x => {
    const c = x.c, n = p.sel[c.id] || 0;
    return `<div class="mc r-${esc(rarityOf(c))}${n ? " sel" : ""}"><button type="button" class="mc-b" data-pk-add="${esc(c.id)}" aria-pressed="${n ? "true" : "false"}" aria-label="${esc(nameOf(c))}${x.max > 1 ? `, ${n} of ${x.max} picked` : n ? ", picked" : ""}"></button><div class="mc-in" aria-hidden="true">${staticCard(c)}<span class="mc-cap"><b>${esc(c.ign)}</b><i>${esc(capOf(c))}</i></span></div>${x.max > 1 || n > 1 ? `<span class="mc-n" aria-hidden="true">${n ? n + "/" + x.max : "×" + x.max}</span>` : n ? `<span class="mc-n mc-ok" aria-hidden="true">✓</span>` : ""}${n && x.max > 1 ? `<button type="button" class="mc-minus" data-pk-sub="${esc(c.id)}" aria-label="Take one ${esc(c.ign)} back out">−</button>` : ""}</div>`;
  }).join("") : `<p class="tr-none">${q ? "No cards match." : esc(p.empty || "No cards here.")}</p>`) +
    (total > p.shown ? `<button type="button" class="tbtn pkr-more" data-pkr-more>Show more (${total - p.shown})</button>` : "");
}
function pickerClick(key, id, delta){
  const p = tr.pk[key]; if (!p) return;
  const x = p.pool().find(y => y.c && y.c.id === id); if (!x) return;
  const n = p.sel[id] || 0;
  if (delta < 0){ if (n <= 1) delete p.sel[id]; else p.sel[id] = n - 1; }
  else if (!n){
    if (Object.keys(p.sel).length >= MAX_ITEMS) return toast(`A trade holds up to ${MAX_ITEMS} different cards a side.`);
    p.sel[id] = 1;
  } else if (x.max === 1) delete p.sel[id];
  else if (n < x.max) p.sel[id] = n + 1;
  else return toast(`That's every copy you can add: ${x.max} of ${x.max}.`);
  drawPicker(key); drawSummary();
  const again = $(`[data-pkr="${key}"] [data-pk-add="${CSS.escape(id)}"]`); if (again) again.focus({preventScroll: true});
}
const chipsHTML = (o, key) => tradeCards(o).map(x => x.c ? `<span class="tr-chip r-${esc(rarityOf(x.c))}">${esc(nameOf(x.c))}${x.n > 1 ? ` ×${x.n}` : ""}${key ? `<button type="button" data-chip-rm="${esc(x.id)}" data-chip-key="${key}" aria-label="Remove ${esc(x.c.ign)}">×</button>` : ""}</span>` : "").join("") || `<span class="tr-nochip">Nothing yet</span>`;
function drawSummary(){
  const box = $("#trsum"); if (!box) return;
  const isOffer = tr.view === "offer", give = isOffer ? tr.offer.give : tr.listing.give, get = isOffer ? tr.offer.get : tr.listing.want;
  const ok = sumN(give) > 0 && sumN(get) > 0;
  $("#trsum-give").innerHTML = chipsHTML(give, isOffer ? "mine" : "lgive");
  $("#trsum-get").innerHTML = chipsHTML(get, isOffer ? "theirs" : "lwant");
  const b = $("#trsend"); b.disabled = !ok || tr.busy; box.classList.toggle("is-ready", ok);
  $("#trsum-help").textContent = ok ? "" : "Pick at least one card on each side.";
  /* phones show one list at a time and the offer is below it: a line that stays in sight says what is picked and what comes next */
  const m = $("#trmini"), two = $(".tr-two"), g = sumN(give), r = sumN(get); if (!m || !two) return;
  const miss = !(isOffer ? r : g) ? 0 : !(isOffer ? g : r) ? 1 : -1, here = miss === +two.dataset.side, mb = $("button", m);
  m.hidden = !(g || r);
  $("span", m).innerHTML = `You give <b>${g}</b> and ${isOffer ? "get" : "want"} <b>${r}</b>`;
  mb.hidden = here; mb.dataset.trMini = miss;
  mb.textContent = miss < 0 ? (isOffer ? "Review offer" : "Review listing") : miss === 0 ? (isOffer ? "Pick theirs" : "Pick yours") : isOffer ? "Pick yours" : "Pick what you want";
}
/* both card lists and the offer fit on one screen when the page stands at the top of the builder */
function seatBuilder(){
  const el = $("#trview .tr-to"), bar = $("#bar"); if (!el || !$(".tr-two")) return;
  const y = el.getBoundingClientRect().top - (getComputedStyle(bar).position === "sticky" ? bar.offsetHeight : 0) - 10;
  if (y > 4) window.scrollTo({top: window.scrollY + y, behavior: reduce.matches ? "auto" : "smooth"});
}
let sumIO = null;
function watchSummary(){          /* the line steps aside once the offer itself is on screen */
  if (sumIO) sumIO.disconnect();
  const s = $("#trsum"), m = $("#trmini"); if (!s || !m || !window.IntersectionObserver) return;
  sumIO = new IntersectionObserver(es => m.classList.toggle("is-off", es[es.length - 1].isIntersecting), {rootMargin: "0px 0px -130px"}); sumIO.observe(s);
}
function summaryHTML(isOffer){
  const o = isOffer ? tr.offer : tr.listing;
  const give = `<div class="tr-sum-s"><h3>You give</h3><div class="tr-chips" id="trsum-give"></div></div>`, get = `<div class="tr-sum-s"><h3>${isOffer ? "You get" : "You want"}</h3><div class="tr-chips" id="trsum-get"></div></div>`;
  /* same sides as the two card pickers above it */
  return `<div class="tr-mini" id="trmini" hidden><div><span></span><button type="button" class="tbtn hot" data-tr-mini></button></div></div>
  <section class="tr-sum" id="trsum" aria-label="${isOffer ? "Your offer" : "Your listing"}">
    ${isOffer ? get : give}<span class="deal-x">${SWAP}</span>${isOffer ? give : get}
    <div class="tr-sum-n"><label for="trnote">Note (optional)</label><input class="search plain" id="trnote" maxlength="140" value="${esc(o.note)}" placeholder="${isOffer ? "Say why it's a fair swap" : "Anything people should know"}" autocomplete="off"></div>
    <div class="tr-sum-a"><span class="tr-help" id="trsum-help" role="status"></span><button type="button" class="tbtn hot" id="trsend" data-tr-send disabled>${isOffer ? "Send offer" : "Post listing"}</button><button type="button" class="tbtn" data-tr-back>${isOffer ? "Start over" : "Cancel"}</button></div>
  </section>`;
}
const myPool = () => Object.keys(acct.me ? acct.me.owned : {}).map(id => ({c: byId(id), max: Math.min(10, acct.me.owned[id])})).filter(x => x.c && x.max > 0);
/* ----- direct offers ----- */
function offerHTML(){
  const o = tr.offer;
  if (!o.user){
    const pre = Object.keys(o.give).length;
    return `<div class="tr-find"><label for="trwho">Find a collector</label>
        <input class="search" id="trwho" type="search" value="${esc(o.q)}" placeholder="Type a username" autocomplete="off" autocapitalize="off" spellcheck="false" aria-describedby="trwho-h" aria-controls="trusers">
        <p class="tr-lead" id="trwho-h">${pre ? `You're offering ${chipsHTML(o.give)}. Pick who gets the offer.` : "Pick who to trade with. You'll see their cards, then choose from both sides."}</p>
        <div class="u-list" id="trusers" role="group" aria-label="Collectors" aria-live="polite"></div></div>`;
  }
  return `<div class="tr-to">${avatar(o.user.handle)}<div><span>Offer to</span><b>${esc(o.user.handle)}</b></div>
      <span class="tr-to-n">${o.theirs ? plural(sumN(o.theirs), "card") : ""}</span><button type="button" class="tbtn" data-tr-change>Change collector</button></div>
    ${o.err ? failHTML(o.err) : !o.theirs ? `<p class="tr-wait" role="status">Loading ${esc(o.user.handle)}'s cards…</p>` : `
    ${twoHTML(["theirs", o.user.handle + "'s cards", "Tap the cards you want."], ["mine", "Your cards", "Tap the cards you'll give."])}
    ${summaryHTML(true)}`}`;
}
function drawUsers(){
  const box = $("#trusers"); if (!box) return;
  const o = tr.offer, q = o.q.replace(/[^A-Za-z0-9_]/g, "");
  if (q.length < 2){ box.innerHTML = `<p class="tr-none">Type at least 2 characters. Usernames use letters, numbers and _.</p>`; return; }
  if (o.searching && !o.results){ box.innerHTML = `<p class="tr-wait" role="status">Searching…</p>`; return; }
  if (o.failed){ box.innerHTML = failHTML(o.failed); return; }
  const list = o.results || [];
  box.innerHTML = list.length ? list.map(u => u.id === myId()
      ? `<div class="u-row is-me">${avatar(u.handle)}<b>${esc(u.handle)}</b><span>That's you</span></div>`
      : `<button type="button" class="u-row" data-user="${esc(u.id)}" data-handle="${esc(u.handle)}">${avatar(u.handle)}<b>${esc(u.handle)}</b><span>${plural(u.cards || 0, "card")}</span></button>`).join("")
    : `<p class="tr-none">No username starts with "${esc(q)}".</p>`;
}
let userT = 0;
function searchUsers(){
  const o = tr.offer, q = o.q.replace(/[^A-Za-z0-9_]/g, ""), seq = ++o.seq;
  clearTimeout(userT);
  if (q.length < 2){ o.results = null; o.searching = false; drawUsers(); return; }
  o.searching = true; drawUsers();
  userT = setTimeout(async () => {
    try { const d = await api("/users?q=" + encodeURIComponent(q), {auth: false}); if (seq !== o.seq) return; o.results = d.users || []; o.failed = ""; }
    catch(e){ if (seq !== o.seq) return; o.results = null; o.failed = errText(e); }
    o.searching = false; drawUsers();
  }, 220);
}
async function startOffer(user, keepGive){
  if (!signedIn()){ openSignIn(); return; }
  if (user.id === myId()) return toast(ERR["that's you"]);
  const o = tr.offer;
  o.user = {id: user.id, handle: user.handle || "collector"}; o.theirs = null; o.err = ""; o.get = {};
  if (!keepGive) o.give = {};
  tr.view = "offer";
  if (state.tab !== "trade") goTab("trade"); else renderTrade();
  const seq = ++o.seq;
  try {
    const [d] = await Promise.all([api("/users/" + encodeURIComponent(user.id), {auth: false}), refreshMe()]);   /* both collections as they are right now */
    if (seq !== o.seq) return;
    o.user = {id: d.user.id, handle: d.user.handle}; o.theirs = d.owned || {};
  } catch(e){ if (seq !== o.seq) return; o.err = errText(e); }
  if (state.tab === "trade" && tr.view === "offer"){ renderTrade(); if (!o.err) seatBuilder(); }
}
async function sendOffer(){
  const o = tr.offer; if (tr.busy || !o.user) return;
  tr.busy = true; drawSummary();
  try {
    await api("/trades", {body: {to: o.user.id, give: o.give, get: o.get, note: o.note}});
    const who = o.user.handle;
    tr.offer = {user: null, theirs: null, err: "", q: "", results: null, searching: false, give: {}, get: {}, note: "", seq: o.seq + 1};
    tr.busy = false; tr.view = "offers"; tr.data = null; renderTrade(); loadTrades();
    toast(`Offer sent to ${who}.`);
  } catch(e){
    tr.busy = false; toast(errText(e));
    if (e.status === 409){ await refreshMe(); try { const d = await api("/users/" + o.user.id, {auth: false}); o.theirs = d.owned || {}; } catch(x){} pruneSel(o.give, acct.me ? acct.me.owned : {}); pruneSel(o.get, o.theirs || {}); renderTrade(); }
    else drawSummary();
  }
}
function pruneSel(sel, owned){ Object.keys(sel).forEach(id => { const n = Math.min(sel[id], owned[id] || 0); if (n > 0) sel[id] = n; else delete sel[id]; }); }
/* ----- new listing ----- */
function newListing(preset){
  if (!signedIn()){ openSignIn(); return; }
  tr.listing = {give: (preset && preset.give) || {}, want: (preset && preset.want) || {}, note: ""};
  tr.view = "new";
  if (state.tab !== "trade") goTab("trade"); else renderTrade();
  seatBuilder();
  refreshMe().then(changed => { if (changed && state.tab === "trade" && tr.view === "new"){ pruneSel(tr.listing.give, acct.me ? acct.me.owned : {}); drawPicker("lgive"); drawSummary(); } });   /* only the grid is redrawn, so a search being typed is left alone */
}
function listingHTML(){
  return `<div class="tr-to"><div><span>Public board</span><b>New listing</b></div><span class="tr-to-n">Anyone who owns what you want can take it</span></div>
    ${twoHTML(["lgive", "You give", "Cards you own. They stay yours until someone takes the swap."], ["lwant", "You want", "Any card on the site. Search for it."])}
    ${summaryHTML(false)}`;
}
async function postListing(){
  const l = tr.listing; if (tr.busy) return;
  tr.busy = true; drawSummary();
  try {
    await api("/board", {body: {give: l.give, want: l.want, note: l.note}});
    tr.busy = false; tr.listing = {give: {}, want: {}, note: ""};
    tr.view = "mine"; tr.data = null; tr.board.list = null; renderTrade(); loadTrades();
    toast("Listing posted on the board.");
  } catch(e){
    tr.busy = false; toast(errText(e));
    if (e.status === 409){ await refreshMe(); pruneSel(l.give, acct.me ? acct.me.owned : {}); renderTrade(); } else drawSummary();
  }
}
/* ----- accept, decline, cancel, take ----- */
function findTrade(id){
  const d = tr.data || {}, all = (d.incoming || []).concat(d.outgoing || [], d.listings || [], d.history || [], tr.board.list || []);
  return all.find(t => t.id === id) || null;
}
const gotText = o => { const cs = tradeCards(o).filter(x => x.c); return cs.length > 2 ? plural(sumN(o), "card") : cs.map(x => nameOf(x.c) + (x.n > 1 ? " ×" + x.n : "")).join(" and "); };
async function tradeAct(id, act, kind){
  if (tr.busy) return;
  if (!signedIn()){ openSignIn(); return; }
  const t = findTrade(id);
  if ((act === "accept" || act === "take") && t){
    const ok = await confirmBox(act === "take" ? "Take this swap?" : "Accept this offer?",
      `<p class="ac-lead">Swaps are final. Once you confirm, the cards change hands right away.</p>
       <div class="cf-deal"><div><h3>You give</h3><div class="tr-chips">${chipsHTML(t.get)}</div></div><div><h3>You get</h3><div class="tr-chips">${chipsHTML(t.give)}</div></div></div>`, "Confirm swap");
    if (!ok) return;
  }
  tr.busy = true;
  $$(`[data-trade="${CSS.escape(id)}"] .deal-f button`).forEach(b => { b.disabled = true; });
  try {
    const d = await api(`/${act === "take" || kind === "board" ? "board" : "trades"}/${id}/${act}`, {method: "POST"});
    if (act === "accept" || act === "take") await swapFx(id);
    if (d.me) setMe(d.me);
    toast(act === "accept" || act === "take" ? `Swap done. You got ${gotText(d.trade.give)}.` : act === "decline" ? "Offer declined." : d.trade.kind === "listing" ? "Listing cancelled." : "Offer cancelled.");
  } catch(e){
    toast(errText(e));
    if (e.status !== 0) await refreshMe();
  }
  tr.busy = false;
  if (state.tab !== "trade") return;
  tr.board.list = tr.view === "board" ? tr.board.list : null;
  setSub();
  if (tr.view === "board") loadBoard(); else loadTrades();
}
/* ----- the tab ----- */
const TR_VIEWS = [["board", "Board"], ["offers", "Offers"], ["offer", "Send offer"], ["mine", "My listings"]];
function tradeHTML(){
  if (!ON_SITE) return `<section class="sec trade"><h2>Trade<small>On valcards.app</small></h2>${offsiteHTML()}</section>`;
  if (!signedIn() && tr.view !== "board") tr.view = "board";
  const cur = tr.view === "new" ? "mine" : tr.view, n = acct.me ? acct.me.trades.incoming : 0;
  return `<section class="sec trade"><h2>Trade<small>Swap cards with other collectors, on the open board or one to one</small></h2>
    <div class="utabs" role="group" aria-label="Trading" id="trseg">${TR_VIEWS.map(([k, lab]) => `<button type="button" data-trv="${k}" aria-pressed="${cur === k}">${lab}${k === "offers" ? `<i${n ? "" : " hidden"}>${n || ""}</i>` : ""}</button>`).join("")}</div>
    <div class="tr-view" id="trview"></div>
  </section>`;
}
function renderTrade(){
  const box = $("#trview"); if (!box) return;
  const cur = tr.view === "new" ? "mine" : tr.view;
  $$("#trseg [data-trv]").forEach(b => b.setAttribute("aria-pressed", b.dataset.trv === cur ? "true" : "false"));
  box.dataset.view = tr.view;
  if (tr.view === "board"){ box.innerHTML = boardHTML(); drawBoard(); }
  else if (!signedIn()){ box.innerHTML = gateHTML("Sign in to trade", "Offers and listings need an account, so the cards have somewhere to go."); }
  else if (tr.view === "offers") box.innerHTML = offersHTML();
  else if (tr.view === "mine") box.innerHTML = mineHTML();
  else if (tr.view === "offer"){
    const o = tr.offer;
    if (o.user && o.theirs){
      pruneSel(o.give, acct.me.owned); pruneSel(o.get, o.theirs);
      setPicker("theirs", () => Object.keys(o.theirs).map(id => ({c: byId(id), max: Math.min(10, o.theirs[id])})).filter(x => x.c && x.max > 0), o.get, Object.assign({empty: o.user.handle + " has no cards yet."}, tr.pk.theirs && tr.pk.theirs.u === o.user.id ? {q: tr.pk.theirs.q, shown: tr.pk.theirs.shown} : {}, {u: o.user.id}));
      setPicker("mine", myPool, o.give, {dupes: tr.pk.mine ? !!tr.pk.mine.dupes : false, q: tr.pk.mine ? tr.pk.mine.q : "", empty: "You have no cards yet. Open a pack first."});
    }
    box.innerHTML = offerHTML();
    if (o.user && o.theirs){ $$("[data-pkr]", box).forEach(el => { const p = tr.pk[el.dataset.pkr]; $("[data-pkr-q]", el).value = p.q; drawPicker(el.dataset.pkr); }); drawSummary(); watchSummary(); }
    else if (!o.user) drawUsers();
  } else if (tr.view === "new"){
    const l = tr.listing; pruneSel(l.give, acct.me.owned);
    setPicker("lgive", myPool, l.give, {dupes: false, empty: "You have no cards yet. Open a pack first."});
    setPicker("lwant", () => COLLECT.map(c => ({c, max: 1})), l.want, {empty: "No cards."});
    box.innerHTML = listingHTML();
    ["lgive", "lwant"].forEach(drawPicker); drawSummary(); watchSummary();
  }
  syncTradeBadges();
}
function afterTrade(){
  renderTrade();
  if (!ON_SITE) return;
  if (tr.view === "board") loadBoard();
  else if (signedIn() && (tr.view === "offers" || tr.view === "mine")) loadTrades();
}
function setTradeView(v, focus){
  tr.view = v;
  if (state.tab !== "trade"){ goTab("trade"); }
  else { renderTrade(); if (v === "board"){ if (tr.board.list == null) drawBoard(); loadBoard(); } else if (v === "offers" || v === "mine") loadTrades(); }
  if (focus){ const f = $(focus); if (f) f.focus({preventScroll: true}); }
}
function goBoard(cardId, side){
  tr.board.card = cardId || null; tr.board.side = side || ""; tr.board.q = ""; tr.board.list = null; tr.view = "board";
  goTab("trade");
}

/* ---------- the opened card: trade it, or find it on the board ---------- */
let tradeCard = null;
function tradeMenuClose(refocus){ const m = $("#cardmenu"); if (!m) return; const b = m.parentNode.querySelector("[aria-controls='cardmenu']"); m.remove(); if (b){ b.setAttribute("aria-expanded", "false"); if (refocus) b.focus(); } }
function tradeBtnSync(btn, c){
  if (!btn) return;
  const can = ON_SITE && signedIn() && c && (c.coach || (c.attrs && !c.unrated));
  btn.hidden = !can; if (!can) return;
  btn.textContent = owns(c.id) ? "Trade" : "Find on board";
  if (owns(c.id)){ btn.setAttribute("aria-haspopup", "true"); btn.setAttribute("aria-expanded", "false"); btn.setAttribute("aria-controls", "cardmenu"); }
  else { btn.removeAttribute("aria-haspopup"); btn.removeAttribute("aria-expanded"); btn.removeAttribute("aria-controls"); }
}
function cardTradeSync(c){
  tradeCard = c; tradeMenuClose(false);
  tradeBtnSync($("#dtrade"), c);
  const lock = $("#dlock"), add = $("#dadd");
  if (lock && !lock.hidden) lock.textContent = !ON_SITE ? "Collect this card on valcards.app" : signedIn() ? "Not yours yet" : "Sign in to collect this card";
  if (add && !owns(c.id)) add.hidden = true;
}
function cardTradeClick(btn){
  const c = tradeCard; if (!c) return;
  if (!owns(c.id)) return goBoard(c.id, "give");
  if ($("#cardmenu")) return tradeMenuClose(true);
  const m = document.createElement("div"); m.className = "d-menu"; m.id = "cardmenu"; m.setAttribute("role", "menu"); m.setAttribute("aria-label", "Trade " + c.ign);
  m.innerHTML = `<button type="button" role="menuitem" data-cm="list">List on the board</button><button type="button" role="menuitem" data-cm="offer">Offer to a collector</button><button type="button" role="menuitem" data-cm="want">See who wants it</button>`;
  btn.parentNode.appendChild(m); btn.setAttribute("aria-expanded", "true");
  $("[role=menuitem]", m).focus();
  m.addEventListener("keydown", e => menuKeys(e, m, tradeMenuClose));
  m.addEventListener("click", e => {
    const b = e.target.closest("[data-cm]"); if (!b) return;
    const what = b.dataset.cm; tradeMenuClose(false);
    if (what === "list") newListing({give: {[c.id]: 1}});
    else if (what === "want") goBoard(c.id, "want");
    else { tr.offer.give = {[c.id]: 1}; tr.offer.user = null; tr.offer.theirs = null; tr.offer.q = ""; tr.offer.results = null; tr.view = "offer"; goTab("trade"); const f = $("#trwho"); if (f) f.focus({preventScroll: true}); }
  });
}

/* ---------- events ---------- */
main.addEventListener("click", e => {
  const op = e.target.closest("[data-open-pack]"), ch = e.target.closest("[data-pick]"), sk = e.target.closest("[data-skip]");
  const gp = e.target.closest("[data-goto-picks]"), cl = e.target.closest("[data-club]");
  if (op){ openPack(op.dataset.openPack); return; }
  if (ch){ e.preventDefault(); choose(+ch.dataset.pick); return; }
  if (sk){ pair = null; const slot = $("#picks-slot"); if (slot) slot.innerHTML = picksHTML(); const nb = $("#picks .open"); if (nb) nb.focus({preventScroll: true}); return; }
  if (gp){ const p = $("#picks"); if (p){ p.scrollIntoView({behavior: reduce.matches ? "auto" : "smooth", block: "center"}); const nb = $(".open", p); if (nb) nb.focus({preventScroll: true}); } return; }
  if (cl){ state.club = cl.dataset.club; state.page = 1; drawMyCards(); const nb = $(`[data-club="${state.club}"]`); if (nb) nb.focus({preventScroll: true}); return; }
  if (state.tab !== "trade") return;
  /* trade */
  const t = e.target, q = s => t.closest(s);
  let b;
  if ((b = q("[data-trv]"))){ setTradeView(b.dataset.trv); return; }
  if ((b = q("[data-tr-side]"))){ press(b.parentNode, b); $(".tr-two").dataset.side = b.dataset.trSide; drawSummary(); return; }
  if ((b = q("[data-bd-side]"))){ tr.board.side = b.dataset.bdSide; $$("#bdside button").forEach(x => x.setAttribute("aria-pressed", x === b ? "true" : "false")); loadBoard(); return; }
  if (q("[data-bd-clear]")){ tr.board.card = null; tr.board.side = ""; tr.board.list = null; renderTrade(); loadBoard(); return; }
  if ((b = q("[data-tr-new]"))){ newListing(b.dataset.want ? {want: {[b.dataset.want]: 1}} : null); return; }
  if (q("[data-tr-reload]")){
    if (tr.view === "board"){ tr.board.list = null; drawBoard(); loadBoard(); }
    else if (tr.view === "offer"){ if (tr.offer.user) startOffer(tr.offer.user, true); else { tr.offer.failed = ""; searchUsers(); } }
    else { tr.dataErr = ""; renderTrade(); loadTrades(); }
    return;
  }
  if ((b = q("[data-tr-act]"))){ const d = b.closest("[data-trade]"); if (d) tradeAct(d.dataset.trade, b.dataset.trAct, b.dataset.kind); return; }
  if ((b = q("[data-user]"))){ startOffer({id: b.dataset.user, handle: b.dataset.handle}, !!b.closest("#trusers")); return; }
  if ((b = q("[data-view-card]"))){ openCard(byId(b.dataset.viewCard), b); return; }
  if ((b = q("[data-pk-add]"))){ pickerClick(b.closest("[data-pkr]").dataset.pkr, b.dataset.pkAdd, 1); return; }
  if ((b = q("[data-pk-sub]"))){ pickerClick(b.closest("[data-pkr]").dataset.pkr, b.dataset.pkSub, -1); return; }
  if ((b = q("[data-pkr-more]"))){ const k = b.closest("[data-pkr]").dataset.pkr; tr.pk[k].shown += 48; drawPicker(k); return; }
  if ((b = q("[data-chip-rm]"))){ const p = tr.pk[b.dataset.chipKey]; if (p){ delete p.sel[b.dataset.chipRm]; drawPicker(b.dataset.chipKey); drawSummary(); const f = $("#trsend"); if (f) f.focus({preventScroll: true}); } return; }
  if (q("[data-tr-change]")){ const o = tr.offer; o.user = null; o.theirs = null; o.get = {}; o.err = ""; renderTrade(); const f = $("#trwho"); if (f) f.focus(); return; }
  if ((b = q("[data-tr-mini]"))){
    if (b.dataset.trMini === "-1") $("#trsum").scrollIntoView({behavior: reduce.matches ? "auto" : "smooth", block: "end"});
    else { const s = $(`[data-tr-side="${b.dataset.trMini}"]`); s.click(); s.focus({preventScroll: true}); const top = $(".tr-side"); if (top.getBoundingClientRect().top < 0) top.scrollIntoView({behavior: "instant", block: "start"}); }
    return;
  }
  if (q("[data-tr-send]")){ if (tr.view === "offer") sendOffer(); else postListing(); return; }
  if (q("[data-tr-back]")){
    if (tr.view === "offer"){ const o = tr.offer; o.user = null; o.theirs = null; o.give = {}; o.get = {}; o.note = ""; o.err = ""; renderTrade(); const f = $("#trwho"); if (f) f.focus(); }
    else setTradeView("mine");
    return;
  }
});
main.addEventListener("input", e => {
  const t = e.target;
  if (t.id === "bdq"){ tr.board.q = t.value; if (tr.board.card){ tr.board.card = null; const c = $("#bdchip"); if (c) c.innerHTML = ""; } clearTimeout(userT); userT = setTimeout(loadBoard, 240); }
  else if (t.id === "trwho"){ tr.offer.q = t.value; searchUsers(); }
  else if (t.id === "trnote"){ (tr.view === "offer" ? tr.offer : tr.listing).note = t.value.slice(0, 140); }
  else if (t.matches("[data-pkr-q]")){ const k = t.closest("[data-pkr]").dataset.pkr; tr.pk[k].q = t.value; tr.pk[k].shown = 24; drawPicker(k); }
});
main.addEventListener("change", e => {
  if (!e.target.matches("[data-pkr-dupes]")) return;
  const k = e.target.closest("[data-pkr]").dataset.pkr; tr.pk[k].dupes = e.target.checked; tr.pk[k].shown = 24; drawPicker(k);
});
document.addEventListener("click", e => {
  const t = e.target;
  if (t.closest("[data-signin]")){ e.preventDefault(); openSignIn(); return; }
  if (t.closest("[data-gretry]")){ gsi.state = "idle"; drawGoogle(); return; }
  if (t.closest("#acctbtn")){ acctMenu($("#acctmenu").hidden); return; }
  const am = t.closest("[data-am]");
  if (am){
    acctMenu(false);
    const what = am.dataset.am;
    if (what === "out") signOut();
    else if (what === "name") openHandle();
    else if (what === "club") goMyCards();
    else if (what === "offers"){ tr.view = "offers"; tr.data = null; if (state.tab === "trade"){ renderTrade(); loadTrades(); } else goTab("trade"); }
    return;
  }
  if (!t.closest("#acct")){ const m = $("#acctmenu"); if (m && !m.hidden) acctMenu(false); }
  const tb = t.closest("#dtrade");
  if (tb){ cardTradeClick(tb); return; }
  if (!t.closest("#cardmenu")) tradeMenuClose(false);
  const g = t.closest("[data-gopacks]"); if (!g) return;
  e.preventDefault();
  if (pick.open) pick.close();
  state.tab = "packs"; state.page = 1; renderFilters(); render(); window.scrollTo({top: 0, behavior: "instant"});
});
document.addEventListener("keydown", e => {
  const m = $("#acctmenu");
  if (m && !m.hidden && (m.contains(e.target) || e.target.id === "acctbtn")) menuKeys(e, m, refocus => { acctMenu(false); if (refocus) $("#acctbtn").focus(); });
});
renderAcct(); syncPackDot();

