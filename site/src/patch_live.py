"""Turns template_pre_live.html (2026/2027/Legacy site) into the live template: one current season, an Events tab,
packs, daily picks, a club of owned cards, and My Team built from owned cards. Re-runnable: always starts from
template_pre_live.html. Packs' opening animation comes from packfx.css/packfx.js when present."""
import os, re
HERE = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(HERE, "template_pre_live.html"), encoding="utf-8").read()

def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:90])
    s = s.replace(a, b)
def cut(start, end, new, include_end=False):
    global s
    i = s.index(start); j = s.index(end, i)
    if include_end: j += len(end)
    s = s[:i] + new + s[j:]

# ------------------------------------------------------------------ data
rep("const DATA = /*__DATA__*/;\nconst S27 = /*__S27__*/;\nconst ICONS = /*__ICONS__*/;\n",
    "const LIVE = /*__LIVE__*/;\nconst VOTE_URL = /*__VOTE_URL__*/;\n")
rep("const CARDS = DATA.cards, TEAMS = DATA.teams, EVENTS = DATA.event_order;\n", r"""const ALL = LIVE.cards, CARDS = ALL, COACHES = LIVE.coaches || [], T27 = LIVE.teams || [], EVS = LIVE.events || [], ALIAS = LIVE.alias || {};
const EVENTS = ["Kickoff","Santiago","Stage 1","London","Stage 2","Shanghai"];   /* 2026 events, for team results */
const SEASON_NAME = String(LIVE.season || "2027");
const TEAMS = {};
Object.keys(LIVE.teams26 || {}).forEach(tag => { const t = LIVE.teams26[tag]; TEAMS[tag] = {tag, name: t.name, region: t.region, results: null}; });
T27.forEach(t => { TEAMS[t.tag] = Object.assign(TEAMS[t.tag] || {}, {tag: t.tag, name: t.name, region: t.region, results: t.results26 || null}); });
TEAMS.FA = TEAMS.FA || {tag: "FA", name: "Free agent", region: "", results: null};
""")
rep("const SPECIAL = {mvp:0, champions:1, masters:2, prime:3};", "const SPECIAL = {mvp:0, champions:1, masters:2, icon:3, prime:4};")

cut("CARDS.forEach(c => {\n  c.events.sort(", "/* ---------- photo storage, keyed by player ---------- */", r"""const SPK = {mvp: 1, champions: 1, masters: 1, icon: 1};
ALL.forEach(c => {
  c.events = c.events || []; c.titles = c.titles || [];
  c._sp = !!SPK[c.kind];
  c._q = norm([c.ign, c.real, c.team, c.team_full, c.featured_event, c.kind === "icon" ? "icon" : c.kind === "prime" ? "prime" : ""].filter(Boolean).join(" "));
});
const cardById = new Map(ALL.map(c => [c.id, c]));
const byId = id => cardById.get(id) || cardById.get(ALIAS[id]) || null;
const SEASON = ALL.filter(c => c.kind === "season");
const PRIMES = ALL.filter(c => c.kind === "prime");
const PRIME_OF = new Map(PRIMES.map(c => [c.pid, c]));
const BASE_OF = new Map(SEASON.map(c => [c.pid, c]));
const EVCARDS = ALL.filter(c => c._sp);
const FA27 = (LIVE.free_agents || []).map(id => cardById.get(id)).filter(Boolean);
/* head coaches: kept out of ALL so rankings, filters and counts never see them */
function prepCoach(c){
  const t = TEAMS[c.team] || {};
  c.coach = true; c.events = []; c._sp = false;
  c.titles = (c.titles || []).map(x => Object.assign({}, x, {name: x.kind === "masters" && !/masters/i.test(x.name) ? "Masters " + x.name : x.kind === "champions" && !/champions/i.test(x.name) ? "Champions " + x.name : x.name}));
  c.team_full = t.name || c.team; c.region = t.region || ""; c.role = "Head coach";
  c._q = norm([c.ign, c.team, c.team_full, "coach"].join(" "));
  cardById.set(c.id, c);
}
COACHES.forEach(prepCoach);
const coachOf = tag => COACHES.find(c => c.team === tag) || null;
const COACH_ATTRS = [
  ["RESULTS","Results: overall 2026 placements, weighted by event"],
  ["INTL","International: Masters and Champions finishes"],
  ["LEAGUE","League: regional Kickoff and Stage finishes"],
  ["MACRO","Macro: how far the team beat what its players' stats predicted"],
  ["TITLES","Titles: trophies won"],
  ["FORM","Form: last event of the year"]
];
const RES_CODES = [["KO","Kickoff"],["M1","Santiago"],["S1","Stage 1"],["M2","London"],["S2","Stage 2"],["CH","Shanghai"]];
const HEADSET = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 14v-2a8 8 0 0 1 16 0v2"/><path d="M4 13h3v6H5a1 1 0 0 1-1-1zM20 13h-3v6h2a1 1 0 0 0 1-1z" fill="currentColor"/><path d="M19 19c0 2-2 3-5 3"/></svg>';
function teamGrids(t){
  const sp = t.cards.filter(c => c._sp), rest = t.cards.filter(c => !c._sp);
  const tail = t.coach ? rest.concat(t.coach) : rest;
  return sp.length && tail.length ? gridHTML(sp) + gridHTML(tail) : gridHTML(t.coach ? t.cards.concat(t.coach) : t.cards);
}
const ROLE_ORD = {DUEL: 0, FLEX: 1, INIT: 2, SENTI: 3, CTRL: 4};
const roleSort = (a, b) => (a.dropped ? 1 : 0) - (b.dropped ? 1 : 0) || (ROLE_ORD[a.pos] ?? 5) - (ROLE_ORD[b.pos] ?? 5) || (b.ovr || 0) - (a.ovr || 0) || a.ign.localeCompare(b.ign);
const teamSort = (a, b) => (a._sp ? SPECIAL[a.tier] : 9) - (b._sp ? SPECIAL[b.tier] : 9) || roleSort(a, b);
const cardSort = (a, b) => (a._sp ? SPECIAL[a.tier] : 9) - (b._sp ? SPECIAL[b.tier] : 9) || b.ovr - a.ovr || b.vlr - a.vlr || a.ign.localeCompare(b.ign);
const ovrSort = (a, b) => (b.ovr || 0) - (a.ovr || 0) || (b.vlr || 0) - (a.vlr || 0) || a.ign.localeCompare(b.ign);

""")

