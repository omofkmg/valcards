/* ---------- views ---------- */
const slug = s => String(s).toLowerCase().replace(/[^a-z0-9]+/g, "");
const FA_TAB = "Free agents", TABS27 = FA27.length ? REGION_TABS.concat(FA_TAB) : REGION_TABS;
const EV_YEARS = [...new Set(EVS.map(e => String(e.year)))];
const state = {tab: "cards", view: "region", region: "All", year: EV_YEARS[0] || "", page: 1, tier: "all", pyear: "All", q: "", dropped: false, club: "all"};
const main = $("#main");
const PER_TEAMS = 4, PER_CARDS = 24;
const RATED = SEASON.filter(c => !c.unrated && c.attrs);
const tierCards = t => RATED.filter(c => c.tier === t);

function regionTeams(r){
  const cls = t => t.partner ? 0 : t.visitor ? 1 : 2;
  return T27.map((t, i) => ({t, i})).filter(x => r === "All" || x.t.region === r)
    .sort((a, b) => REGIONS.indexOf(a.t.region) - REGIONS.indexOf(b.t.region) || cls(a.t) - cls(b.t) || a.i - b.i)
    .map(({t}) => {
      const cards = (t.cards || []).map(id => cardById.get(id)).filter(Boolean).sort(roleSort), k = cls(t);
      return {
        tag: t.tag, name: t.name,
        head: `${headLogo(t.tag)}<h3>${esc(t.name)}</h3><span class="tg">${esc(t.tag)}</span>${logoCtl(t.tag)}<span class="bd b${k}">${k === 0 ? "Partner" : k === 1 ? "Visitor" : "Non-partner"}</span>${r === "All" ? `<span class="rg">${esc(t.region)}</span>` : ""}${cards.length < 5 ? `<span class="rg known">${cards.length} of 5 known</span>` : ""}${TEAMS[t.tag] && TEAMS[t.tag].results ? resultsHTML(TEAMS[t.tag]) : ""}`,
        cards, coach: coachOf(t.tag)
      };
    }).filter(t => t.cards.length || t.coach);
}
function topCards(){ return RATED.filter(c => c.team !== "FA").slice().sort(ovrSort).slice(0, 30); }
const RANK_BY = [["ovr","OVR"],["vlr","VLR rating"]].concat(ATTRS.map(a => [a[0], a[0]]));
const rk = {by: "ovr", role: "All", region: "All", asc: false};
const rankVal = (c, by) => by === "ovr" ? c.ovr : by === "vlr" ? c.vlr : (c.attrs || {})[by];
function rankHTML(){
  const seen = new Set();
  const pool = RATED
    .filter(c => (rk.role === "All" || c.pos === rk.role) && (rk.region === "All" || c.region === rk.region) && rankVal(c, rk.by) != null)
    .filter(c => seen.has(c.pid) ? false : (seen.add(c.pid), true));
  const dir = rk.asc ? 1 : -1;
  pool.sort((a, b) => dir * (rankVal(a, rk.by) - rankVal(b, rk.by)) || ovrSort(a, b));
  const pages = Math.max(1, Math.ceil(pool.length / 30)); state.page = Math.min(Math.max(1, state.page), pages);
  const ctl = (key, opts, lab) => `<div class="rk-g"><span>${lab}</span><div class="seg" role="group" aria-label="${lab}">${opts.map(([v, t]) => `<button type="button" data-rk="${key}" data-v="${esc(v)}" aria-pressed="${rk[key] === v}">${esc(t)}</button>`).join("")}</div></div>` +
    `<label class="rk-sel"><span>${lab}</span><select class="pickbox" data-rksel="${key}">${opts.map(([v, t]) => `<option value="${esc(v)}"${rk[key] === v ? " selected" : ""}>${esc(t)}</option>`).join("")}</select></label>`;
  const lab = (RANK_BY.find(x => x[0] === rk.by) || [])[1] || rk.by, fmt = v => rk.by === "vlr" ? f2(v) : esc(v);
  const start = (state.page - 1) * 30, pg = pagerHTML(pages);
  return `<section class="sec rank" data-by="${esc(rk.by)}"><h2>Rankings<small>${pool.length} ${pool.length === 1 ? "player" : "players"}, one season card each, ${rk.asc ? "lowest" : "highest"} ${esc(lab)} first. Free agents included</small></h2>
    <div class="rk-ctl">
      <div class="rk-row">${ctl("by", RANK_BY, "Sort by")}<button type="button" class="tbtn" data-rk="asc" aria-pressed="${rk.asc}" title="Flip the order">${rk.asc ? "Lowest first" : "Highest first"}</button></div>
      <div class="rk-row">${ctl("role", ["All","DUEL","FLEX","INIT","SENTI","CTRL"].map(x => [x, x]), "Role")}${ctl("region", ["All"].concat(REGIONS).map(x => [x, x]), "Region")}</div>
    </div>
    ${pool.length ? pg + `<div class="grid">${pool.slice(start, start + 30).map((c, i) => `<div class="rk${start + i < 3 && !rk.asc ? " rk-top rk-" + (start + i + 1) : ""}"><div class="rk-n"><b>#${start + i + 1}</b><span>${esc(lab)} ${fmt(rankVal(c, rk.by))}</span></div>${cardHTML(c)}</div>`).join("")}</div>` + pagerEnd(pg)
      : `<div class="none"><b>Nobody fits</b><span>No player in that region has that role. Pick another one.</span></div>`}
  </section>`;
}
function pagerHTML(pages){
  if (pages < 2) return "";
  let h = `<nav class="pager" aria-label="Pages"><button type="button" data-page="${state.page - 1}"${state.page === 1 ? " disabled" : ""}>Prev</button>`;
  for (let i = 1; i <= pages; i++) h += `<button type="button" data-page="${i}"${i === state.page ? ' aria-current="page"' : ""}>${i}</button>`;
  return h + `<button type="button" data-page="${state.page + 1}"${state.page === pages ? " disabled" : ""}>Next</button></nav>`;
}
const pagerEnd = pg => pg.replace('aria-label="Pages"', 'aria-label="Pages, end of the list"');      /* the same row again under the list */
const gridHTML = cards => `<div class="grid">${cards.map(cardHTML).join("")}</div>`;
let secTeams = [];

