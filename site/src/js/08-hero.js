/* ---------- hero showcase: presentational only. Shows the three highest-OVR cards of the season on screen ---------- */
(function(){
  const box = $("#herocards"); if (!box) return;
  let key = null;
  function pick(){
    const s = document.body.dataset.season, team = document.body.dataset.view === "team";
    const first = (a, b) => b.ovr - a.ovr || (b.vlr || 0) - (a.vlr || 0) || (a.ign < b.ign ? -1 : 1), top = [];
    RATED.forEach(c => { if (c.team === "FA" || c.coach || top.some(t => t.pid === c.pid)) return; top.push(c); if (top.length > 3) top.sort(first).pop(); });
    return top.sort(first);
  }
  function draw(){
    try {
      const top = pick(), k = top.map(c => c.id).join("|");
      if (k === key) return; key = k;
      const order = top.length === 3 ? [top[1], top[0], top[2]] : top;
      box.innerHTML = order.map((c, i) => `<div class="hcard hcard-${top.length === 3 ? i : 1}" data-id="${esc(c.id)}"><article class="card" inert aria-hidden="true">${faceHTML(c, false).replace("<img ", '<img fetchpriority="high" ')}</article>${openBtn(`${c.ign}, ${c.ovr} overall. Open stats.`)}</div>`).join("");
      box.hidden = !top.length;
    } catch(e){ box.hidden = true; }
  }
  const open = el => { try { openCard(cardById.get(el.dataset.id), el); } catch(e){} };
  box.addEventListener("click", e => { const el = e.target.closest(".hcard"); if (el) open(el); });
  try { new MutationObserver(draw).observe(document.body, {attributes: true, attributeFilter: ["data-season", "data-view"]}); } catch(e){}
  draw();
})();