# PRIME switch on every season card that has a PRIME
rep('<div class="nodata">${c.coach ? "No 2026 head-coach record" : "No 2026 VCT data"}</div>', '<div class="nodata">${c.coach ? "No 2026 head-coach record" : "No VCT data yet"}</div>')
rep("${interactive && !c.season27 && (c.prime ? BASE_OF.has(c.pid) : !c._sp && PRIME_OF.has(c.pid)) ?",
    "${interactive && (c.prime ? BASE_OF.has(c.pid) : !c._sp && PRIME_OF.has(c.pid)) ?")
rep('''title="${c.prime ? "Back to his season card" : "Show his PRIME card: " + esc(PRIME_OF.get(c.pid).featured_event)}"''',
    '''title="${c.prime ? "Back to his season card" : "Show his PRIME card: his best year, " + esc(PRIME_OF.get(c.pid).featured_event)}"''')
# photos: a card may name fallbacks (pk): its own photo first, then e.g. the player's portrait
rep("const pkey = c => c._sp ? c.id : c.pid;   /* PRIME uses the regular portrait */",
    "/* PRIME: its own photo if one is added (pr-<id>), else his best event photo already on the site, else his portrait */\n"
    "const PHOTO_ALT = {};   /* the player's event photos, his PRIME year first */\n"
    "PRIMES.forEach(p => { PHOTO_ALT[p.pid] = EVCARDS.filter(c => c.pid === p.pid).sort((a, b) => (b.year === p.prime_year) - (a.year === p.prime_year) || (b.year || 0) - (a.year || 0)).map(c => (c.pk || [c.id])[0]); });\n"
    "const pkeys = c => c.pk || (c.kind === \"prime\" ? [c.id].concat(PHOTO_ALT[c.pid] || [], [c.pid]) : [c._sp ? c.id : c.pid]);\n"
    "const pkey = c => { const ks = pkeys(c); return ks.find(k => store.get(k) || sharedOf(k)) || ks[0]; };")
rep("function photoHTML(c){\n  const k = pkey(c), local = store.get(k), url = local || sharedOf(k);",
    "function photoHTML(c){\n  const k = pkey(c), local = store.get(k), url = local || sharedOf(k);")
rep('''  return `<div class="photo${url ? " has-img" : ""}${local ? " is-local" : ""}${local || (isOwner && sharedOf(k)) ? " can-rm" : ""}" data-pid="${esc(k)}">''',
    '''  return `<div class="photo${url ? " has-img" : ""}${local ? " is-local" : ""}${local || (isOwner && sharedOf(k)) ? " can-rm" : ""}" data-pid="${esc(k)}"${pkeys(c).length > 1 ? ` data-pk="${esc(pkeys(c).join("|"))}"` : ""}>''')
rep('function showAllPhotos(){ new Set($$(".photo").map(s => s.dataset.pid)).forEach(showPhoto); }',
    'function showAllPhotos(){\n  /* a card with fallbacks (data-pk) takes the first key that has a photo, once the photo list has loaded */\n  $$(".photo[data-pk]").forEach(s => { const k = s.dataset.pk.split("|").find(x => store.get(x) || sharedOf(x)); if (k && k !== s.dataset.pid) s.dataset.pid = k; });\n  new Set($$(".photo").map(s => s.dataset.pid)).forEach(showPhoto);\n}')
# card back: PRIME year and live season captions
rep('''(c.season27 ? "2026 season" : "Season") + ", year-weighted"''',
    '''(c.kind === "prime" ? "PRIME year: " + esc(c.featured_event) : c.scope_label ? esc(c.scope_label) : "2026 season, year-weighted")''')
rep('''${c.icon ? `<p class="b-titles"><b>ICON</b>''', '''${c.kind === "mvp" && c.year ? `<p class="b-titles"><b>MVP</b><span class="tro k-${esc(c.trophy || "masters")}" aria-hidden="true">${TROPHY[c.trophy || "masters"] || ""}</span>${esc(c.featured_event)}</p>` : ""}
    ${c.icon ? `<p class="b-titles"><b>ICON</b>''')
rep('''    ${c.icon ? `<div class="b-foot"><span>Event role score''', '''    ${c.icon || (c._sp && c.year && c.year < 2026) ? `<div class="b-foot"><span>Event role score''')
rep('''<span>${c.icon_kind === "mvp" ? "MVP" : "Pick"} <b>${esc({official: "Official award", vlr: "VLR.gg award", community: "Media/community", credited: "Credited", top: "Top 5 rating"}[m.mvp_basis] || m.mvp_basis)}</b></span>''',
    '''${m.mvp_basis ? `<span>${c.kind === "mvp" ? "MVP" : "Pick"} <b>${esc({official: "Official award", vlr: "VLR.gg award", community: "Media/community", credited: "Credited", top: "Top 5 rating"}[m.mvp_basis] || m.mvp_basis)}</b></span>` : `<span>Card <b>${esc(TIER_NAME[c.tier] || "")}</b></span>`}''')
rep('''<span style="flex-basis:100%">${esc(m.mvp_note)}''', '''<span style="flex-basis:100%">${esc(m.mvp_note || "")}''')
rep('''<span>Base OVR <b>${f0(m.base_ovr)}</b></span></div>`}''',
    '''<span>Base OVR <b>${f0(m.base_ovr)}</b></span>${c.kind === "prime" && m.year_z != null ? `<span>Best-year score <b>${sign(m.year_z)}</b></span>` : ""}${m.comm ? `<span>Fan picks <b>${esc(m.comm.wins)}-${esc(m.comm.losses)}</b>, ${m.comm.ovr > 0 ? "+" : ""}${f1(m.comm.ovr)} OVR</span>` : ""}</div>`}''')

