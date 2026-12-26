/* ==== Motion: the Animations setting, the intro, tab changes, card effects ==== */
try {
/* valcards FX: the site's motion layer. fx_patch.py places it inside the page script, just before the first render().
   Every part is wrapped, so a failure here never breaks the site.
   Two modes, set on <html data-motion> by the script in <head>: "full" (everything) and "reduced" (no movement, short fades).
   The device's reduced-motion preference is only the default: the Animations switch in the footer is the person's own choice. */
(function () {
  "use strict";
  const root = document.documentElement;
  const $q = (s, r) => (r || document).querySelector(s);
  const $qa = (s, r) => Array.from((r || document).querySelectorAll(s));
  const full = () => root.getAttribute("data-motion") !== "reduced";
  const raf = fn => requestAnimationFrame(fn);
  const safe = (name, fn) => { try { return fn(); } catch (e) { try { console.warn("fx: " + name, e); } catch (_) {} } };
  const say = msg => safe("toast", () => { if (typeof toast === "function") toast(msg); });
  const MOTION_KEY = "vctcards.motion", ASKED_KEY = "vctcards.motion.asked";
  root.classList.add("fx-on");

  /* ------------------------------------------------------------------ Motion setting */
  function setMotion(mode, by) {
    root.setAttribute("data-motion", mode); root.setAttribute("data-motion-by", by);
    try { if (by === "you") localStorage.setItem(MOTION_KEY, mode); else localStorage.removeItem(MOTION_KEY); } catch (e) {}
    if (mode === "reduced") root.classList.remove("fx-hold");
    syncMotionUI();
  }
  function syncMotionUI() {
    const b = $q("#fxmotion");
    if (b) { const on = full(); b.setAttribute("aria-pressed", on ? "true" : "false"); $q("b", b).textContent = on ? "On" : "Off"; }
  }
  let askTimer = 0;
  function hideAsk() {
    clearTimeout(askTimer);
    const a = $q("#fxask"); if (!a) return;
    a.classList.remove("on"); document.body.classList.remove("fx-asking");
    setTimeout(() => { if (a.parentNode) a.parentNode.removeChild(a); }, 300);
  }
  /* turning motion on replays the intro and deals the cards in again, so the change is visible at once */
  function replay() {
    root.classList.add("fx-reset"); void root.offsetWidth;
    raf(() => { root.classList.remove("fx-reset"); safe("intro", intro); safe("cards", () => enterCards(true)); safe("plate", () => placePlate(false)); });
  }
  safe("motion switch", () => {
    const foot = $q("footer.note"); if (!foot) return;
    const b = document.createElement("button");
    b.type = "button"; b.id = "fxmotion"; b.className = "fx-motion"; b.title = "Turn this site's animations on or off";
    b.innerHTML = '<i aria-hidden="true"></i>Animations <b></b>';
    foot.appendChild(b);
    b.addEventListener("click", () => {
      const on = !full();
      setMotion(on ? "full" : "reduced", "you"); hideAsk();
      if (on) replay();
      say(on ? "Animations on." : "Animations off.");
    });
    syncMotionUI();
  });
  safe("device motion", () => {
    if (!window.matchMedia) return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const on = e => {
      root.setAttribute("data-motion-os", e.matches ? "reduced" : "full");
      if (root.getAttribute("data-motion-by") !== "you") setMotion(e.matches ? "reduced" : "full", "device");
    };
    if (mq.addEventListener) mq.addEventListener("change", on); else if (mq.addListener) mq.addListener(on);
  });
  /* the device asks for less motion and the person has not chosen yet: say so once per visit, with both answers one tap away */
  safe("motion question", () => {
    if (root.getAttribute("data-motion-os") !== "reduced" || root.getAttribute("data-motion-by") === "you") return;
    let asked = false; try { asked = sessionStorage.getItem(ASKED_KEY) === "1"; } catch (e) {}
    if (asked) return;
    const a = document.createElement("div");
    a.id = "fxask"; a.className = "fx-ask"; a.setAttribute("role", "region"); a.setAttribute("aria-label", "Animation setting");
    a.innerHTML = '<p><b>Animations are off</b>This device asks sites for less motion. You can still turn them on here.</p>' +
      '<div class="fx-ask-b"><button type="button" class="tbtn hot" data-fx-set="full">Turn on</button><button type="button" class="tbtn" data-fx-set="reduced">Keep off</button></div>';
    document.body.appendChild(a);
    a.addEventListener("click", e => {
      const b = e.target.closest("[data-fx-set]"); if (!b) return;
      const mode = b.getAttribute("data-fx-set");
      setMotion(mode, "you"); hideAsk();
      if (mode === "full") { window.scrollTo(0, 0); replay(); }
    });
    setTimeout(() => {
      if (root.getAttribute("data-motion-by") === "you") return hideAsk();
      a.classList.add("on"); document.body.classList.add("fx-asking");
      try { sessionStorage.setItem(ASKED_KEY, "1"); } catch (e) {}
    }, 1200);
    askTimer = setTimeout(hideAsk, 24000);
  });

  /* ------------------------------------------------------------------ Intro extras: light sweep, glints, parallax */
  function intro() {
    if (!full()) return;
    const hero = $q(".hero"); if (!hero) return;
    $qa(".fx-sweep", hero).forEach(n => n.remove());
    const sw = document.createElement("i"); sw.className = "fx-sweep"; sw.setAttribute("aria-hidden", "true");
    hero.appendChild(sw);
    const drop = () => { if (sw.parentNode) sw.parentNode.removeChild(sw); };
    sw.addEventListener("animationend", drop); setTimeout(drop, 2600);
    $qa(".hcard .plate").forEach(p => {
      $qa(".fx-glint", p).forEach(n => n.remove());
      const g = document.createElement("i"); g.className = "fx-glint"; g.setAttribute("aria-hidden", "true");
      const hc = p.closest(".hcard"), order = hc && hc.classList.contains("hcard-1") ? 0 : hc && hc.classList.contains("hcard-0") ? 1 : 2;
      g.style.animationDelay = (1.02 + order * 0.13) + "s";
      p.appendChild(g);
      const out = () => { if (g.parentNode) g.parentNode.removeChild(g); };
      g.addEventListener("animationend", out); setTimeout(out, 3200);
    });
  }
  safe("intro", () => {
    if (!full()) return;
    /* the script in <head> lifts fx-hold when the display fonts are in; the extras start with it */
    let n = 0;
    const wait = () => { if (!root.classList.contains("fx-hold") || ++n > 200) return intro(); raf(wait); };
    raf(wait);   /* a frame later: the hero cards are rendered by then */
  });
  safe("hero parallax", () => {
    const box = $q("#herocards"), hero = $q(".hero"); if (!box || !hero) return;
    let ev = null, queued = false;
    hero.addEventListener("pointermove", e => {
      if (e.pointerType !== "mouse" || !full()) return;
      ev = e; if (queued) return; queued = true;
      raf(() => {
        queued = false;
        const r = hero.getBoundingClientRect(); if (!r.width || !r.height) return;
        box.style.setProperty("--fx-px", (((ev.clientX - r.left) / r.width) * 2 - 1).toFixed(3));
        box.style.setProperty("--fx-py", (((ev.clientY - r.top) / r.height) * 2 - 1).toFixed(3));
      });
    });
    hero.addEventListener("pointerleave", () => { box.style.setProperty("--fx-px", "0"); box.style.setProperty("--fx-py", "0"); });
    if ("IntersectionObserver" in window) new IntersectionObserver(es => es.forEach(e => box.classList.toggle("fx-away", !e.isIntersecting))).observe(box);
  });

  /* ------------------------------------------------------------------ Tabs: the red plate that slides under the labels */
  let plate = null;
  function placePlate(animate, make) {
    const tabs = $q("#tabs"); if (!tabs || (!plate && !make)) return;
    if (!plate) {
      plate = document.createElement("i"); plate.className = "fx-plate"; plate.setAttribute("aria-hidden", "true");
      tabs.appendChild(plate); tabs.classList.add("fx-plate-on");
    }
    const b = $q('button[aria-pressed="true"]', tabs);
    if (!b || !b.offsetWidth) { plate.style.opacity = "0"; return; }
    if (animate === false) plate.style.transition = "none";
    plate.style.opacity = "";
    plate.style.width = b.offsetWidth + "px"; plate.style.height = b.offsetHeight + "px";
    plate.style.transform = "translate(" + b.offsetLeft + "px," + b.offsetTop + "px)";
    plate.style.clipPath = getComputedStyle(b).clipPath;
    if (animate === false) { void plate.offsetWidth; plate.style.transition = ""; }
  }
  safe("tab plate", () => {
    /* until the first press the open tab has a red background of its own, so nothing has to be measured while the page loads */
    const first = e => { if (!plate && e.target.closest && e.target.closest("#tabs button")) safe("plate", () => placePlate(false, true)); };
    document.addEventListener("pointerdown", first, true); document.addEventListener("click", first, true);
    let rz = 0; window.addEventListener("resize", () => { if (!plate) return; clearTimeout(rz); rz = setTimeout(() => placePlate(false), 80); });
  });

  safe("tab tap", () => {
    const tabs = $q("#tabs"); if (!tabs) return;
    tabs.addEventListener("click", e => { if (e.target.closest("button[data-tab]")) { tabs.classList.remove("fx-tapped"); void tabs.offsetWidth; tabs.classList.add("fx-tapped"); } });
  });

  /* Swaps (tab, view, filter, section, page) are not delayed or wrapped in anything: the page's own handler runs at once and
     the new content animates in (sections rise, cards are dealt, the title rolls, the tab plate slides). A cross-fade through the
     View Transitions API was tried and dropped: it holds the click until the browser has taken its snapshot, which on a slow
     or background tab can reorder quick clicks. */

  /* ------------------------------------------------------------------ Packs: the one you pressed leaves the shelf and lands in the scene */
  safe("pack flight", () => {
    let from = null, hooked = false;                /* PackFX sits in its own script further down the page, so it is wrapped on the first press */
    document.addEventListener("click", e => {
      if (!hooked && window.PackFX && typeof window.PackFX.open === "function") { hooked = true; hook(window.PackFX); }
      const b = e.target.closest("[data-open-pack]"), tile = b && b.closest(".pk-tile"), pk = tile && $q(".pk-pack", tile); from = null;
      if (pk) { tile.classList.add("is-flying"); from = {kind: b.getAttribute("data-open-pack"), r: pk.getBoundingClientRect(), y: window.scrollY, at: performance.now()}; tile.classList.remove("is-flying"); }
    }, true);
    function hook(P) {
    const base = P.open;
    P.open = function (o) {
      const r = base.apply(this, arguments);
      safe("fly", () => {
        const dlg = $q("dialog.pfx-dlg[open]"), wrap = dlg && $q(".pfx-packwrap", dlg), src = from, kind = o && o.pack && o.pack.kind; from = null;
        if (!wrap || !wrap.animate || !full()) return;
        const tile = $q('.pk-tile[data-tile="' + kind + '"]'), pk = tile && $q(".pk-pack", tile);
        let a = src && src.kind === kind && performance.now() - src.at < 15000 ? src.r : pk ? pk.getBoundingClientRect() : null;     /* the daily pack opens without a press */
        if (a && src && src.r === a) a = {left: a.left, top: a.top + src.y - window.scrollY, width: a.width, height: a.height};
        if (!a || !a.width || a.top > window.innerHeight || a.top + a.height < 0) return;
        const b = wrap.getBoundingClientRect(), dx = a.left + a.width / 2 - b.left - b.width / 2, dy = a.top + a.height / 2 - b.top - b.height / 2, s = a.width / b.width;
        dlg.classList.add("fx-fly"); if (tile) tile.classList.add("fx-gone");
        const m = wrap.animate([
          {transform: "translate(" + dx + "px," + dy + "px) scale(" + s + ")"},
          {transform: "translate(" + dx * .42 + "px," + (dy * .42 - 34) + "px) scale(" + (s + (1.06 - s) * .72) + ") rotate(" + (dx > 0 ? 5 : -5) + "deg)", offset: .5},
          {transform: "none"}
        ], {duration: 640, easing: "cubic-bezier(.3,.1,.2,1)"});
        const land = () => { dlg.classList.remove("fx-fly"); };
        m.finished.then(land, land); setTimeout(land, 900);
        dlg.addEventListener("close", () => { if (tile) tile.classList.remove("fx-gone"); }, {once: true});
      });
      return r;
    };
    }
  });

  /* ------------------------------------------------------------------ An accepted trade: the two sides cross over */
  swapFx = async function (id) {
    if (!full()) return;
    const art = $q('#trview [data-trade="' + CSS.escape(id) + '"]'); if (!art || !art.animate) return;
    const sides = $qa(".deal-side", art), mark = $q(".deal-x", art); if (sides.length < 2) return;
    const box = s => { const r = ($q(".deal-cards", s) || s).getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + r.height / 2}; };
    const a = box(sides[0]), b = box(sides[1]), ease = "cubic-bezier(.6,0,.2,1)", runs = [];
    art.classList.add("fx-swap");
    const cross = (side, to, from, up) => $qa(".mc", side).forEach((m, i) => {
      const dx = to.x - from.x, dy = to.y - from.y, bow = up ? -58 : 46, turn = up ? 7 : -7;
      runs.push(m.animate([
        {transform: "none", zIndex: up ? 3 : 1},
        {transform: "translate(0," + (up ? -14 : 8) + "px) scale(" + (up ? 1.05 : .97) + ")", offset: .2},
        {transform: "translate(" + dx / 2 + "px," + (dy / 2 + bow) + "px) rotate(" + turn + "deg) scale(" + (up ? 1.1 : .92) + ")", offset: .55},
        {transform: "translate(" + dx + "px," + dy + "px)", zIndex: up ? 3 : 1}
      ], {duration: 860, delay: i * 45, easing: ease, fill: "forwards"}));
    });
    cross(sides[0], b, a, true); cross(sides[1], a, b, false);
    if (mark) runs.push(mark.animate([{transform: "none"}, {transform: "rotate(180deg) scale(1.35)", offset: .6}, {transform: "rotate(360deg)"}], {duration: 900, easing: ease}));
    await Promise.race([Promise.all(runs.map(r => r.finished.catch(() => {}))), wait(1500)]);
    art.classList.add("fx-swapped");
    await wait(620);
  };

  /* ------------------------------------------------------------------ After every render */
  let navKey = null, lastTitle = null, lastSub = null, lastSlots = null, navTimer = 0, io = null;
  const keyOf = () => safe("key", () => [state.tab, state.view, state.tier, state.page, state.region, state.year, state.q].join("|")) || "";
  /* Cards are dealt in when they are on screen. Nothing here measures the page: every new card is parked (.fx-wait) and handed to
     an IntersectionObserver, which reports where each one is after the browser has laid the page out anyway. */
  const told = typeof WeakSet === "function" ? new WeakSet() : null;
  function enterCards(force) {
    const main = $q("#main"); if (!main) return;
    const k = keyOf(), nav = force || k !== navKey; navKey = k;
    if (force) $qa(".card.fx-in, .card.fx-done, .card.fx-wait", main).forEach(c => { if (io) io.unobserve(c); if (told) told.delete(c); c.classList.remove("fx-in", "fx-done", "fx-wait"); });
    const fresh = $qa(".card:not(.fx-in):not(.fx-done):not(.fx-wait)", main);
    if (!fresh.length) return;
    if (!full() || !nav || !io || !told) { fresh.forEach(c => c.classList.add("fx-done")); return; }
    /* section-level rise for a moment after a navigation (not on in-place refreshes) */
    main.classList.add("fx-nav"); clearTimeout(navTimer); navTimer = setTimeout(() => main.classList.remove("fx-nav"), 900);
    const shelf = $q(".pk-shelf", main); if (shelf) { shelf.classList.add("pk-enter"); setTimeout(() => shelf.classList.remove("pk-enter"), 900); }
    fresh.forEach(c => {
      if (c.closest("#picks")) { c.classList.add("fx-done"); return; }                          /* the pick pair has its own entrance */
      c.classList.add("fx-wait"); io.observe(c);
    });
  }
  safe("card observer", () => {
    if (!("IntersectionObserver" in window) || !told) return;
    io = new IntersectionObserver(entries => {
      const vh = window.innerHeight || 800, first = [], later = [];
      entries.forEach(e => {
        const c = e.target, isNew = !told.has(c); told.add(c);
        if (e.isIntersecting) (isNew ? first : later).push(e);
      });
      const byPlace = (a, b) => a.boundingClientRect.top - b.boundingClientRect.top || a.boundingClientRect.left - b.boundingClientRect.left;
      const show = (e, i) => { const c = e.target; io.unobserve(c); c.classList.remove("fx-wait"); if (i < 0 || !full()) c.classList.add("fx-done"); else { c.style.setProperty("--fx-i", String(i)); c.classList.add("fx-in"); } };
      /* on screen when the page was drawn: dealt in order */
      first.sort(byPlace).forEach((e, i) => show(e, Math.min(i, 16)));
      /* scrolled in later: a short stagger; anything that arrives well inside the screen (a jump, a fast flick) just shows */
      let n = 0;
      later.sort(byPlace).forEach(e => show(e, e.boundingClientRect.top < vh * 0.45 ? -1 : Math.min(n++, 7)));
    }, {rootMargin: "0px 0px 140px 0px", threshold: 0.01});
    document.addEventListener("animationend", e => {
      if (e.animationName !== "fx-card-in" && e.animationName !== "fx-drop") return;
      const c = e.target; if (c && c.classList) { c.classList.remove("fx-in", "fx-drop"); c.classList.add("fx-done"); }
    });
  });
  function sweepImages() { $qa("#main .photo img:not(.fx-ld)").forEach(im => { if (im.complete) im.classList.add("fx-ld"); }); }
  safe("photo fade", () => {
    const mark = e => { const t = e.target; if (t && t.tagName === "IMG") t.classList.add("fx-ld"); };
    document.addEventListener("load", mark, true); document.addEventListener("error", mark, true);
    sweepImages();
  });
  function titleSwap() {
    const h = $q("#h1season"), s = $q("#sub");
    const ease = "cubic-bezier(.16,1,.3,1)";
    if (h) { const t = h.textContent; if (lastTitle !== null && t !== lastTitle && full() && h.animate) h.animate([{clipPath: "inset(0 0 100% 0)", transform: "translateY(34%)"}, {clipPath: "inset(-14% -8% -14% -8%)", transform: "none"}], {duration: 500, easing: ease}); lastTitle = t; }
    if (s) { const t = s.textContent; if (lastSub !== null && t !== lastSub && s.animate) s.animate([{opacity: 0}, {opacity: 1}], {duration: full() ? 400 : 200, easing: "ease-out"}); lastSub = t; }
  }
  function syncClub() { safe("club class", () => document.body.classList.toggle("fx-club", !!(acct.me || (acct.token && acct.booting)))); }
  /* My Team: the card that just went into a slot drops in */
  function teamDrop() {
    const main = $q("#main"); if (!main) return;
    const now = {}; $qa(".slot[data-slot]", main).forEach(s => { const c = $q(".card[data-id]", s); now[s.getAttribute("data-slot")] = c ? c.getAttribute("data-id") : ""; });
    if (lastSlots && full() && document.body.getAttribute("data-tab") === "team") {
      Object.keys(now).forEach(k => { if (now[k] && lastSlots[k] !== undefined && now[k] !== lastSlots[k]) { const c = $q('.slot[data-slot="' + k + '"] .card', main); if (c) { c.classList.remove("fx-done"); c.classList.add("fx-drop"); } } });
    }
    lastSlots = document.body.getAttribute("data-tab") === "team" ? now : null;
  }
  let plateDue = false;
  function afterRender() {
    safe("club", syncClub); safe("slots", teamDrop);
    safe("cards", () => enterCards(false)); safe("photos", sweepImages); safe("title", titleSwap);
    if (!plateDue) { plateDue = true; raf(() => { plateDue = false; safe("plate", () => placePlate(true)); }); }   /* reads layout: next frame, when the page is laid out anyway */
  }
  safe("render hook", () => {
    if (typeof render !== "function") return;
    const base = render;
    render = function () { const r = base.apply(this, arguments); afterRender(); return r; };   /* render is a global function declaration: every caller gets this one */
    if (typeof renderTeam === "function") { const bt = renderTeam; renderTeam = function () { const r = bt.apply(this, arguments); afterRender(); return r; }; }
    if (typeof drawTeam === "function") { const bt = drawTeam; drawTeam = function () { const r = bt.apply(this, arguments); afterRender(); return r; }; }
    if (typeof drawMyCards === "function") { const bm = drawMyCards; drawMyCards = function () { const r = bm.apply(this, arguments); afterRender(); return r; }; }
    if (typeof renderAcct === "function") { const ba = renderAcct; renderAcct = function () { const r = ba.apply(this, arguments); syncClub(); return r; }; }
    syncClub();   /* the page's first render() comes right after this script and goes through the wrapper */
  });

  /* ------------------------------------------------------------------ Toasts */
  safe("toasts", () => {
    if (typeof toast !== "function") return;
    const base = toast; let out = 0;
    toast = function (msg) {
      const r = base.apply(this, arguments);
      safe("toast fx", () => {
        const t = $q("#toast"); if (!t) return;
        clearTimeout(out); t.classList.remove("fx-toast", "fx-toast-out"); void t.offsetWidth; t.classList.add("fx-toast");
        out = setTimeout(() => t.classList.add("fx-toast-out"), 3850);
      });
      return r;
    };
  });

  /* ------------------------------------------------------------------ Cards under the pointer: glare */
  function glareOn(card) {
    const p = $q(".plate", card); if (!p || $q(".fx-glare", p)) return;
    const g = document.createElement("i"); g.className = "fx-glare"; g.setAttribute("aria-hidden", "true"); p.appendChild(g);
  }
  safe("glare", () => {
    const main = $q("#main"); if (!main) return;
    main.addEventListener("pointerover", e => {
      if (e.pointerType !== "mouse" || !full()) return;
      const c = e.target.closest && e.target.closest(".card"); if (c && !c.hasAttribute("inert")) glareOn(c);
    });
  });

  /* ------------------------------------------------------------------ The opened card: grows out of the grid, tilts, counts up, goes back */
  safe("card dialog", () => {
    if (typeof openCard !== "function") return;
    const dlg = $q("#dlg"), flipper = $q("#flipper"); if (!dlg || !flipper || !flipper.animate) return;
    let src = null, closing = false, flight = null, sheet = null;
    const wide = () => typeof wideView !== "undefined" && wideView.matches;
    const mover = () => wide() ? $q("#mf") : flipper;                    /* side by side: the card moves without its stats sheet */
    const boxOf = el => {
      if (!el || !el.isConnected) return null;
      const card = (el.closest && el.closest(".card")) || $q(".card", el) || el;
      const r = card.getBoundingClientRect();
      return r.width > 8 && r.bottom > 0 && r.top < window.innerHeight && r.right > 0 && r.left < window.innerWidth ? {el: card, r: r} : null;
    };
    const delta = (a, b) => "translate(" + (a.left + a.width / 2 - (b.left + b.width / 2)).toFixed(1) + "px," + (a.top + a.height / 2 - (b.top + b.height / 2)).toFixed(1) + "px) scale(" + (a.width / b.width).toFixed(4) + ")";
    function tick(el, from, to, dur, delay) {
      const final = el.textContent; el.textContent = String(from);
      const t0 = performance.now() + delay;
      const step = () => {
        if (!el.isConnected) return;
        const p = Math.min(1, Math.max(0, (performance.now() - t0) / dur));   /* one clock for start and progress */
        el.textContent = p >= 1 ? final : String(Math.round(from + (to - from) * (1 - Math.pow(1 - p, 3))));
        if (p < 1) raf(step);
      };
      raf(step);
    }
    function countUp() {
      const ovr = $q("#mf .ovr"), to = ovr ? parseInt(ovr.textContent, 10) : NaN;
      if (ovr && to > 0 && String(to) === ovr.textContent.trim()) tick(ovr, Math.max(40, to - 14), to, 560, 120);
      $qa("#mf .attrs b").forEach((b, i) => { const v = parseInt(b.textContent, 10); if (v > 0 && String(v) === b.textContent.trim()) tick(b, Math.max(0, v - 22), v, 420, 220 + i * 50); });
    }
    const base = openCard;
    openCard = function (c, from) {
      const was = dlg.open, a = !was && full() ? boxOf(from) : null;
      if (a) dlg.classList.add("fx-flip"); else if (!was) dlg.classList.remove("fx-flip");
      const r = base.apply(this, arguments);
      safe("card in", () => {
        if (!dlg.open || !full()) return;
        countUp();
        if (was) {                                                         /* stepped to a neighbour: that one is now the card to fly back to */
          const to = boxOf(from);
          if (src) src.classList.remove("fx-src");
          src = to ? to.el : null; if (src) src.classList.add("fx-src");
          return;
        }
        if (wide()) sheet = $q("#mb").animate([{transform: "translateX(-58%) scale(.94)", opacity: 0}, {opacity: 1, offset: .45}, {transform: "none", opacity: 1}], {duration: 620, delay: a ? 150 : 40, easing: "cubic-bezier(.16,1,.3,1)", fill: "backwards"});
        const card = $q("#mf .card"); if (!a || !card) return;
        const b = card.getBoundingClientRect(); if (!b.width) return;
        src = a.el; src.classList.add("fx-src");
        flight = mover().animate([{transform: delta(a.r, b)}, {transform: "none"}], {duration: 480, easing: "cubic-bezier(.16,1,.3,1)"});
      });
      return r;
    };
    const land = () => { if (src) src.classList.remove("fx-src"); src = null; dlg.classList.remove("fx-flip", "fx-out"); closing = false; };
    dlg.addEventListener("close", () => { safe("flight", () => { if (flight) flight.cancel(); if (sheet) sheet.cancel(); }); flight = sheet = null; land(); });
    /* closing: the card flies back to where it came from, then the dialog closes */
    function leave() {
      if (closing) return true;
      if (!full() || !dlg.open) return false;
      const card = $q("#mf .card"), back = !wide() && flipper.classList.contains("is-back");
      const a = src && !back ? boxOf(src) : null, b = card && card.getBoundingClientRect();
      closing = true; dlg.classList.add("fx-out");
      const done = () => { safe("close", () => dlg.close()); };
      try {
        flight = a && b && b.width
          ? mover().animate([{transform: "none"}, {transform: delta(a.r, b)}], {duration: 280, easing: "cubic-bezier(.5,0,.3,1)", fill: "forwards"})
          : dlg.animate([{opacity: 1}, {opacity: 0}], {duration: 170, easing: "ease-in", fill: "forwards"});
        if (wide() && a) sheet = $q("#mb").animate([{transform: "none", opacity: 1}, {transform: "translateX(-34%) scale(.95)", opacity: 0}], {duration: 200, easing: "ease-in", fill: "forwards"});
        flight.finished.then(done, done);
      } catch (e) { done(); }
      setTimeout(() => { if (closing) done(); }, 600);
      return true;
    }
    dlg.addEventListener("click", e => {
      if (e.target !== dlg && !(e.target.closest && e.target.closest("#dclose"))) return;
      if (leave()) { e.stopImmediatePropagation(); e.preventDefault(); }
    }, true);
    dlg.addEventListener("cancel", e => { if (leave()) e.preventDefault(); });
    /* the big card leans toward the pointer, with the same sheen and glare as the grid cards */
    let ev = null, queued = false;
    const stage = $q(".stage", dlg) || dlg;
    stage.addEventListener("pointermove", e => {
      if (e.pointerType !== "mouse" || !full() || flipper.classList.contains("is-back")) return;
      ev = e; if (queued) return; queued = true;
      raf(() => {
        queued = false;
        const card = $q("#mf .card"); if (!card || !card.firstElementChild) return;
        const r = card.getBoundingClientRect(); if (!r.width) return;
        const x = Math.min(1.25, Math.max(-.25, (ev.clientX - r.left) / r.width)), y = Math.min(1.25, Math.max(-.25, (ev.clientY - r.top) / r.height));
        card.classList.add("is-tilting", "fx-big"); glareOn(card);
        card.firstElementChild.style.transform = "perspective(1400px) rotateX(" + ((.5 - y) * 7).toFixed(2) + "deg) rotateY(" + ((x - .5) * 9).toFixed(2) + "deg)";
        card.style.setProperty("--sx", (Math.min(1, Math.max(0, x)) * 100).toFixed(1) + "%"); card.style.setProperty("--sy", (Math.min(1, Math.max(0, y)) * 100).toFixed(1) + "%");
      });
    });
    stage.addEventListener("pointerleave", () => { const card = $q("#mf .card"); if (card && card.firstElementChild) { card.classList.remove("is-tilting"); card.firstElementChild.style.transform = ""; } });
  });
})();

} catch (e) { try { console.warn("fx", e); } catch (_) {} }
readHash(); renderFilters(); render();
})();
