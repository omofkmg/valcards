/* ---------- clip button + clip viewer (self-contained) ----------
   Embed only: the video always plays in YouTube's own player with YouTube's controls. Nothing is downloaded or cut.
   The capture-phase listeners below run before every other click handler on the page, so pressing the button never
   opens the card, flips the big card or reaches the photo picker. */
const CLIP_YT = "https://www.youtube-nocookie.com/embed/";
const shortURL = k => k.url || "https://www.youtube.com/shorts/" + encodeURIComponent(k.yt);   /* every clip is a Short; build.py keeps url only for one that is not */
function clipBtnHTML(c){
  const k = c && c.clip;
  if (!k || !k.yt || c.coach || c.tier === "pick") return "";
  return `<button type="button" class="clip-btn" aria-haspopup="dialog" aria-label="Play ${esc(c.ign)} clip" title="Play clip"><span class="clip-chip" aria-hidden="true"><i><svg viewBox="0 0 10 10"><path d="M2 .7 9.2 5 2 9.3z"/></svg></i><b>CLIP</b></span></button>`;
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
  /* who, which map moment, and which card it came from: the last two arrive with details.json */
  function notes(c){
    const k = c.clip, what = String(k.what || "").trim();
    $("#clipv-eye", d).innerHTML = "Clip" + (k.agent ? ` <span>· ${esc(k.agent)}</span>` : "");
    $("#clipv-name", d).textContent = c.ign;
    $("#clipv-what", d).textContent = what ? what.charAt(0).toUpperCase() + what.slice(1) : "A highlight from " + c.ign + ".";
    const src = $("#clipv-src", d); src.hidden = !k.src;
    src.innerHTML = k.src ? (k.borrowed ? `From his <b>${esc(k.src)}</b> card` : `From this card: <b>${esc(k.src)}</b>`) : "";
    $("#clipv-yt", d).href = shortURL(k);
  }
  function open(c, btn){
    const k = c.clip; if (!d) build(); if (d.open) return;
    cur = c; from = btn || null; fromId = c.id;
    notes(c); if (!fill(c)) loadDetails().then(() => { if (fill(c) && cur === c) notes(c); }, () => {});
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
    const w = window.open(shortURL(c.clip), "_blank");
    if (w) { try { w.opener = null; } catch(err){} } else toast("Your browser blocked the new tab. Allow pop-ups to watch this clip on YouTube.");
    return;
  }
  clipView.open(c, b);
}, true);
document.addEventListener("keydown", e => {   /* Enter and Space on the button belong to the button only */
  if ((e.key === "Enter" || e.key === " ") && e.target.closest && e.target.closest(".clip-btn")) e.stopPropagation();
}, true);

let overSlot = null;
function setOver(s){ if (overSlot === s) return; if (overSlot) overSlot.classList.remove("is-over"); overSlot = s; if (s) s.classList.add("is-over"); }
window.addEventListener("dragover", e => { e.preventDefault(); const s = e.target.closest && e.target.closest(".photo"); setOver(s); if (s && e.dataTransfer) e.dataTransfer.dropEffect = "copy"; });
window.addEventListener("dragleave", e => { if (!e.relatedTarget) setOver(null); });
window.addEventListener("drop", e => {
  e.preventDefault();
  const s = e.target.closest && e.target.closest(".photo"); setOver(null);
  if (!s) return;
  const f = [...((e.dataTransfer && e.dataTransfer.files) || [])].find(f => /^image\//.test(f.type));
  if (f) addPhoto(s.dataset.pid, f); else toast("Drop an image file.");
});
function notePid(e){ const c = e.target.closest && e.target.closest(".card"); if (c){ const s = $(".photo", c); if (s) lastPid = s.dataset.pid; } }
document.addEventListener("pointerover", notePid);
document.addEventListener("focusin", notePid);
document.addEventListener("paste", e => {
  const item = [...((e.clipboardData && e.clipboardData.items) || [])].find(i => i.kind === "file" && /^image\//.test(i.type));
  if (!item) return;
  e.preventDefault();
  if (!lastPid){ toast("Point at a card first, then paste."); return; }
  addPhoto(lastPid, item.getAsFile());
});

/* cheap tilt: one listener, one card at a time */
let tiltCard = null, tiltEv = null, tiltQ = false;
function untilt(){ if (!tiltCard) return; tiltCard.classList.remove("is-tilting"); const f = tiltCard.firstElementChild; if (f) f.style.transform = ""; tiltCard = null; }
main.addEventListener("pointermove", e => {
  if (e.pointerType !== "mouse" || reduce.matches) return;
  tiltEv = e; if (tiltQ) return; tiltQ = true;
  requestAnimationFrame(() => {
    tiltQ = false;
    const card = tiltEv.target.closest && tiltEv.target.closest(".card");
    if (card !== tiltCard) untilt();
    if (!card) return;
    tiltCard = card;
    const r = card.getBoundingClientRect(), x = (tiltEv.clientX - r.left) / r.width, y = (tiltEv.clientY - r.top) / r.height;
    card.classList.add("is-tilting");
    card.firstElementChild.style.transform = `perspective(900px) rotateX(${((.5 - y) * 9).toFixed(2)}deg) rotateY(${((x - .5) * 11).toFixed(2)}deg)`;
    card.style.setProperty("--sx", (x * 100).toFixed(1) + "%"); card.style.setProperty("--sy", (y * 100).toFixed(1) + "%");
    card.style.setProperty("--tilt", card.firstElementChild.style.transform);
  });
});
main.addEventListener("pointerleave", untilt);