# ------------------------------------------------------------------ views
cut("/* ---------- views ---------- */", "/* ---------- section tabs and team jump ---------- */", r"""/* ---------- views ---------- */
const slug = s => String(s).toLowerCase().replace(/[^a-z0-9]+/g, "");
const FA_TAB = "Free agents", TABS27 = FA27.length ? REGION_TABS.concat(FA_TAB) : REGION_TABS;
const EV_YEARS = [...new Set(EVS.map(e => String(e.year)))];
const state = {tab: "cards", view: "region", region: "All", year: EV_YEARS[0] || "", page: 1, tier: "all", q: "", dropped: false, club: "all"};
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
  const seg = (key, opts, lab) => `<div class="seg" role="group" aria-label="${lab}">${opts.map(([v, t]) => `<button type="button" data-rk="${key}" data-v="${esc(v)}" aria-pressed="${rk[key] === v}">${esc(t)}</button>`).join("")}</div>`;
  const lab = (RANK_BY.find(x => x[0] === rk.by) || [])[1] || rk.by, fmt = v => rk.by === "vlr" ? f2(v) : esc(v);
  const start = (state.page - 1) * 30, pg = pagerHTML(pages);
  return `<section class="sec rank" data-by="${esc(rk.by)}"><h2>Rankings<small>${pool.length} ${pool.length === 1 ? "player" : "players"}, one season card each, ${rk.asc ? "lowest" : "highest"} ${esc(lab)} first. Free agents included</small></h2>
    <div class="rk-ctl">
      <span class="ctl-l">Sort by</span>${seg("by", RANK_BY, "Sort by")}
      <button type="button" class="tbtn" data-rk="asc" aria-pressed="${rk.asc}" title="Flip the order">${rk.asc ? "Lowest first" : "Highest first"}</button>
      <span class="ctl-l">Role</span>${seg("role", ["All","DUEL","FLEX","INIT","SENTI","CTRL"].map(x => [x, x]), "Role")}
      <span class="ctl-l">Region</span>${seg("region", ["All"].concat(REGIONS).map(x => [x, x]), "Region")}
    </div>
    ${pool.length ? pg + `<div class="grid">${pool.slice(start, start + 30).map((c, i) => `<div class="rk"><div class="rk-n"><b>#${start + i + 1}</b><span>${esc(lab)} ${fmt(rankVal(c, rk.by))}</span></div>${cardHTML(c)}</div>`).join("")}</div>` + pg
      : `<p class="empty-note">No players match these filters.</p>`}
  </section>`;
}
function pagerHTML(pages){
  if (pages < 2) return "";
  let h = `<nav class="pager" aria-label="Pages"><button type="button" data-page="${state.page - 1}"${state.page === 1 ? " disabled" : ""}>Prev</button>`;
  for (let i = 1; i <= pages; i++) h += `<button type="button" data-page="${i}"${i === state.page ? ' aria-current="page"' : ""}>${i}</button>`;
  return h + `<button type="button" data-page="${state.page + 1}"${state.page === pages ? " disabled" : ""}>Next</button></nav>`;
}
const gridHTML = cards => `<div class="grid">${cards.map(cardHTML).join("")}</div>`;
let secTeams = [];

/* Events: every international since 2021. MVP, then the winning roster (CHAMP or WINNER), then ICONs */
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
  return `<section class="sec"><h2>${esc(head)}<small>${q ? "Search across every event" : "MVP 99 · CHAMP and WINNER 90–99 for the whole winning roster (LOCK//IN counts as a Masters) · ICON: an event's top 5 by rating, one per player"}</small></h2>${blocks || '<p class="empty-note">No event cards match. Clear the search.</p>'}</section>`;
}
function primeHTML(){
  const cards = PRIMES.slice().sort(ovrSort), yrs = [...new Set(cards.map(c => c.prime_year))].sort((a, b) => b - a);
  return `<section class="sec"><h2>PRIME<small>${cards.length} cards: each player's best VCT year (2023 on), shown as his card with upgraded numbers. Grouped by that year, highest OVR first. First-year players get one after a season of data</small></h2>` +
    yrs.map(y => { const cs = cards.filter(c => c.prime_year === y); return `<div class="tgrp"><div class="tgrp-h"><b>${esc(y)}</b><span class="tg">${cs.length}</span></div>${gridHTML(cs)}</div>`; }).join("") + "</section>";
}
function cardsHTML(){
  if (state.q){
    const cards = RATED.concat(SEASON.filter(c => c.unrated), PRIMES, EVCARDS, COACHES).filter(c => c._q.indexOf(state.q) >= 0).sort(ovrSort);
    const pages = Math.max(1, Math.ceil(cards.length / PER_CARDS)); state.page = Math.min(Math.max(1, state.page), pages);
    if (!cards.length) return "";
    const pg = pagerHTML(pages);
    return `<section class="sec"><h2>Search<small>${cards.length} ${cards.length === 1 ? "card" : "cards"}, highest OVR first</small></h2>${pg}${gridHTML(cards.slice((state.page - 1) * PER_CARDS, state.page * PER_CARDS))}${pg}</section>`;
  }
  if (state.tier === "coach"){
    const ord = T27.map(t => t.tag);
    const cards = COACHES.slice().sort((a, b) => REGIONS.indexOf(a.region) - REGIONS.indexOf(b.region) || ord.indexOf(a.team) - ord.indexOf(b.team) || a.ign.localeCompare(b.ign));
    state.page = 1;
    return cards.length ? `<section class="sec"><h2>Coaches<small>${cards.length} head coaches, by region, then roster order. Coaches aren't rated</small></h2>${gridHTML(cards)}</section>` : "";
  }
  if (state.tier === "prime"){ state.page = 1; return primeHTML(); }
  if (state.tier !== "all"){
    const cards = tierCards(state.tier).sort(ovrSort); state.page = 1;
    return cards.length ? `<section class="sec"><h2>${esc(TIER_NAME[state.tier])}<small>${cards.length} ${cards.length === 1 ? "card" : "cards"}, all regions and free agents, highest OVR first</small></h2>${gridHTML(cards)}</section>` : "";
  }
  if (state.view === "rank") return rankHTML();
  if (state.view === "top"){
    state.page = 1;
    return `<section class="sec"><h2>Top 30<small>Season cards of rostered players, highest OVR first, ties by VLR rating</small></h2>${gridHTML(topCards())}</section>`;
  }
  if (state.region === FA_TAB){
    secTeams = []; state.page = 1;
    const cards = FA27.slice().sort(ovrSort);
    return `<section class="sec"><h2>Free agents<small>${cards.length} players with no ${esc(SEASON_NAME)} roster yet, highest OVR first. The chip shows their last team</small></h2>${gridHTML(cards)}</section>`;
  }
  secTeams = regionTeams(state.region);
  const pages = Math.max(1, Math.ceil(secTeams.length / PER_TEAMS)); state.page = Math.min(Math.max(1, state.page), pages);
  if (!secTeams.length) return "";
  const pg = pagerHTML(pages), title = state.region === "All" ? "All regions" : state.region;
  return `<section class="sec"><h2>${esc(title)}<small>Partner teams first, then visiting and non-partner teams</small></h2>${pg}` +
    secTeams.slice((state.page - 1) * PER_TEAMS, state.page * PER_TEAMS).map(t => `<div class="team" id="team-${esc(t.tag)}"><div class="t-head">${t.head}</div>${teamGrids(t)}</div>`).join("") + pg + "</section>";
}

function setSub(){
  const n = club_count(), tot = ALL.length + COACHES.length;
  const sub = {
    cards: `${RATED.length} rated players on ${T27.length} teams and in free agency, ${PRIMES.length} PRIME cards, ${COACHES.length} coaches. Ratings start from 2026 and move with ${SEASON_NAME} stats as matches are played. Gray cards aren't in your club yet.`,
    events: `${EVCARDS.length} cards from ${EVS.length} international events since 2021: every MVP, every winning roster, and the ICONs.`,
    packs: club.starter ? "Pick the better player five times a day for your daily pack. A special pack every week, an ICON pack every month." : "Open your starter pack: 10 cards, with a PRIME and a special card in it.",
    club: `You own ${n} of ${tot} cards.`,
    team: "Build a five from the cards in your club. Any card fits any slot. Add a head coach and see how well they link up."
  };
  $("#sub").textContent = sub[state.tab] || "";
  $("#h1season").textContent = state.tab === "events" ? "VCT History" : state.tab === "packs" ? "VCT Packs" : "VCT " + SEASON_NAME;
}
function render(){
  document.body.dataset.tab = state.tab;
  document.body.dataset.season = SEASON_NAME;
  document.body.dataset.view = state.tab === "team" ? "team" : state.view;
  press($("#tabs"), $(`#tabs [data-tab="${state.tab}"]`));
  if (state.tab === "cards") press($("#views"), $(`#views [data-view="${state.view}"]`));
  $("#banner").hidden = state.tab !== "cards";
  setSub();
  secTeams = [];
  if (state.tab === "team"){ renderTabs(); renderTeam(); syncHash(); return; }
  let html = "";
  if (state.tab === "packs") html = packsHTML();
  else if (state.tab === "club") html = clubHTML();
  else if (state.tab === "events") html = eventsHTML();
  else html = cardsHTML();
  if ((state.tab === "cards" || state.tab === "events") && !club.starter && html) html = starterCTA() + html;
  main.innerHTML = html || '<p class="empty-note">No cards match. Clear the search or pick another filter.</p>';
  if (state.tab === "packs") afterPacks();
  renderTabs(); syncHash();
}

""")

