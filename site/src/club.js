/* ---------- accounts: who you are, the cards you own, packs and trades. Everything is kept by the API; nothing is owned in the browser ---------- */
const ON_SITE = /(^|\.)valcards\.app$|^localhost$|^127\.0\.0\.1$/.test(location.hostname);   /* claude.ai blocks outside requests and iframes */
const GOOGLE_CLIENT_ID = /*__GOOGLE_CLIENT_ID__*/"";
const API = String(VOTE_URL || "").replace(/\/$/, "");
const SITE_URL = "https://valcards.app/";
const TOKEN_KEY = "vctcards.session1", ME_KEY = "vctcards.me1", CID_KEY = "vctcards.cid1", PICKS_KEY = "vctcards.picks1", LOG_KEY = "vctcards.packlog1.";
const pad2 = n => String(n).padStart(2, "0");
const dayKey = d => d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate());
const today = () => dayKey(new Date());
const newId = () => { try { return crypto.randomUUID(); } catch(e){ return "c" + Math.random().toString(36).slice(2) + Date.now().toString(36); } };
const lsGet = k => { try { return localStorage.getItem(k); } catch(e){ return null; } };
const lsSet = (k, v) => { try { if (v == null) localStorage.removeItem(k); else localStorage.setItem(k, v); return true; } catch(e){ return false; } };
const lsJSON = k => { try { return JSON.parse(lsGet(k) || "null"); } catch(e){ return null; } };
const wait = ms => new Promise(r => setTimeout(r, ms));
const plural = (n, w) => n + " " + w + (n === 1 ? "" : "s");
const DAY_MS = 86400000, WEEK_MS = 7 * DAY_MS, MONTH_MS = 30 * DAY_MS;

const acct = {token: null, me: null, skew: 0, booting: false, adopted: false, at: 0};
const signedIn = () => !!acct.me;
const myId = () => acct.me ? acct.me.user.id : "";
const packsOf = () => acct.me ? acct.me.packs : null;
const starterDone = () => !!(acct.me && acct.me.packs.starter.opened);
const srvNow = () => Date.now() + acct.skew;
function owns(id){ return !!(acct.me && acct.me.owned[id] > 0); }
const ownedN = id => acct.me ? acct.me.owned[id] || 0 : 0;
function club_count(){ return acct.me ? Object.keys(acct.me.owned).filter(id => acct.me.owned[id] > 0 && byId(id)).length : 0; }
const club = {get starter(){ return starterDone(); }};   /* read by the page's header text */

/* the anonymous id that keeps one device from voting twice on a pair */
let CID = lsGet(CID_KEY);
if (!CID || !/^[A-Za-z0-9:-]{8,64}$/.test(CID)){ CID = newId(); lsSet(CID_KEY, CID); }

/* ---------- API ---------- */
async function api(path, o){
  o = o || {};
  const h = {};
  if (o.body) h["content-type"] = "application/json";
  if (acct.token && o.auth !== false) h.Authorization = "Bearer " + acct.token;
  let r;
  try { r = await fetch(API + path, {method: o.method || (o.body ? "POST" : "GET"), headers: h, body: o.body ? JSON.stringify(o.body) : undefined, keepalive: !!o.keepalive}); }
  catch(e){ const err = new Error("network"); err.status = 0; throw err; }
  let d = null; try { d = await r.json(); } catch(e){}
  if (!r.ok || !d || d.ok === false){
    const err = new Error((d && d.error) || "server"); err.status = r.status; err.data = d;
    if (r.status === 401 && h.Authorization && !/^\/auth\//.test(path)) sessionLost();
    throw err;
  }
  return d;
}
const ERR = {
  "network": "Can't reach the server. Check your connection and try again.",
  "server": "Something went wrong on the server. Try again in a moment.",
  "sign in": "Your session ended. Sign in again.",
  "limit": "That's the limit for today. Try again tomorrow.",
  "picks": "Make 5 picks first.",
  "not ready": "That pack isn't ready yet.",
  "already opened": "You already opened that pack.",
  "starter first": "Open your starter pack first.",
  "empty pack": "That pack came up empty. Try again in a moment.",
  "they no longer have those cards": "They no longer have those cards. The offer is closed.",
  "you don't have the cards they want": "You don't have the cards they want.",
  "cards changed, try again": "The cards changed while you were swapping. Try again.",
  "already done": "That swap is already done.",
  "you don't have those cards": "You don't have those cards any more.",
  "they don't have those cards": "They don't have those cards any more.",
  "too many open trades": "You have too many open offers. Cancel one first.",
  "too many listings": "You can have 10 open listings. Cancel one first.",
  "both sides need a card": "Pick at least one card on each side.",
  "cards": "Pick at least one card on each side.",
  "no such user": "No player with that name.",
  "that's you": "You can't trade with yourself.",
  "that's your listing": "That's your own listing.",
  "not yours": "That trade isn't yours to change.",
  "no such trade": "That trade no longer exists.",
  "that name is taken": "That name is taken. Try another.",
  "sign-in not set up": "Sign-in isn't set up yet. Try again later.",
  "origin": "This copy of the site can't reach accounts. Use valcards.app."
};
function errText(e){
  const m = String((e && e.message) || "server");
  if (ERR[m]) return ERR[m];
  if (/^trade is /.test(m)) return "That trade is already closed (" + m.slice(9) + ").";
  if (/^handle/.test(m)) return "Names are 3 to 16 letters, numbers or _.";
  if (/^google/.test(m)) return "Google sign-in didn't go through. Try again.";
  return m.charAt(0).toUpperCase() + m.slice(1) + ".";
}

/* ---------- session ---------- */
const meSig = m => m ? JSON.stringify([m.user.handle, m.owned, m.packs.starter.opened, m.packs.daily.picks, m.packs.daily.opened, m.packs.daily.ready, m.packs.weekly.next, m.packs.monthly.next, m.packs.weekly.ready, m.packs.monthly.ready, m.trades.incoming]) : "";
function setMe(m){
  if (!m || !m.user || !m.packs) return false;
  const changed = meSig(m) !== meSig(acct.me);
  acct.me = m; acct.skew = (m.now || Date.now()) - Date.now(); acct.at = Date.now();
  lsSet(ME_KEY, JSON.stringify({k: (acct.token || "").slice(-12), me: m}));
  if (!acct.adopted){ acct.adopted = true; adoptTeam(m); }
  renderAcct(); syncPackDot();
  return changed;
}
function startSession(token, m){
  acct.token = token; acct.adopted = false; lsSet(TOKEN_KEY, token);
  setMe(m);
  const d = $("#signin"); if (d && d.open) d.close();
  toast(m.packs.starter.ready ? `Signed in as ${m.user.handle}. Your starter pack is ready.` : `Signed in as ${m.user.handle}.`);
  resetTrade(); render();
}
function clearSession(){
  acct.token = null; acct.me = null; acct.adopted = false;
  lsSet(TOKEN_KEY, null); lsSet(ME_KEY, null);
  clearTimeout(teamTimer); teamTimer = 0; teamLast = "";
  sq = {active: 0, list: [0, 1, 2].map(blankSquad)}; lsSet(SQ_KEY, null);   /* squads live in the account */
  resetTrade(); renderAcct(); syncPackDot();
}
function sessionLost(){ if (!acct.token) return; clearSession(); toast(ERR["sign in"]); render(); }
async function signOut(){
  const t = acct.token; if (!t) return;
  try { await flushTeam(); } catch(e){}
  try { await api("/auth/logout", {method: "POST"}); } catch(e){}
  try { if (window.google && google.accounts && google.accounts.id) google.accounts.id.disableAutoSelect(); } catch(e){}
  clearSession(); toast("Signed out."); render();
}
let meBusy = null;
function refreshMe(){
  if (!acct.token) return Promise.resolve(false);
  if (meBusy) return meBusy;
  meBusy = api("/me").then(d => {
    const before = acct.me ? acct.me.trades.incoming : 0;
    const changed = setMe(d.me);
    if (acct.me && acct.me.trades.incoming > before && acct.at && before >= 0 && !acct.booting) toast(acct.me.trades.incoming - before === 1 ? "You have a new trade offer." : "You have new trade offers.");
    return changed;
  }).catch(() => false).then(x => { meBusy = null; return x; });
  return meBusy;
}
/* a quiet refresh: redraw only when something changed and the person isn't in the middle of building a trade */
async function softRefresh(){
  if (!acct.token || document.hidden) return;
  const changed = await refreshMe();
  if (!changed) return;
  if (state.tab === "trade" && (tr.view === "offer" || tr.view === "new")){ syncTradeBadges(); return; }
  if (state.tab === "trade" && tr.view === "offers") loadTrades();
  render();
}
(function boot(){
  if (!ON_SITE || !API) return;
  const t = lsGet(TOKEN_KEY);
  const dev = /^(localhost|127\.0\.0\.1)$/.test(location.hostname) ? window.__VALCARDS_DEV_LOGIN : null;   /* local tests only; the live API refuses it */
  if (t && /^[a-f0-9]{64}$/.test(t)){
    acct.token = t; acct.booting = true;
    const c = lsJSON(ME_KEY);
    if (c && c.k === t.slice(-12) && c.me && c.me.user && c.me.packs && c.me.owned){ acct.me = c.me; acct.skew = 0; acct.adopted = true; }   /* last known state, so the page doesn't flash gray */
    api("/me").then(d => { acct.adopted = false; setMe(d.me); }).catch(() => {}).then(() => { acct.booting = false; render(); });
  } else if (dev){
    acct.booting = true;
    api("/auth/dev", {body: {name: String(dev), tz: new Date().getTimezoneOffset()}, auth: false})
      .then(d => { acct.token = d.token; lsSet(TOKEN_KEY, d.token); setMe(d.me); }).catch(() => {}).then(() => { acct.booting = false; render(); });
  }
  setInterval(softRefresh, 60000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden && Date.now() - acct.at > 20000) softRefresh(); });
})();

