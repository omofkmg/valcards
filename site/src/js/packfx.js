/* PackFX: pack opening for valcards. Vanilla JS, no dependencies.
   PackFX.open({pack, cards, clips}) -> Promise (resolves when the summary is closed).

   Highlight snippet (special cards with card.clip = {yt, start, end}; every clip is a vertical YouTube Short):
   a 9:16 player sits beside the walkout beats for end - start seconds (kept to 3..6 s, 5 s when end is missing),
   muted, and is taken out before the card is revealed. It follows YouTube's player rules:
   the frame is at least 207 x 368 px, nothing is drawn over it and nothing crops it, it is loaded without autoplay
   and playVideo is only sent once it is whole, opaque and on top; at the end it is paused and removed.
   Options: clips (false = never), clipTimeout (ms the player gets to answer, and then to start; default 4000),
   clipReady ("load" = treat the frame's load event as ready when the player API is silent; not recommended),
   _embedBase (TESTS ONLY: URL prefix the video id is appended to, instead of youtube-nocookie.com/embed/). */
(function () {
  "use strict";

  var ORDER = ["coach", "bronze", "silver", "gold", "diamond", "emerald", "prime", "masters", "champions", "mvp", "icon"];
  var NAME = {coach: "Coach", bronze: "Bronze", silver: "Silver", gold: "Gold", diamond: "Platinum", emerald: "Emerald", prime: "Prime",
              masters: "Masters", champions: "Champions", mvp: "MVP", icon: "Icon"};
  var SPECIAL = {masters: 1, champions: 1, mvp: 1, icon: 1};
  var LEVEL = {coach: "l0", bronze: "l0", silver: "l0", gold: "l1", diamond: "l2", emerald: "l3", prime: "lp"};
  /* length of the whole reveal per level, ms (CSS runs the same numbers) */
  var REVEAL_MS = {l0: 600, l1: 1020, l2: 1050, l3: 1150, lp: 1150, ls: 1050};
  var ROLE = {DUEL: "Duelist", INIT: "Initiator", CTRL: "Controller", SENTI: "Sentinel", FLEX: "Flex", COACH: "Coach"};
  var KINDS = {starter: "Starter", daily: "Daily", weekly: "Weekly special", monthly: "Monthly ICON"};
  var YT = "https://www.youtube-nocookie.com/embed/";
  var CLIP_MIN = 3, CLIP_MAX = 6, CLIP_DEF = 5;   /* seconds a snippet may run */
  var FRAME_MIN = 207;                            /* 207 x 368: the smallest 9:16 frame over YouTube's 200 px minimum */
  var DEAD_MS = 300000;                           /* after a player failed to answer, skip clips from that host for 5 min */
  var deadHosts = {};
  var ICON_MUTED = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square" aria-hidden="true"><path d="M4 9.500h4l5-4v13l-5-4H4z" fill="currentColor" stroke="none"/><path d="M16.500 9.500l5 5M21.500 9.500l-5 5"/></svg>';
  var ICON_SOUND = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square" aria-hidden="true"><path d="M4 9.500h4l5-4v13l-5-4H4z" fill="currentColor" stroke="none"/><path d="M16.500 9a4.500 4.500 0 010 6M19 6.500a8 8 0 010 11"/></svg>';

  var current = null;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
    });
  }
  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html != null) n.innerHTML = html;
    return n;
  }
  function rnd(a, b) { return a + Math.random() * (b - a); }
  function originOf(url) { var a = document.createElement("a"); a.href = url; return a.protocol + "//" + a.host; }
  function unhook(n) { if (n && n.parentNode) n.parentNode.removeChild(n); }

  function normCard(c) {
    c = c || {};
    var rarity = String(c.rarity || "").toLowerCase();
    if (ORDER.indexOf(rarity) < 0) rarity = "silver";
    var clip = null;
    if (c.clip && typeof c.clip.yt === "string" && /^[\w-]{6,20}$/.test(c.clip.yt)) {
      var s = Math.max(0, Math.floor(Number(c.clip.start) || 0)), e = Math.floor(Number(c.clip.end) || 0);
      var len = Math.max(CLIP_MIN, Math.min(CLIP_MAX, e > s ? e - s : CLIP_DEF));
      clip = {yt: c.clip.yt, start: s, end: s + len, len: len};
    }
    return {
      html: String(c.html || ""), rarity: rarity, tone: ORDER.indexOf(c.tone) < 0 ? rarity : c.tone, special: c.special == null ? !!SPECIAL[rarity] : !!c.special,
      ign: String(c.ign == null ? "" : c.ign), team: String(c.team == null ? "" : c.team), teamFull: String(c.teamFull == null ? "" : c.teamFull),
      pos: String(c.pos == null ? "" : c.pos), ovr: c.ovr == null ? "" : String(c.ovr), label: String(c.label == null ? "" : c.label),
      flagHTML: String(c.flagHTML || ""), logoHTML: String(c.logoHTML || ""), dupe: !!c.dupe, clip: clip
    };
  }
  function roleName(pos) { return ROLE[String(pos).toUpperCase()] || pos; }
  function describe(c) {
    var parts = [NAME[c.rarity] + (c.ovr ? " " + c.ovr : ""), c.ign];
    if (c.pos) parts.push(String(roleName(c.pos)).toLowerCase());
    if (c.special && c.label) parts.push(c.label);
    if (c.dupe) parts.push("duplicate");
    return parts.filter(Boolean).join(", ");
  }
  function shards(n, spread, t0) {
    var box = el("div", "pfx-shards");
    for (var i = 0; i < n; i++) {
      var s = document.createElement("i"), a = (i / n) * Math.PI * 2 + rnd(-.25, .25), r = spread * rnd(.55, 1.1);
      s.style.setProperty("--dx", Math.round(Math.cos(a) * r) + "px");
      s.style.setProperty("--dy", Math.round(Math.sin(a) * r * 1.15) + "px");
      s.style.setProperty("--rot", Math.round(rnd(-320, 320)) + "deg");
      s.style.setProperty("--s", Math.round(rnd(8, 18)) + "px");
      s.style.setProperty("--d", rnd(.55, .8).toFixed(2) + "s");
      s.style.setProperty("--dl", (t0 + rnd(0, .08)).toFixed(2) + "s");
      box.appendChild(s);
    }
    return box;
  }

  function open(opts) {
    opts = opts || {};
    if (current) current.close();
    return new Promise(function (resolve) { current = session(opts, resolve); });
  }

  function session(opts, resolve) {
    var pack = opts.pack || {};
    var kind = KINDS[pack.kind] ? pack.kind : "starter";
    var cards = (opts.cards || []).map(normCard);
    var clipsOK = opts.clips !== false;
    var clipTimeout = opts.clipTimeout > 0 ? opts.clipTimeout : 4000;
    var rmClips = opts.reducedMotionClips !== false;   /* a <=6 s muted, skippable clip still autoplays with reduced motion (WCAG 2.2.2 covers motion over 5 s); false = "Watch highlight" button instead */
    var embedBase = typeof opts._embedBase === "string" && opts._embedBase ? opts._embedBase : YT;   /* tests only */
    var embedOrigin = originOf(embedBase);
    var mq = window.__motionMQ || (window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null);
    var rm = opts.reducedMotion == null ? !!(mq && mq.matches) : !!opts.reducedMotion;
    var beatMs = rm ? 800 : 850;

    var best = "coach", bestTone = "coach";      /* tone: the colour. A PRIME card's is that of its rating */
    cards.forEach(function (c) { if (ORDER.indexOf(c.rarity) > ORDER.indexOf(best)) { best = c.rarity; bestTone = c.tone; } });

    var state = "pack";   /* pack | opening | card | summary | closed */
    var phase = "";       /* card: wait | beats | anim | idle */
    var idx = -1, seen = 0, skipped = false, lastAdv = 0;
    var timers = [], slot = null, clip = null, announced = -1;
    var prevFocus = document.activeElement;

    /* ---------- shell ---------- */
    var dlg = el("dialog", "pfx-dlg pfx-k-" + kind + " pfx-r-" + bestTone + (rm ? " pfx-rm" : ""));
    dlg.setAttribute("aria-label", (pack.title || "Pack") + ": pack opening");
    dlg.innerHTML =
      '<div class="pfx-bg" aria-hidden="true"></div><div class="pfx-tint" aria-hidden="true"></div>' +
      '<div class="pfx-top"><div class="pfx-ttl"><b>' + esc(pack.title || KINDS[kind] + " pack") + '</b><span>' + esc(pack.sub || "") + '</span></div>' +
        '<div class="pfx-count" aria-hidden="true"></div>' +
        '<button type="button" class="pfx-btn pfx-skipall">Skip all</button></div>' +
      '<div class="pfx-stage"></div>' +
      '<div class="pfx-bar"><div class="pfx-bar-row"><button type="button" class="pfx-btn pfx-pri pfx-go pfx-adv">Open pack</button>' +
        '<button type="button" class="pfx-btn pfx-watch" hidden>Watch highlight</button></div>' +
        '<div class="pfx-hint" aria-hidden="true">' + (window.matchMedia && matchMedia("(hover:none)").matches ? "Tap anywhere" : "Click, Space or Enter. Esc skips to the summary") + '</div></div>' +
      '<div class="pfx-sr" aria-live="polite" aria-atomic="true"></div>';
    var tint = dlg.querySelector(".pfx-tint"), stage = dlg.querySelector(".pfx-stage"), bar = dlg.querySelector(".pfx-bar"),
        adv = dlg.querySelector(".pfx-adv"), count = dlg.querySelector(".pfx-count"), skipAll = dlg.querySelector(".pfx-skipall"),
        live = dlg.querySelector(".pfx-sr"), watch = dlg.querySelector(".pfx-watch");

    function later(fn, ms) { var t = setTimeout(fn, ms); timers.push(t); return t; }
    function clearTimers() { timers.forEach(clearTimeout); timers = []; }
    function setAdv(text, go) { adv.textContent = text; adv.classList.toggle("pfx-go", !!go); }
    function say(text) { live.textContent = ""; live.textContent = text; }
    function setTint(tone, on, o) {
      ORDER.forEach(function (r) { dlg.classList.remove("pfx-r-" + r); });
      dlg.classList.add("pfx-r-" + tone);
      tint.style.setProperty("--pfx-tint-o", o == null ? ".16" : String(o));
      tint.classList.toggle("pfx-on", !!on);
    }
    function setView(node) { stage.textContent = ""; stage.appendChild(node); }
    function focusAdv() { try { adv.focus({preventScroll: true}); } catch (e) { adv.focus(); } }

    /* ---------- pack ---------- */
    function packArt() {
      var title = pack.title || KINDS[kind] + " pack";
      return '<div class="pfx-pk-art"><div class="pfx-pk-plate"><div class="pfx-pk-lines"></div>' +
        '<div class="pfx-pk-kick">Val<b>cards</b></div><div class="pfx-pk-no">' + esc(cards.length) + '</div>' +
        '<div class="pfx-pk-emb"><i></i><i></i><i></i><em>' + esc(cards.length) + '</em></div>' +
        '<div class="pfx-pk-name"><b' + (title.length > 14 ? ' class="pfx-long"' : "") + '>' + esc(title) + '</b><span>' + esc(pack.sub || KINDS[kind]) + '</span></div></div>' +
        '<div class="pfx-pk-crimp pfx-t"></div><div class="pfx-pk-crimp pfx-b"></div><div class="pfx-pk-sheen"></div></div>';
    }
    function showPack() {
      var art = packArt();
      var v = el("div", "pfx-view", '<div class="pfx-packwrap" aria-hidden="true"><div class="pfx-pk-glow"></div><div class="pfx-pk-rays"></div>' +
        '<div class="pfx-pk-shadow"></div><div class="pfx-pack"><div class="pfx-pk-piece pfx-pk-body">' + art + '</div><div class="pfx-pk-piece pfx-pk-top">' + art + '</div>' +
        '<div class="pfx-pk-leak"></div></div><div class="pfx-pk-flash"></div></div>');
      setView(v);
      count.innerHTML = "";
      setAdv("Open pack", true);
    }
    function startOpen() {
      state = "opening";
      var wrap = stage.querySelector(".pfx-packwrap");
      setAdv("Skip", false);
      say("Opening " + (pack.title || "pack"));
      if (rm) {
        wrap.classList.add("pfx-burst");
        later(afterOpen, 260);
        return;
      }
      wrap.classList.add("pfx-charge");
      later(function () { wrap.classList.remove("pfx-charge"); wrap.classList.add("pfx-burst"); }, 620);
      later(afterOpen, 620 + 500);
    }
    function afterOpen() { cards.length ? showCard(0) : showSummary(); }

    /* ---------- cards ---------- */
    function buildSlot(c, level) {
      var s = el("div", "pfx-slot pfx-" + level);
      var fxb = el("div", "pfx-fxb", '<div class="pfx-glow"></div>');
      if (level === "l3" || level === "ls") fxb.appendChild(el("div", "pfx-rays", "<i></i>"));
      if (level === "l2") fxb.appendChild(el("div", "pfx-ring pfx-prism"));
      if (level === "l3" || level === "ls") fxb.appendChild(el("div", "pfx-ring"));
      if (level === "lp") { fxb.appendChild(el("div", "pfx-ring")); fxb.appendChild(el("div", "pfx-ring")); }
      s.appendChild(fxb);
      var pulse = el("div", "pfx-pulse"), flip = el("div", "pfx-flip");
      flip.appendChild(el("div", "pfx-face pfx-back"));
      var front = el("div", "pfx-face pfx-front", c.html);
      front.setAttribute("inert", "");
      front.setAttribute("aria-hidden", "true");
      flip.appendChild(front);
      flip.appendChild(el("div", "pfx-sweep", "<i></i>"));
      if (c.dupe) flip.appendChild(el("div", "pfx-dupe", "Duplicate"));
      pulse.appendChild(flip);
      s.appendChild(pulse);
      if (!rm && (level === "l3" || level === "ls")) {
        var w = Math.max(260, Math.min(window.innerWidth, window.innerHeight) * .6);
        var fxf = el("div", "pfx-fxf");
        fxf.appendChild(shards(level === "ls" ? 26 : 16, w, level === "ls" ? .05 : .42));
        s.appendChild(fxf);
      }
      return s;
    }
    function runReveal(c, level) {
      phase = "anim";
      void slot.offsetWidth;
      slot.classList.add("pfx-run");
      setTint(c.tone, true, level === "l0" ? .08 : level === "l1" ? .14 : level === "ls" ? .24 : .2);
      var faceAt = rm ? 60 : level === "ls" ? 120 : Math.round(parseFloat(getComputedStyle(slot).getPropertyValue("--pfx-t")) * 620) || 380;
      later(function () { announce(c); }, faceAt);
      later(settle, rm ? 260 : REVEAL_MS[level]);
    }
    function announce(c) {
      if (announced === idx) return;
      announced = idx;
      say(describe(c));
      if (typeof opts.onReveal === "function") { try { opts.onReveal(idx, opts.cards[idx]); } catch (e) {} }
    }
    function settle() {
      phase = "idle";
      setAdv(idx + 1 < cards.length ? "Next card" : "View summary", idx + 1 >= cards.length);
      /* reduced motion: the highlight never plays by itself, it is offered once the card is shown */
      setWatch(rm && !rmClips && cards[idx].special && clipUsable(cards[idx]) && !!clipFit());
    }
    function setWatch(on) { watch.hidden = !on; watch.parentNode.classList.toggle("pfx-two", !!on); }
    function showCard(i) {
      clearTimers();
      dropClip();
      state = "card"; idx = i; seen = Math.max(seen, i + 1);
      setWatch(false);
      var c = cards[i];
      count.innerHTML = (i + 1) + " <i>/ " + cards.length + "</i>";
      if (c.special) return walkout(c);
      var level = LEVEL[c.rarity] || "l0";
      var v = el("div", "pfx-view");
      slot = buildSlot(c, level);
      v.appendChild(slot);
      setView(v);
      setAdv("Skip", false);
      runReveal(c, level);
    }
    function next() { idx + 1 < cards.length ? showCard(idx + 1) : showSummary(); }

    /* ---------- walkout ---------- */
    function beatsFor(c) {
      var out = [], team = c.teamFull || c.team;
      if (c.flagHTML) out.push('<small>Nation</small><div class="pfx-flagbox">' + c.flagHTML + '</div>');
      if (c.logoHTML) out.push('<small>Team</small><div class="pfx-logobox">' + c.logoHTML + '</div>' + (team ? '<em>' + esc(team) + '</em>' : ""));
      else if (team) out.push('<small>Team</small><strong' + (team.length > 9 ? ' class="pfx-long"' : "") + '>' + esc(team) + '</strong>');
      if (c.pos) { var r = String(roleName(c.pos)); out.push('<small>Role</small><strong' + (r.length > 9 ? ' class="pfx-long"' : "") + '>' + esc(r) + '</strong>'); }
      if (c.label) out.push('<small>' + esc(NAME[c.rarity]) + '</small><div class="pfx-ribbon">' + esc(c.label) + '</div>');
      return out;
    }
    function ambient(v, before) {
      v.insertBefore(el("div", "pfx-beams", "<i></i><i></i><i></i><i></i>"), before);
      var conf = el("div", "pfx-conf");
      for (var k = 0; k < 22; k++) {
        var s = document.createElement("i");
        s.style.setProperty("--x", Math.round(rnd(2, 98)) + "%");
        s.style.setProperty("--s", Math.round(rnd(8, 18)) + "px");
        s.style.setProperty("--d", rnd(2.4, 4.6).toFixed(2) + "s");
        s.style.setProperty("--dl", rnd(-4, .6).toFixed(2) + "s");
        s.style.setProperty("--dx", Math.round(rnd(-90, 90)) + "px");
        s.style.setProperty("--rot", Math.round(rnd(-540, 540)) + "deg");
        conf.appendChild(s);
      }
      v.insertBefore(conf, before);
    }
    function walkout(c, noClip) {
      /* the snippet only joins when a 9:16 player of legal size fits beside the beats (and never under reduced motion) */
      var fit = (!rm || rmClips) && !noClip && clipUsable(c) ? clipFit() : null;
      var wo = el("div", "pfx-wo");
      var v = el("div", "pfx-view");
      var main = el("div", "pfx-wo-main"), side = null, at = idx;
      wo.appendChild(main);
      v.appendChild(wo);
      /* beams and confetti cross the whole stage, so with a snippet they wait until the player is gone */
      if (!rm && !fit) ambient(v, wo);
      setView(v);
      setTint(c.tone, true, .2);
      setAdv("Skip walkout", false);
      say("Walkout");
      slot = null;

      var beats = beatsFor(c), pips = null;
      function startBeats(ms) {
        phase = "beats";
        main.textContent = "";
        if (beats.length && !side) {
          pips = el("div", "pfx-pips", beats.map(function () { return "<i></i>"; }).join(""));
          pips.setAttribute("aria-hidden", "true");
          v.appendChild(pips);
        }
        if (side && !beats.length) clipSeg(0, ms);
        beats.forEach(function (html, n) {
          later(function () {
            main.textContent = "";
            var b = el("div", "pfx-beat", html);
            b.style.setProperty("--pfx-bt", ms + "ms");
            b.setAttribute("aria-hidden", "true");
            main.appendChild(b);
            if (pips) pips.children[n].classList.add("pfx-on");
            if (side) clipSeg(n, ms);          /* with a snippet the meter under the player does the pips' job */
          }, n * ms);
        });
        if (!side) later(reveal, beats.length * ms);   /* with a snippet the reveal comes from the clip's own end */
      }
      function reveal() {
        clearTimers();
        dropClip();                             /* the player is paused and out before anything bursts in */
        if (side) {
          wo.className = "pfx-wo";
          wo.appendChild(main);
          unhook(side);
          side = null;
          if (!rm) ambient(v, wo);
        }
        unhook(pips);
        main.textContent = "";
        slot = buildSlot(c, "ls");
        main.appendChild(slot);
        setAdv("Skip", false);
        runReveal(c, "ls");
      }
      walkout.reveal = reveal;

      if (!fit) return startBeats(beatMs);

      /* snippet: wait for the player (clipTimeout at most); the beats start when it is really playing and share its length */
      phase = "wait";
      side = el("div", "pfx-wo-side");
      wo.appendChild(side);
      side.appendChild(main);
      main.appendChild(el("div", "pfx-wait", "Walkout"));
      mountClip(c, wo, side, fit, Math.max(1, beats.length), {
        play: function () { if (state === "card" && phase === "wait") startBeats(c.clip.len * 1000 / Math.max(1, beats.length)); },
        end: function () { if (state === "card" && idx === at) reveal(); },
        fail: function () { if (state === "card" && idx === at) walkout(c, true); }   /* no player: the plain walkout, nothing left behind */
      });
    }

    /* ---------- highlight snippet ---------- */
    function clipUsable(c) {
      return !!(c.clip && clipsOK && !(deadHosts[embedBase] && Date.now() - deadHosts[embedBase] < DEAD_MS));
    }
    /* Where a 9:16 player fits on this stage, or null. The numbers mirror packfx.css (.pfx-clip*):
       tag 36, bezel 4, meter 10, controls 52. row = player left, beats right; stack = beats under the player;
       rail = narrow column right of the player holding the beats and the controls. */
    function clipFit() {
      var W = stage.clientWidth, H = stage.clientHeight, f;
      function f9(w) { return Math.floor(w / 9) * 9; }
      if (W >= 700 && W >= H * 1.1) {
        f = f9(Math.min(405, (H - 20 - 102) * 9 / 16, W - 48 - 28 - 280 - 4));
        if (f >= FRAME_MIN) return {mode: "row", w: f};
      }
      f = f9(Math.min(315, (H - 16 - 102 - 12 - 150) * 9 / 16, W - 24 - 4));
      if (f >= FRAME_MIN) return {mode: "stack", w: f};
      f = f9(Math.min(270, (H - 16 - 50) * 9 / 16, W - 20 - 10 - 118 - 4));
      return f >= FRAME_MIN ? {mode: "rail", w: f} : null;
    }
    function applyFit(me, fit) {
      me.wo.className = "pfx-wo pfx-hasclip pfx-m-" + fit.mode;
      me.wo.style.setProperty("--pfx-fw", fit.w + "px");
      me.wo.style.setProperty("--pfx-fh", (fit.w / 9 * 16) + "px");
      (fit.mode === "rail" ? me.side : me.box).appendChild(me.ctl);
    }
    /* true when the whole player is on screen, opaque, untransformed, unclipped and the topmost thing where it sits */
    function frameShown(fr) {
      if (document.hidden) return false;
      var r = fr.getBoundingClientRect(), vw = document.documentElement.clientWidth, vh = window.innerHeight;
      if (r.width < 200 || r.height < 200 || r.left < 0 || r.top < 0 || r.right > vw + .5 || r.bottom > vh + .5) return false;
      for (var n = fr; n && n.nodeType === 1; n = n.parentNode) {
        var cs = getComputedStyle(n);
        if (cs.display === "none" || cs.visibility !== "visible" || parseFloat(cs.opacity) < 1) return false;
        if ((cs.transform && cs.transform !== "none") || (cs.filter && cs.filter !== "none") || (cs.clipPath && cs.clipPath !== "none")) return false;
      }
      var pts = [[.5, .5], [.02, .02], [.98, .02], [.02, .98], [.98, .98]];
      for (var k = 0; k < pts.length; k++) {
        if (document.elementFromPoint(r.left + r.width * pts[k][0], r.top + r.height * pts[k][1]) !== fr) return false;
      }
      return true;
    }
    function clipSeg(n, ms) {
      var seg = clip && clip.box.querySelector(".pfx-clip-meter").children[n];
      if (!seg) return;
      seg.style.setProperty("--pfx-bt", ms + "ms");
      seg.classList.add("pfx-on");
    }
    /* cb.play: the video is really playing; cb.end: time is up or Skip; cb.fail: no player, everything already removed */
    function mountClip(c, wo, side, fit, nseg, cb) {
      dropClip();                                /* never two players */
      var box = el("div", "pfx-clip"), segs = "";
      for (var k = 0; k < nseg; k++) segs += "<i></i>";
      /* label, meter and controls are siblings of the frame: nothing sits on the player, and no ancestor clips it */
      box.innerHTML = '<div class="pfx-clip-tag"><b>Highlight</b><span>' + esc(c.ign) + '</span></div>' +
        '<div class="pfx-clip-frame"><div class="pfx-clip-ph" aria-hidden="true"><b>Replay</b></div></div>' +
        '<div class="pfx-clip-meter" aria-hidden="true">' + segs + '</div>';
      var ctl = el("div", "pfx-clip-ctl", '<button type="button" class="pfx-btn pfx-mute" aria-pressed="false">' + ICON_MUTED + '<span>Unmute</span></button>' +
        '<button type="button" class="pfx-btn pfx-skipclip">Skip</button>');
      var muteBtn = ctl.querySelector(".pfx-mute"), skipBtn = ctl.querySelector(".pfx-skipclip");
      skipBtn.setAttribute("aria-label", "Skip highlight");
      /* no autoplay and no end in the URL: playback is started and stopped from here */
      var q = "start=" + c.clip.start + "&mute=1&playsinline=1&controls=0&rel=0&fs=0&disablekb=1&iv_load_policy=3&enablejsapi=1";
      if (/^https?:$/.test(location.protocol)) q += "&origin=" + encodeURIComponent(location.origin);
      var fr = document.createElement("iframe");
      fr.className = "pfx-cold";                 /* hidden while it loads; shown before it is told to play */
      fr.setAttribute("allow", "autoplay; encrypted-media; picture-in-picture");
      fr.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
      fr.setAttribute("title", "Highlight clip: " + c.ign);
      fr.setAttribute("tabindex", "-1");
      var me = clip = {box: box, ctl: ctl, frame: fr, wo: wo, side: side, cb: cb, card: c, ready: false, api: false, sent: false, playing: false, done: false,
        muted: true, seen: 0, stopAt: c.clip.end, timer: 0, ping: 0, gate: 0, blind: 0, endTimer: 0, onMsg: null};

      function post(obj) { try { fr.contentWindow.postMessage(JSON.stringify(obj), "*"); } catch (e) {} }
      me.cmd = function (func, args) { post({event: "command", func: func, args: args || []}); };
      function fail() {
        if (clip !== me) return;
        deadHosts[embedBase] = Date.now();
        dropClip();
        cb.fail();
      }
      function ready() {
        if (me.ready || clip !== me) return;
        me.ready = true;
        unhook(box.querySelector(".pfx-clip-ph"));
        fr.className = "";
        box.classList.add("pfx-live");
        clearTimeout(me.timer);
        me.timer = setTimeout(fail, clipTimeout);     /* shown and playing by then, or the clip is dropped */
        me.gate = setInterval(gate, 60);
      }
      /* playVideo only goes out after the player has been fully visible for three checks in a row (about 0.2 s) */
      function gate() {
        if (clip !== me) return;
        if (!frameShown(fr)) { me.seen = 0; return; }
        if (++me.seen < 3) return;
        clearInterval(me.gate);
        me.sent = true;
        me.cmd(me.muted ? "mute" : "unMute");
        me.cmd("playVideo");
        if (!me.api) me.blind = setTimeout(playing, 500);   /* clipReady "load": no state messages to wait for */
      }
      function playing() {
        if (me.playing || clip !== me) return;
        me.playing = true;
        clearTimeout(me.timer); clearTimeout(me.blind);
        me.endTimer = setTimeout(finish, c.clip.len * 1000);
        cb.play();
      }
      /* time is up: pause, then (a beat later, so the pause lands) the frame is removed. Never an end screen, never a fade. */
      function finish() {
        if (clip !== me || me.done) return;
        me.done = true;
        clearTimeout(me.endTimer);
        me.cmd("pauseVideo");
        me.endTimer = setTimeout(function () { if (clip === me) cb.end(); }, 60);
      }
      /* the player answers a "listening" ping once it is really up; a blocked or error page never does */
      me.onMsg = function (ev) {
        if (clip !== me || ev.origin !== embedOrigin || ev.source !== fr.contentWindow) return;
        var d = ev.data;
        if (typeof d === "string") { try { d = JSON.parse(d); } catch (e) { return; } }
        if (!d || typeof d !== "object") return;
        me.api = true;
        clearInterval(me.ping);
        ready();
        var info = d.info && typeof d.info === "object" ? d.info : null;
        var st = d.event === "onStateChange" ? d.info : (info ? info.playerState : undefined);
        if (info && info.duration > 0) me.stopAt = Math.min(c.clip.end, info.duration - .3);   /* stay ahead of the video's own end */
        if (!me.sent) return;
        if (st === 1) playing();
        if (st === 0 || (me.playing && info && info.currentTime >= me.stopAt)) finish();
      };
      window.addEventListener("message", me.onMsg);
      fr.addEventListener("load", function () {
        if (clip !== me) return;
        var ping = function () { post({event: "listening", id: "pfx", channel: "widget"}); };
        ping();
        me.ping = setInterval(ping, 250);
        if (opts.clipReady === "load") ready();
      });
      me.timer = setTimeout(fail, clipTimeout);

      muteBtn.addEventListener("click", function (e) {
        e.stopPropagation();
        me.muted = !me.muted;
        muteBtn.setAttribute("aria-pressed", String(!me.muted));
        muteBtn.innerHTML = (me.muted ? ICON_MUTED : ICON_SOUND) + "<span>" + (me.muted ? "Unmute" : "Mute") + "</span>";
        if (!me.sent || me.done) return;         /* before playback starts the choice is applied by gate() */
        me.cmd(me.muted ? "mute" : "unMute");
        if (!me.muted) { me.cmd("setVolume", [100]); me.cmd("playVideo"); }
      });
      skipBtn.addEventListener("click", function (e) {
        e.stopPropagation();
        if (clip === me) cb.end();
        focusAdv();
      });
      /* clicks on the insert's own chrome do nothing; the player itself gets no handlers of ours at all */
      box.addEventListener("click", function (e) { e.stopPropagation(); });
      ctl.addEventListener("click", function (e) { e.stopPropagation(); });

      box.querySelector(".pfx-clip-frame").appendChild(fr);
      wo.insertBefore(box, wo.firstChild);
      applyFit(me, fit);
      fr.src = embedBase + c.clip.yt + (embedBase.indexOf("?") < 0 ? "?" : "&") + q;
    }
    /* pause, then take the player and everything that belongs to it out of the page */
    function dropClip() {
      var me = clip;
      if (!me) return;
      clip = null;
      clearTimeout(me.timer); clearInterval(me.ping); clearInterval(me.gate); clearTimeout(me.blind); clearTimeout(me.endTimer);
      window.removeEventListener("message", me.onMsg);
      if (me.sent && !me.done) me.cmd("pauseVideo");
      unhook(me.frame); unhook(me.ctl); unhook(me.box);
      me.frame = null;
    }
    /* reduced motion: the card as it stands after its reveal, and the highlight on request */
    function showStill(c) {
      var v = el("div", "pfx-view"), wo = el("div", "pfx-wo"), main = el("div", "pfx-wo-main");
      slot = buildSlot(c, "ls");
      slot.classList.add("pfx-run");
      slot.classList.add("pfx-fin");
      main.appendChild(slot);
      wo.appendChild(main);
      v.appendChild(wo);
      setView(v);
      settle();
    }
    function watchClip() {
      var c = cards[idx], at = idx, fit;
      if (state !== "card" || phase !== "idle" || !c || !c.special || !clipUsable(c)) return;
      setWatch(false);                          /* first, so the stage is measured as it will be while the clip shows */
      setAdv("Back to card", false);
      fit = clipFit();
      if (!fit) return settle();
      clearTimers();
      phase = "clip"; slot = null;
      var v = el("div", "pfx-view"), wo = el("div", "pfx-wo"), side = el("div", "pfx-wo-side"), main = el("div", "pfx-wo-main");
      main.innerHTML = '<div class="pfx-beat pfx-still" aria-hidden="true"><small>' + esc(NAME[c.rarity]) + '</small><strong' + (c.ign.length > 9 ? ' class="pfx-long"' : "") + '>' + esc(c.ign) + '</strong></div>';
      side.appendChild(main);
      wo.appendChild(side);
      v.appendChild(wo);
      setView(v);
      focusAdv();                               /* the Watch button is hidden now: keep the keyboard inside the dialog */
      say("Highlight clip, " + c.clip.len + " seconds");
      function back(ok) {
        if (state !== "card" || idx !== at) return;
        dropClip();
        showStill(c);
        if (!ok) say("Highlight not available");
        focusAdv();
      }
      mountClip(c, wo, side, fit, 1, {
        play: function () { clipSeg(0, c.clip.len * 1000); },
        end: function () { back(true); },
        fail: function () { back(false); }
      });
    }

    /* ---------- summary ---------- */
    var grid = null;
    /* The best pull leads and nothing is left over on a row of its own.
       wide screens: best card on the left, as tall as the block of the others; three cards stand as a podium
       tall screens: best card on top, the others in full rows below it */
    function layout() {
      if (!grid) return;
      var box = grid.parentNode, n = cards.length, m = n - 1, cs = getComputedStyle(box), A = grid.querySelector(".cban") ? 1.606 : 1.52;   /* card height over width, with or without the PRIME / MVP tab on top */
      var W = box.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      var H = box.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
      var gap = W < 520 ? 10 : 18, pick = null;
      var wide = W > H * 1.05;
      function offer(o) { o.score = o.sw * (o.empty ? .8 : 1); if (o.sw > 0 && (!pick || o.score > pick.score)) pick = o; }
      if (m < 1) offer({mode: "", cols: 1, rows: 1, tw: Math.min(W, H / A, 330), sw: 1, empty: 0});
      else if (wide && m === 2) {
        var p = Math.min((W - gap * 4) / 3.34, H / (1.34 * A), 270);
        offer({mode: "pfx-podium", cols: 2, rows: 1, sw: p, tw: p * 1.34, empty: 0});
      } else for (var c = 1; c <= Math.min(m, wide ? 6 : 4); c++) {
        var r = Math.ceil(m / c), e = c * r - m, sw, tw;
        if (wide) {
          sw = Math.min((H - (r - 1) * gap) / (r * A), (W - gap * (c + .8) - (r - 1) * gap / A) / (r + c), 230);
          tw = r * sw + (r - 1) * gap / A;
          if (r === 1) { sw = Math.min(H / (1.4 * A), (W - gap * (c + .8)) / (c + 1.4), 230); tw = sw * 1.4; }
          if (tw > 600) { sw = (600 - (r - 1) * gap / A) / r; tw = 600; }
          offer({mode: "pfx-side", cols: c, rows: r, sw: sw, tw: tw, empty: e});
        } else {
          var k = c < 3 ? 1.36 : 1.65;
          sw = Math.min((W - (c - 1) * gap) / c, (H - gap * (r + .4)) / (A * (r + k)), 230);
          offer({mode: "pfx-tall", cols: c, rows: r, sw: sw, tw: Math.min(sw * k, W), empty: e});
        }
      }
      if (!pick) return;
      if (m >= 1 && pick.sw < 58) { pick.tw *= 58 / pick.sw; pick.sw = 58; }     /* a very small window: stay readable and scroll */
      grid.className = "pfx-sum-grid " + pick.mode;
      grid.style.setProperty("--pfx-cols", pick.cols);
      grid.style.setProperty("--pfx-rows", pick.rows);
      grid.style.setProperty("--pfx-sw", Math.floor(m < 1 ? pick.tw : pick.sw) + "px");
      grid.style.setProperty("--pfx-tw", Math.floor(pick.tw) + "px");
      grid.style.setProperty("--pfx-gap", gap + "px");
      box.style.placeItems = grid.scrollHeight > box.clientHeight ? "start center" : "center";
    }
    function showSummary() {
      if (state === "summary") return;
      clearTimers();
      dropClip();
      if (seen < cards.length) skipped = true;
      state = "summary"; phase = ""; slot = null;
      setTint(bestTone, true, .1);
      count.innerHTML = "";
      skipAll.hidden = true;
      bar.hidden = true;
      var v = el("div", "pfx-view pfx-sum");
      var dupes = cards.filter(function (c) { return c.dupe; }).length;
      /* cards come out of the pack worst first; the summary turns that round */
      var top = cards.slice().reverse();
      var cells = top.map(function (c, i) {
        return '<li class="pfx-sum-cell pfx-r-' + c.tone + (i ? "" : " pfx-top1") + '" style="--i:' + i + '" aria-label="' + esc(describe(c)) + '">' +
          '<div class="pfx-front" aria-hidden="true" inert>' + c.html + '</div>' + (c.dupe ? '<div class="pfx-dupe" aria-hidden="true">Duplicate</div>' : "") + '</li>';
      }).join("");
      v.innerHTML = '<div class="pfx-sum-scroll" tabindex="0" role="group" aria-label="Pack summary">' +
        (cards.length ? '<ul class="pfx-sum-grid" aria-label="Cards in this pack">' + cells + '</ul>' : '<p class="pfx-empty">This pack was empty.</p>') + '</div>' +
        '<div class="pfx-sum-foot"><div class="pfx-sum-note"><b>' + cards.length + '</b> card' + (cards.length === 1 ? "" : "s") +
        (cards.length > 1 ? ' · Best pull <b>' + esc(top[0].ign) + (top[0].ovr ? " " + esc(top[0].ovr) : "") + '</b>' : "") +
        (dupes ? ' · <b>' + dupes + '</b> duplicate' + (dupes === 1 ? "" : "s") : "") + '</div>' +
        '<button type="button" class="pfx-btn pfx-pri pfx-done">Done</button></div>';
      setView(v);
      grid = v.querySelector(".pfx-sum-grid");
      layout();
      var done = v.querySelector(".pfx-done");
      done.addEventListener("click", function (e) { e.stopPropagation(); close(); });
      try { done.focus({preventScroll: true}); } catch (e) { done.focus(); }
      say("Pack summary: " + cards.length + " card" + (cards.length === 1 ? "" : "s") + (dupes ? ", " + dupes + " duplicate" + (dupes === 1 ? "" : "s") : "") + ".");
    }

    /* ---------- input ---------- */
    function advance() {
      var now = Date.now();
      if (now - lastAdv < 140) return;
      lastAdv = now;
      if (state === "pack") startOpen();
      else if (state === "opening") { clearTimers(); afterOpen(); }
      else if (state === "card") {
        if (phase === "wait" || phase === "beats") walkout.reveal();
        else if (phase === "clip") { if (clip) clip.cb.end(); }
        else if (phase === "anim") { clearTimers(); slot.classList.add("pfx-fin"); announce(cards[idx]); settle(); }
        else next();
      }
    }
    function onClick(e) {
      if (state === "summary" || state === "closed") return;
      var t = e.target;
      if (t.closest && t.closest("button,a,iframe,.pfx-clip,.pfx-clip-ctl")) { if (t.closest(".pfx-adv")) advance(); return; }
      advance();
      focusAdv();
    }
    function onKey(e) {
      if (e.key === "Escape" || e.key === "Esc") {
        e.preventDefault();
        if (state === "summary") close(); else showSummary();
        return;
      }
      if (e.key !== " " && e.key !== "Enter" && e.key !== "Spacebar") return;
      if (state === "summary") return;
      var t = e.target;
      if (t && t.closest && t.closest("button") && !t.closest(".pfx-adv")) return;   /* other buttons keep their own key handling */
      e.preventDefault();
      if (!e.repeat) advance();
    }
    function onKeyUp(e) {      /* stop Space on the focused advance button from also firing a click */
      if ((e.key === " " || e.key === "Spacebar") && e.target === adv) e.preventDefault();
    }
    function onCancel(e) { e.preventDefault(); if (state === "summary") close(); else showSummary(); }
    function onResize() {
      if (state === "summary") layout();
      if (clip) {                               /* keep the player legal after a rotate or resize, or end it */
        var f = clipFit();
        if (f) applyFit(clip, f); else clip.cb.end();
      }
      if (state === "card" && phase === "idle" && rm && !rmClips) setWatch(cards[idx].special && clipUsable(cards[idx]) && !!clipFit());
    }

    function close() {
      if (state === "closed") return;
      clearTimers();
      dropClip();
      state = "closed";
      window.removeEventListener("resize", onResize);
      try { if (dlg.open) dlg.close(); } catch (e) {}
      if (dlg.parentNode) dlg.parentNode.removeChild(dlg);
      document.documentElement.classList.remove("pfx-lock");
      if (current === api) current = null;
      if (prevFocus && prevFocus.focus && document.contains(prevFocus)) { try { prevFocus.focus({preventScroll: true}); } catch (e) {} }
      resolve({cards: cards.length, revealed: seen, skipped: skipped});
    }

    dlg.addEventListener("click", onClick);
    dlg.addEventListener("keydown", onKey);
    /* the focus ring only shows for people using the keyboard */
    dlg.addEventListener("keydown", function () { dlg.classList.add("pfx-key"); }, true);
    dlg.addEventListener("pointerdown", function () { dlg.classList.remove("pfx-key"); }, true);
    dlg.addEventListener("keyup", onKeyUp);
    dlg.addEventListener("cancel", onCancel);
    skipAll.addEventListener("click", function (e) { e.stopPropagation(); showSummary(); });
    watch.addEventListener("click", function (e) { e.stopPropagation(); watchClip(); });
    window.addEventListener("resize", onResize);

    document.body.appendChild(dlg);
    document.documentElement.classList.add("pfx-lock");
    showPack();
    if (typeof dlg.showModal === "function") { try { dlg.showModal(); } catch (e) { dlg.setAttribute("open", ""); } }
    else dlg.setAttribute("open", "");
    focusAdv();

    var api = {close: close, toSummary: showSummary, advance: advance, get state() { return state; }, get phase() { return phase; }, get index() { return idx; }};
    return api;
  }

  window.PackFX = {
    open: open,
    close: function () { if (current) current.close(); },
    advance: function () { if (current) current.advance(); },
    toSummary: function () { if (current) current.toSummary(); },
    get isOpen() { return !!current; },
    get state() { return current ? {state: current.state, phase: current.phase, index: current.index} : null; },
    version: "1.1.0"
  };
})();