# ------------------------------------------------------------------ section tabs
cut("function renderTabs(){", "function toTop(el)", r"""function renderTabs(){
  const reg = state.tab === "cards" && !state.q && state.tier === "all" && state.view === "region";
  const evt = state.tab === "events" && !state.q;
  $("#jump").hidden = !(reg || evt);
  if (!(reg || evt)) return;
  const list = evt ? EV_YEARS : TABS27, cur = evt ? state.year : state.region;
  jsec.innerHTML = list.map(s => `<button type="button" data-sec="${esc(s)}" class="${s === cur ? "on" : ""}"${s === cur ? ' aria-current="true"' : ""}>${esc(s)}</button>`).join("");
  const jt = evt ? EVS.filter(e => String(e.year) === state.year).map(e => ({tag: "ev-" + e.slug, lab: e.short, name: e.name})) : secTeams.map(t => ({tag: "team-" + t.tag, lab: t.tag, name: t.name}));
  jteams.hidden = !jt.length;
  jteams.innerHTML = jt.map(t => `<button type="button" data-team="${esc(t.tag)}" title="Go to ${esc(t.name || t.lab)}">${esc(t.lab)}</button>`).join("");
}
""")
rep("""  if (s){ state[state.view === "event" ? "event" : "region"] = s.dataset.sec; state.page = 1; render(); }
  else if (t){
    const i = secTeams.findIndex(x => x.tag === t.dataset.team); if (i < 0) return;
    const p = Math.floor(i / PER_TEAMS) + 1; if (p !== state.page){ state.page = p; render(); }
    const el = document.getElementById("team-" + t.dataset.team); if (el) el.scrollIntoView({behavior: reduce.matches ? "auto" : "smooth", block: "start"});
  }""", """  if (s){ if (state.tab === "events") state.year = s.dataset.sec; else state.region = s.dataset.sec; state.page = 1; render(); }
  else if (t){
    const id = t.dataset.team;
    if (id.startsWith("team-")){
      const i = secTeams.findIndex(x => "team-" + x.tag === id); if (i < 0) return;
      const p = Math.floor(i / PER_TEAMS) + 1; if (p !== state.page){ state.page = p; render(); }
    }
    const el = document.getElementById(id); if (el) el.scrollIntoView({behavior: reduce.matches ? "auto" : "smooth", block: "start"});
  }""")