/* Sign in with Google: the script is only loaded on the real site */
const gsi = {state: GOOGLE_CLIENT_ID ? "idle" : "none", init: false};
function loadGSI(){
  if (!ON_SITE || !GOOGLE_CLIENT_ID || gsi.state === "loading" || gsi.state === "ready") return;
  gsi.state = "loading";
  const s = document.createElement("script"); s.src = "https://accounts.google.com/gsi/client"; s.async = true; s.defer = true;
  s.onload = () => { gsi.state = window.google && google.accounts && google.accounts.id ? "ready" : "failed"; drawGoogle(); };
  s.onerror = () => { gsi.state = "failed"; s.remove(); drawGoogle(); };
  document.head.appendChild(s);
}
async function onGoogle(resp){
  const box = $("#gstate");
  if (!resp || !resp.credential){ if (box) box.textContent = "Google sign-in didn't go through. Try again."; return; }
  if (box) box.textContent = "Signing you in…";
  try {
    const d = await api("/auth/google", {body: {credential: resp.credential, tz: new Date().getTimezoneOffset()}, auth: false});
    startSession(d.token, d.me);
  } catch(e){ if (box) box.textContent = errText(e); toast(errText(e)); }
}
function drawGoogle(){
  const box = $("#gbtn"); if (!box) return;
  const st = $("#gstate"); if (st) st.textContent = "";
  if (gsi.state === "none"){ box.innerHTML = `<div class="ac-gph"><span class="ac-gico" aria-hidden="true">G</span><span>Sign in with Google</span></div>`; if (st) st.textContent = "Google sign-in isn't switched on for this copy of the site yet."; return; }
  if (gsi.state === "failed"){ box.innerHTML = `<button type="button" class="tbtn" data-gretry>Try again</button>`; if (st) st.textContent = "Google sign-in could not load. Check your connection or content blocker."; return; }
  if (gsi.state !== "ready"){ box.innerHTML = `<div class="ac-gph is-wait"><span>Loading Google sign-in…</span></div>`; loadGSI(); return; }
  try {
    if (!gsi.init){ google.accounts.id.initialize({client_id: GOOGLE_CLIENT_ID, callback: onGoogle, ux_mode: "popup", auto_select: false, cancel_on_tap_outside: true}); gsi.init = true; }
    box.innerHTML = "";
    google.accounts.id.renderButton(box, {type: "standard", theme: "filled_black", size: "large", shape: "rectangular", text: "signin_with", logo_alignment: "left", width: Math.min(320, Math.max(220, box.clientWidth || 280))});
  } catch(e){ gsi.state = "failed"; drawGoogle(); }
}
if (ON_SITE && GOOGLE_CLIENT_ID && !lsGet(TOKEN_KEY)) setTimeout(loadGSI, 1200);

