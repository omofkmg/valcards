/* ---------- My Team: the line-up on top, every card you own under it ---------- */
const SLOTS = ["DUEL","INIT","CTRL","SENTI","FLEX"], ALLSLOTS = SLOTS.concat("COACH");      /* a fixed order: team codes and saved teams load by it */
const VIEWSLOTS = ["INIT","DUEL","FLEX","SENTI","CTRL","COACH"];      /* how they stand: three on top, two below, the coach on the side */
const SLOT_NAME = {INIT: "Initiator", DUEL: "Duelist", FLEX: "Flex", SENTI: "Sentinel", CTRL: "Controller", COACH: "Head coach"};
const SQ_KEY = "vctcards.squads27";   /* the old 2026 builder used vctcards.squads; those squads are not carried over */
const blankSquad = i => ({name: "Team " + (i + 1), slots: {}});
let sq = {active: 0, list: [0, 1, 2].map(blankSquad)}, sqWarned = false;
function loadSquads(raw){
  if (raw && Array.isArray(raw.list)){
    sq.active = Math.min(2, Math.max(0, raw.active | 0));
    sq.list = [0, 1, 2].map(i => {
      const s = raw.list[i] || {}, o = blankSquad(i);
      if (typeof s.name === "string" && s.name.trim() && s.name !== "Squad " + (i + 1)) o.name = s.name.slice(0, 24);      /* the default names were "Squad 1" to "Squad 3" until December 2026 */
      ALLSLOTS.forEach(k => { const c = s.slots && byId(s.slots[k]); if (c && fits(c, k)) o.slots[k] = c.id; });
      return o;
    });
  }
}
try { loadSquads(JSON.parse(localStorage.getItem(SQ_KEY) || "null")); } catch(e){}
function fits(c, slot){ return slot === "COACH" ? !!c.coach : !c.coach && !c.unrated && !!c.attrs; }   /* any player card fits any player slot */
/* the picker's card sets */
const setOf = c => c.coach ? "coach" : c.kind === "icon" ? "icon" : c._sp ? "event" : c.kind === "prime" ? "prime" : "season";
const SET_NAME = {all: "All", season: "Season", prime: "PRIME", event: "Event", icon: "ICON", coach: "Coaches"};
const PICK_POOL = () => ALL.filter(c => owns(c.id));
const COACH_POOL = () => COACHES.filter(c => owns(c.id));
function saveSquads(){
  teamSync();
  try { localStorage.setItem(SQ_KEY, JSON.stringify(sq)); }
  catch(e){ if (!sqWarned){ sqWarned = true; toast("Your teams are kept for this session only. Browser storage is full or blocked."); } }
}
const squad = () => sq.list[sq.active];
const squadCards = s => SLOTS.map(k => { const c = cardById.get(s.slots[k]) || null; return c && owns(c.id) ? c : null; });   /* cards you don't own stay in the slot, locked, and don't count */
function pairLink(a, b){
  const t = a.team === b.team && a.team !== "FA" ? 3 : 0, n = a.nat === b.nat && FLAG_CODES.has(String(a.nat).toLowerCase()) ? 2 : 0, r = a.region === b.region ? 1 : 0;
  return {score: Math.min(3, t + n + r), type: t ? "team" : n ? "nat" : r ? "region" : "", why: t ? "same team" : n && r ? "same country and region" : n ? "same country" : r ? "same region" : ""};
}
function squadStats(s, any){          /* any: count cards that are not owned (the example squad) */
  const cs = any ? SLOTS.map(k => cardById.get(s.slots[k]) || null) : squadCards(s), filled = cs.filter(Boolean), links = [], per = {};
  for (let i = 0; i < 5; i++) for (let j = i + 1; j < 5; j++){
    if (!cs[i] || !cs[j]) continue;
    const l = pairLink(cs[i], cs[j]); if (!l.score) continue;
    links.push(Object.assign(l, {a: SLOTS[i], b: SLOTS[j], an: cs[i].ign, bn: cs[j].ign}));
    per[SLOTS[i]] = (per[SLOTS[i]] || 0) + l.score; per[SLOTS[j]] = (per[SLOTS[j]] || 0) + l.score;
  }
  const coach0 = cardById.get(s.slots.COACH) || null, coach = coach0 && (any || owns(coach0.id)) ? coach0 : null;
  if (coach) for (let i = 0; i < 5; i++){
    if (!cs[i]) continue;
    const l = pairLink(coach, cs[i]); if (!l.score) continue;
    links.push(Object.assign(l, {a: "COACH", b: SLOTS[i], an: coach.ign + " (coach)", bn: cs[i].ign}));
    per.COACH = (per.COACH || 0) + l.score; per[SLOTS[i]] = (per[SLOTS[i]] || 0) + l.score;
  }
  const chem = links.reduce((x, l) => x + l.score, 0), avg = filled.length ? filled.reduce((x, c) => x + c.ovr, 0) / filled.length : 0;
  const cap = filled.filter(c => c.igl).sort(ovrSort)[0] || null, igl = cap ? 1 : 0;          /* the shotcaller: the best in-game leader on the squad */
  return {cs: cs.concat(coach), coach, n: filled.length, links, per, chem, avg, cap, igl, rating: filled.length ? Math.min(99, avg + chem / 5 + igl) : 0};
}
/* ---- the board ---- */
let placing = null, placeBack = null, sumOpen = false;      /* placing: the card waiting for a spot when all five are taken. placeBack: the page it was added from, for Cancel. sumOpen: phones, the sums are unfolded */
const wideTeam = window.matchMedia("(min-width:1181px)");
function slotHTML(k, c, chem, demo){
  const locked = c && !demo && !owns(c.id), who = c ? c.ign + (c.coach ? "" : `, ${c.ovr} overall, ${kindOf(c)}`) : "", new5 = placing && k !== "COACH";
  return `<div class="slot s-${k}" data-slot="${k}">
      <div class="s-lab"><b${c ? "" : ' class="vac"'}>${k}</b>${locked ? '<span class="lockt">Not yours</span>' : c ? `<span title="Chemistry links for this ${k === "COACH" ? "coach" : "player"}">Chem ${chem || 0}</span>` : ""}</div>
      ${c ? `<article class="card mini${c.dropped ? " is-dropped" : ""}${c.coach ? " is-coach" : ""}${locked ? " unowned" : ""}" data-id="${esc(c.id)}">${faceHTML(c, false)}<button type="button" class="s-hit" data-act="${demo ? "view" : "pick"}" aria-label="${esc(`${SLOT_NAME[k]}: ${who}. ${demo ? "Open his card" : new5 ? "Put the new card here" : "Change or remove"}`)}"></button></article>`
          : `<button type="button" class="s-empty" data-act="pick" aria-label="${SLOT_NAME[k]} spot, empty. Add a ${k === "COACH" ? "head coach" : "player"}"><i>+</i><span>${k === "COACH" ? "Add a coach" : "Add a player"}</span></button>`}
    </div>`;
}
const linksHTML = st => st.links.slice().sort((a, b) => b.score - a.score).map(l => `<li class="l-${l.type}"><b>+${l.score}</b>${esc(l.an)} and ${esc(l.bn)}<i>${l.why}</i></li>`).join("");
/* the total, and how it adds up: beside the board, or one line above it that unfolds */
function sumHTML(st, demo){
  const li = demo ? "" : linksHTML(st);
  return `<details class="tb-sum"${wideTeam.matches || sumOpen ? " open" : ""}>
        <summary class="tb-rate"><b${st.n ? "" : ' class="vac"'}>${st.n ? st.rating.toFixed(1) : "Empty"}</b><span>Team rating${st.n < 5 ? `, ${st.n} of 5 players in` : ""}</span>${st.n ? `<span class="tb-chem">Chemistry ${st.chem} of 45</span>` : ""}</summary>
        <dl>
          <dt>Average OVR</dt><dd>${st.n ? st.avg.toFixed(1) : "–"}</dd>
          <dt>Chemistry</dt><dd>${st.chem} of 45 <i>+${(st.chem / 5).toFixed(1)}</i></dd>
          <dt>In-game leader (IGL)</dt><dd>${st.cap ? esc(st.cap.ign) + " <i>+1.0</i>" : st.n ? "No IGL yet" : "None yet"}</dd>
          <dt>Head coach</dt><dd>${st.coach ? esc(st.coach.ign) : "None yet"}</dd>
        </dl>
        ${li ? `<ul class="tb-links">${li}</ul>` : demo ? "" : `<p class="tb-none">No links yet. Players from the same team, country or region link up.</p>`}
        <p class="tb-how">Every pair links up: same team +3, same country +2, same region +1, at most 3 per pair. The coach links with each player the same way. Team rating = average OVR + chemistry ÷ 5, + 1 with an IGL. It tops out at 99.</p>
        <ul class="tb-key"><li class="l-team">Team</li><li class="l-nat">Country</li><li class="l-region">Region</li></ul>
      </details>`;
}
const formHTML = (s, st, demo) => `<div class="form${placing && !demo ? " is-placing" : ""}" id="form"><svg class="links" id="links" aria-hidden="true"></svg>${VIEWSLOTS.map(k => slotHTML(k, cardById.get(s.slots[k]) || null, st.per[k], demo)).join("")}</div>`;
function teamHTML(){
  const s = squad(), st = squadStats(s), nw = placing && cardById.get(placing);
  return `<section class="sec tb" id="tb">
    <h2>My Team<small>Five players and a head coach, picked from your cards. Any player fits any spot</small></h2>
    <div class="tb-bar">
      <div class="seg" role="group" aria-label="Saved teams">${sq.list.map((x, i) => `<button type="button" data-sq="${i}" aria-pressed="${i === sq.active}">${esc(x.name)}</button>`).join("")}</div>
      <input class="search plain tb-name" id="sqname" value="${esc(s.name)}" maxlength="24" aria-label="Team name">
      <button type="button" class="tbtn hot" data-tb="best">Best team</button>
      <button type="button" class="tbtn" data-tb="clear">Clear</button>
      <button type="button" class="tbtn tb-share" data-tb="codes" aria-expanded="false">Team code</button>
      <button type="button" class="tbtn" data-tb="copy">Copy team code</button>
      <input class="search plain tb-code" id="sqcode" placeholder="Paste a team code" aria-label="Team code" autocomplete="off" spellcheck="false">
      <button type="button" class="tbtn" data-tb="load">Load code</button>
    </div>
    ${nw ? `<p class="tb-place" role="status"><span>All five spots are taken. Press the one <b>${esc(nw.ign)}</b> should take.</span><button type="button" class="tbtn" data-tb="noplace">Cancel</button></p>` : ""}
    <div class="tb-body">${sumHTML(st)}${formHTML(s, st)}</div>
  </section>`;
}
/* the team in one line: it stays on the screen while you go through your cards. A box is that spot, the rating goes back up to the line-up */
function stripHTML(){
  const s = squad(), st = squadStats(s);
  return `<div class="tstrip" id="tstrip"><b class="ts-n">${esc(s.name)}</b><div class="ts-s" role="group" aria-label="${esc(s.name)}, spot by spot">${VIEWSLOTS.map(k => { const c = cardById.get(s.slots[k]), on = c && owns(c.id);
    return `<button type="button" class="${on ? "on t-" + esc(c.coach ? "staff" : skinOf(c)) : c ? "off" : ""}" data-tspot="${k}" aria-label="${esc(`${SLOT_NAME[k]}: ${c ? c.ign + (on ? c.coach ? "" : ", " + c.ovr : ", not yours") + ". Change or remove" : `empty. Add a ${k === "COACH" ? "head coach" : "player"}`}`)}"><u>${k}</u><b>${on ? esc(c.coach ? c.ign : c.ovr) : c ? "" : "+"}</b></button>`; }).join("")}</div><button type="button" class="ts-r" data-tsup aria-label="${st.n ? `Team rating ${st.rating.toFixed(1)}. ` : ""}Back to the line-up">${st.n ? st.rating.toFixed(1) : ""}</button></div>`;
}
function drawStrip(){
  const el = $("#tstrip"); if (!el) return;
  const was = {}; $$("[data-tspot]", el).forEach(b => { was[b.dataset.tspot] = b.textContent; });
  el.outerHTML = stripHTML(); $$("#tstrip .on").forEach(b => b.classList.toggle("new", was[b.dataset.tspot] !== b.textContent));      /* the spot that just changed gives a small jump */
}
/* ---- My Cards: everything you own, on the same page ---- */
const inTeam = c => ALLSLOTS.some(k => squad().slots[k] === c.id);
const addLabel = c => inTeam(c) ? "In your team" : "Add to team";
const MY_SETS = [["all", "All"], ["season", "Season"], ["prime", "PRIME"], ["event", "Event"], ["icon", "ICON"], ["coach", "Coaches"], ["dupes", "Duplicates"]];
const inSet = (c, k) => k === "all" || (k === "dupes" ? ownedN(c.id) > 1 : setOf(c) === k);
let mineQ = "";
function myCardsList(){
  const cs = COLLECT.filter(c => owns(c.id) && inSet(c, state.club) && (!mineQ || c._q.indexOf(mineQ) >= 0)).sort(raritySort);
  const pages = Math.max(1, Math.ceil(cs.length / PER_CARDS)); state.page = Math.min(Math.max(1, state.page), pages);
  if (!cs.length) return `<div class="none"><b>${mineQ ? "No cards match" : state.club === "dupes" ? "No duplicates yet" : "None of these yet"}</b><span>${mineQ ? "You don't own a card by that name." : state.club === "dupes" ? "Spare copies show up here, ready to trade." : "Open packs or trade for them."}</span></div>`;
  const pg = pagerHTML(pages);
  return `<div class="grid">${cs.slice((state.page - 1) * PER_CARDS, state.page * PER_CARDS).map(c => `<div class="cl-c"${ownedN(c.id) > 1 ? ` data-n="×${ownedN(c.id)}"` : ""}>${cardHTML(c)}<button type="button" class="cl-add" data-addteam="${esc(c.id)}" aria-pressed="${inTeam(c)}" aria-label="${esc(`${c.ign}: ${inTeam(c) ? "in your team, take him out" : "add to team"}`)}">${addLabel(c)}</button></div>`).join("")}</div>${pg ? pagerEnd(pg) : ""}`;
}
function myCardsHTML(){
  const all = COLLECT, own = all.filter(c => owns(c.id)), pct = all.length ? Math.round(own.length / all.length * 1000) / 10 : 0, of = (list, k) => list.filter(c => inSet(c, k)).length;
  return `<section class="sec club" id="mycards">
    <h2>My Cards<small>${own.length} of ${all.length} collected (${pct}%)</small></h2>
    <div class="cl-meter" aria-hidden="true"><i style="width:${Math.min(100, pct)}%"></i></div>
    ${own.length ? `${stripHTML()}<div class="cl-ctl"><input class="search" id="mcq" type="search" value="${esc(mineQ)}" placeholder="Search my cards" aria-label="Search my cards" autocomplete="off" spellcheck="false">
      <div class="cl-bar"><div class="seg" role="group" aria-label="Card set">${MY_SETS.map(([k, lab]) => `<button type="button" data-club="${k}" aria-pressed="${state.club === k}">${esc(lab)}<i>${k === "dupes" ? of(own, k) : of(own, k) + "/" + of(all, k)}</i></button>`).join("")}</div></div></div>
    <div id="mclist">${myCardsList()}</div>`
      : `<div class="none"><b>No cards yet</b><span>${starterDone() ? "Open a pack and its cards land here." : "Your free starter pack has 10 cards in it."}</span><button type="button" class="tbtn hot lg" data-gopacks>${starterDone() ? "Go to packs" : "Open your starter pack"}</button></div>${setsHTML()}`}
  </section>`;
}
/* before signing in: what the page is for, with a finished team and the five sets */
function teamOutHTML(){
  return `<section class="sec tb" id="tb"><h2>My Team<small>${ON_SITE ? "Your line-up, and every card you own" : "On valcards.app"}</small></h2>${gateHTML("Sign in to build your team", "Every card you pull is kept here. Pick five players and a head coach from them. It's saved to your Google account, so it's the same on your phone and your computer.")}${ON_SITE && acct.booting ? "" : demoTeamHTML() + setsHTML()}</section>`;
}
const photosLater = () => { if (pageLoaded) setTimeout(wakePhotos, 60); };
function renderTeam(){
  if (!signedIn()){ placing = null; main.innerHTML = teamOutHTML(); drawLinks(); photosLater(); return; }
  main.innerHTML = teamHTML() + myCardsHTML(); drawLinks(); photosLater();
  if (state.club !== "all") requestAnimationFrame(() => keepChip($(".cl-bar")));
  if (state.at === "cards"){ state.at = ""; toTop($("#mycards")); }
}
/* one part at a time: a change to the team leaves the cards under it alone, and the other way round */
function drawTeam(){ const el = $("#tb"); if (!el || !signedIn()) return renderTeam(); el.outerHTML = teamHTML(); drawLinks(); markMyCards(); }
function drawMyCards(){ const el = $("#mycards"); if (!el) return renderTeam(); el.outerHTML = myCardsHTML(); photosLater(); requestAnimationFrame(() => keepChip($(".cl-bar"))); }
function markMyCards(){ drawStrip(); $$("#mclist [data-addteam]").forEach(b => { const c = cardById.get(b.dataset.addteam), on = inTeam(c); b.setAttribute("aria-pressed", on); b.textContent = addLabel(c); b.setAttribute("aria-label", `${c.ign}: ${on ? "in your team, take him out" : "add to team"}`); }); }
/* the account menu and old #club links land on the cards */
function goMyCards(){ state.at = "cards"; goTab("team"); const el = $("#mycards"); if (el) toTop(el); }
let pickFrom = "";      /* "strip": the spot was pressed in the strip, so that's where the focus goes back */
const focusSlot = k => { const b = $(pickFrom === "strip" ? `#tstrip [data-tspot="${k}"]` : `.slot[data-slot="${k}"] :is(.s-hit,.s-empty)`); if (b) b.focus({preventScroll: true}); };
if (wideTeam.addEventListener) wideTeam.addEventListener("change", () => { const d = $(".tb-sum"); if (d) d.open = wideTeam.matches || sumOpen; });
main.addEventListener("toggle", e => { if (e.target.matches(".tb-sum") && !wideTeam.matches) sumOpen = e.target.open; }, true);
main.addEventListener("input", e => { if (e.target.id !== "mcq") return; mineQ = norm(e.target.value.trim()); state.page = 1; $("#mclist").innerHTML = myCardsList(); photosLater(); });
main.addEventListener("click", e => {
  const sp = e.target.closest("[data-tspot]"); if (sp) return pressSpot(sp.dataset.tspot, "strip");
  if (e.target.closest("[data-tsup]")){ toTop($("#tb")); pickFrom = ""; focusSlot(VIEWSLOTS.find(k => !squad().slots[k]) || VIEWSLOTS[0]); return; }
  const b = e.target.closest("[data-addteam]"); if (!b) return;
  const c = cardById.get(b.dataset.addteam); if (!c) return;
  if (inTeam(c)) removeFromTeam(c); else addToTeam(c);
});
function drawLinks(){
  const form = $("#form"), svg = $("#links"); if (!form || !svg) return;
  const dm = signedIn() ? null : demoSquad(), st = dm ? squadStats(dm, true) : squadStats(squad()), fr = form.getBoundingClientRect(), pt = {};
  ALLSLOTS.forEach(k => { const el = $(`.slot[data-slot="${k}"] .card`, form); if (el){ const r = el.getBoundingClientRect(); pt[k] = [r.left - fr.left + r.width / 2, r.top - fr.top + r.height / 2]; } });
  svg.setAttribute("viewBox", `0 0 ${fr.width} ${fr.height}`);
  svg.innerHTML = st.links.filter(l => pt[l.a] && pt[l.b]).map(l => `<line class="l-${l.type}" x1="${pt[l.a][0].toFixed(1)}" y1="${pt[l.a][1].toFixed(1)}" x2="${pt[l.b][0].toFixed(1)}" y2="${pt[l.b][1].toFixed(1)}"/>`).join("") +
    ALLSLOTS.filter(k => pt[k] && st.per[k]).map(k => `<circle cx="${pt[k][0].toFixed(1)}" cy="${pt[k][1].toFixed(1)}" r="5"/>`).join("");
}
let rz; window.addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(drawLinks, 120); });
function teamChanged(msg, quiet){ placing = null; saveSquads(); if (state.tab === "team") drawTeam(); if (msg) toast(msg, quiet); syncAdd(); }
function slotOf(s, pid){ return ALLSLOTS.find(k => { const c = cardById.get(s.slots[k]); return c && c.pid === pid; }); }
function addToTeam(c){
  if (!owns(c.id)) return toast("Not yours yet. Open packs to pull it.");
  if (c.coach){ squad().slots.COACH = c.id; return teamChanged(`${c.ign} is now head coach of ${squad().name}.`); }
  if (c.unrated || !c.attrs) return toast("Unrated players can't be picked yet.");
  const s = squad(), had = slotOf(s, c.pid);
  if (had){ s.slots[had] = c.id; return teamChanged(`${c.ign}'s card swapped in ${s.name}.`); }
  const slot = [c.pos, "FLEX"].concat(VIEWSLOTS).find(k => SLOTS.includes(k) && !s.slots[k]);
  if (!slot){                                 /* a full team: he picks who makes way */
    opener = null; $$("dialog[open]").forEach(d => d.close()); placing = c.id;
    placeBack = {tab: state.tab, page: state.page, y: window.scrollY};
    if (state.tab === "team") drawTeam(); else goTab("team");
    toTop($("#tb")); pickFrom = ""; focusSlot(VIEWSLOTS[0]); return;
  }
  s.slots[slot] = c.id; teamChanged(`${c.ign} joined ${s.name} at ${slot}.`);
}
function removeFromTeam(c){ const s = squad(), k = ALLSLOTS.find(k => s.slots[k] === c.id); if (!k) return; delete s.slots[k]; teamChanged(`Removed ${c.ign} from ${s.name}.`); }
function squadCode(s){ return ALLSLOTS.map(k => s.slots[k] || "").join(","); }
function loadCode(txt){
  const s = squad(), ids = String(txt || "").split("|")[0].split(",").map(x => x.trim());      /* older codes end in "|" and the IGL's spot, which is worked out now */
  if ((ids.length !== 5 && ids.length !== 6) || !ids.some(Boolean)) return toast("That is not a team code. It should be five player card ids and a coach id, separated by commas.");
  const slots = {}, seen = new Set();
  for (let i = 0; i < ids.length; i++){
    if (!ids[i]) continue;
    const c = byId(ids[i]);
    if (!c) return toast(`Unknown card "${ids[i]}" in that code.`);
    if (!c.coach && (c.unrated || !c.attrs)) return toast(`${c.ign} has no rating yet and cannot be picked.`);
    if (!fits(c, ALLSLOTS[i])) return toast(`${c.ign} cannot go in the ${ALLSLOTS[i]} spot.`);
    if (seen.has(c.pid)) return toast(`${c.ign} appears twice in that code.`);
    seen.add(c.pid); slots[ALLSLOTS[i]] = c.id;
  }
  s.slots = slots;
  teamChanged("Loaded code into " + s.name + ".");
}
function pressSpot(k, from){
  const s = squad(); pickFrom = from;
  if (!placing) openPicker(k);
  else if (k === "COACH") toast("That spot is for a head coach.");
  else if (!owns(placing)){ placing = null; drawTeam(); toast("That card isn't yours any more."); }
  else { const c = cardById.get(placing), out = cardById.get(s.slots[k]); s.slots[k] = c.id; teamChanged(`${c.ign} takes ${out ? out.ign + "'s" : "the " + k} spot.`); focusSlot(k); }
}
main.addEventListener("click", e => {
  const tb = e.target.closest("[data-tb]"), sb = e.target.closest("[data-sq]"), act = e.target.closest("[data-act]");
  const s = squad();
  if (sb){ sq.active = +sb.dataset.sq; teamChanged(); }
  else if (tb){
    const what = tb.dataset.tb;
    if (what === "clear"){ s.slots = {}; teamChanged("Cleared " + s.name + "."); }
    else if (what === "noplace"){
      const id = placing, from = placeBack; placing = placeBack = null;
      if (from && from.tab !== "team") goTab(from.tab, {page: from.page}); else { drawTeam(); if (from && state.page !== from.page){ state.page = from.page; drawMyCards(); } }
      if (from) window.scrollTo({top: from.y, behavior: "instant"});
      const el = $(`#mclist [data-addteam="${id}"]`) || $(`#main .card[data-id="${id}"] .open`); if (el) el.focus({preventScroll: true});
    }
    else if (what === "load") loadCode($("#sqcode").value);
    else if (what === "copy"){
      const code = squadCode(s), box = $("#sqcode");
      const fail = () => { box.value = code; box.focus(); box.select(); toast("Could not copy. The code is in the box, copy it from there."); };
      try { navigator.clipboard.writeText(code).then(() => toast("Team code copied."), fail); } catch(err){ fail(); }
    }
  } else if (act){
    const k = act.closest(".slot").dataset.slot, face = $(".face", act.closest(".slot"));
    if (act.dataset.act === "view") openCard(cardById.get(act.closest(".card").dataset.id), face);
    else pressSpot(k, "");
  }
});
main.addEventListener("change", e => {
  if (e.target.id !== "sqname") return;
  const s = squad(); s.name = e.target.value.trim().slice(0, 24) || "Team " + (sq.active + 1); teamChanged();
});