# ------------------------------------------------------------------ hash + controls
cut("/* ---------- plain #name hash", "/* ---------- my team ---------- */", r"""/* ---------- plain #name hash: #cards, #emea-2, #top30, #rankings, #events-2024, #packs, #club, #myteam ---------- */
function hashName(){
  if (state.tab === "team") return "myteam";
  if (state.tab === "packs") return "packs";
  if (state.tab === "club") return "club";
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
function press(group, b){ [...group.children].forEach(x => x.setAttribute("aria-pressed", x === b ? "true" : "false")); }
filters.addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; state.tier = b.dataset.tier; state.page = 1; renderFilters(); render(); });
$("#views").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; state.view = b.dataset.view; state.page = 1; if (state.tier !== "all"){ state.tier = "all"; renderFilters(); } render(); });
main.addEventListener("click", e => {
  const b = e.target.closest("[data-rk]"); if (!b) return;
  if (b.dataset.rk === "asc") rk.asc = !rk.asc; else rk[b.dataset.rk] = b.dataset.v;
  state.page = 1; render();
});
let qt; $("#q").addEventListener("input", e => { clearTimeout(qt); qt = setTimeout(() => { state.q = norm(e.target.value.trim()); state.page = 1; render(); }, 140); });
$("#droplab").hidden = true;
$("#tabs").addEventListener("click", e => {
  const b = e.target.closest("button[data-tab]"); if (!b || b.dataset.tab === state.tab) return;
  state.tab = b.dataset.tab; state.page = 1;
  renderFilters(); render(); window.scrollTo(0, Math.min(window.scrollY, $("header.top").offsetTop));
});
(function(){
  const d = LIVE.as_of ? new Date(LIVE.as_of + "T00:00:00") : null, u = LIVE.updated ? new Date(LIVE.updated) : null;
  const fmt = x => x && !isNaN(x) ? x.toLocaleDateString("en-US", {month: "short", day: "numeric", year: "numeric"}) : "";
  const sc = LIVE.signings_checked ? new Date(LIVE.signings_checked + "T00:00:00") : null;
  const chk = sc && !isNaN(sc) && (!d || sc > d) ? `, with free-agent signings checked ${fmt(sc)}` : "";
  $("#banner").textContent = `${SEASON_NAME} rosters as of ${fmt(d) || LIVE.as_of || ""}${chk}. Ratings start from 2026 and update nightly from vlr.gg as ${SEASON_NAME} matches are played${u && !isNaN(u) ? ` (last update ${fmt(u)})` : ""}. Rumored moves are marked and may change.`;
})();

""")

# ------------------------------------------------------------------ my team: owned cards only, any card in any slot
rep('ALLSLOTS.forEach(k => { const c = s.slots && cardById.get(s.slots[k]); if (c && fits(c, k)) o.slots[k] = c.id; });',
    'ALLSLOTS.forEach(k => { const c = s.slots && byId(s.slots[k]); if (c && fits(c, k)) o.slots[k] = c.id; });')
cut("function fits(c, slot){", "function saveSquads(){", r"""function fits(c, slot){ return slot === "COACH" ? !!c.coach : !c.coach && !c.unrated && !!c.attrs; }   /* any player card fits any player slot */
/* the picker's card sets */
const setOf = c => c.coach ? "coach" : c.kind === "icon" ? "icon" : c._sp ? "event" : c.kind === "prime" ? "prime" : "season";
const SET_NAME = {all: "All", season: "Season", prime: "PRIME", event: "MVP/CHAMP/WINNER", icon: "ICON", coach: "Coaches"};
const PICK_POOL = () => ALL.filter(c => owns(c.id));
const COACH_POOL = () => COACHES.filter(c => owns(c.id));
""")
rep("const squadCards = s => SLOTS.map(k => cardById.get(s.slots[k]) || null);",
    "const squadCards = s => SLOTS.map(k => { const c = cardById.get(s.slots[k]) || null; return c && owns(c.id) ? c : null; });   /* cards you don't own stay in the slot, locked, and don't count */")
rep("  const coach = cardById.get(s.slots.COACH) || null;\n", "  const coach0 = cardById.get(s.slots.COACH) || null, coach = coach0 && owns(coach0.id) ? coach0 : null;\n")
rep("""  const slotHTML = k => {
    const c = st.cs[ALLSLOTS.indexOf(k)];""", """  const slotHTML = k => {
    const c = cardById.get(s.slots[k]) || null, locked = c && !owns(c.id);""")
rep("""      <div class="s-lab"><b>${k}</b>${c ? `<span title="Chemistry links for this ${k === "COACH" ? "coach" : "player"}">Chem ${st.per[k] || 0}</span>` : ""}</div>""",
    """      <div class="s-lab"><b>${k}</b>${c && !locked ? `<span title="Chemistry links for this ${k === "COACH" ? "coach" : "player"}">Chem ${st.per[k] || 0}</span>` : ""}${locked ? '<span class="lockt">Not in your club</span>' : ""}</div>""")
rep("<h2>My Team<small>Any card: 2027, 2026, PRIME, MVP, CHAMP, WINNER or ICON. Five player slots, one per role, plus a head coach. Flex takes anyone. One card per player.</small></h2>",
    "<h2>My Team<small>Cards from your club. Five player slots plus a head coach; any card fits any slot. One card per player.</small></h2>")