/* ---------- small dialogs: sign in, change name, confirm ---------- */
function makeDialog(id, label, inner){
  let d = document.getElementById(id);
  if (!d){
    d = document.createElement("dialog"); d.className = "dlg pick acd"; d.id = id;
    d.addEventListener("click", e => { if (e.target === d || e.target.closest("[data-close]")) d.close(); });
    document.body.appendChild(d);
  }
  d.setAttribute("aria-labelledby", id + "-t");
  d.innerHTML = `<div class="p-box"><div class="p-head"><h2 id="${id}-t">${esc(label)}</h2><button type="button" data-close>Close</button></div>${inner}</div>`;
  return d;
}
function openSignIn(){
  if (!ON_SITE || signedIn()) return;
  const d = makeDialog("signin", "Sign in", `
    <p class="ac-lead">Sign in with Google to own cards, open packs and trade.</p>
    <ul class="ac-points"><li><b>10</b>A free starter pack with a PRIME and a special card</li><li><b>3</b>Daily, weekly and monthly packs</li><li><b>1:1</b>Card swaps with other collectors</li></ul>
    <div class="ac-g" id="gbtn"></div>
    <p class="ac-state" id="gstate" role="status"></p>
    <p class="ac-fine">We keep your Google account ID and the player name you choose. No email, no password. Your club is saved to your Google account, so it follows you to any device. <a href="privacy.html" target="_blank" rel="noopener">Privacy</a> · <a href="terms.html" target="_blank" rel="noopener">Terms</a></p>`);
  if (!d.open) d.showModal();
  drawGoogle();
  const f = $("#gbtn [tabindex], #gbtn button, #gbtn iframe", d) || $("[data-close]", d); if (f) f.focus();
}
function openHandle(){
  if (!signedIn()) return;
  const d = makeDialog("handledlg", "Player name", `
    <form class="ac-form" id="handleform" novalidate>
      <label for="handlein">The name other collectors see and use to find you</label>
      <input class="search" id="handlein" name="handle" value="${esc(acct.me.user.handle)}" minlength="3" maxlength="16" pattern="[A-Za-z0-9_]{3,16}" autocomplete="off" autocapitalize="off" spellcheck="false" required aria-describedby="handlehelp handleerr">
      <p class="ac-fine" id="handlehelp">3 to 16 letters, numbers or _.</p>
      <p class="ac-err" id="handleerr" role="alert"></p>
      <div class="ac-row"><button type="submit" class="tbtn hot">Save name</button><button type="button" class="tbtn" data-close>Cancel</button></div>
    </form>`);
  d.showModal(); const inp = $("#handlein"); inp.focus(); inp.select();
  $("#handleform").addEventListener("submit", async e => {
    e.preventDefault();
    const v = inp.value.trim(), err = $("#handleerr"), btn = $("#handleform [type=submit]");
    if (!/^[A-Za-z0-9_]{3,16}$/.test(v)){ err.textContent = "Names are 3 to 16 letters, numbers or _."; inp.focus(); return; }
    if (v === acct.me.user.handle){ d.close(); return; }
    btn.disabled = true; err.textContent = "";
    try { const r = await api("/me", {method: "PATCH", body: {handle: v}}); setMe(r.me); d.close(); toast(`You're now ${r.me.user.handle}.`); if (state.tab === "trade") render(); }
    catch(x){ err.textContent = errText(x); btn.disabled = false; inp.focus(); }
  });
}
function confirmBox(title, bodyHTML, okLabel){
  return new Promise(resolve => {
    const d = makeDialog("confirmdlg", title, `${bodyHTML}<div class="ac-row"><button type="button" class="tbtn hot" data-ok>${esc(okLabel)}</button><button type="button" class="tbtn" data-close>Back</button></div>`);
    let ok = false;
    $("[data-ok]", d).addEventListener("click", () => { ok = true; d.close(); });
    d.addEventListener("close", () => resolve(ok), {once: true});
    d.showModal(); $("[data-ok]", d).focus();
  });
}

