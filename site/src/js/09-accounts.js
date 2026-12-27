/* ---------- accounts: who you are, the cards you own, packs and trades. Everything is kept by the API; nothing is owned in the browser ---------- */
const ON_SITE = /(^|\.)valcards\.app$|^localhost$|^127\.0\.0\.1$/.test(location.hostname);   /* claude.ai blocks outside requests and iframes */
const GOOGLE_CLIENT_ID = __GOOGLE_CLIENT_ID__;
const API = String(VOTE_URL || "").replace(/\/$/, "");
const SITE_URL = "https://valcards.app/";
if (!ON_SITE) $$(".f-links a").forEach(a => { a.href = SITE_URL + a.getAttribute("href"); a.target = "_blank"; a.rel = "noopener"; });   /* those pages are only on the site */
const avatar = name => `<i class="acct-av" aria-hidden="true" data-i="${esc(name.charAt(0).toUpperCase())}"></i>`;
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
  if (state.owned){ state.owned = false; renderFilters(); }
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
    if (c && c.k === t.slice(-12) && c.me && c.me.user && c.me.packs && c.me.owned){ acct.me = c.me; acct.skew = 0; acct.adopted = true; }   /* last known state, so the check marks are there at once */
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
/* fetched when someone reaches for a sign-in button (or opens the sign-in box), not for every visitor */
["pointerover", "touchstart", "focusin"].forEach(ev => document.addEventListener(ev, e => { if (!signedIn() && e.target.closest && e.target.closest("[data-signin]")) loadGSI(); }, {passive: true}));

/* ---------- small dialogs: sign in, change name, confirm ---------- */
function makeDialog(id, label, inner){
  let d = document.getElementById(id);
  if (!d){
    d = document.createElement("dialog"); d.className = "dlg pick acd"; d.id = id; d.tabIndex = -1;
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
    <ul class="ac-points"><li><b>10</b>cards in your free starter pack</li><li><b>3</b>more packs: daily, weekly and monthly</li><li><b>1:1</b>card swaps with other collectors</li></ul>
    <div class="ac-g" id="gbtn"></div>
    <p class="ac-state" id="gstate" role="status"></p>
    <p class="ac-fine">We keep your Google account ID and the username you choose. No email, no password. Your cards are saved to your account, so they're the same on every device. <a href="privacy.html" target="_blank" rel="noopener">Privacy</a> · <a href="terms.html" target="_blank" rel="noopener">Terms</a></p>`);
  if (!d.open) d.showModal();
  drawGoogle();
  d.focus({preventScroll: true});
}
function openHandle(){
  if (!signedIn()) return;
  const d = makeDialog("handledlg", "Username", `
    <form class="ac-form" id="handleform" novalidate>
      <label for="handlein">Other collectors see this name and find you by it</label>
      <input class="search plain" id="handlein" name="handle" value="${esc(acct.me.user.handle)}" minlength="3" maxlength="16" pattern="[A-Za-z0-9_]{3,16}" autocomplete="off" autocapitalize="off" spellcheck="false" required aria-describedby="handlehelp handleerr">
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
    d.showModal(); d.focus({preventScroll: true});
  });
}

/* ---------- header: account chip ---------- */
function renderAcct(){
  const box = $("#acct"); if (!box) return;
  document.body.classList.toggle("offsite", !ON_SITE);
  document.body.classList.toggle("signed-in", signedIn()); document.body.classList.toggle("no-cards", signedIn() && !Object.keys(acct.me.owned).length);
  if (!ON_SITE){ box.innerHTML = `<a class="acct-btn" href="${SITE_URL}" target="_blank" rel="noopener">Play on valcards.app</a>`; return; }
  if (!signedIn()){ box.innerHTML = acct.booting ? `<span class="acct-btn is-wait" aria-hidden="true">…</span>` : `<button type="button" class="acct-btn hot" data-signin>Sign in</button>`; return; }
  const me = acct.me, n = me.trades.incoming, wasOpen = !!$("#acctmenu:not([hidden])");
  box.innerHTML = `<button type="button" class="acct-btn" id="acctbtn" aria-haspopup="true" aria-expanded="${wasOpen}" aria-controls="acctmenu">
      ${avatar(me.user.handle)}<span class="sr">Account: </span><span class="acct-name">${esc(me.user.handle)}</span>${n ? `<span class="sr">, ${plural(n, "trade offer")} waiting</span>` : ""}${n ? `<b class="acct-n" aria-hidden="true">${n > 9 ? "9+" : n}</b>` : ""}<svg class="acct-car" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1.5l5 5 5-5" fill="none" stroke="currentColor" stroke-width="2"/></svg></button>
    <div class="acct-menu" id="acctmenu" role="menu" aria-label="Account"${wasOpen ? "" : " hidden"}>
      <p class="am-who"><b>${esc(me.user.handle)}</b><span>${plural(club_count(), "card")} collected</span></p>
      <button type="button" role="menuitem" data-am="offers">Trade offers${n ? `<i>${n}</i>` : ""}</button>
      <button type="button" role="menuitem" data-am="club">My cards</button>
      <button type="button" role="menuitem" data-am="name">Change username</button>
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
  window.scrollTo({top: 0, behavior: "instant"});
}

/* ---------- sign-in invitations and the claude.ai notice ---------- */
const PACK_META = {
  starter: {title: "Starter pack", sub: "10 cards"},
  daily: {title: "Daily pack", sub: "3 cards"},
  weekly: {title: "Weekly special", sub: "2 PRIME + 1 event card"},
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
  return `<div class="gate is-off"><div class="gate-art">${PACK_ART("starter")}</div><div class="gate-t"><b>Packs, your team and trading are on valcards.app</b>
    <span>They need an account, and this copy can't sign you in. Every card and rating is here to browse.</span>
    <a class="tbtn hot lg" href="${SITE_URL}" target="_blank" rel="noopener">Open valcards.app</a></div></div>`;
}
function gateHTML(title, text){
  if (!ON_SITE) return offsiteHTML();
  if (acct.booting) return `<p class="tr-wait" role="status">Loading your account…</p>`;
  return `<div class="gate"><div class="gate-art">${PACK_ART("starter")}</div><div class="gate-t"><b>${esc(title)}</b><span>${esc(text)}</span>
    <button type="button" class="tbtn hot lg" data-signin>Sign in with Google</button></div></div>`;
}

