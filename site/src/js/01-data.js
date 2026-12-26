const LIVE = JSON.parse(document.getElementById("live-data").textContent);
const VOTE_URL = __VOTE_URL__;

(function(){
"use strict";
const ALL = LIVE.cards, CARDS = ALL, COACHES = LIVE.coaches || [], T27 = LIVE.teams || [], EVS = LIVE.events || [], ALIAS = LIVE.alias || {};
const EVENTS = ["Kickoff","Santiago","Stage 1","London","Stage 2","Shanghai"];   /* 2026 events, for team results */
const SEASON_NAME = String(LIVE.season || "2027");
const TEAMS = {};
Object.keys(LIVE.teams26 || {}).forEach(tag => { const t = LIVE.teams26[tag]; TEAMS[tag] = {tag, name: t.name, region: t.region, results: null}; });
T27.forEach(t => { TEAMS[t.tag] = Object.assign(TEAMS[t.tag] || {}, {tag: t.tag, name: t.name, region: t.region, results: t.results26 || null}); });
TEAMS.FA = TEAMS.FA || {tag: "FA", name: "Free agent", region: "", results: null};
const $ = (s, r) => (r || document).querySelector(s);
const $$ = (s, r) => [...(r || document).querySelectorAll(s)];
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const reduce = window.__motionMQ || window.matchMedia("(prefers-reduced-motion: reduce)");
const FLAG_CODES = new Set(__FLAG_CODES__);

/* ---------- original artwork ---------- */
const TROPHY = {
  champions: '<svg viewBox="0 0 64 96" fill="currentColor" aria-hidden="true"><path d="M17 6h30v24c0 15-7 24-15 24s-15-9-15-24z"/><path d="M17 12C5 12 5 33 19 36M47 12c12 0 12 21-2 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"/><path d="M29 53h6v15h-6z"/><ellipse cx="32" cy="61" rx="7" ry="2.6"/><path d="M21 68h22l5 11H16z"/><path d="M11 80h42v9H11z"/><path d="M32 15l3.1 6.4 7 .9-5.1 4.9 1.3 7-6.3-3.4-6.3 3.4 1.3-7-5.1-4.900 7-.9z" style="fill:var(--tro-cut,#060606)" opacity=".6"/></svg>',
  masters: '<svg viewBox="0 0 64 96" fill="currentColor" aria-hidden="true"><path d="M32 3l21 24-21 37L11 27z"/><path d="M11 27h42M32 3l-8 24 8 37 8-37z" fill="none" style="stroke:var(--tro-cut,#1b1446)" stroke-opacity=".6" stroke-width="1.6"/><path d="M5 40l9 4-3 14zM59 40l-9 4 3 14z" opacity=".7"/><path d="M29.5 60h5v14h-5z"/><path d="M22 74h20l3 7H19z"/><path d="M14 82h36l4 8H10z"/></svg>'
};
TROPHY.stage = '<svg viewBox="0 0 64 64" fill="currentColor" aria-hidden="true"><path d="M15 8h34l-4 21c-1.500 8-6.500 12-13 12s-11.500-4-13-12z"/><path d="M29 40h6v9h-6z"/><path d="M19 49h26v7H19z"/><path d="M22 14h20" fill="none" style="stroke:var(--tro-cut,#111)" stroke-opacity=".55" stroke-width="2.4"/></svg>';
TROPHY.kickoff = '<svg viewBox="0 0 64 64" fill="currentColor" aria-hidden="true"><path d="M12 8h40v21c0 14-9 22-20 27-11-5-20-13-20-27z"/><path d="M22 22l10 9 10-9M22 33l10 9 10-9" fill="none" style="stroke:var(--tro-cut,#111)" stroke-opacity=".6" stroke-width="3" stroke-linejoin="round"/></svg>';
const KIND_RANK = {champions: 0, masters: 1, stage: 2, kickoff: 3};
const titlesOf = c => (c.titles || []).slice().sort((x, y) => (KIND_RANK[x.kind] - KIND_RANK[y.kind]) || String(y.code).localeCompare(String(x.code)));
function shelfHTML(c){
  const t = titlesOf(c).filter(x => TROPHY[x.kind]);
  return t.length ? `<div class="shelf">${t.map(x => `<span class="tro k-${esc(x.kind)}" role="img" aria-label="${esc(x.name)} winner" title="${esc(x.name)} winner">${TROPHY[x.kind]}</span>`).join("")}</div>` : "";
}
/* base cards of Masters and Champions winners get a quiet ribbon */
function winnerLabel(c){
  const t = titlesOf(c).find(x => x.kind === "champions" || x.kind === "masters");
  return !t ? "" : t.kind === "champions" ? "Champions 2026 Winner" : t.name + " Winner";
}
const SILHOUETTE = '<svg viewBox="0 0 200 200" fill="currentColor" aria-hidden="true"><path d="M100 22l30 17v40l-30 20-30-20V39z"/><path d="M14 200l16-62 44-24 26 16 26-16 44 24 16 62z"/><path d="M100 130l-12 70h24z" opacity=".5"/></svg>';
const TURN = '<svg class="turn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3"/><path d="M18 2v5h-5M6 22v-5h5"/></svg>';

const TIERS = ["mvp","champions","masters","prime","emerald","diamond","gold","silver","bronze"];
const TIER_NAME = {icon:"ICON", mvp:"MVP", champions:"CHAMP", masters:"WINNER", prime:"PRIME", emerald:"90+", diamond:"80–89", gold:"70–79", silver:"60–69", bronze:"50–59"};
const kindOf = c => c.label || (SPECIAL[c.tier] != null ? TIER_NAME[c.tier] : "Season") + " card";      /* what a card is, in words */
const SPECIAL = {mvp:0, champions:1, masters:2, icon:3, prime:4};
const ATTRS = [
  ["FIREPOWER","Firepower: K:D and kills per round"],
  ["ENTRY","Entry: net opening duels per round vs the agent average, Operator effect removed"],
  ["IMPACT","Impact: damage beyond what kills explain, plus multi-kill rounds"],
  ["CLUTCH","Clutch: clutches won per round, weighted by difficulty"],
  ["UTILITY","Utility: assists, and rounds he helped in without a kill"],
  ["CONSIST","Consistency: KAST, and how rarely he has a bad map"]
];
const EV_W = {"Kickoff":1,"Stage 1":1.5,"Stage 2":2,"Santiago":3,"London":3.5,"Shanghai":4};
const EV_SUB = {"Shanghai":"Champions","London":"Masters","Santiago":"Masters","Stage 2":"Regional leagues","Stage 1":"Regional leagues","Kickoff":"Regional leagues"};
const EV_VIEW = ["Shanghai","London","Santiago","Stage 2","Stage 1","Kickoff"].filter(e => EVENTS.includes(e));
const REGIONS = ["Americas","EMEA","Pacific","China"], REGION_TABS = ["All"].concat(REGIONS);
const evIdx = e => { const i = EVENTS.indexOf(e); return i < 0 ? 99 : i; };

const num = (v, d) => (v == null || isNaN(v)) ? "–" : Number(v).toFixed(d);
const f2 = v => num(v, 2), f1 = v => num(v, 1), f0 = v => num(v, 0);
const pct = v => v == null ? "–" : f0(v) + "%";
const placeTxt = p => p == null || /group/i.test(p) ? "Groups" : p;
const placeRank = p => { if (p == null || /group/i.test(p)) return 50; const m = /\d+/.exec(p); return m ? +m[0] : 60; };
const PTS = {1:10, 2:8, 3:6, 4:5, 5:4, 6:3.5, 7:3, 9:2, 11:1.5};
const placePts = p => { const r = placeRank(p); return r === 50 ? 1 : (PTS[r] || 1); };
const MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" "), DAYS = "Sun Mon Tue Wed Thu Fri Sat".split(" ");
const shortDate = d => MON[d.getMonth()] + " " + d.getDate();
const norm = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

const SPK = {mvp: 1, champions: 1, masters: 1, icon: 1};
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
const rated = c => !!(c && !c.coach && !c.unrated && c.attrs);
const COLLECT = ALL.filter(rated).concat(COACHES);          /* every card a pack can hold: the total everywhere on the site */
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