/* ---------- header: account chip ---------- */
function renderAcct(){
  const box = $("#acct"); if (!box) return;
  document.body.classList.toggle("offsite", !ON_SITE);
  document.body.classList.toggle("signed-in", signedIn());
  if (!ON_SITE){ box.innerHTML = `<a class="acct-btn" href="${SITE_URL}" target="_blank" rel="noopener">Play on valcards.app</a>`; return; }
  if (!signedIn()){ box.innerHTML = acct.booting ? `<span class="acct-btn is-wait" aria-hidden="true">…</span>` : `<button type="button" class="acct-btn hot" data-signin>Sign in</button>`; return; }
  const me = acct.me, n = me.trades.incoming, wasOpen = !!$("#acctmenu:not([hidden])");
  box.innerHTML = `<button type="button" class="acct-btn" id="acctbtn" aria-haspopup="true" aria-expanded="${wasOpen}" aria-controls="acctmenu" aria-label="Account: ${esc(me.user.handle)}${n ? ", " + plural(n, "trade offer") + " waiting" : ""}">
      <i class="acct-av" aria-hidden="true">${esc(me.user.handle.charAt(0).toUpperCase())}</i><span class="acct-name">${esc(me.user.handle)}</span>${n ? `<b class="acct-n" aria-hidden="true">${n > 9 ? "9+" : n}</b>` : ""}<svg class="acct-car" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1.5l5 5 5-5" fill="none" stroke="currentColor" stroke-width="2"/></svg></button>
    <div class="acct-menu" id="acctmenu" role="menu" aria-label="Account"${wasOpen ? "" : " hidden"}>
      <p class="am-who"><b>${esc(me.user.handle)}</b><span>${plural(club_count(), "card")} in your club</span></p>
      <button type="button" role="menuitem" data-am="offers">Trade offers${n ? `<i>${n}</i>` : ""}</button>
      <button type="button" role="menuitem" data-am="club">Your club</button>
      <button type="button" role="menuitem" data-am="name">Change name</button>
      <button type="button" role="menuitem" data-am="out">Sign out</button>
    </div>`;
}
function acctMenu(open){
  const m = $("#acctmenu"), b = $("#acctbtn"); if (!m || !b) return;
  m.hidden = !open; b.setAttribute("aria-expanded", open ? "true" : "false");
  if (open){ const f = $("[role=menuitem]", m); if (f) f.focus(); }
}
function menuKeys(e, menu, close){
  const items = $$("[role=menuitem]", menu), i = items.indexOf(document.activeElement);
  if (e.key === "Escape"){ e.preventDefault(); e.stopPropagation(); close(true); }
  else if (e.key === "ArrowDown"){ e.preventDefault(); items[(i + 1) % items.length].focus(); }
  else if (e.key === "ArrowUp"){ e.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
  else if (e.key === "Home"){ e.preventDefault(); items[0].focus(); }
  else if (e.key === "End"){ e.preventDefault(); items[items.length - 1].focus(); }
  else if (e.key === "Tab") close(false);
}
function goTab(tab, extra){
  $$("dialog[open]").forEach(d => { if (!d.classList.contains("pfx-dlg")) d.close(); });
  state.tab = tab; state.page = 1; Object.assign(state, extra || {});
  renderFilters(); render();
  window.scrollTo(0, Math.min(window.scrollY, $("header.top").offsetTop));
}

/* ---------- sign-in invitations and the claude.ai notice ---------- */
const PACK_META = {
  starter: {title: "Starter pack", sub: "10 cards"},
  daily: {title: "Daily pack", sub: "3 cards"},
  weekly: {title: "Weekly special", sub: "2 PRIME + 1 special"},
  monthly: {title: "Monthly ICON", sub: "2 ICON + 1 MVP"}
};
/* the pack on the shelf uses the opening scene's own markup, so the two match and one can fly into the other */
const PACK_N = {starter: 10, daily: 3, weekly: 3, monthly: 3};
const PACK_ART = kind => {
  const m = PACK_META[kind], n = PACK_N[kind];
  return `<div class="pk-art pk-foil pk-k-${kind}" aria-hidden="true"><i class="pk-glow"></i><i class="pk-floor"></i>` +
    `<div class="pk-pack pfx-k-${kind}" data-pack="${kind}"><div class="pfx-pk-art"><div class="pfx-pk-plate"><div class="pfx-pk-lines"></div>` +
    `<div class="pfx-pk-kick">Val<b>cards</b></div><div class="pfx-pk-no">${n}</div>` +
    `<div class="pfx-pk-emb"><i></i><i></i><i></i><em>${n}</em></div>` +
    `<div class="pfx-pk-name"><b${m.title.length > 14 ? ' class="pfx-long"' : ""}>${esc(m.title)}</b><span>${esc(m.sub)}</span></div></div>` +
    `<div class="pfx-pk-crimp pfx-t"></div><div class="pfx-pk-crimp pfx-b"></div><div class="pfx-pk-sheen"></div></div></div></div>`;
};
function offsiteHTML(){
  return `<div class="gate is-off"><div class="gate-art">${PACK_ART("starter")}</div><div class="gate-t"><b>Packs, your club and trading are on valcards.app</b>
    <span>They need an account, and this copy can't sign you in. Every card and rating is still here to browse.</span>
    <a class="tbtn hot" href="${SITE_URL}" target="_blank" rel="noopener">Open valcards.app</a></div></div>`;
}
function gateHTML(title, text, small){
  if (!ON_SITE) return offsiteHTML();
  if (acct.booting) return `<p class="tr-wait" role="status">Loading your account…</p>`;
  return `<div class="gate${small ? " is-small" : ""}">${small ? "" : `<div class="gate-art">${PACK_ART("starter")}</div>`}<div class="gate-t"><b>${esc(title)}</b><span>${esc(text)}</span>
    <button type="button" class="tbtn hot" data-signin>Sign in with Google</button></div></div>`;
}
function starterCTA(){
  if (!ON_SITE || acct.booting || starterDone()) return "";
  if (!signedIn()) return `<div class="starter-cta"><b>New here?</b><span>Every card is here to browse. Sign in to own them: your free starter pack has 10, with a PRIME and a special card.</span><button type="button" class="tbtn hot" data-signin>Sign in</button></div>`;
  return `<div class="starter-cta"><b>Your starter pack is waiting</b><span>Cards stay gray until they're in your club. The starter has 10, with a PRIME and a special card.</span><button type="button" class="tbtn hot" data-gopacks>Open starter pack</button></div>`;
}
function acctSub(tab, dflt){
  const where = "Packs, your club and trading are on valcards.app.";
  if (!ON_SITE) return tab === "cards" ? dflt.replace(" Gray cards aren't in your club yet.", "") : tab === "events" ? dflt : where;
  if (tab === "trade") return signedIn() ? "Swap cards with other collectors. Send a direct offer, or post a swap on the public board." : "Browse the public trade board. Sign in to make a swap.";
  if (!signedIn()){
    if (tab === "cards") return dflt.replace("Gray cards aren't in your club yet.", "Sign in to start collecting them.");
    if (tab === "packs") return "Sign in with Google to open packs. Picks work without an account.";
    if (tab === "club") return "Sign in to start your club.";
    if (tab === "team") return "Sign in to build a team from your cards.";
    return dflt;
  }
  if (tab === "packs") return starterDone() ? "Five picks a day open your daily pack. A special pack every 7 days, an ICON pack every 30." : "Open your starter pack: 10 cards, with a PRIME and a special card in it.";
  return dflt;
}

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
    pos: c.coach ? "COACH" : c.pos, ovr: c.coach ? "" : c.ovr, label: c.label || TIER_NAME[c.tier] || (c.coach ? "Head coach" : ""),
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
  const line = !p ? "Picks work without an account. They only feed the fan rating. Sign in and five picks a day also open a daily pack."
    : !starterDone() ? "Picks count now. Open your starter pack to start earning daily packs."
    : p.daily.opened ? "Today's pack is open. Extra picks still count toward the fan rating."
    : need ? `${need} more ${need === 1 ? "pick" : "picks"} and today's pack opens by itself.`
    : "Daily pack unlocked. Extra picks still count toward the fan rating.";
  return `<div class="picks" id="picks">
    <div class="pk-head">${dots}
      <h3>Who's better? <span>Two ${esc(POS_NAME[a.pos] || "players")}, ratings hidden</span></h3>
      <p>${esc(line)}</p></div>
    <div class="pk-pair">
      <div class="pk-choice" role="button" tabindex="0" data-pick="0" aria-label="Pick ${esc(a.ign)}, ${esc(a.team_full)}">${blindCard(a)}<span class="pk-who"><b>${esc(a.ign)}</b>${esc(a.team_full)}</span></div>
      <span class="pk-vs" aria-hidden="true">VS</span>
      <div class="pk-choice" role="button" tabindex="0" data-pick="1" aria-label="Pick ${esc(b.ign)}, ${esc(b.team_full)}">${blindCard(b)}<span class="pk-who"><b>${esc(b.ign)}</b>${esc(b.team_full)}</span></div>
    </div>
    <div class="pk-foot"><button type="button" class="tbtn" data-skip>Can't decide, show another pair</button>${p && p.daily.ready ? `<button type="button" class="tbtn hot" data-open-pack="daily">Open daily pack</button>` : !p ? `<button type="button" class="tbtn hot" data-signin>Sign in for daily packs</button>` : ""}</div>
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
    if (!unlocked){ const nb = $("#picks .pk-choice"); if (nb) nb.focus({preventScroll: true}); }
  }
  if (unlocked){ toast("Five picks. Here's your daily pack."); openPack("daily", true); }
}

/* ---------- Packs tab ---------- */
/* one .pk-tile per pack; data-state: ready | wait | progress | opened | locked */
const PACK_FACT = {
  starter: "10 cards: a PRIME, a special card, a head coach and seven more.",
  daily: "3 cards after five picks.",
  weekly: "2 PRIME cards and an MVP, CHAMP or WINNER.",
  monthly: "2 ICON cards and an MVP."
};
const PACK_EVERY = {starter: "Free with sign-in", daily: "Every day", weekly: "Every 7 days", monthly: "Every 30 days"};
function tileHTML(kind){
  const p = packsOf(), meta = PACK_META[kind];
  let st = "locked", tag = "Locked", body = `<p>${PACK_FACT[kind]}</p>`, btn = "", ready = false;
  const open = `<button type="button" class="tbtn hot" data-open-pack="${kind}">Open</button>`;
  const day = t => esc(new Date(t).toLocaleDateString("en-US", {weekday: "short", month: "short", day: "numeric"}));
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
      btn = `<button type="button" class="tbtn" data-goto-picks>Pick players</button>`;
    }
  } else {
    const t = p[kind], week = kind === "weekly"; ready = t.ready;
    if (ready){ st = "ready"; tag = "Ready"; body = `<p>${week ? "2 PRIME cards of players you own, plus an MVP, CHAMP or WINNER." : PACK_FACT.monthly}</p>`; btn = open; }
    else { st = "wait"; tag = "Opened"; body = timer("Next one in", t.next, week ? WEEK_MS : MONTH_MS, `Opens ${day(t.next)}, ${week ? "7" : "30"} days after your last one`); }
  }
  return `<div class="pk-tile${ready ? " ready" : ""}${p ? "" : " is-locked"}" data-tile="${kind}" data-state="${st}">${PACK_ART(kind)}<div class="pk-body"><span class="pk-tag">${esc(tag)}</span><h3>${esc(meta.title)}</h3>${body}${btn}</div></div>`;
}
function refreshTiles(){ $$(".pk-tile[data-tile]").forEach(t => { t.outerHTML = tileHTML(t.dataset.tile); }); }
const KIND_NAME = {starter: "Starter pack", daily: "Daily pack", weekly: "Weekly special", monthly: "Monthly ICON"};
function oddsHTML(){
  return `<details class="odds"><summary>What's in each pack</summary><div class="odds-b">
      <p><b>Starter</b> (once, when you first sign in): an MVP, CHAMP or WINNER card (WINNER 60%, CHAMP 30%, MVP 10%); one player's season card together with his PRIME (70+ 45%, 80+ 40%, 90+ 15%); six season cards; a head coach.</p>
      <p><b>Daily</b> (3 cards, after ${PICKS_NEEDED} picks; resets at your midnight): each card is a season card 85%, a PRIME 8%, a head coach 5%, an MVP, CHAMP or WINNER 2%. Season cards: 50+ 16%, 60+ 30%, 70+ 33%, 80+ 16%, 90+ 5%. It opens by itself after your fifth pick.</p>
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
    <button type="button" class="tbtn hot" data-signin>Sign in with Google</button></div>`;
}
function packShelfHTML(){
  const p = packsOf();
  const kinds = starterDone() ? ["daily", "weekly", "monthly"] : ["starter", "daily", "weekly", "monthly"];
  return `<div class="pk-shelf pk-n${kinds.length}${p ? "" : " is-out"}${ON_SITE ? "" : " is-off"}"><div class="pk-scene">${p || !ON_SITE ? "" : packGateHTML()}<div class="pk-grid">${kinds.map(tileHTML).join("")}</div></div></div>`;
}
function packsHTML(){
  if (!ON_SITE) return `<section class="sec packs"><h2>Packs<small>On valcards.app</small></h2>${offsiteHTML()}${packShelfHTML()}${oddsHTML()}</section>`;
  const p = packsOf();
  const log = packLog().slice(0, 8).map(x => {
    const d = new Date(x.t), cs = (x.ids || []).map(byId).filter(Boolean).sort((a, b) => rrank(b) - rrank(a));
    return `<li><b>${esc(KIND_NAME[x.k] || x.k)}</b><span>${esc(d.toLocaleDateString("en-US", {month: "short", day: "numeric"}))}</span><span class="pl-cards">${cs.map(c => `<i class="r-${esc(rarityOf(c))}">${esc(c.ign)}${c.coach ? "" : " " + esc(c.ovr)}</i>`).join("")}</span></li>`;
  }).join("");
  return `<section class="sec packs"><h2>Packs<small>${!p ? "Sign in to open them" : starterDone() ? "Daily, weekly and monthly packs. Every card you pull joins your club and can go in My Team" : "Start with your free starter pack"}</small></h2>
    ${packShelfHTML()}
    <div id="picks-slot">${picksHTML()}</div>
    ${oddsHTML()}
    ${log ? `<div class="pk-log"><h3>Recent packs on this device</h3><ul>${log}</ul></div>` : ""}
  </section>`;
}
function afterPacks(){ syncPackDot(); }
function clubHTML(){
  if (!signedIn()) return `<section class="sec club"><h2>Your club<small>${ON_SITE ? "The cards you own" : "On valcards.app"}</small></h2>${gateHTML("Sign in to start your club", "Your club is every card you own. It's saved to your Google account, so it's the same on your phone and your computer.")}</section>`;
  const all = ALL.concat(COACHES), own = all.filter(c => owns(c.id));
  const SETS = [["all", "All"], ["season", "Season"], ["prime", "PRIME"], ["event", "MVP/CHAMP/WINNER"], ["icon", "ICON"], ["coach", "Coaches"], ["dupes", "Duplicates"]];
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
    ${cs.length ? pg + `<div class="grid">${page.map(c => `<div class="cl-c"${ownedN(c.id) > 1 ? ` data-n="×${ownedN(c.id)}"` : ""}>${cardHTML(c)}</div>`).join("")}</div>` + pg
      : `<p class="empty-note">${own.length ? (state.club === "dupes" ? "No duplicates yet. Spare copies show up here, ready to trade." : "No cards in your club match.") : `Your club is empty. <a href="#packs" data-gopacks>Open your starter pack</a>.`}</p>`}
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
  main.innerHTML = `<section class="sec tb"><h2>My Team<small>${ON_SITE ? "Built from the cards you own" : "On valcards.app"}</small></h2>${gateHTML("Sign in to build your team", "Pick five players and a head coach from the cards in your club. Your squads are saved to your account.")}</section>`;
  return true;
}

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
  return new Date(t).toLocaleDateString("en-US", {month: "short", day: "numeric"});
}
function miniHTML(x, o){
  o = o || {};
  if (!x.c) return `<div class="mc mc-x"><span class="mc-unk">Retired card</span></div>`;
  const c = x.c, lab = nameOf(c) + (x.n > 1 ? ", " + x.n + " copies" : "") + (o.lack ? ". You don't have this." : "");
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
    left = `<div class="deal-side"><h4>${mine ? "You give" : "You get"}</h4>${minisHTML(t.give)}</div>`;
    right = `<div class="deal-side"><h4>${mine ? "You want" : "You give"}</h4>${minisHTML(t.get, mine || !signedIn() ? null : {lackOf: acct.me.owned})}</div>`;
    foot = mine ? `<button type="button" class="tbtn" data-tr-act="cancel" data-kind="board">Cancel listing</button>`
      : !signedIn() ? `<button type="button" class="tbtn hot" data-signin>Sign in to take it</button>`
      : can ? `<button type="button" class="tbtn hot" data-tr-act="take">Take this swap</button><button type="button" class="tbtn" data-user="${esc(t.from.id)}" data-handle="${esc(t.from.handle || "")}">Make another offer</button>`
      : `<span class="deal-need">You don't own what they want.</span><button type="button" class="tbtn" data-user="${esc(t.from.id)}" data-handle="${esc(t.from.handle || "")}">Offer something else</button>`;
  } else {
    const other = mine ? (t.to || t.taker) : t.from, done = t.status === "accepted", open = t.status === "open";
    const iGive = mine ? t.give : t.get, iGet = mine ? t.get : t.give;
    head = `<span class="deal-who">${listing ? (mine ? (other ? `Your listing, taken by ${userBtn(other)}` : "Your listing") : `Listing by ${userBtn(other)}`) : mine ? `To ${userBtn(other)}` : `From ${userBtn(other)}`}</span>`;
    left = `<div class="deal-side"><h4>${done ? "You got" : "You get"}</h4>${minisHTML(iGet)}</div>`;
    right = `<div class="deal-side"><h4>${done ? "You gave" : "You give"}</h4>${minisHTML(iGive, open && !mine ? {lackOf: acct.me ? acct.me.owned : {}} : null)}</div>`;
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
  const chip = $("#bdchip"); if (chip) chip.innerHTML = fc ? `<span class="tr-chip">${b.side === "want" ? "Wanting" : b.side === "give" ? "Giving" : "With"} <b>${esc(nameOf(fc))}</b><button type="button" data-bd-clear aria-label="Clear the card filter">×</button></span>` : "";
  if (b.list == null){ box.innerHTML = `<p class="tr-wait" role="status">Loading the board…</p>`; return; }
  const filtered = !!(b.card || b.q.trim());
  const n = b.list.length;
  box.innerHTML = (b.err ? `<p class="tr-err" role="alert">${esc(b.err)}</p>` : "") +
    `<p class="tr-count" role="status">${n ? plural(n, "open listing") + (filtered ? " match" + (n === 1 ? "es" : "") : "") : ""}</p>` +
    (n ? `<div class="deals">${b.list.map(t => dealHTML(t, "board")).join("")}</div>`
       : b.err ? "" : `<div class="tr-empty"><b>${filtered ? "No open listings match" : "The board is empty"}</b><span>${fc && b.side !== "want" ? `Nobody is giving ${esc(nameOf(fc))} right now. Post a listing that asks for it and wait for a taker.` : filtered ? "Try another player, or switch sides." : "Be the first: post a card you can spare and name what you want for it."}</span>${signedIn() ? `<button type="button" class="tbtn hot" data-tr-new${fc && b.side !== "want" ? ` data-want="${esc(fc.id)}"` : ""}>${fc && b.side !== "want" ? "Ask for this card" : "New listing"}</button>` : `<button type="button" class="tbtn hot" data-signin>Sign in to post</button>`}</div>`);
}
function boardHTML(){
  const b = tr.board;
  return `<div class="tr-bar">
      <input class="search" id="bdq" type="search" value="${esc(b.q)}" placeholder="Filter by player or card" aria-label="Filter listings by player or card" autocomplete="off" spellcheck="false">
      <div class="seg" role="group" aria-label="Which side of the listing" id="bdside">${[["", "Either side"], ["give", "They give"], ["want", "They want"]].map(([k, lab]) => `<button type="button" data-bd-side="${k}" aria-pressed="${b.side === k}">${lab}</button>`).join("")}</div>
      ${signedIn() ? `<button type="button" class="tbtn hot tr-new" data-tr-new>New listing</button>` : ""}
    </div>
    <div id="bdchip"></div>
    ${signedIn() ? "" : gateHTML("Sign in to trade", "Anyone can browse the board. Sign in to take a swap or post your own.", true)}
    <div id="bdlist"></div>`;
}
/* ----- offers and my listings ----- */
function offersHTML(){
  const d = tr.data;
  if (!d) return tr.dataErr ? `<p class="tr-err" role="alert">${esc(tr.dataErr)}</p><button type="button" class="tbtn" data-tr-reload>Try again</button>` : `<p class="tr-wait" role="status">Loading your offers…</p>`;
  const grp = (title, list, empty, mode) => `<section class="tr-grp"><h3>${esc(title)}<i>${list.length}</i></h3>${list.length ? `<div class="deals">${list.map(t => dealHTML(t, mode)).join("")}</div>` : `<p class="tr-none">${empty}</p>`}</section>`;
  return (tr.dataErr ? `<p class="tr-err" role="alert">${esc(tr.dataErr)}</p>` : "") +
    grp("Incoming", d.incoming, "No offers waiting for you.", "offer") +
    grp("Outgoing", d.outgoing, `Nothing sent. <button type="button" class="lnk" data-trv="offer">Send an offer</button> to another player.`, "offer") +
    grp("History", d.history, "Finished trades show up here.", "offer");
}
function mineHTML(){
  const d = tr.data;
  if (!d) return tr.dataErr ? `<p class="tr-err" role="alert">${esc(tr.dataErr)}</p><button type="button" class="tbtn" data-tr-reload>Try again</button>` : `<p class="tr-wait" role="status">Loading your listings…</p>`;
  return `<div class="tr-bar"><p class="tr-lead">Your open listings on the public board. You can have 10 at a time. Cards stay in your club until someone takes the swap.</p><button type="button" class="tbtn hot tr-new" data-tr-new>New listing</button></div>` +
    (d.listings.length ? `<div class="deals">${d.listings.map(t => dealHTML(t, "board")).join("")}</div>` : `<div class="tr-empty"><b>No open listings</b><span>Post a card you can spare and name what you want for it. Anyone who owns it can take the swap.</span></div>`);
}
/* ----- card pickers (used by offers and listings) ----- */
function pickerHTML(key, title, hint){
  return `<section class="pkr" data-pkr="${key}" aria-label="${esc(title)}"><div class="pkr-h"><h4>${esc(title)}</h4><span class="pkr-n" data-pkr-n></span></div>
    ${hint ? `<p class="pkr-hint">${esc(hint)}</p>` : ""}
    <div class="pkr-tools"><input class="search" type="search" data-pkr-q placeholder="Search player or team" aria-label="Search ${esc(title)}" autocomplete="off" spellcheck="false">${tr.pk[key] && tr.pk[key].dupes != null ? `<label class="tog pkr-d"><input type="checkbox" data-pkr-dupes${tr.pk[key].dupes ? " checked" : ""}><span>Duplicates only</span></label>` : ""}</div>
    <div class="pkr-grid" data-pkr-grid></div></section>`;
}
function setPicker(key, pool, sel, o){ tr.pk[key] = Object.assign({pool, sel, q: "", shown: 24, dupes: null}, o || {}); }
function drawPicker(key){
  const p = tr.pk[key], box = $(`[data-pkr="${key}"]`); if (!p || !box) return;
  const q = norm(p.q.trim());
  let list = p.pool().filter(x => x.c && (!q || x.c._q.indexOf(q) >= 0) && (!p.dupes || x.max > 1 || p.sel[x.c.id]));
  list.sort((a, b) => raritySort(a.c, b.c));
  const total = list.length, kinds = Object.keys(p.sel).length;
  $("[data-pkr-n]", box).textContent = kinds ? `${plural(sumN(p.sel), "card")} picked` : "";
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
  const b = $("#trsend"); b.disabled = !ok || tr.busy;
  $("#trsum-help").textContent = ok ? "" : "Pick at least one card on each side.";
}
function summaryHTML(isOffer){
  const o = isOffer ? tr.offer : tr.listing;
  const give = `<div class="tr-sum-s"><h4>You give</h4><div class="tr-chips" id="trsum-give"></div></div>`, get = `<div class="tr-sum-s"><h4>${isOffer ? "You get" : "You want"}</h4><div class="tr-chips" id="trsum-get"></div></div>`;
  /* same sides as the two card pickers above it */
  return `<section class="tr-sum" id="trsum" aria-label="${isOffer ? "Your offer" : "Your listing"}">
    ${isOffer ? get : give}<span class="deal-x">${SWAP}</span>${isOffer ? give : get}
    <div class="tr-sum-n"><label for="trnote">Note (optional)</label><input class="search" id="trnote" maxlength="140" value="${esc(o.note)}" placeholder="${isOffer ? "Say why it's a fair swap" : "Anything takers should know"}" autocomplete="off"></div>
    <div class="tr-sum-a"><span class="tr-help" id="trsum-help" role="status"></span><button type="button" class="tbtn hot" id="trsend" data-tr-send disabled>${isOffer ? "Send offer" : "Post listing"}</button><button type="button" class="tbtn" data-tr-back>${isOffer ? "Start over" : "Cancel"}</button></div>
  </section>`;
}
const myPool = () => Object.keys(acct.me ? acct.me.owned : {}).map(id => ({c: byId(id), max: Math.min(10, acct.me.owned[id])})).filter(x => x.c && x.max > 0);
const ALL_WANT = ALL.filter(c => c.attrs && !c.unrated).concat(COACHES);
/* ----- direct offers ----- */
function offerHTML(){
  const o = tr.offer;
  if (!o.user){
    const pre = Object.keys(o.give).length;
    return `<div class="tr-find"><label for="trwho">Find a player by name</label>
        <input class="search" id="trwho" type="search" value="${esc(o.q)}" placeholder="Start typing a player name" autocomplete="off" autocapitalize="off" spellcheck="false" aria-describedby="trwho-h" aria-controls="trusers">
        <p class="tr-lead" id="trwho-h">${pre ? `You're offering ${chipsHTML(o.give)}. Pick who gets the offer.` : "Pick a player to see their club, then choose cards from both sides."}</p>
        <div class="u-list" id="trusers" role="group" aria-label="Players" aria-live="polite"></div></div>`;
  }
  return `<div class="tr-to"><i class="acct-av" aria-hidden="true">${esc(o.user.handle.charAt(0).toUpperCase())}</i><div><span>Offer to</span><b>${esc(o.user.handle)}</b></div>
      <span class="tr-to-n">${o.theirs ? plural(sumN(o.theirs), "card") : ""}</span><button type="button" class="tbtn" data-tr-change>Change player</button></div>
    ${o.err ? `<p class="tr-err" role="alert">${esc(o.err)}</p>` : !o.theirs ? `<p class="tr-wait" role="status">Loading ${esc(o.user.handle)}'s club…</p>` : `
    <div class="tr-two">${pickerHTML("theirs", o.user.handle + "'s cards", "Tap the cards you want.")}${pickerHTML("mine", "Your cards", "Tap the cards you'll give.")}</div>
    ${summaryHTML(true)}`}`;
}
function drawUsers(){
  const box = $("#trusers"); if (!box) return;
  const o = tr.offer, q = o.q.replace(/[^A-Za-z0-9_]/g, "");
  if (q.length < 2){ box.innerHTML = `<p class="tr-none">Type at least 2 letters. Names use letters, numbers and _.</p>`; return; }
  if (o.searching && !o.results){ box.innerHTML = `<p class="tr-wait" role="status">Searching…</p>`; return; }
  const list = o.results || [];
  box.innerHTML = list.length ? list.map(u => u.id === myId()
      ? `<div class="u-row is-me"><i class="acct-av" aria-hidden="true">${esc(u.handle.charAt(0).toUpperCase())}</i><b>${esc(u.handle)}</b><span>That's you</span></div>`
      : `<button type="button" class="u-row" data-user="${esc(u.id)}" data-handle="${esc(u.handle)}"><i class="acct-av" aria-hidden="true">${esc(u.handle.charAt(0).toUpperCase())}</i><b>${esc(u.handle)}</b><span>${plural(u.cards || 0, "card")}</span></button>`).join("")
    : `<p class="tr-none">No player's name starts with "${esc(q)}".</p>`;
}
let userT = 0;
function searchUsers(){
  const o = tr.offer, q = o.q.replace(/[^A-Za-z0-9_]/g, ""), seq = ++o.seq;
  clearTimeout(userT);
  if (q.length < 2){ o.results = null; o.searching = false; drawUsers(); return; }
  o.searching = true; drawUsers();
  userT = setTimeout(async () => {
    try { const d = await api("/users?q=" + encodeURIComponent(q), {auth: false}); if (seq !== o.seq) return; o.results = d.users || []; }
    catch(e){ if (seq !== o.seq) return; o.results = []; toast(errText(e)); }
    o.searching = false; drawUsers();
  }, 220);
}
async function startOffer(user, keepGive){
  if (!signedIn()){ openSignIn(); return; }
  if (user.id === myId()) return toast(ERR["that's you"]);
  const o = tr.offer;
  o.user = {id: user.id, handle: user.handle || "player"}; o.theirs = null; o.err = ""; o.get = {};
  if (!keepGive) o.give = {};
  tr.view = "offer";
  if (state.tab !== "trade") goTab("trade"); else renderTrade();
  const seq = ++o.seq;
  try {
    const [d] = await Promise.all([api("/users/" + encodeURIComponent(user.id), {auth: false}), refreshMe()]);   /* both clubs as they are right now */
    if (seq !== o.seq) return;
    o.user = {id: d.user.id, handle: d.user.handle}; o.theirs = d.owned || {};
  } catch(e){ if (seq !== o.seq) return; o.err = errText(e); }
  if (state.tab === "trade" && tr.view === "offer") renderTrade();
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
  refreshMe().then(changed => { if (changed && state.tab === "trade" && tr.view === "new"){ pruneSel(tr.listing.give, acct.me ? acct.me.owned : {}); drawPicker("lgive"); drawSummary(); } });   /* only the grid is redrawn, so a search being typed is left alone */
}
function listingHTML(){
  return `<div class="tr-to"><div><span>Public board</span><b>New listing</b></div><span class="tr-to-n">Anyone who owns what you want can take it</span></div>
    <div class="tr-two">${pickerHTML("lgive", "You give", "Cards from your club. They stay yours until someone takes the swap.")}${pickerHTML("lwant", "You want", "Any card on the site. Search for it.")}</div>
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
      `<p class="ac-lead">Swaps are final. Once you confirm, the cards change clubs right away.</p>
       <div class="cf-deal"><div><h4>You give</h4><div class="tr-chips">${chipsHTML(t.get)}</div></div><div><h4>You get</h4><div class="tr-chips">${chipsHTML(t.give)}</div></div></div>`, "Confirm swap");
    if (!ok) return;
  }
  tr.busy = true;
  $$(`[data-trade="${CSS.escape(id)}"] .deal-f button`).forEach(b => { b.disabled = true; });
  try {
    const d = await api(`/${act === "take" || kind === "board" ? "board" : "trades"}/${id}/${act}`, {method: "POST"});
    if (d.me) setMe(d.me);
    toast(act === "accept" || act === "take" ? `Swap done. ${gotText(d.trade.give)} joined your club.` : act === "decline" ? "Offer declined." : d.trade.kind === "listing" ? "Listing cancelled." : "Offer cancelled.");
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
  return `<section class="sec trade"><h2>Trade<small>Direct offers and a public board. Every swap is card for card</small></h2>
    <div class="seg tr-seg" role="group" aria-label="Trading" id="trseg">${TR_VIEWS.map(([k, lab]) => `<button type="button" data-trv="${k}" aria-pressed="${cur === k}">${lab}${k === "offers" ? `<i${n ? "" : " hidden"}>${n || ""}</i>` : ""}</button>`).join("")}</div>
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
      setPicker("mine", myPool, o.give, {dupes: tr.pk.mine ? !!tr.pk.mine.dupes : false, q: tr.pk.mine ? tr.pk.mine.q : "", empty: "Your club is empty. Open a pack first."});
    }
    box.innerHTML = offerHTML();
    if (o.user && o.theirs){ $$("[data-pkr]", box).forEach(el => { const p = tr.pk[el.dataset.pkr]; $("[data-pkr-q]", el).value = p.q; drawPicker(el.dataset.pkr); }); drawSummary(); }
    else if (!o.user) drawUsers();
  } else if (tr.view === "new"){
    const l = tr.listing; pruneSel(l.give, acct.me.owned);
    setPicker("lgive", myPool, l.give, {dupes: false, empty: "Your club is empty. Open a pack first."});
    setPicker("lwant", () => ALL_WANT.map(c => ({c, max: 1})), l.want, {empty: "No cards."});
    box.innerHTML = listingHTML();
    ["lgive", "lwant"].forEach(drawPicker); drawSummary();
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
  if (lock && !lock.hidden) lock.textContent = !ON_SITE ? "Collect this card on valcards.app" : signedIn() ? "Not in your club" : "Sign in to collect this card";
  if (add && !owns(c.id)) add.hidden = true;
}
function noteTradeSync(c){ tradeCard = c; tradeMenuClose(false); tradeBtnSync($("#notetrade"), c); }
function cardTradeClick(btn){
  const c = tradeCard; if (!c) return;
  if (!owns(c.id)) return goBoard(c.id, "give");
  if ($("#cardmenu")) return tradeMenuClose(true);
  const m = document.createElement("div"); m.className = "d-menu"; m.id = "cardmenu"; m.setAttribute("role", "menu"); m.setAttribute("aria-label", "Trade " + c.ign);
  m.innerHTML = `<button type="button" role="menuitem" data-cm="list">List on the board</button><button type="button" role="menuitem" data-cm="offer">Offer to a player</button><button type="button" role="menuitem" data-cm="want">See who wants it</button>`;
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
  if (sk){ pair = null; const slot = $("#picks-slot"); if (slot) slot.innerHTML = picksHTML(); const nb = $("#picks .pk-choice"); if (nb) nb.focus({preventScroll: true}); return; }
  if (gp){ const p = $("#picks"); if (p){ p.scrollIntoView({behavior: reduce.matches ? "auto" : "smooth", block: "center"}); const nb = $(".pk-choice", p); if (nb) nb.focus({preventScroll: true}); } return; }
  if (cl){ state.club = cl.dataset.club; state.page = 1; render(); return; }
  if (state.tab !== "trade") return;
  /* trade */
  const t = e.target, q = s => t.closest(s);
  let b;
  if ((b = q("[data-trv]"))){ setTradeView(b.dataset.trv); return; }
  if ((b = q("[data-bd-side]"))){ tr.board.side = b.dataset.bdSide; $$("#bdside button").forEach(x => x.setAttribute("aria-pressed", x === b ? "true" : "false")); loadBoard(); return; }
  if (q("[data-bd-clear]")){ tr.board.card = null; tr.board.side = ""; tr.board.list = null; renderTrade(); loadBoard(); return; }
  if ((b = q("[data-tr-new]"))){ newListing(b.dataset.want ? {want: {[b.dataset.want]: 1}} : null); return; }
  if (q("[data-tr-reload]")){ tr.dataErr = ""; renderTrade(); loadTrades(); return; }
  if ((b = q("[data-tr-act]"))){ const d = b.closest("[data-trade]"); if (d) tradeAct(d.dataset.trade, b.dataset.trAct, b.dataset.kind); return; }
  if ((b = q("[data-user]"))){ startOffer({id: b.dataset.user, handle: b.dataset.handle}, !!b.closest("#trusers")); return; }
  if ((b = q("[data-view-card]"))){ openCard(byId(b.dataset.viewCard), b); return; }
  if ((b = q("[data-pk-add]"))){ pickerClick(b.closest("[data-pkr]").dataset.pkr, b.dataset.pkAdd, 1); return; }
  if ((b = q("[data-pk-sub]"))){ pickerClick(b.closest("[data-pkr]").dataset.pkr, b.dataset.pkSub, -1); return; }
  if ((b = q("[data-pkr-more]"))){ const k = b.closest("[data-pkr]").dataset.pkr; tr.pk[k].shown += 48; drawPicker(k); return; }
  if ((b = q("[data-chip-rm]"))){ const p = tr.pk[b.dataset.chipKey]; if (p){ delete p.sel[b.dataset.chipRm]; drawPicker(b.dataset.chipKey); drawSummary(); const f = $("#trsend"); if (f) f.focus({preventScroll: true}); } return; }
  if (q("[data-tr-change]")){ const o = tr.offer; o.user = null; o.theirs = null; o.get = {}; o.err = ""; renderTrade(); const f = $("#trwho"); if (f) f.focus(); return; }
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
main.addEventListener("keydown", e => {
  if (e.key !== "Enter" && e.key !== " ") return;
  const ch = e.target.closest && e.target.closest(".pk-choice[data-pick]");
  if (ch && e.target === ch){ e.preventDefault(); choose(+ch.dataset.pick); }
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
    else if (what === "club") goTab("club");
    else if (what === "offers"){ tr.view = "offers"; tr.data = null; if (state.tab === "trade"){ renderTrade(); loadTrades(); } else goTab("trade"); }
    return;
  }
  if (!t.closest("#acct")){ const m = $("#acctmenu"); if (m && !m.hidden) acctMenu(false); }
  const tb = t.closest("#dtrade, #notetrade");
  if (tb){ cardTradeClick(tb); return; }
  if (!t.closest("#cardmenu")) tradeMenuClose(false);
  const g = t.closest("[data-gopacks]"); if (!g) return;
  e.preventDefault();
  if (pick.open) pick.close();
  state.tab = "packs"; state.page = 1; renderFilters(); render(); window.scrollTo(0, Math.min(window.scrollY, $("header.top").offsetTop));
});
document.addEventListener("keydown", e => {
  const m = $("#acctmenu");
  if (m && !m.hidden && (m.contains(e.target) || e.target.id === "acctbtn")) menuKeys(e, m, refocus => { acctMenu(false); if (refocus) $("#acctbtn").focus(); });
});
renderAcct(); syncPackDot();
