/* ---------- templates ---------- */
function flag(nat){
  const code = String(nat || "").toLowerCase(), up = code.toUpperCase();
  return FLAG_CODES.has(code)
    ? `<span class="flag fl-${code}" role="img" aria-label="${esc(up)}" title="${esc(up)}"></span>`
    : `<span class="flag nat0" role="img" aria-label="Nationality not listed" title="Nationality not listed"></span>`;
}
/* --n is the length of the text: on small cards a long event name gets smaller letters instead of being cut */
const ribbon = (t, quiet) => `<div class="ribbon${quiet ? " quiet" : ""}"${t && t.length > 16 ? ` style="--n:${t.length}"` : ""}>${esc(t)}</div>`;
/* What opens a card is one real button over it. The mouse goes through to the card, so the small tooltips and the PRIME and CLIP buttons
   work; the keyboard and screen readers get the button. The figures printed on the card are in its name or on the sheet it opens. */
const quiet = on => on ? ' aria-hidden="true"' : "";
const openBtn = label => `<button type="button" class="open" aria-haspopup="dialog" aria-label="${esc(label)}"></button>`;
function emblemFor(c){ return TROPHY[c.trophy] || ""; }
function coachRecord(c){
  const res = c.results || {}, rows = RES_CODES.filter(([k]) => res[k] != null);
  if (!rows.length) return {rows, best: null};
  const top = rows.slice().sort((a, b) => placeRank(res[a[0]]) - placeRank(res[b[0]]) || (EV_W[b[1]] || 0) - (EV_W[a[1]] || 0)), best = top[0];
  return {rows, top: top.slice(0, 3), best: {place: placeTxt(res[best[0]]), event: best[1]}};
}
function coachFaceHTML(c, interactive){
  const res = c.results || {}, rec = coachRecord(c), of = c.coach_of || c.moved_from || c.team;
  const body = !rec.rows.length ? `<div class="nodata">No 2026 head-coach record</div>`
    : c.season27 ? `<div class="crec"><span>Coached <b>${esc(of)}</b> in 2026</span><span>Best finish <b>${esc(rec.best.place)}</b>, ${esc(rec.best.event)}</span></div>`
    : `<div class="cres">${rec.top.map(([k, name]) => `<div><span>${name}</span><b${placeRank(res[k]) === 1 ? ' class="first"' : ""}>${esc(placeTxt(res[k]))}</b></div>`).join("")}</div>`;
  return `
  <div class="face front t-staff"><div class="plate">${interactive ? openBtn(`${c.ign}, head coach of ${c.team_full}${owns(c.id) ? ", yours" : ""}. Open his record.`) : ""}
    ${photoHTML(c, interactive)}
    <div class="rate"${quiet(interactive)}>
      <div class="cglyph">${HEADSET}</div>
      <div class="pos">COACH</div>
      <hr>
      ${shelfHTML(c)}
      <div class="chips">${c.rumored ? '<i class="rm" title="Reported move, not confirmed">RUMORED</i>' : ""}${c.signed_with ? `<i class="mv to" title="Signed with ${esc(c.signed_with)}, a team not on this site${c.moved_from ? "; 2026 team: " + esc((TEAMS[c.moved_from] || {}).name || c.moved_from) : ""}">to ${esc(c.signed_with)}</i>` : c.moved_from ? `<i class="mv" title="2026 team: ${esc((TEAMS[c.moved_from] || {}).name || c.moved_from)}">from ${esc(c.moved_from)}</i>` : ""}</div>
    </div>
    <div class="vlr hc" title="Head coach"${quiet(interactive)}><b>HEAD COACH</b></div>
    <div class="lower"${quiet(interactive)}>
      ${ribbon(winnerLabel(c), true)}
      <div class="ign${c.ign.length > 9 ? " long" : ""}">${esc(c.ign)}</div>
      <div class="meta">${tagHTML(c)}${flag(c.nat)}<span>Head coach</span></div>
      ${body}
      ${TURN}
    </div>
  </div></div>`;
}
function newFaceHTML(c, interactive){
    return `
  <div class="face front t-unrated"><div class="plate">${interactive ? openBtn(`${c.ign}, ${c.team_full || c.team}, no rating yet. Open his card.`) : ""}
    ${photoHTML(c, interactive)}
    <div class="rate"${quiet(interactive)}>
      <div class="ovr" title="No rating yet">?</div>
      <div class="pos">${c.coach ? "COACH" : "NEW"}</div>
      <hr>
      <div class="chips">${c.rumored ? '<i class="rm" title="Reported move, not confirmed">RUMORED</i>' : ""}</div>
    </div>
    <div class="lower"${quiet(interactive)}>
      <div class="ribbon"></div>
      <div class="ign${c.ign.length > 9 ? " long" : ""}">${esc(c.ign)}</div>
      <div class="meta">${tagHTML(c)}${c.nat ? flag(c.nat) : ""}<span>${esc(c.role || "New to VCT")}</span></div>
      <div class="nodata">${c.coach ? "No 2026 head-coach record" : "No recorded matches yet"}</div>
      ${TURN}
    </div>
  </div></div>`;
}
/* the look of a card: the event cards have one each, everything else goes by its number, PRIME cards too */
const skinOf = c => c.tier || "unrated";
const banHTML = c => (skinOf(c) === "emerald" ? '<i class="halo" aria-hidden="true"></i>' : "") + ( SPECIAL[c.kind] != null && c.tier !== "pick" ? `<div class="cban cban-${esc(c.kind)}${c.prime ? " cb-" + esc(skinOf(c)) : ""}" aria-hidden="true"><b>${esc(TIER_NAME[c.kind])}</b></div>` : "");
function faceHTML(c, interactive){
  if (c.coach) return coachFaceHTML(c, interactive);
  if (c.unrated || !c.attrs) return newFaceHTML(c, interactive);
  const a = c.attrs, emb = emblemFor(c);
  return `
  <div class="face front t-${esc(skinOf(c))}"><div class="plate">${interactive ? openBtn(`${c.ign}, ${c.ovr} overall, ${c.role}, ${c.team_full || c.team}, ${kindOf(c)}${owns(c.id) ? ", yours" : ""}. Open stats.`) : ""}
    ${emb ? `<div class="emblem-bg">${emb}</div>` : ""}
    ${photoHTML(c, interactive)}
    <div class="sheen"></div>
    <div class="rate"${quiet(interactive)}>
      <div class="ovr">${esc(c.ovr)}</div>
      <div class="pos" title="${esc(c.role)}">${esc(c.pos)}</div>
      <hr>
      ${shelfHTML(c)}
      <div class="chips">${c.igl ? '<i class="igl" title="In-game leader">IGL</i>' : ""}${c.rookie ? '<i class="rk" title="First year in VCT">ROOKIE</i>' : ""}${c.provisional ? '<i class="rk" title="Under 300 rounds: stats shrunk harder toward the role average">PROV</i>' : ""}${c.sub ? '<i class="sb" title="Lost his spot in the team\'s last event">SUB</i>' : ""}${c.dropped && !c.sub ? '<i class="dp" title="Replaced mid-season">DROPPED</i>' : ""}${c.rumored ? '<i class="rm" title="Reported move, not confirmed">RUMORED</i>' : ""}${c.signed_with ? `<i class="mv to" title="Signed with ${esc(c.signed_with)}, a team not on this site${c.moved_from ? "; 2026 team: " + esc((TEAMS[c.moved_from] || {}).name || c.moved_from) : ""}">to ${esc(c.signed_with)}</i>` : c.moved_from ? `<i class="mv" title="2026 team: ${esc((TEAMS[c.moved_from] || {}).name || c.moved_from)}">from ${esc(c.moved_from)}</i>` : ""}</div>
    </div>
    <div class="vlr" title="${c.vlr_est ? "Rating estimated from K:D, kills, assists and ACS (vlr.gg lists none for these events)" : "VLR rating, " + esc(c.vlr_scope)}"${quiet(interactive)}><span>VLR</span><b>${c.vlr_est ? "~" : ""}${f2(c.vlr)}</b></div>
    ${interactive && (c.prime ? BASE_OF.has(c.pid) : !c._sp && PRIME_OF.has(c.pid)) ? `<button type="button" class="prime-sw${c.prime ? " on" : ""}" data-pid="${esc(c.pid)}" title="${c.prime ? "Back to his season card" : "Show his PRIME card: his best year, " + esc(PRIME_OF.get(c.pid).featured_event)}"><b>${c.prime ? "SEASON" : "PRIME"}</b></button>` : ""}
    ${clipBtnHTML(c)}
    <div class="lower"${quiet(interactive)}>
      ${ribbon((c.historical && !c.prime ? "" : c.label) || winnerLabel(c), !c.label || (c.historical && !c.prime))}
      <div class="ign${c.ign.length > 9 ? " long" : ""}">${esc(c.ign)}</div>
      <div class="meta">${tagHTML(c)}${flag(c.nat)}<span>${esc(c.role)}</span></div>
      <div class="attrs">${ATTRS.map(([k, tip], i) => i < 3 ? `<div data-k="${k}" title="${tip}"><span>${k}</span><b>${esc(a[k])}</b></div>` : `<div data-k="${k}" title="${tip}"><b>${esc(a[k])}</b><span>${k}</span></div>`).join("")}</div>
      ${TURN}
    </div>
  </div></div>${banHTML(c)}`;
}
const cardHTML = c => `<article class="card${c.dropped ? " is-dropped" : ""}${c.coach ? " is-coach" : ""}${owns(c.id) ? " owned" : ""}" data-id="${esc(c.id)}">${faceHTML(c, true)}</article>`;