cut("function addToTeam(c){", "function removeFromTeam(c){", r"""function addToTeam(c){
  if (!owns(c.id)) return toast("Not in your club yet. Open packs to pull it.");
  if (c.coach){ squad().slots.COACH = c.id; return teamChanged(`${c.ign} is now head coach of ${squad().name}.`); }
  if (c.unrated || !c.attrs) return toast("Unrated players can't be picked yet.");
  const s = squad(), had = slotOf(s, c.pid);
  if (had){ s.slots[had] = c.id; return teamChanged(`${c.ign} swapped to this card at ${had} in ${s.name}.`); }
  const slot = [c.pos, "FLEX"].concat(SLOTS).find(k => SLOTS.includes(k) && !s.slots[k]);
  if (!slot) return teamChanged("No room. All five player slots are taken. Remove one in My Team first.");
  s.slots[slot] = c.id; teamChanged(`Added ${c.ign} at ${slot} in ${s.name}.`);
}
""")
rep("    const c = cardById.get(ids[i]);\n    if (!c) return toast(`Unknown card \"${ids[i]}\" in that code.`);",
    "    const c = byId(ids[i]);\n    if (!c) return toast(`Unknown card \"${ids[i]}\" in that code.`);")
rep("""    if (!fits(c, ALLSLOTS[i])) return toast(`${c.ign} is ${c.pos} and cannot go in the ${ALLSLOTS[i]} slot.`);""",
    """    if (!fits(c, ALLSLOTS[i])) return toast(`${c.ign} cannot go in the ${ALLSLOTS[i]} slot.`);""")
rep('''function openPicker(k){ pickSlot = k; $("#picktitle").textContent = k === "FLEX" ? "Pick a flex, any role" : "Pick a " + SLOT_NAME[k];''',
    '''function openPicker(k){ pickSlot = k; $("#picktitle").textContent = k === "COACH" ? "Pick a head coach" : "Pick a card for " + k;''')
rep('''  const sets = ["all"].concat(["2027", "2026", "legacy"].filter(k => base.some(c => setOf(c) === k)));''',
    '''  const sets = ["all"].concat(["season", "prime", "event", "icon"].filter(k => base.some(c => setOf(c) === k)));''')
rep('''(all.length ? "" : `<p class="p-more">No players fit. Players already in your team are left out.</p>`);''',
    '''(all.length ? "" : `<p class="p-more">${base.length ? "No cards match." : "No cards for this slot in your club yet."} Players already in your team are left out. <a href="#packs" data-gopacks>Open packs</a> for more cards.</p>`);''')
rep('''<span class="p-k">${c.icon ? "" : `<em>${setOf(c)}</em> `}${esc(c.coach ? c.team_full : c.icon ? c.featured_event : c.prime ? "PRIME, " + (c.featured_event || "") : c.label || TIER_NAME[c.tier] || "")}''',
    '''<span class="p-k">${esc(c.coach ? c.team_full : c._sp ? c.label || c.featured_event : c.prime ? c.label : TIER_NAME[c.tier] || "")}''')

# dialog: only owned cards can be added
rep('''  $("#dadd").hidden = !!(c.unrated || (!c.coach && !c.attrs));''',
    '''  $("#dadd").hidden = !!(c.unrated || (!c.coach && !c.attrs));
  $("#dlock").hidden = owns(c.id); $("#dadd").disabled = !owns(c.id);''')
rep('''function syncAdd(){ if (!dlgCard) return; const inTeam''', '''function syncAdd(){ if (!dlgCard) return; if (!owns(dlgCard.id)){ $("#dadd").textContent = "Not in your club"; $("#dadd").dataset.on = ""; return; } const inTeam''')
rep('''<div class="d-bar"><button type="button" id="dadd">Add to team</button>''',
    '''<div class="d-bar"><span class="dlock" id="dlock" hidden>Not in your club yet: pull it from a pack</span><button type="button" id="dadd">Add to team</button>''')
rep('''  const b = $("#noteadd"), c = noteCard; b.hidden = !(c && c.coach && fits(c, "COACH")); if (b.hidden) return;''',
    '''  const b = $("#noteadd"), c = noteCard; b.hidden = !(c && c.coach && fits(c, "COACH")); if (b.hidden) return;
  if (!owns(c.id)){ b.textContent = "Not in your club"; b.disabled = true; b.dataset.on = ""; return; } b.disabled = false;''')
rep('''    ${c.note && !c.season27 ? `<p class="n-note">${esc(c.note)}</p>` : ""}''', '''    ${c.note ? `<p class="n-note">${esc(c.note)}</p>` : ""}''')
rep('''    <p>No 2026 VCT data, so there is no rating or stats table yet.</p>''', '''    <p>No VCT data yet, so there is no rating or stats table. The card gets rated once he plays.</p>''')

# hero: the three best season cards
rep('''    const pool = (!team && s === "legacy") ? IC : (team || s === "2027") ? C27.filter(c => !c.free_agent) : CARDS.filter(c => !c.dropped && !c.prime);''',
    '''    const pool = RATED.filter(c => c.team !== "FA");''')

# global card click: picks pick a player instead of opening the card
rep('''  const face = e.target.closest("#main .card > .face");
  if (face) openCard(cardById.get(face.parentNode.dataset.id), face);
});''', '''  if (e.target.closest(".picks, .pk-tile")) return;
  const face = e.target.closest("#main .card > .face");
  if (face) openCard(cardById.get(face.parentNode.dataset.id), face);
});''')
rep('''  const face = e.target.closest && e.target.closest("#main .card > .face");
  if (face && e.target === face){ e.preventDefault(); openCard(cardById.get(face.parentNode.dataset.id), face); }''',
    '''  const face = e.target.closest && e.target.closest("#main .card > .face");
  if (face && e.target === face && !face.closest(".picks")){ e.preventDefault(); openCard(cardById.get(face.parentNode.dataset.id), face); }''')
rep("""document.addEventListener("click", e => {
  const slot = e.target.closest(".photo");
  if (slot){""", """document.addEventListener("click", e => {
  const slot = e.target.closest(".photo");
  if (slot && slot.closest(".picks, .pk-tile, dialog.pkd, .pfx-root, .blind")) return;
  if (slot){""")
