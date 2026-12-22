# valcards.app: play button on cards and clip viewer

Every rated card that has a `clip` gets a small CLIP tab on its face. Pressing it opens a vertical 9:16 viewer with the clip in YouTube's own embedded player. Coach cards, unrated cards, blind daily-pick cards, pick tiles, the hero stack, pack openings and pack results get no button.

Each change below is one exact string replacement against `site_index.html`. Every "Before" occurs exactly once in the original, and no two changes touch the same text, so they can be applied in any order. `index.html` in this folder is the original with exactly these 3 replacements applied (`tmp/apply.py` builds it; applying this file with the usual regex gives a byte-identical result).

## How it works

- Markup: `faceHTML` calls `clipBtnHTML(c)` right after the PRIME switch. It returns `<button type="button" class="clip-btn" ...><span class="clip-chip">...</span></button>` when `c.clip` exists, the card is not a coach and `c.tier` is not `"pick"`; otherwise an empty string. The button is a child of `.plate`, so the face shape clips it like everything else on the face. `card.firstElementChild` is still the face.
- It is rendered for both interactive and non-interactive faces, so the opened card (`#mf`) has it too. Cards marked `inert` (pack opening, pack results, blind picks) hide it in CSS, and the click handler ignores them as a second guard.
- Look: a two-cell tab in the same shape as the VLR tab (red cell with a play triangle, dark cell reading CLIP; ivory cell on ICON cards). It sits under the VLR tab, in the spot the PRIME switch uses. When a card has a PRIME switch the tab moves down one row (`.prime-sw + .clip-btn`). On locked and dropped cards it greys out with the face.
- Hit area: the `<button>` is a clear box of at least 24 x 24 px around the drawn chip. It never reaches the PRIME switch or the photo buttons.
- Clicks: one capture-phase listener on `document` handles `.clip-btn` and calls `stopPropagation()`, so the delegated card handlers (open card, flip the big card, photo picker, PRIME switch, team slots) never see the press. Everything else on the card behaves as before.
- Viewer: a native `<dialog class="clipv">` opened with `showModal()`, built on first use and appended to `<body>`. Being a modal dialog it stacks above the card dialog, makes the rest of the page inert, closes on Esc, and Tab wraps inside it. Close button, Esc and a press on the backdrop all close it; the iframe is removed on close (that stops the video) and focus goes back to the button that opened it.
- Player: `https://www.youtube-nocookie.com/embed/<yt>?start=<start>&end=<end>&autoplay=1&playsinline=1&rel=0` with YouTube's controls on. Replay swaps in a fresh iframe with the same address (no Back-button history entry).
- YouTube rules: the player box is 9:16 and never under 356 px tall (200 px wide). No ancestor of the iframe has clip-path, border-radius, overflow hidden, opacity, filter or transform, and no element of ours overlaps it. The opening animation only moves the text and buttons. The "Loading clip" text is behind the iframe, not over it. Embed only: nothing is downloaded or cut.
- Layout: on phones the name and Close sit above the player and the text and buttons below it. From 760 px wide the text and buttons sit in a 330 px column to the right. At 390 x 844 the player is 311 x 552; at 1366 x 768 it is 406 x 722.
- Text around the player: "Clip · agent", the player name, `what` (first letter capitalised), the source card ("From his PRIME · 2026 · SEN card" for borrowed clips, "From this card: ..." otherwise), Replay, "Watch on YouTube" (`url`, new tab, `rel="noopener"`), Close.
- Not on valcards.app or localhost (`ON_SITE` false, for example the claude.ai copy): the button opens `clip.url` in a new tab with no opener, and the viewer is never built. If the browser blocks the tab a toast says so.
- Tests only: `window.__CLIP_EMBED_BASE` replaces the embed base, and only when the hostname is `localhost` or `127.0.0.1`. On valcards.app it is ignored.
- Reduced motion: the viewer opens with no animation and the chip has no colour transition. The video still plays because the person pressed play.

## Not changed

- No existing rule, handler or markup is edited; the three changes only add lines. Nothing in the header, nav, pack or club code is touched.
- The card backs (`#mb`), the team picker list and the pack-opening highlight clips (PackFX) are untouched.
- New class names all start with `clip` (`clip-btn`, `clip-chip`, `clipv`, `clipv-*`). New JS names: `CLIP_YT`, `clipBtnHTML`, `clipView`.

