/* ---------- my team ---------- */
const SLOTS = ["DUEL","INIT","CTRL","SENTI","FLEX"], ALLSLOTS = SLOTS.concat("COACH");
/* display order only; ALLSLOTS order stays fixed so old share codes still load */
const VIEWSLOTS = ["DUEL","FLEX","INIT","SENTI","CTRL","COACH"];
const SQ_KEY = "vctcards.squads27";   /* the old 2026 builder used vctcards.squads; those squads are not carried over */
const blankSquad = i => ({name: "Squad " + (i + 1), slots: {}, igl: null});
let sq = {active: 0, list: [0, 1, 2].map(blankSquad)}, sqWarned = false;
function loadSquads(raw){
  if (raw && Array.isArray(raw.list)){
    sq.active = Math.min(2, Math.max(0, raw.active | 0));
    sq.list = [0, 1, 2].map(i => {
      const s = raw.list[i] || {}, o = blankSquad(i);
      if (typeof s.name === "string" && s.name.trim()) o.name = s.name.slice(0, 24);
      ALLSLOTS.forEach(k => { const c = s.slots && byId(s.slots[k]); if (c && fits(c, k)) o.slots[k] = c.id; });
      if (SLOTS.includes(s.igl)) o.igl = s.igl;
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
  catch(e){ if (!sqWarned){ sqWarned = true; toast("Squads are kept for this session only. Browser storage is full or blocked."); } }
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
function renderTeam(){
  if (teamGate()) return;
  const s = squad(), st = squadStats(s);
  const slotHTML = k => {
    const c = cardById.get(s.slots[k]) || null, locked = c && !owns(c.id);
    return `<div class="slot s-${k}" data-slot="${k}">
      <div class="s-lab"><b${c ? "" : ' class="open"'}>${c ? esc(c.pos) : k}</b>${c && !locked ? `<span title="Chemistry links for this ${k === "COACH" ? "coach" : "player"}">Chem ${st.per[k] || 0}</span>` : ""}${locked ? '<span class="lockt">Not in your club</span>' : ""}</div>
      ${c ? cardHTML(c) + `<div class="s-act"><button type="button" data-act="pick">Change</button><button type="button" data-act="rm">Remove</button></div>`
          : `<button type="button" class="s-empty" data-act="pick"><i>+</i>${k === "COACH" ? "Add a head coach" : "Add a player"}</button>`}
    </div>`;
  };
  const linkLi = st.links.slice().sort((a, b) => b.score - a.score).map(l => `<li class="l-${l.type}"><b>+${l.score}</b>${esc(l.an)} and ${esc(l.bn)}<i>${l.why}</i></li>`).join("");
  main.innerHTML = `<section class="sec tb">
    <h2>My Team<small>Five players and a head coach from your club. Any player fits any slot</small></h2>
    <div class="tb-bar">
      <div class="seg" role="group" aria-label="Saved squads">${sq.list.map((x, i) => `<button type="button" data-sq="${i}" aria-pressed="${i === sq.active}">${esc(x.name)}</button>`).join("")}</div>
      <input class="search plain tb-name" id="sqname" value="${esc(s.name)}" maxlength="24" aria-label="Squad name">
      <button type="button" class="tbtn hot" data-tb="best">Best squad</button>
      <button type="button" class="tbtn" data-tb="clear">Clear</button>
      <button type="button" class="tbtn tb-share" data-tb="codes" aria-expanded="false">Squad code</button>
      <button type="button" class="tbtn" data-tb="copy">Copy squad code</button>
      <input class="search plain tb-code" id="sqcode" placeholder="Paste a squad code" aria-label="Squad code" autocomplete="off" spellcheck="false">
      <button type="button" class="tbtn" data-tb="load">Load code</button>
    </div>
    ${st.n ? `<p class="tb-mini"><b>${st.rating.toFixed(1)}</b><span>${st.n < 5 ? `Team rating, ${st.n} of 5 players in` : "Team rating"}</span><span>Chemistry ${st.chem} of 45</span>${st.cap ? "<span>IGL +1</span>" : ""}</p>` : ""}
    <div class="tb-body">
      <div class="form" id="form"><svg class="links" id="links" aria-hidden="true"></svg>${VIEWSLOTS.map(slotHTML).join("")}</div>
      <aside class="tb-sum" aria-live="polite">
        <div class="tb-rate"><b${st.n ? "" : ' class="none"'}>${st.n ? st.rating.toFixed(1) : "Empty"}</b><span>Team rating${st.n < 5 ? `, ${st.n} of 5 players in` : ""}</span></div>
        <dl>
          <dt>Average OVR</dt><dd>${st.n ? st.avg.toFixed(1) : "–"}</dd>
          <dt>Chemistry</dt><dd>${st.chem} of 45 <i>+${(st.chem / 5).toFixed(1)}</i></dd>
          <dt>In-game leader (IGL)</dt><dd>${st.cap ? esc(st.cap.ign) + " <i>+1.0</i>" : st.n ? "No IGL yet" : "None yet"}</dd>
          <dt>Head coach</dt><dd>${st.coach ? esc(st.coach.ign) : "None yet"}</dd>
        </dl>
        ${linkLi ? `<ul class="tb-links">${linkLi}</ul>` : `<p class="tb-none">No links yet. Players from the same team, country or region link up.</p>`}
        <p class="tb-how">Every pair links up: same team +3, same country +2, same region +1, at most 3 per pair. The coach links with each player the same way. Team rating = average OVR + chemistry ÷ 5, + 1 with an IGL on the squad. It tops out at 99.</p>
        <ul class="tb-key"><li class="l-team">Team</li><li class="l-nat">Country</li><li class="l-region">Region</li></ul>
      </aside>
    </div>
  </section>`;
  drawLinks();
}
function drawLinks(){
  const form = $("#form"), svg = $("#links"); if (!form || !svg) return;
  const dm = signedIn() ? null : demoSquad(), st = dm ? squadStats(dm, true) : squadStats(squad()), fr = form.getBoundingClientRect(), pt = {};
  ALLSLOTS.forEach(k => { const el = $(`.slot[data-slot="${k}"] .card`, form); if (el){ const r = el.getBoundingClientRect(); pt[k] = [r.left - fr.left + r.width / 2, r.top - fr.top + r.height / 2]; } });
  svg.setAttribute("viewBox", `0 0 ${fr.width} ${fr.height}`);
  svg.innerHTML = st.links.filter(l => pt[l.a] && pt[l.b]).map(l => `<line class="l-${l.type}" x1="${pt[l.a][0].toFixed(1)}" y1="${pt[l.a][1].toFixed(1)}" x2="${pt[l.b][0].toFixed(1)}" y2="${pt[l.b][1].toFixed(1)}"/>`).join("") +
    ALLSLOTS.filter(k => pt[k] && st.per[k]).map(k => `<circle cx="${pt[k][0].toFixed(1)}" cy="${pt[k][1].toFixed(1)}" r="5"/>`).join("");
}
let rz; window.addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(drawLinks, 120); });
function teamChanged(msg, quiet){ saveSquads(); if (state.tab === "team") renderTeam(); if (msg) toast(msg, quiet); syncAdd(); }
function slotOf(s, pid){ return ALLSLOTS.find(k => { const c = cardById.get(s.slots[k]); return c && c.pid === pid; }); }
function addToTeam(c){
  if (!owns(c.id)) return toast("Not in your club yet. Open packs to pull it.");
  if (c.coach){ squad().slots.COACH = c.id; return teamChanged(`${c.ign} is now head coach of ${squad().name}.`); }
  if (c.unrated || !c.attrs) return toast("Unrated players can't be picked yet.");
  const s = squad(), had = slotOf(s, c.pid);
  if (had){ s.slots[had] = c.id; return teamChanged(`${c.ign}'s card swapped in ${s.name}.`); }
  const slot = [c.pos, "FLEX"].concat(SLOTS).find(k => SLOTS.includes(k) && !s.slots[k]);
  if (!slot) return toast("All five player slots are taken. Remove one in My Team first.");
  s.slots[slot] = c.id; teamChanged(`${c.ign} joined ${s.name}.`);
}
function removeFromTeam(c){ const s = squad(), k = ALLSLOTS.find(k => s.slots[k] === c.id); if (!k) return; delete s.slots[k]; if (s.igl === k) s.igl = null; teamChanged(`Removed ${c.ign} from ${s.name}.`); }
function squadCode(s){ return ALLSLOTS.map(k => s.slots[k] || "").join(",") + (s.igl ? "|" + SLOTS.indexOf(s.igl) : ""); }
function loadCode(txt){
  const s = squad(), parts = String(txt || "").trim().split("|"), ids = parts[0].split(",").map(x => x.trim());
  if ((ids.length !== 5 && ids.length !== 6) || !ids.some(Boolean)) return toast("That is not a squad code. It should be five player card ids and a coach id, separated by commas.");
  const slots = {}, seen = new Set();
  for (let i = 0; i < ids.length; i++){
    if (!ids[i]) continue;
    const c = byId(ids[i]);
    if (!c) return toast(`Unknown card "${ids[i]}" in that code.`);
    if (!c.coach && (c.unrated || !c.attrs)) return toast(`${c.ign} has no rating yet and cannot be picked.`);
    if (!fits(c, ALLSLOTS[i])) return toast(`${c.ign} cannot go in the ${ALLSLOTS[i]} slot.`);
    if (seen.has(c.pid)) return toast(`${c.ign} appears twice in that code.`);
    seen.add(c.pid); slots[ALLSLOTS[i]] = c.id;
  }
  s.slots = slots; const g = SLOTS[+parts[1]]; s.igl = parts.length > 1 && g && slots[g] ? g : null;
  teamChanged("Loaded code into " + s.name + ".");
}
main.addEventListener("click", e => {
  const tb = e.target.closest("[data-tb]"), sb = e.target.closest("[data-sq]"), act = e.target.closest("[data-act]");
  const s = squad();
  if (sb){ sq.active = +sb.dataset.sq; teamChanged(); }
  else if (tb){
    const what = tb.dataset.tb;
    if (what === "clear"){ s.slots = {}; s.igl = null; teamChanged("Cleared " + s.name + "."); }
    else if (what === "load") loadCode($("#sqcode").value);
    else if (what === "copy"){
      const code = squadCode(s), box = $("#sqcode");
      const fail = () => { box.value = code; box.focus(); box.select(); toast("Could not copy. The code is in the box, copy it from there."); };
      try { navigator.clipboard.writeText(code).then(() => toast("Squad code copied."), fail); } catch(err){ fail(); }
    }
  } else if (act){
    const k = act.closest(".slot").dataset.slot, what = act.dataset.act;
    if (what === "pick") openPicker(k);
    else if (what === "rm"){ const c = cardById.get(s.slots[k]); if (c) removeFromTeam(c); }
  }
});
main.addEventListener("change", e => {
  if (e.target.id !== "sqname") return;
  const s = squad(); s.name = e.target.value.trim().slice(0, 24) || "Squad " + (sq.active + 1); teamChanged();
});

/* picker */
const pick = $("#pick"), pickList = $("#picklist"), pickQ = $("#pickq");
let pickSlot = null, pickSet = "all";
function openPicker(k){ pickSlot = k; $("#picktitle").textContent = k === "COACH" ? "Pick a head coach" : "Pick a player"; pickQ.placeholder = k === "COACH" ? "Search coach or team" : "Search player or team"; pickQ.value = ""; renderPick(); pick.showModal(); if (window.matchMedia("(hover:hover)").matches) pickQ.focus(); else pick.focus({preventScroll: true}); }
function renderPick(){
  const s = squad(), q = norm(pickQ.value.trim());
  const used = new Set(ALLSLOTS.filter(k => k !== pickSlot).map(k => (cardById.get(s.slots[k]) || {}).pid).filter(Boolean));
  const base = (pickSlot === "COACH" ? COACH_POOL() : PICK_POOL()).filter(c => fits(c, pickSlot) && !used.has(c.pid) && (!q || c._q.indexOf(q) >= 0));
  const sets = ["all"].concat(["season", "prime", "event", "icon"].filter(k => base.some(c => setOf(c) === k)));
  if (!sets.includes(pickSet)) pickSet = "all";
  $("#picksets").innerHTML = sets.length > 2 ? sets.map(k => `<button type="button" data-set="${k}" aria-pressed="${k === pickSet}">${SET_NAME[k]}<i>${k === "all" ? base.length : base.filter(c => setOf(c) === k).length}</i></button>`).join("") : "";
  const all = base.filter(c => pickSet === "all" || setOf(c) === pickSet).sort(pickSlot === "COACH" ? (a, b) => setOf(b).localeCompare(setOf(a)) || a.team_full.localeCompare(b.team_full) : (a, b) => ovrSort(a, b) || setOf(b).localeCompare(setOf(a)));
  pickList.innerHTML = all.map(c => `<button type="button" class="p-row t-${esc(c.tier)}" data-id="${esc(c.id)}">
      <b class="p-ovr">${c.coach ? "HC" : esc(c.ovr)}</b>${flag(c.nat)}<span class="p-n">${esc(c.ign)}</span><span class="p-t">${esc(c.team)}</span><span class="p-p">${esc(c.pos)}</span>
      <span class="p-k${c._sp || c.prime ? "" : " p-min"}">${esc(c.coach ? c.team_full : c._sp ? c.label || c.featured_event : c.prime ? c.label : "Season")}${c.igl ? ", IGL" : ""}${c.rookie ? ", rookie" : ""}${c.dropped ? ", dropped" : ""}</span></button>`).join("") +
     (all.length ? "" : `<p class="p-more">${base.length ? "No cards match." : "No cards for this slot in your club yet."} Players already in your team are left out. <a href="#packs" data-gopacks>Open packs</a> for more cards.</p>`);
}
pickQ.addEventListener("input", renderPick);
$("#picksets").addEventListener("click", e => { const b = e.target.closest("[data-set]"); if (b){ pickSet = b.dataset.set; renderPick(); } });
pickList.addEventListener("click", e => {
  const b = e.target.closest(".p-row"); if (!b) return;
  const c = cardById.get(b.dataset.id), s = squad(); s.slots[pickSlot] = c.id; pick.close(); teamChanged();
});
$("#pickclose").addEventListener("click", () => pick.close());
pick.addEventListener("click", e => { if (e.target === pick) pick.close(); });