# card markup: gray until owned
rep('''const cardHTML = c => `<article class="card${c.dropped ? " is-dropped" : ""}${c.coach ? " is-coach" : ""}" data-id="${esc(c.id)}">${faceHTML(c, true)}</article>`;''',
    '''const cardHTML = c => `<article class="card${c.dropped ? " is-dropped" : ""}${c.coach ? " is-coach" : ""}${(c.attrs || c.coach) && !owns(c.id) ? " unowned" : ""}" data-id="${esc(c.id)}">${faceHTML(c, true)}</article>`;''')

# ------------------------------------------------------------------ club, packs, picks
CLUB = open(os.path.join(HERE, "club.js"), encoding="utf-8").read()
rep("readHash(); renderFilters(); render();\n})();", CLUB + "\nreadHash(); renderFilters(); render();\n})();")
# PackFX module (animations), if built
fx_js = os.path.join(HERE, "packfx.js"); fx_css = os.path.join(HERE, "packfx.css")
if os.path.exists(fx_js):
    rep("</body>\n</html>", "<script>\n" + open(fx_js, encoding="utf-8").read() + "\n</script>\n</body>\n</html>")
if os.path.exists(fx_css):
    rep("</style>\n</head>", open(fx_css, encoding="utf-8").read() + "\n</style>\n</head>")

s = s.replace('if (sl && state.view === "team"){', 'if (sl && state.tab === "team"){')
rep('function teamChanged(msg){ saveSquads(); if (state.view === "team") renderTeam(); if (msg) toast(msg); syncAdd(); }',
    'function teamChanged(msg){ saveSquads(); if (state.tab === "team") renderTeam(); if (msg) toast(msg); syncAdd(); }')
# ------------------------------------------------------------------ markup
cut('      <div class="seg yr" role="group" aria-label="Season" id="seasons">', '    </div>\n    </div>\n    <div class="dock">', """      <div class="seg yr" role="group" aria-label="Sections" id="tabs">
        <button type="button" data-tab="cards" aria-pressed="true">Cards</button>
        <button type="button" data-tab="events" aria-pressed="false">Events</button>
        <button type="button" data-tab="packs" aria-pressed="false">Packs<i id="packdot" hidden></i></button>
        <button type="button" data-tab="club" aria-pressed="false">Club</button>
        <button type="button" data-tab="team" aria-pressed="false">My Team</button>
      </div>
""")
rep("""        <button type="button" data-view="event" aria-pressed="false">By event</button>\n""", "")
rep('<h1><span id="h1season">VCT 2026</span>', '<h1><span id="h1season">VCT 2027</span>')
rep('<title>VCT 2026 · Player Cards</title>', '<title>VCT 2027 · Player Cards</title>')

# ------------------------------------------------------------------ how ratings work
rep('''PRIME  = same card, upgraded numbers
           stage OVR ≥ season + 2, eased hard:
           max 94 (97 if season card is 90+)
ICON   = legacy best event: 95–99
Normal = 50–97</pre>''', '''PRIME  = best VCT year, same card upgraded
           year OVR, floored at season + 2, eased:
           max 94 (97 if season card is 90+)
ICON   = an event's top 5, best event: 95–99
Normal = 50–97</pre>''')
rep('''        <p>PRIME: any player's regional stage (6+ maps) where his stage OVR, the same formula on that stage's stats and placement, beats his season card by 2+. It's his normal card with upgraded numbers; the PRIME switch on the card flips between them. He keeps his best stage.</p>''',
    '''        <p>PRIME: every player's best VCT year (2023 on, 300+ rounds; else his most-played year with 100+). Year score = the same steps on that year's event stats (opponent league strength, agent averages out, shrunk by k) with a neutral team part; best year = highest score. His card with upgraded numbers, always at least +1, each attribute the better of season and year. The PRIME switch flips between them. First-year players get one after a season.</p>''')
rep('''        <h3>ICON (Legacy)</h3>''', '''        <h3>Events since 2021</h3>
        <p>Every Masters (LOCK//IN counts as one) and Champions has an MVP card (99) and CHAMP or WINNER cards for the whole winning roster (50+ rounds). 2021–2025 winners: 85 + 5·event z + boost (Champions 5, Masters 3), eased into 99, min 90. 2026 on: the special-card formula above. A 2027 MVP is a formula pick until the official MVP is entered.</p>
        <h3>ICON</h3>''')
rep('''        <h3>2027</h3>
        <pre class="f">z′ = prior + r·(z − prior)</pre>
        <p>prior = first-year VCT avg (−0.30). r = 1 (2026), 0.67 (2025), 0.55 (2024): year-to-year correlation. Neutral team score. Challengers stats × 0.88 (kills, damage, R) and count half toward n. No VCT stats → unrated.</p>''',
    '''        <h3>2027 season</h3>
        <pre class="f">S = (n27·stat27 + 2k·stat26) ÷ (n27 + 2k)
Team = (Σ w·pts27 + 3·team26) ÷ (Σ w + 3)</pre>
        <p>Updated nightly from vlr.gg. Every 2027 map goes through the 2026 model unchanged (Elo carried on, same opponent slopes and agent effects); a player's 2026 line counts as 2k rounds, so 2027 takes over as he plays. A player's team follows his latest matches. No 2027 maps: card unchanged. First-year players: role average as the start, rated after 100 rounds. Returning players with no 2026 maps: older seasons, z′ = prior + r·(z − prior), r = 0.67 (2025), 0.55 (2024).</p>
        <h3>Fan picks</h3>
        <pre class="f">P(A beats B) = σ(0.2·((OVR_A + d_A) − (OVR_B + d_B)))
d ~ Normal(0, 2), fitted on every pick</pre>
        <p>Daily picks show two players of the same role with ratings hidden. Each device counts once per pair. A player's d reaches his card once he has 10+ picks, rounded, within ±3 OVR.</p>''')
rep('''        <p>Rookie: no VCT maps 2024–25. PROV: under 300 rounds.''', '''        <p>Rookie: no VCT maps 2024–25. PROV: under 300 rounds.''')