## Known behaviour

- Sound: the address has no `mute=1`, as specified. Browsers that refuse autoplay with sound (iOS Safari in particular) will show YouTube's player paused, and one tap on it starts the clip.
- A card switched to PRIME plays the PRIME card's clip, because the switch re-renders the face.
- On a very short and wide screen (under about 400 px tall) the viewer scrolls inside the dialog rather than shrinking the player under YouTube's minimum.

## 1. CSS: clip button and clip viewer (new block)

New rules, inserted right after the PRIME switch rules. Nothing existing is edited. All new class names start with `clip`.

Before (exact, occurs once in the original):

```
.prime-sw:focus-visible{outline:2px solid #3fd99a;outline-offset:2px}
```

After:

```
.prime-sw:focus-visible{outline:2px solid #3fd99a;outline-offset:2px}
/* ---------- clip button on card faces ----------
   A two-cell tab under the VLR tab (and under the PRIME switch when a card has one): red play cell + dark CLIP cell.
   The button itself is a clear hit box (24px or more); only .clip-chip is drawn. Clicks are taken in the capture phase
   by the clip viewer module, so the card's own click handlers never see them. */
.clip-btn{position:absolute;z-index:6;right:3.4cqw;top:13.6cqw;display:flex;justify-content:flex-end;align-items:flex-start;min-width:24px;min-height:24px;margin:0;padding:.9cqw 2cqw 3cqw 3.4cqw;border:0;background:none;color:inherit;cursor:pointer;outline:none;-webkit-tap-highlight-color:transparent}
.prime-sw + .clip-btn{top:calc(16.9cqw + max(3.4cqw,8px))}
.clip-chip{display:flex;align-items:stretch;font-family:var(--cond);line-height:1;clip-path:polygon(0 0,100% 0,100% 100%,2.4cqw 100%,0 calc(100% - 2.4cqw))}
.clip-chip i{display:flex;align-items:center;padding:0 1.6cqw 0 2.2cqw;background:var(--crimson);color:#fff}
.clip-chip svg{display:block;width:max(3.1cqw,7px);height:max(3.1cqw,7px);fill:currentColor}
.clip-chip b{padding:1.5cqw 2cqw 1.2cqw 1.7cqw;background:rgba(8,10,14,.82);color:#ece8e1;font-weight:800;font-size:max(3.6cqw,8px);letter-spacing:.1em}
.t-icon .clip-chip b{background:#fffaf0;color:#2a1d08;box-shadow:inset 0 0 0 1px rgba(122,88,20,.5)}
.clip-btn:hover .clip-chip i,.clip-btn:focus-visible .clip-chip i{background:#fff;color:var(--crimson)}
.clip-btn:hover .clip-chip b,.clip-btn:focus-visible .clip-chip b{background:var(--crimson);color:#fff;box-shadow:none}
.clip-btn:focus-visible{outline:2px solid #fff;outline-offset:-1px}
.clip-btn:active .clip-chip{transform:translateY(1px)}
@media (prefers-reduced-motion:no-preference){.clip-chip i,.clip-chip b{transition:background-color .15s,color .15s}}
/* never on blind picks, pick tiles, pack openings, pack results, the hero stack or any inert card */
.pfx-root .clip-btn,.pfx-dlg .clip-btn,.pkd .clip-btn,.card[inert] .clip-btn,.card.blind .clip-btn,.picks .clip-btn,.pk-tile .clip-btn,.hcard .clip-btn{display:none !important}

/* ---------- clip viewer: a 9:16 YouTube embed in a modal dialog ----------
   YouTube's rules: the player is never under 200 x 200, and nothing of ours is drawn over it. So no ancestor of the
   iframe has clip-path, border-radius or overflow:hidden, and every label and control sits beside or below it. */
dialog.clipv{border:0;padding:12px;margin:auto;background:none;color:var(--bone);width:fit-content;max-width:100vw;max-height:100vh;max-height:100dvh;overflow:auto;
  --ph:max(356px,min(calc((100vw - 26px) * 16 / 9),calc(100vh - 292px)))}
@supports (height:100dvh){dialog.clipv{--ph:max(356px,min(calc((100vw - 26px) * 16 / 9),calc(100dvh - 292px)))}}
dialog.clipv::backdrop{background:radial-gradient(58% 48% at 50% 42%,rgba(255,70,85,.2),transparent 72%),rgba(4,6,9,.9);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
.clipv-box{display:grid;grid-template-columns:calc(var(--ph) * 9 / 16);grid-template-areas:"head" "stage" "info";background:linear-gradient(180deg,#141d27,#0b1117 60%);border:1px solid var(--line);border-top:3px solid var(--crimson)}
.clipv-head{grid-area:head;display:flex;align-items:flex-end;justify-content:space-between;gap:10px;padding:9px 10px 8px 12px;min-width:0}
.clipv-ttl{min-width:0}
.clipv-eye{margin:0 0 3px;font-family:var(--cond);font-weight:800;font-size:13px;line-height:1;letter-spacing:.2em;text-transform:uppercase;color:var(--crimson)}
.clipv-eye span{color:#aab2bc}
.clipv-name{margin:0;font-family:var(--display);font-weight:900;font-size:30px;line-height:.92;text-transform:uppercase;letter-spacing:.01em;overflow-wrap:anywhere}
.clipv-stage{grid-area:stage;background:#000}
.clipv-frame{position:relative;width:calc(var(--ph) * 9 / 16);height:var(--ph);min-width:200px;min-height:200px;background:#000;display:grid;place-items:center}
.clipv-frame::before{content:"Loading clip";grid-area:1/1;font-family:var(--cond);font-weight:700;font-size:14px;letter-spacing:.18em;text-transform:uppercase;color:#59626d}
.clipv-frame iframe{grid-area:1/1;position:relative;display:block;width:100%;height:100%;border:0;background:#000}
.clipv-info{grid-area:info;padding:10px 12px 11px;min-width:0}
.clipv-what{margin:0;font-size:15.5px;line-height:1.3;font-weight:600;color:var(--bone)}
.clipv-src{margin:5px 0 0;font-family:var(--cond);font-size:14.5px;line-height:1.25;color:#aab2bc}
.clipv-src b{font-weight:800;letter-spacing:.06em;text-transform:uppercase;color:var(--bone)}
.clipv-act{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.clipv-b{appearance:none;display:inline-flex;align-items:center;gap:7px;margin:0;border:0;padding:9px 14px 8px;background:rgba(236,232,225,.12);color:var(--bone);clip-path:polygon(6px 0,100% 0,100% calc(100% - 6px),calc(100% - 6px) 100%,0 100%,0 6px);
  font-family:var(--cond);font-weight:700;font-size:15px;line-height:1.1;letter-spacing:.09em;text-transform:uppercase;text-decoration:none;white-space:nowrap;cursor:pointer}
.clipv-b svg{width:13px;height:13px;flex:none;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}
.clipv-b:hover{background:var(--bone);color:var(--ink)}
.clipv-b.hot{background:var(--crimson);color:#fff}
.clipv-b.hot:hover{background:#fff;color:var(--crimson)}
.clipv-x:hover{background:var(--crimson);color:#fff}
.clipv-b:focus-visible{outline:none;box-shadow:inset 0 0 0 2px var(--bone),inset 0 0 0 4px var(--ink)}
.clipv-fine{margin:9px 0 0;font-size:12.5px;line-height:1.3;color:#7f8994}
/* wide and tall enough: player on the left, text and controls in a column on the right */
@media (min-width:760px){
  dialog.clipv{padding:20px;--ph:max(356px,min(calc(100vh - 46px),760px,calc((100vw - 400px) * 16 / 9)))}
  @supports (height:100dvh){dialog.clipv{--ph:max(356px,min(calc(100dvh - 46px),760px,calc((100vw - 400px) * 16 / 9)))}}
  .clipv-box{grid-template-columns:calc(var(--ph) * 9 / 16) 330px;grid-template-rows:auto 1fr;grid-template-areas:"stage head" "stage info"}
  .clipv-head{align-items:flex-start;padding:22px 20px 0 24px}
  .clipv-eye{font-size:14px;margin-bottom:7px}
  .clipv-name{font-size:46px}
  .clipv-info{display:flex;flex-direction:column;padding:16px 24px 20px}
  .clipv-what{font-size:19px;line-height:1.28}
  .clipv-src{margin-top:10px;font-size:16px}
  .clipv-act{margin-top:20px}
  .clipv-fine{margin-top:auto;padding-top:18px;font-size:13px}
}
@media (prefers-reduced-motion:no-preference){
  /* only the text and controls move; the player and the box around it never fade or shift */
  dialog.clipv[open] .clipv-head,dialog.clipv[open] .clipv-info{animation:clipv-in .3s cubic-bezier(.2,.8,.2,1) both}
  dialog.clipv[open]::backdrop{animation:clipv-fade .24s ease-out both}
  .clipv-b{transition:background-color .18s,color .18s}
}
@keyframes clipv-in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes clipv-fade{from{opacity:0}to{opacity:1}}
```