/* the picker: who is in the spot now, then everybody who could take it. Players of that role first */
const pick = $("#pick"), pickList = $("#picklist"), pickQ = $("#pickq");
let pickSlot = null, pickSet = "all";
function openPicker(k){ pickSlot = k; $("#picktitle").textContent = SLOT_NAME[k] + (k === "COACH" ? "" : " spot"); pickQ.placeholder = k === "COACH" ? "Search coach or team" : "Search player or team"; pickQ.value = ""; renderPick(); pick.showModal(); if (window.matchMedia("(hover:hover)").matches) pickQ.focus(); else pick.focus({preventScroll: true}); }
function rowHTML(c, note){
  return `<button type="button" class="p-row t-${esc(c.coach ? "staff" : skinOf(c))}" data-id="${esc(c.id)}">
      <b class="p-ovr">${c.coach ? "HC" : esc(c.ovr)}</b>${flag(c.nat)}<span class="p-n">${esc(c.ign)}</span><span class="p-t">${esc(c.team)}</span><span class="p-p">${esc(c.pos)}</span>
      <span class="p-k${note || c._sp || c.prime ? "" : " p-min"}">${esc(note || (c.coach ? c.team_full : c._sp ? c.label || c.featured_event : c.prime ? c.label : "Season"))}${note ? "" : (c.igl ? ", IGL" : "") + (c.rookie ? ", rookie" : "") + (c.dropped ? ", dropped" : "")}</span></button>`;
}
function renderPick(){
  const s = squad(), q = norm(pickQ.value.trim()), now = cardById.get(s.slots[pickSlot]) || null, coach = pickSlot === "COACH", hit = c => !q || c._q.indexOf(q) >= 0;
  $("#picknow").innerHTML = now ? `<div class="p-now t-${esc(coach ? "staff" : skinOf(now))}"><b class="p-ovr">${coach ? "HC" : esc(now.ovr)}</b><span class="p-n">${esc(now.ign)}</span><span class="p-k">${esc(coach ? now.team_full : kindOf(now))}</span><button type="button" class="tbtn" data-pn="view">See card</button><button type="button" class="tbtn" data-pn="rm">Remove</button></div>` : "";
  const mates = coach ? [] : SLOTS.filter(k => k !== pickSlot && s.slots[k]).map(k => ({k, c: cardById.get(s.slots[k])})).filter(x => x.c && owns(x.c.id));
  const used = new Set(mates.map(x => x.c.pid));
  const base = (coach ? COACH_POOL() : PICK_POOL()).filter(c => fits(c, pickSlot) && !used.has(c.pid) && c !== now && hit(c));
  const sets = ["all"].concat(["season", "prime", "event", "icon"].filter(k => base.some(c => setOf(c) === k)));
  if (!sets.includes(pickSet)) pickSet = "all";
  $("#picksets").innerHTML = sets.length > 2 ? sets.map(k => `<button type="button" data-set="${k}" aria-pressed="${k === pickSet}">${SET_NAME[k]}<i>${k === "all" ? base.length : base.filter(c => setOf(c) === k).length}</i></button>`).join("") : "";
  const all = base.filter(c => pickSet === "all" || setOf(c) === pickSet).sort(coach ? (a, b) => a.team_full.localeCompare(b.team_full) : (a, b) => ovrSort(a, b) || setOf(b).localeCompare(setOf(a)));
  const own = coach || pickSlot === "FLEX" ? all : all.filter(c => c.pos === pickSlot), rest = coach || pickSlot === "FLEX" ? [] : all.filter(c => c.pos !== pickSlot), sw = mates.filter(x => hit(x.c));
  const cap = t => `<p class="p-cap">${t}</p>`;
  pickList.innerHTML = (rest.length && own.length ? cap(SLOT_NAME[pickSlot] + "s") : "") + own.map(c => rowHTML(c)).join("") + (rest.length ? cap(own.length ? "Other roles" : `No ${SLOT_NAME[pickSlot].toLowerCase()} in your cards. Anyone can stand in`) : "") + rest.map(c => rowHTML(c)).join("") +
    (sw.length ? cap("Already in your team: they swap places") + sw.map(x => rowHTML(x.c, "now at " + x.k)).join("") : "") +
    (all.length ? "" : `<p class="p-more">${q ? "No other cards match." : coach ? "You don't own another head coach yet." : "You don't own another player yet."} <a href="#packs" data-gopacks>Open packs</a> for more cards.</p>`);
}
pickQ.addEventListener("input", renderPick);
$("#picksets").addEventListener("click", e => { const b = e.target.closest("[data-set]"); if (b){ pickSet = b.dataset.set; renderPick(); } });
$("#picknow").addEventListener("click", e => {
  const b = e.target.closest("[data-pn]"), c = cardById.get(squad().slots[pickSlot]); if (!b || !c) return;
  const k = pickSlot; pick.close();
  if (b.dataset.pn === "rm"){ removeFromTeam(c); focusSlot(k); } else openCard(c, $(pickFrom === "strip" ? `#tstrip [data-tspot="${k}"]` : `.slot[data-slot="${k}"] .face`));
});
pickList.addEventListener("click", e => {
  const b = e.target.closest(".p-row"); if (!b) return;
  const c = cardById.get(b.dataset.id), s = squad(), from = SLOTS.find(k => s.slots[k] === c.id), was = s.slots[pickSlot], k = pickSlot;
  if (from){ if (was) s.slots[from] = was; else delete s.slots[from]; }      /* a team-mate: the two change places */
  SLOTS.forEach(x => { const o = x !== k && cardById.get(s.slots[x]); if (o && o.pid === c.pid) delete s.slots[x]; });      /* a card of his that you no longer own makes way */
  s.slots[k] = c.id; pick.close(); teamChanged(); focusSlot(k);
});
$("#pickclose").addEventListener("click", () => pick.close());
pick.addEventListener("click", e => { if (e.target === pick) pick.close(); });