# ------------------------------------------------------------------ css
rep('body[data-season="legacy"] #vrow #views,body[data-season="legacy"] #frow,body[data-season="legacy"] #jump{display:none}',
    'body:not([data-tab="cards"]) #views,body:not([data-tab="cards"]) #frow{display:none}\nbody[data-tab="packs"] .dock,body[data-tab="packs"] #jump{display:none}')
rep('body[data-season="2027"] #droplab,body[data-season="2027"] #views [data-view="event"],body[data-season="2027"] #views [data-view="top"]{display:none}', '')
rep('body[data-season="legacy"]:not([data-view="team"]) #vrow .search{margin-left:0;max-width:440px}', 'body[data-tab="events"] #vrow .search,body[data-tab="club"] #vrow .search{margin-left:0;max-width:440px}')
rep('body[data-season="legacy"]:not([data-view="team"]) .dock{padding-top:12px;padding-bottom:12px}', 'body[data-tab="events"] .dock,body[data-tab="club"] .dock{padding-top:12px;padding-bottom:12px}')
CSS = open(os.path.join(HERE, "club.css"), encoding="utf-8").read()
rep("</style>\n</head>", CSS + "\n</style>\n</head>")

# free agents who signed with a team that isn't on the site: "to <team>" instead of "from <last team>"
rep("""${c.moved_from ? `<i class="mv" title="2026 team: ${esc((TEAMS[c.moved_from] || {}).name || c.moved_from)}">from ${esc(c.moved_from)}</i>` : ""}</div>""",
    """${c.signed_with ? `<i class="mv to" title="Signed with ${esc(c.signed_with)}, a team not on this site${c.moved_from ? "; 2026 team: " + esc((TEAMS[c.moved_from] || {}).name || c.moved_from) : ""}">to ${esc(c.signed_with)}</i>` : c.moved_from ? `<i class="mv" title="2026 team: ${esc((TEAMS[c.moved_from] || {}).name || c.moved_from)}">from ${esc(c.moved_from)}</i>` : ""}</div>""", n=2)
rep("</style>\n</head>", ".chips .mv.to{max-width:62cqw;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}\n</style>\n</head>")
rep("players with no ${esc(SEASON_NAME)} roster yet, highest OVR first. The chip shows their last team", "players not on a team on this site, highest OVR first. The chip shows their last team, or the team they've since joined")


# pressing a card's photo opens the card; adding a photo is an explicit button inside the opened card (drag and paste still work)
rep('<div class="ph-empty">${SILHOUETTE}<b>Drop photo</b><small>or click, or paste</small></div>',
    '<div class="ph-empty">${SILHOUETTE}<b>No photo</b><small>drop or paste one</small></div>')
rep("""  const slot = e.target.closest(".photo");
  if (slot && slot.closest(".picks, .pk-tile, dialog.pkd, .pfx-root, .blind")) return;
  if (slot){
    if (e.target.closest(".ph-remove")){ removePhoto(slot.dataset.pid); }
    else if (e.target.closest(".ph-pick")){ pickPid = slot.dataset.pid; fileIn.click(); }
    return;
  }""", """  const slot = e.target.closest(".photo");
  if (slot && slot.closest(".picks, .pk-tile, dialog.pkd, .pfx-root, .blind")) return;
  if (slot){
    if (e.target.closest(".ph-remove")){ removePhoto(slot.dataset.pid); return; }
    if (e.target.closest(".ph-pick")){ pickPid = slot.dataset.pid; fileIn.click(); return; }
    if (e.target.closest(".ph-mine")) return;
  }""")
rep('$("#mf").addEventListener("click", e => { if (!e.target.closest(".photo")) setBack(true); });',
    '$("#mf").addEventListener("click", e => { if (!e.target.closest(".ph-pick,.ph-remove,.ph-mine")) setBack(true); });')
rep(".ph-pick{position:absolute;inset:0;width:100%;height:100%;background:none;border:0;padding:0;cursor:copy;z-index:2}",
    """.ph-pick{display:none}
#mf .ph-pick{display:block;position:absolute;left:4cqw;bottom:40%;z-index:3;border:0;cursor:pointer;background:rgba(8,10,14,.72);color:#ece8e1;font-family:var(--cond);font-weight:700;font-size:max(3.4cqw,10px);line-height:1;padding:1.4cqw 2.2cqw}
#mf .ph-pick::after{content:"Add photo"}
#mf .photo.has-img .ph-pick::after{content:"Change photo"}
#mf .ph-pick:hover{background:var(--crimson)}""")

open(os.path.join(HERE, "template.html"), "w", encoding="utf-8").write(s)
print("template.html written", len(s))
import subprocess, sys as _s
subprocess.run([_s.executable, os.path.join(HERE, "apply_banner.py"), os.path.join(HERE, "template.html")], check=True)
for _md in ("play_changes.md",):   # later designer change sets, applied in order when present
    if os.path.exists(os.path.join(HERE, _md)):
        subprocess.run([_s.executable, os.path.join(HERE, "apply_changes.py"), os.path.join(HERE, _md), os.path.join(HERE, "template.html")], check=True)
if os.path.exists(os.path.join(HERE, "acct_patch.py")):   # accounts / trading markup outside club.js
    subprocess.run([_s.executable, os.path.join(HERE, "acct_patch.py"), os.path.join(HERE, "template.html")], check=True)
if os.path.exists(os.path.join(HERE, "ratings_patch.py")):   # newcomer ratings: explainer text, "~" on estimated ratings
    subprocess.run([_s.executable, os.path.join(HERE, "ratings_patch.py"), os.path.join(HERE, "template.html")], check=True)
if os.path.exists(os.path.join(HERE, "ui_patch.py")):     # navigation, layout, card viewer, link preview (ui.css, ui.js)
    subprocess.run([_s.executable, os.path.join(HERE, "ui_patch.py"), os.path.join(HERE, "template.html")], check=True)
if os.path.exists(os.path.join(HERE, "fx_patch.py")):     # motion setting + the FX layer (fx.css, fx.js); always last
    subprocess.run([_s.executable, os.path.join(HERE, "fx_patch.py"), os.path.join(HERE, "template.html")], check=True)