## 2. Markup: the button in `faceHTML`

One line added in the rated-card face, right after the PRIME switch and before `.lower`. Coach and unrated faces use other functions and are not touched.

Before (exact, occurs once in the original):

```
    <div class="lower">
      <div class="ribbon${c.label && !c.historical
```

After:

```
    ${clipBtnHTML(c)}
    <div class="lower">
      <div class="ribbon${c.label && !c.historical
```

## 3. JS: `clipBtnHTML` and the viewer module (new block)

One self-contained block, inserted after the photo file-input listener in the delegated card events section. It only reads `cardById`, `esc`, `$`, `$$`, `toast` and `ON_SITE` from the page.

Before (exact, occurs once in the original):

```
fileIn.addEventListener("change", () => { if (fileIn.files[0] && pickPid) addPhoto(pickPid, fileIn.files[0]); fileIn.value = ""; });
```

After:

```
fileIn.addEventListener("change", () => { if (fileIn.files[0] && pickPid) addPhoto(pickPid, fileIn.files[0]); fileIn.value = ""; });
/* ---------- clip button + clip viewer (self-contained) ----------
   Embed only: the video always plays in YouTube's own player with YouTube's controls. Nothing is downloaded or cut.
   The capture-phase listeners below run before every other click handler on the page, so pressing the button never
   opens the card, flips the big card or reaches the photo picker. */
const CLIP_YT = "https://www.youtube-nocookie.com/embed/";
function clipBtnHTML(c){
  const k = c && c.clip;
  if (!k || !k.yt || c.coach || c.tier === "pick") return "";
  return `<button type="button" class="clip-btn" aria-haspopup="dialog" aria-label="Play ${esc(c.ign)} clip" title="Play clip${k.what ? ": " + esc(k.what) : ""}"><span class="clip-chip" aria-hidden="true"><i><svg viewBox="0 0 10 10"><path d="M2 .7 9.2 5 2 9.3z"/></svg></i><b>CLIP</b></span></button>`;
}
const clipView = (() => {
  let d = null, from = null, fromId = "", cur = null;
  /* tests only: window.__CLIP_EMBED_BASE swaps the player for a local stub, and only on localhost / 127.0.0.1 */
  const embedBase = () => { const t = window.__CLIP_EMBED_BASE; return /^(localhost|127\.0\.0\.1)$/.test(location.hostname) && typeof t === "string" && t ? t : CLIP_YT; };
  function embedURL(k){
    const b = embedBase(), s = Math.max(0, Math.floor(+k.start || 0)), e = Math.floor(+k.end || 0);
    return b + encodeURIComponent(k.yt) + (b.indexOf("?") < 0 ? "?" : "&") + "start=" + s + (e > s ? "&end=" + e : "") + "&autoplay=1&playsinline=1&rel=0";
  }
  function build(){
    d = document.createElement("dialog"); d.className = "clipv"; d.setAttribute("aria-labelledby", "clipv-name"); d.setAttribute("aria-describedby", "clipv-what");
    d.innerHTML = `<div class="clipv-box">
      <div class="clipv-head"><div class="clipv-ttl"><p class="clipv-eye" id="clipv-eye"></p><h2 class="clipv-name" id="clipv-name"></h2></div><button type="button" class="clipv-b clipv-x" data-clipv="close">Close</button></div>
      <div class="clipv-stage"><div class="clipv-frame" id="clipv-frame"></div></div>
      <div class="clipv-info">
        <p class="clipv-what" id="clipv-what"></p>
        <p class="clipv-src" id="clipv-src"></p>
        <div class="clipv-act"><button type="button" class="clipv-b hot" data-clipv="replay"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12a8 8 0 1 0 2.6-5.9"/><path d="M4 3.5v5h5"/></svg>Replay</button><a class="clipv-b" id="clipv-yt" target="_blank" rel="noopener">Watch on YouTube<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 16 19 5M10 5h9v9"/></svg></a></div>
        <p class="clipv-fine">Plays in YouTube's player. Use its controls for sound, pause and full screen.</p>
      </div></div>`;
    document.body.appendChild(d);
    d.addEventListener("click", e => {
      const b = e.target.closest("[data-clipv]");
      if (e.target === d || (b && b.dataset.clipv === "close")) d.close();
      else if (b && b.dataset.clipv === "replay") load();
    });
    d.addEventListener("keydown", e => {   /* keep Tab inside the viewer */
      if (e.key !== "Tab") return;
      const first = $(".clipv-x", d), last = $("#clipv-yt", d);
      if (e.shiftKey && document.activeElement === first){ e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last){ e.preventDefault(); first.focus(); }
    });
    d.addEventListener("close", () => {
      $("#clipv-frame", d).textContent = "";   /* removing the iframe stops the video */
      let b = from && from.isConnected ? from : null;
      if (!b && fromId) b = $$(".card .clip-btn").find(x => { const a = x.closest(".card"); return a && a.dataset.id === fromId && x.offsetParent; }) || null;
      from = null; cur = null;
      if (b) b.focus({preventScroll: true});
    });
  }
  function load(){   /* a fresh iframe each time: plays from the start and adds nothing to the Back button history */
    const box = $("#clipv-frame", d), f = document.createElement("iframe");
    f.title = cur.ign + " clip, YouTube video player";
    f.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; f.allowFullscreen = true;
    f.referrerPolicy = "strict-origin-when-cross-origin";
    f.src = embedURL(cur.clip);
    box.textContent = ""; box.appendChild(f);
  }
  function open(c, btn){
    const k = c.clip; if (!d) build(); if (d.open) return;
    cur = c; from = btn || null; fromId = c.id;
    const what = String(k.what || "").trim();
    $("#clipv-eye", d).innerHTML = "Clip" + (k.agent ? ` <span>· ${esc(k.agent)}</span>` : "");
    $("#clipv-name", d).textContent = c.ign;
    $("#clipv-what", d).textContent = what ? what.charAt(0).toUpperCase() + what.slice(1) : "A highlight from " + c.ign + ".";
    const src = $("#clipv-src", d); src.hidden = !k.src;
    src.innerHTML = k.src ? (k.borrowed ? `From his <b>${esc(k.src)}</b> card` : `From this card: <b>${esc(k.src)}</b>`) : "";
    const yt = $("#clipv-yt", d); yt.href = k.url || "https://www.youtube.com/watch?v=" + encodeURIComponent(k.yt);
    d.showModal(); load();
    $(".clipv-x", d).focus({preventScroll: true});
  }
  return {open};
})();
document.addEventListener("click", e => {
  const b = e.target.closest && e.target.closest(".clip-btn"); if (!b) return;
  e.stopPropagation(); e.preventDefault();
  if (b.closest(".picks, .pk-tile, .blind, .pfx-root, .pfx-dlg, .pkd, [inert]")) return;
  const art = b.closest(".card[data-id]"), c = art && cardById.get(art.dataset.id);
  if (!c || !c.clip) return;
  if (!ON_SITE){   /* the claude.ai copy blocks iframes: open the clip on YouTube instead */
    const w = window.open(c.clip.url || "https://www.youtube.com/watch?v=" + encodeURIComponent(c.clip.yt), "_blank");
    if (w) { try { w.opener = null; } catch(err){} } else toast("Your browser blocked the new tab. Allow pop-ups to watch this clip on YouTube.");
    return;
  }
  clipView.open(c, b);
}, true);
document.addEventListener("keydown", e => {   /* Enter and Space on the button belong to the button only */
  if ((e.key === "Enter" || e.key === " ") && e.target.closest && e.target.closest(".clip-btn")) e.stopPropagation();
}, true);
```