/* Events: every international since 2021. MVP, then the winning roster (CHAMP or WINNER), then ICONs */
const evShort = e => e.short.replace(/ '\d\d$/, "");      /* the year is on the page already */
const EV_ORD = {mvp: 0, champions: 1, masters: 1, icon: 2};
function eventsHTML(){
  const q = state.q;
  const evs = EVS.filter(e => q || String(e.year) === state.year);
  const blocks = evs.map(e => {
    let cs = e.cards.map(id => cardById.get(id)).filter(Boolean);
    if (q) cs = cs.filter(c => c._q.indexOf(q) >= 0);
    if (!cs.length) return "";
    cs.sort((a, b) => EV_ORD[a.kind] - EV_ORD[b.kind] || b.ovr - a.ovr || a.ign.localeCompare(b.ign));
    const mvp = cardById.get(e.mvp), wc = cs.find(c => c.team === e.winner && c.kind !== "icon") || cs.find(c => c.team === e.winner) || {};
    const win = wc.team_full || (TEAMS[e.winner] || {}).name || e.winner;
    const own = cs.filter(c => owns(c.id)).length;
    return `<div class="tgrp ev-grp" id="ev-${esc(e.slug)}"><div class="tgrp-h"><span class="ev-k k-${esc(e.kind)}" aria-hidden="true">${TROPHY[e.kind === "champions" ? "champions" : "masters"]}</span><b>${esc(e.name)}</b><span class="tg">Won by ${esc(win)}${mvp ? ` · MVP ${esc(mvp.ign)}` : ""}</span><span class="tg own-n">${own} of ${cs.length} owned</span></div>${gridHTML(cs)}</div>`;
  }).join("");
  const head = q ? "Event cards" : state.year;
  /* phones: the strip has room for the years only, so the year's events are listed under the title */
  const go = q || evs.length < 2 ? "" : `<div class="seg ev-go" role="group" aria-label="Go to an event">${evs.map(e => `<button type="button" data-goev="ev-${esc(e.slug)}" aria-label="Go to ${esc(e.name)}">${esc(evShort(e).replace(/^Masters /, ""))}</button>`).join("")}</div>`;
  return `<section class="sec"><h2>${esc(head)}<small>${q ? `Every event since 2021. <button type="button" class="lnk" data-clearq>Clear search</button>` : "The MVP, the whole winning roster (CHAMP for Champions, WINNER for a Masters) and ICONs for the event's best-rated players"}</small></h2>${go}${blocks || '<div class="none"><b>No event cards match “${esc($("#q").value.trim())}”</b><span>Try a player, a team or an event city.</span><button type="button" class="tbtn" data-clearq>Clear search</button></div>'}</section>`;
}
/* one long list, a page at a time */
function listHTML(title, note, cards, draw){
  const pages = Math.max(1, Math.ceil(cards.length / PER_CARDS)); state.page = Math.min(Math.max(1, state.page), pages);
  const pg = pagerHTML(pages), part = cards.slice((state.page - 1) * PER_CARDS, state.page * PER_CARDS);
  return cards.length ? `<section class="sec"><h2>${esc(title)}<small>${note}</small></h2>${pg}${(draw || gridHTML)(part)}${pagerEnd(pg)}</section>` : "";
}
/* PRIME cards by year: all of them, newest year first, or one year from the strip */
const PRIME_YEARS = ["All"].concat([...new Set(PRIMES.map(c => c.prime_year))].sort((a, b) => b - a).map(String));
function primeHTML(){
  const n = y => PRIMES.filter(c => c.prime_year === y).length;
  const cards = PRIMES.filter(c => state.pyear === "All" || String(c.prime_year) === state.pyear).sort((a, b) => b.prime_year - a.prime_year || ovrSort(a, b));
  return listHTML("PRIME", "One card for each player's best VCT year since 2023. First-year players get theirs after a season", cards, part =>
    [...new Set(part.map(c => c.prime_year))].map(y => `<div class="tgrp"><div class="tgrp-h"><b>${esc(y)}</b><span class="tg">${n(y)} cards</span></div>${gridHTML(part.filter(c => c.prime_year === y))}</div>`).join(""));
}
function cardsHTML(){
  if (state.q){
    const cards = RATED.concat(SEASON.filter(c => c.unrated), PRIMES, EVCARDS, COACHES).filter(c => c._q.indexOf(state.q) >= 0).sort(ovrSort);
    return listHTML("Search", `${cards.length} ${cards.length === 1 ? "card" : "cards"} for “${esc($("#q").value.trim())}”, highest OVR first. <button type="button" class="lnk" data-clearq>Clear search</button>`, cards);
  }
  if (state.tier === "coach"){
    const ord = T27.map(t => t.tag);
    const cards = COACHES.slice().sort((a, b) => REGIONS.indexOf(a.region) - REGIONS.indexOf(b.region) || ord.indexOf(a.team) - ord.indexOf(b.team) || a.ign.localeCompare(b.ign));
    return listHTML("Coaches", `${cards.length} head coaches, by region, then roster order. Coaches aren't rated`, cards);
  }
  if (state.tier === "prime") return primeHTML();
  if (state.tier !== "all"){
    const cards = tierCards(state.tier).sort(ovrSort);
    return listHTML(TIER_NAME[state.tier], `${cards.length} ${cards.length === 1 ? "card" : "cards"}, all regions and free agents, highest OVR first`, cards);
  }
  if (state.view === "rank") return rankHTML();
  if (state.view === "top"){
    state.page = 1;
    return `<section class="sec"><h2>Top 30<small>The best season cards of players on a team, highest OVR first</small></h2>${gridHTML(topCards())}</section>`;
  }
  if (state.region === FA_TAB){
    secTeams = [];
    return listHTML("Free agents", `${FA27.length} players not on a team on this site, highest OVR first. The chip shows their last team, or the team they've since joined`, FA27.slice().sort(ovrSort));
  }
  secTeams = regionTeams(state.region);
  const pages = Math.max(1, Math.ceil(secTeams.length / PER_TEAMS)); state.page = Math.min(Math.max(1, state.page), pages);
  if (!secTeams.length) return "";
  const pg = pagerHTML(pages), title = state.region === "All" ? "All regions" : state.region;
  return `<section class="sec"><h2>${esc(title)}<small>Partner teams first, then the rest</small></h2>${pg}` +
    secTeams.slice((state.page - 1) * PER_TEAMS, state.page * PER_TEAMS).map(t => `<div class="team" id="team-${esc(t.tag)}"><div class="t-head">${t.head}</div>${teamGrids(t)}</div>`).join("") + pagerEnd(pg) + "</section>";
}

function setSub(){          /* the hero is on the Cards tab only */
  $("#sub").textContent = `${RATED.length} VCT pros, rated from their vlr.gg stats and who they played against. Ratings move as ${SEASON_NAME} matches are played.`;
  $("#h1season").textContent = "VCT " + SEASON_NAME; $("#h1page").textContent = `Valcards: VCT ${SEASON_NAME} player cards`;
}
/* rows that run sideways fade at the right edge for as long as there is more */
const edge = el => { if (el) el.classList.toggle("more", el.scrollLeft < el.scrollWidth - el.clientWidth - 8); };
["#jump", "#mb"].forEach(s => $(s).addEventListener("scroll", e => { if (e.target.matches("#jump,.b-scroll")) edge(e.target); }, {capture: true, passive: true}));
window.addEventListener("resize", () => { edge($("#jump")); edge($("#mb .b-scroll")); });
/* chips that run sideways on phones: the chosen one stays in sight */
function keepChip(row){
  const b = row && row.scrollWidth > row.clientWidth && $('[aria-pressed="true"]', row); if (!b) return;
  const r = b.getBoundingClientRect(), w = row.getBoundingClientRect();
  if (r.left < w.left + 12 || r.right > w.right - 34) row.scrollLeft += r.left - w.left - (w.width - r.width) / 2;
}
function render(){
  document.body.dataset.tab = state.tab;
  document.body.dataset.season = SEASON_NAME;
  document.body.dataset.view = state.tab === "team" ? "team" : state.view;
  press($("#tabs"), $(`#tabs [data-tab="${state.tab}"]`));
  const plain = state.tier === "all" && !state.q;
  if (state.tab === "cards") press($("#views"), plain ? $(`#views [data-view="${state.view}"]`) : null);
  document.body.dataset.list = state.q ? "search" : !plain ? "tier" : state.view;      /* what the list shows; the filter row goes by it */
  /* the hero belongs to the landing view: once a view, a region, a filter or a search is chosen, the list starts at the top of the page */
  document.body.toggleAttribute("data-land", state.tab === "cards" && plain && state.view === "region" && state.region === "All" && state.page === 1);
  $("#h1page").hidden = document.body.hasAttribute("data-land");      /* the page keeps a title for screen readers while the hero is away */
  $("#banner").hidden = state.tab !== "cards";
  setSub();
  secTeams = [];
  if (state.tab === "team"){ renderTabs(); renderTeam(); syncHash(); return; }
  let html = "";
  if (state.tab === "packs") html = packsHTML();
  else if (state.tab === "club") html = clubHTML();
  else if (state.tab === "trade") html = tradeHTML();
  else if (state.tab === "events") html = eventsHTML();
  else html = cardsHTML();
  main.innerHTML = html || `<div class="none"><b>No cards match${state.q ? ` “${esc($("#q").value.trim())}”` : ""}</b><span>Try part of a player's name, a team, or a tag like SEN.</span><button type="button" class="tbtn" data-clearq>Clear search</button></div>`;
  if (state.tab === "packs") afterPacks();
  if (state.tab === "trade") afterTrade();
  if (state.tab === "club" ? state.club !== "all" : state.tier !== "all") requestAnimationFrame(() => keepChip($(state.tab === "club" ? ".cl-bar" : "#frow")));
  if (pageLoaded) setTimeout(wakePhotos, 60);
  renderTabs(); syncHash();
}

/* ---------- section tabs and team jump ---------- */
const jsec = $("#jsec"), jteams = $("#jteams");
function renderTabs(){
  const reg = state.tab === "cards" && !state.q && state.tier === "all" && state.view === "region";
  const evt = state.tab === "events" && !state.q, pri = state.tab === "cards" && !state.q && state.tier === "prime";
  $("#jump").hidden = !(reg || evt || pri);
  if (!(reg || evt || pri)) return;
  const list = evt ? EV_YEARS : pri ? PRIME_YEARS : TABS27, cur = evt ? state.year : pri ? state.pyear : state.region;
  jsec.innerHTML = list.map(s => `<button type="button" data-sec="${esc(s)}" class="${s === cur ? "on" : ""}"${s === cur ? ' aria-current="true"' : ""}>${esc(s)}</button>`).join("");
  const jt = evt ? EVS.filter(e => String(e.year) === state.year).map(e => ({tag: "ev-" + e.slug, lab: evShort(e), name: e.name})) : secTeams.map(t => ({tag: "team-" + t.tag, lab: t.tag, name: t.name}));
  jteams.hidden = !jt.length;
  requestAnimationFrame(() => edge($("#jump")));
  jteams.innerHTML = jt.map(t => `<button type="button" data-team="${esc(t.tag)}" title="Go to ${esc(t.name || t.lab)}">${esc(t.lab)}</button>`).join("");
}
main.addEventListener("click", e => { const b = e.target.closest("[data-goev]"), el = b && document.getElementById(b.dataset.goev); if (el) el.scrollIntoView({behavior: reduce.matches ? "auto" : "smooth", block: "start"}); });
function toTop(el){
  const j = $("#jump"), bar = $("#bar"), pad = (bar && getComputedStyle(bar).position === "sticky" ? bar.offsetHeight : 0) + (j.hidden ? 0 : j.offsetHeight);
  const y = (el || main).getBoundingClientRect().top + window.scrollY - pad;
  window.scrollTo({top: y < 90 ? 0 : y, behavior: "instant"});      /* nothing worth hiding above the list: stay at the very top */
}
$("#jump").addEventListener("click", e => {
  const s = e.target.closest("button[data-sec]"), t = e.target.closest("button[data-team]");
  if (s){ if (state.tab === "events") state.year = s.dataset.sec; else if (state.tier === "prime") state.pyear = s.dataset.sec; else state.region = s.dataset.sec; state.page = 1; render(); toTop(); }
  else if (t){
    const id = t.dataset.team;
    if (id.startsWith("team-")){
      const i = secTeams.findIndex(x => "team-" + x.tag === id); if (i < 0) return;
      const p = Math.floor(i / PER_TEAMS) + 1; if (p !== state.page){ state.page = p; render(); }
    }
    const el = document.getElementById(id); if (el) el.scrollIntoView({behavior: reduce.matches ? "auto" : "smooth", block: "start"});
  }
});
main.addEventListener("click", e => {
  const sw = e.target.closest(".prime-sw"); if (!sw) return;
  e.stopPropagation(); e.preventDefault();
  const art = sw.closest(".card"); if (!art) return;
  const cur = cardById.get(art.dataset.id), next = cur && cur.prime ? BASE_OF.get(cur.pid) : PRIME_OF.get(sw.dataset.pid);
  if (!next) return;
  const y0 = art.getBoundingClientRect().top, hold = el => { const d = el ? el.getBoundingClientRect().top - y0 : 0; if (Math.abs(d) > .5) window.scrollBy({top: d, behavior: "instant"}); };
  const sl = art.closest(".slot");
  if (sl && state.tab === "team"){ const sk = squad(); if (sk.slots[sl.dataset.slot] === cur.id && fits(next, sl.dataset.slot)){ sk.slots[sl.dataset.slot] = next.id; teamChanged(); const nb = main.querySelector(`.slot.s-${sl.dataset.slot} .prime-sw`); if (nb){ nb.focus(); hold(nb.closest(".card")); } return; } }
  art.dataset.id = next.id; art.innerHTML = faceHTML(next, true);
  const nb = art.querySelector(".prime-sw"); if (nb) nb.focus();
  hold(art);
}, true);
main.addEventListener("click", e => {
  const b = e.target.closest(".pager button[data-page]"); if (!b || b.disabled) return;
  state.page = +b.dataset.page; render(); toTop();
});

/* ---------- plain #name hash: #cards, #emea-2, #top30, #rankings, #events-2024, #packs, #club, #myteam ---------- */
function hashName(){
  if (state.tab === "team") return "myteam";
  if (state.tab === "packs") return "packs";
  if (state.tab === "club") return "club";
  if (state.tab === "trade") return "trade";
  if (state.tab === "events") return "events-" + state.year;
  if (state.view === "rank") return "rankings" + (state.page > 1 ? "-" + state.page : "");
  if (state.view === "top") return "top30";
  return (state.region === "All" ? "cards" : slug(state.region)) + (state.page > 1 ? "-" + state.page : "");
}
function syncHash(){
  if (state.q || (state.tab === "cards" && state.tier !== "all")) return;
  try { const h = "#" + hashName(); if (location.hash !== h) history.replaceState(null, "", h); } catch(e){}
}
function readHash(){
  let h = ""; try { h = decodeURIComponent(location.hash.slice(1)).toLowerCase(); } catch(e){}
  if (!h) return false;
  const go = (tab, extra) => { state.tab = tab; state.page = 1; Object.assign(state, extra || {}); return true; };
  if (h === "myteam") return go("team");
  if (h === "packs" || h === "picks") return go("packs");
  if (h === "club") return go("club");
  if (h === "trade" || h === "trades") return go("trade");
  if (h === "legacy" || h === "icons" || h === "events") return go("events", {year: h === "events" ? EV_YEARS[0] : EV_YEARS.find(y => y < "2026") || EV_YEARS[0]});
  const me = /^events-(\d{4})$/.exec(h);
  if (me) return go("events", {year: EV_YEARS.includes(me[1]) ? me[1] : EV_YEARS[0]});
  const m27 = /^2027(?:-([a-z]+))?(?:-(\d+))?$/.exec(h);
  if (m27){
    if (m27[1] === "rankings") return go("cards", {view: "rank", page: m27[2] ? +m27[2] : 1});
    const r = m27[1] ? TABS27.find(x => slug(x) === m27[1]) : "All";
    return go("cards", {view: "region", region: r || "All", page: m27[2] ? +m27[2] : 1});
  }
  const m = /^([a-z0-9]+)(?:-(\d+))?$/.exec(h); if (!m) return false;
  const r = TABS27.find(x => slug(x) === m[1]), pg = m[2] ? +m[2] : 1;
  if (m[1] === "rankings") return go("cards", {view: "rank", page: pg});
  if (m[1] === "top30" || m[1] === "top25") return go("cards", {view: "top"});
  if (m[1] === "cards") return go("cards", {view: "region", region: "All", page: pg});
  if (r) return go("cards", {view: "region", region: r, page: pg});
  return go("cards", {view: "region", region: "All"});   /* old 2026 event links land on the card list */
}
window.addEventListener("hashchange", () => { if ("#" + hashName() !== location.hash && readHash()){ renderFilters(); render(); } });

/* ---------- controls ---------- */
const filters = $("#filters");
const FILTER_TIERS = ["prime","emerald","diamond","gold","silver","bronze"];
function renderFilters(){
  filters.innerHTML = [["all", "All", RATED.length]].concat(FILTER_TIERS.map(t => [t, TIER_NAME[t], t === "prime" ? PRIMES.length : tierCards(t).length]).filter(x => x[2] || x[0] === state.tier))
    .concat([["coach", "Coaches", COACHES.length]]).map(([k, lab, n]) =>
    `<button type="button" data-tier="${k}" aria-pressed="${k === state.tier}">${esc(lab)}<i>${n}</i></button>`).join("");
}
const toStart = () => window.scrollTo({top: 0, behavior: "instant"});
function press(group, b){ [...group.children].forEach(x => x.setAttribute("aria-pressed", x === b ? "true" : "false")); }
filters.addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; state.tier = b.dataset.tier; state.pyear = "All"; state.page = 1; renderFilters(); render(); toStart(); });
$("#views").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; state.view = b.dataset.view; state.page = 1; if (state.tier !== "all"){ state.tier = "all"; renderFilters(); } render(); toStart(); });
main.addEventListener("change", e => { const s = e.target.closest("[data-rksel]"); if (!s) return; rk[s.dataset.rksel] = s.value; state.page = 1; render(); const n = $(`[data-rksel="${s.dataset.rksel}"]`); if (n) n.focus({preventScroll: true}); });
main.addEventListener("click", e => {
  const b = e.target.closest("[data-rk]"); if (!b) return;
  if (b.dataset.rk === "asc") rk.asc = !rk.asc; else rk[b.dataset.rk] = b.dataset.v;
  state.page = 1; render();
});
/* any "Clear search" button */
document.addEventListener("click", e => { if (!e.target.closest("[data-clearq]")) return; const q = $("#q"); q.value = ""; state.q = ""; state.page = 1; renderFilters(); render(); q.focus({preventScroll: true}); });
let qt; $("#q").addEventListener("input", e => { clearTimeout(qt); qt = setTimeout(() => { const was = state.q; state.q = norm(e.target.value.trim()); state.page = 1; if (!was !== !state.q){ state.tier = "all"; renderFilters(); } render(); if (state.q && !was) toStart(); }, 140); });
const tabSpot = {};
$("#tabs").addEventListener("click", e => {
  const b = e.target.closest("button[data-tab]"); if (!b) return;
  if (b.dataset.tab === state.tab){ window.scrollTo({top: 0, behavior: reduce.matches ? "auto" : "smooth"}); return; }
  hideToast(); tabSpot[state.tab] = {y: window.scrollY, page: state.page};
  const was = tabSpot[b.dataset.tab];
  state.tab = b.dataset.tab; state.page = was ? was.page : 1;
  renderFilters(); render(); window.scrollTo({top: was ? was.y : 0, behavior: "instant"});
});
(function(){
  const d = LIVE.as_of ? new Date(LIVE.as_of + "T00:00:00") : null, u = LIVE.updated ? new Date(LIVE.updated) : null;
  const fmt = x => x && !isNaN(x) ? shortDate(x) + ", " + x.getFullYear() : "";
  const sc = LIVE.signings_checked ? new Date(LIVE.signings_checked + "T00:00:00") : null;
  const chk = sc && !isNaN(sc) && (!d || sc > d) ? `, with free-agent signings checked ${fmt(sc)}` : "";
  $("#banner").textContent = `Rosters as of ${fmt(d) || LIVE.as_of || ""}${chk}. Ratings update nightly from vlr.gg. Rumored moves are marked.`;
})();