/* The numbers behind a card (season line, event table, model lines, clip notes) sit in details.json. It is fetched once the page is
   up, or at once when a card is opened before that; each card's part is unpacked when it is needed. */
const DETAILS_URL = __DETAILS_URL__;
let details = null, detailsP = null;
const loadDetails = () => detailsP || (detailsP = fetch(DETAILS_URL).then(r => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); }).then(d => { details = d; }).catch(e => { detailsP = null; throw e; }));
function fill(c){
  if (c.season) return true;
  const x = details && details.c[c.id]; if (!x) return false;
  const obj = (row, keys) => { const o = {}; keys.forEach((k, i) => { o[k] = row[i] === undefined ? null : row[i]; }); return o; };
  c.season = obj(x[0], details.s); c.model = x[1]; c.events = x[2].map(r => obj(r, details.e));
  if (x[3] && c.clip) Object.assign(c.clip, x[3]);
  return true;
}
/* the sheet beside (or behind) the opened card. Every kind of card gets the same head */
function backHead(c){
  const none = c.unrated || (!c.coach && !c.attrs), who = [c.real, c.team_full || c.team, c.region].filter(Boolean).map(esc).join(", ");
  const chip = (on, text, solid) => on ? `<i class="chip${solid ? "" : " alt"}">${text}</i>` : "";
  return `<div class="b-head"><div class="o">${c.coach ? HEADSET : none ? "?" : esc(c.ovr)}</div><div class="n"><b>${esc(c.ign)}</b>
      <span>${c.nat || !none ? flag(c.nat) : ""}${who}</span>
      <span>${esc(c.role || "New to VCT")}${chip(c.igl, "IGL", 1)}${chip(c.rookie, "Rookie")}${chip(c.provisional, "Provisional")}${chip(c.sub, "Sub")}${chip(c.dropped, "Dropped")}${chip(c.rumored, "Rumored")}${chip(c.moved_from, "from " + esc(c.moved_from))}${c.label && c.kind !== "season" ? chip(1, esc(c.label), 1) : c.coach || none ? "" : `<i style="font-style:normal">Season card</i>`}</span></div></div>`;
}
const ownPhoto = c => `<span class="b-own"><button type="button" class="lnk" data-ownphoto>${sharedOf(pkey(c)) || store.get(pkey(c)) ? (isOwner ? "Change this photo for everyone" : "Use your own photo") : "Add a photo"}</button></span>`;
function coachBackHTML(c){
  const res = c.results || {}, rows = RES_CODES.filter(([k]) => res[k] != null), of = c.coach_of || c.moved_from || c.team, ofName = (TEAMS[of] || {}).name || of;
  const five = (((T27.find(t => t.tag === c.team) || {}).cards) || []).map(id => cardById.get(id)).filter(Boolean).sort(roleSort);
  return `<div class="mb-in t-staff">${backHead(c)}
    ${c.titles.length ? `<p class="b-titles"><b>2026 titles</b>${titlesOf(c).map(t => `<span class="tro k-${esc(t.kind)}" aria-hidden="true">${TROPHY[t.kind] || ""}</span>${esc(t.name)}`).join("")}</p>` : ""}
    <div class="b-cap"><span>${esc(ofName)} in 2026</span><i>${rows.length ? "Finish at each event" : ""}</i></div>
    ${rows.length ? `<table class="ev ev-c"><tbody>${rows.map(([k, name]) => { const r = placeRank(res[k]); return `<tr><th scope="row">${name}</th><td class="${r === 1 ? "first" : r === 50 ? "grp" : ""}">${esc(placeTxt(res[k]))}</td></tr>`; }).join("")}</tbody></table>` : `<p class="b-note">No record as a head coach in 2026.</p>`}
    ${c.moved_from && rows.length ? `<p class="b-note">He coached ${esc(ofName)} in 2026, so these are that team's results.</p>` : ""}
    ${five.length ? `<div class="b-cap"><span>${esc(c.team_full || c.team)} in 2027</span><i>Season cards</i></div><div class="b-five">${five.map(p => `<button type="button" class="p-row t-${esc(p.tier || "unrated")}" data-tocard="${esc(p.id)}"><b class="p-ovr">${p.attrs && !p.unrated ? esc(p.ovr) : "?"}</b>${flag(p.nat)}<span class="p-n">${esc(p.ign)}</span><span class="p-p">${esc(p.role || "New to VCT")}</span></button>`).join("")}</div>` : ""}
    <div class="b-foot"><span>Coaches have no rating. On your team, a head coach adds chemistry.</span>${ownPhoto(c)}</div></div>`;
}
/* how a number comes about, in whole points that add up to it */
function whyHTML(c, m){
  let p; const w = m.why, fixed = new Set(["Average pro", "Season card", "Before 2027", "Leader", "MVP", "Same as his ICON"]);
  if (c.kind === "season" && w) p = [["Average pro", 77], ["His stats", w[0]], ["Opposition", w[1]], ["Agents", w[2]], ["Sample size", w[3]], ["Past years", w[4]], ["Leader", w[5]]];
  else if (c.kind === "season" && m.was != null) p = [["Before 2027", m.was], ["2027 so far", m.base_ovr - m.was]];
  else if (c.kind === "prime" && m.base_ovr != null) p = [["Season card", m.base_ovr], ["His " + esc(c.prime_year) + " season", c.ovr - m.base_ovr]];
  else if (c._sp && w) p = [["Season card", w[0]], ["Title", w[1]], ["Event form", w[2]], ["Team's run", w[3]], ["MVP", w[4]], ["Same as his ICON", w[5] || 0]];
  else return "";
  if (m.comm && m.comm.ovr) p.push(["Fan picks", m.comm.ovr]);
  p = p.filter(([k, v]) => fixed.has(k) ? v : Math.abs(v) >= .05);
  const left = c.ovr - p.reduce((a, x) => a + x[1], 0);
  if (Math.abs(left) >= .95) p.push([left < 0 ? "Top of scale" : "Card minimum", left]);
  const r = p.map(x => Math.round(x[1])); let gap = c.ovr - r.reduce((a, x) => a + x, 0);
  const order = p.map((x, i) => i).filter(i => !fixed.has(p[i][0])).sort((a, b) => (p[b][1] - r[b] - p[a][1] + r[a]) * Math.sign(gap || 1));
  for (let i = 0; gap && order.length; i = (i + 1) % order.length){ r[order[i]] += Math.sign(gap); gap -= Math.sign(gap); }
  const first = i => i === 0;
  return `<div class="b-cap"><span>Why ${esc(c.ovr)}</span><i>${c.kind === "season" ? (w ? "Points on top of the average pro's 77" : "Since the first 2027 match") : "Points on top of his season card"}</i></div>
    <div class="season why" style="--n:${p.length}">${p.map((x, i) => `<div${first(i) ? ' class="base"' : ""}><b>${first(i) ? r[i] : r[i] > 0 ? "+" + r[i] : r[i] < 0 ? "−" + -r[i] : "0"}</b><span>${x[0]}</span></div>`).join("")}</div>`;
}
function backHTML(c, failed){
  if (c.coach) return coachBackHTML(c);
  if (c.unrated || !c.attrs) return `<div class="mb-in t-unrated">${backHead(c)}<p class="b-note">No matches on vlr.gg yet, so there is nothing to rate. The card gets a rating once he has played.</p><div class="b-foot">${ownPhoto(c)}</div></div>`;
  if (!fill(c)) return `<div class="mb-in t-${esc(skinOf(c))}">${backHead(c)}<div class="b-wait" role="status">${failed ? `<p>His stats didn't load.</p><button type="button" class="tbtn" data-details>Try again</button>` : `<i aria-hidden="true"></i><p>Loading his stats</p>`}</div></div>`;
  const s = c.season, ev = c.events, m = c.model || {};
  const isF = e => !!c.featured_event && e.event === c.featured_event;
  const cell = (e, v, cls) => `<td class="${isF(e) ? "feat " : ""}${cls || ""}">${v}</td>`;
  const row = (lab, fn, cls, tdc) => `<tr${cls ? ` class="${cls}"` : ""}><th scope="row">${lab}</th>${ev.map(e => cell(e, fn(e), tdc)).join("")}</tr>`;
  const multi = new Set(ev.map(e => e.team)).size > 1;
  /* all from one year, which the head of the sheet already names: the columns leave it out */
  const yr = new Set(ev.map(e => (/ '(\d\d)$/.exec(e.event) || [])[1])), evName = e => yr.size === 1 ? e.event.replace(/ '\d\d$/, "") : e.event;
  const agent = e => e.agents && e.agents.length ? `${esc(e.agents[0][0])}<small>${f0(e.agents[0][1])}%</small>` : "–";
  const sign = v => v == null ? "–" : (v > 0 ? "+" : "") + Number(v).toFixed(2);
  return `<div class="mb-in t-${esc(skinOf(c))}">${backHead(c)}
    ${(c.titles || []).length ? `<p class="b-titles"><b>2026 titles</b>${titlesOf(c).map(t => `<span class="tro k-${esc(t.kind)}" aria-hidden="true">${TROPHY[t.kind] || ""}</span>${esc(t.name)}`).join("")}</p>` : ""}
    ${c.kind === "mvp" && c.year ? `<p class="b-titles"><b>MVP</b><span class="tro k-${esc(c.trophy || "masters")}" aria-hidden="true">${TROPHY[c.trophy || "masters"] || ""}</span>${esc(c.featured_event)}</p>` : ""}
    ${c.icon ? `<p class="b-titles"><b>ICON</b><span class="tro k-${esc(c.trophy)}" aria-hidden="true">${TROPHY[c.trophy] || ""}</span>${esc(c.featured_event)} ${c.icon_kind === "mvp" ? "MVP" : "top 5"}</p>` : ""}
    <div class="b-cap"><span>${c._sp && c.year && (c.icon || c.year !== 2026) ? esc(c.featured_event) : c.historical ? esc(c.label || "2024–25 stats") : c.kind === "prime" ? "Best year: " + esc(c.featured_event) : esc(c.scope_label || "2026 season")}</span><i>${esc(s.maps)} maps, ${esc(s.rounds)} rounds</i></div>
    <div class="season">
      <div><b>${c.vlr_est ? "~" : ""}${f2(s.R)}</b><span>Rating</span></div><div><b>${f0(s.ACS)}</b><span>ACS</span></div><div><b>${f2(s.KD)}</b><span>K:D</span></div><div><b>${pct(s.KAST)}</b><span>KAST</span></div><div><b>${f1(s.ADR)}</b><span>ADR</span></div>
      <div><b>${f2(s.KPR)}</b><span>KPR</span></div><div><b>${f2(s.APR)}</b><span>APR</span></div><div><b>${s.FK == null ? "–" : f1(s.FK) + "%"}</b><span>FK%</span></div><div><b>${s.FD == null ? "–" : f1(s.FD) + "%"}</b><span>FD%</span></div><div><b>${s.CL == null ? "–" : f1(s.CL) + "%"}</b><span>CL%</span></div>
    </div>
    ${whyHTML(c, m)}
    <div class="b-cap"><span>By event</span><i>${c._sp ? "Card is from " + esc(c.featured_event) : c.kind === "prime" ? "Card uses the whole year" : c.historical ? "Card uses all of these" : c.kind === "season" && m.was != null ? "2027 moves the card he had" : "Card uses the whole season"}</i></div>
    <div class="b-scroll" tabindex="0" role="group" aria-label="Stats by event">
      <table class="ev${ev.length > 3 ? " many" : ""}">
        <colgroup><col>${ev.map(() => '<col class="e">').join("")}</colgroup>
        <thead><tr><th scope="col"><span style="position:absolute;clip:rect(0 0 0 0)">Stat</span></th>${ev.map(e => `<th scope="col"${isF(e) ? ' class="feat"' : ""}>${esc(evName(e))}</th>`).join("")}</tr></thead>
        <tbody>
          ${row("Place", e => (c.historical || c.kind === "prime") && e.placement == null ? "–" : esc(placeTxt(e.placement)), "pl")}
          ${multi ? row("Team", e => esc(e.team)) : ""}
          ${row("Maps", e => esc(e.maps), "sep")}
          ${row("Rating", e => (e.R_est ? "~" : "") + f2(e.R))}
          ${row("ACS", e => f0(e.ACS))}
          ${row("K:D", e => f2(e.KD))}
          ${row("KAST", e => pct(e.KAST))}
          ${row("ADR", e => f0(e.ADR))}
          ${row("KPR", e => f2(e.KPR))}
          ${row("APR", e => f2(e.APR))}
          ${row("FK%", e => pct(e.FK))}
          ${row("FD%", e => pct(e.FD))}
          ${row("HS%", e => pct(e.HS))}
          ${row("Clutches", e => e.CL == null ? "–" : pct(e.CL) + (e.cla == null ? "" : `<small>${esc(e.clw)}/${esc(e.cla)}</small>`), "", "ag")}
          ${row("Top agent", agent, "", "ag")}
        </tbody>
      </table>
    </div>
    ${c.icon || (c._sp && c.year && c.year < 2026) ? `<div class="b-foot"><span>Event score <b>${sign(m.role_z)}</b></span>${c.ev_rank ? `<span>Event rank <b>#${esc(c.ev_rank)}</b></span>` : ""}${m.mvp_basis ? `<span>${c.kind === "mvp" ? "MVP" : "Pick"} <b>${esc({official: "Official award", vlr: "VLR.gg award", community: "Media/community", credited: "Credited", top: "Top 5 rating"}[m.mvp_basis] || m.mvp_basis)}</b></span>` : `<span>Card <b>${esc(TIER_NAME[c.tier] || "")}</b></span>`}<span style="flex-basis:100%">${esc(m.mvp_note || "")}${m.r_estimated ? ". vlr.gg has no rating for this event; Rating here is estimated from ACS" : ""}</span>${ownPhoto(c)}</div>` :
    `<div class="b-foot">${c.historical && c.kind !== "prime" ? `<span>Score <b>${sign(m.role_z)}</b></span>` : ""}${m.comm ? `<span>Fan picks <b>${esc(m.comm.wins)}-${esc(m.comm.losses)}</b></span>` : ""}${ownPhoto(c)}</div>`}
  </div>`;
}

function resultsHTML(t){
  const li = EVENTS.filter(e => t.results[e] != null).map(e => {
    const p = t.results[e], r = placeRank(p);
    return `<li>${esc(e)}<b class="${r === 1 ? "first" : r === 50 ? "grp" : ""}">${esc(placeTxt(p))}</b></li>`;
  }).join("");
  return `<ul class="res" aria-label="2026 results"><li class="res-y" aria-hidden="true">2026</li>${li}</ul>`;
}

