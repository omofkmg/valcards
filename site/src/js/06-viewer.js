/* ---------- dialog: the card flips to a wide stats back ---------- */
const flipper = $("#flipper"), dflip = $("#dflip");
let opener = null, dlgCard = null;
function syncAdd(){ if (!dlgCard) return; if (!owns(dlgCard.id)){ $("#dadd").textContent = "Not in your club"; $("#dadd").dataset.on = ""; return; } const inTeam = ALLSLOTS.some(k => squad().slots[k] === dlgCard.id); $("#dadd").textContent = inTeam ? "Remove from team" : "Add to team"; $("#dadd").dataset.on = inTeam ? "1" : ""; }
$("#dadd").addEventListener("click", () => { if (!dlgCard) return; if ($("#dadd").dataset.on) removeFromTeam(dlgCard); else addToTeam(dlgCard); });
function setBack(on){
  const both = typeof wideView !== "undefined" && wideView.matches;      /* side by side: nothing to flip */
  if (both){ flipper.classList.remove("is-back"); $("#mf").inert = false; $("#mb").inert = false; return; }
  flipper.classList.toggle("is-back", on);
  dflip.textContent = on ? "Show front" : "Show stats";
  $("#mf").inert = on; $("#mb").inert = !on;
}
/* fills the sheet; the numbers may still be on their way (see details.json in 03-cards.js) */
function showBack(c){
  const mb = $("#mb"), draw = failed => { if (dlgCard === c && dlg.open){ mb.innerHTML = backHTML(c, failed); edge($(".b-scroll", mb)); } };
  mb.className = "mb t-" + (c.coach ? "staff" : c.unrated || !c.attrs ? "unrated" : c.tier); mb.innerHTML = backHTML(c);
  if (!c.coach && !c.unrated && c.attrs && !c.season) loadDetails().then(() => draw(!fill(c)), () => draw(true));
}
$("#mb").addEventListener("click", e => {
  if (!dlgCard) return;
  const to = e.target.closest("[data-tocard]");
  if (to){                       /* from a coach to one of his players: the arrows now go through the coach and his squad */
    viewer.list = [dlgCard.id].concat($$("[data-tocard]", $("#mb")).map(b => b.dataset.tocard)); viewer.i = viewer.list.indexOf(to.dataset.tocard);
    openCard(byId(to.dataset.tocard), opener); viewerSync();
  }
  else if (e.target.closest("[data-details]")) showBack(dlgCard);
  else if (e.target.closest("[data-ownphoto]")){ const s = $("#mf .photo"); if (s){ pickPid = s.dataset.pid; fileIn.click(); } }
});
function openCard(c, from){
  if (!c) return;
  $("#dadd").hidden = !c.coach && (!!c.unrated || !c.attrs);
  $("#dlock").hidden = owns(c.id) || $("#dadd").hidden; $("#dadd").disabled = !owns(c.id); cardTradeSync(c);
  opener = from || null; dlgCard = c; syncAdd();
  $("#mf").innerHTML = `<article class="card${c.coach ? " is-coach" : ""}" data-id="${esc(c.id)}">${bigPhoto(faceHTML(c, false))}</article>`;
  showBack(c);
  dlg.setAttribute("aria-label", c.ign + (c.coach ? ", head coach" : " stats"));
  const was = dlg.open;                                 /* stepping to the next card keeps the side you were looking at, and the focus */
  flipper.style.transition = "none"; setBack(was && flipper.classList.contains("is-back"));   /* opens on the big card front; "Show stats" or a tap flips it */
  if (!was) dlg.showModal();
  edge($("#mb .b-scroll"));
  requestAnimationFrame(() => { flipper.style.transition = ""; });
  if (!was) dlg.focus({preventScroll: true});
}
dflip.addEventListener("click", () => setBack(!flipper.classList.contains("is-back")));
$("#dclose").addEventListener("click", () => dlg.close());
dlg.addEventListener("click", e => { if (e.target === dlg) dlg.close(); });
dlg.addEventListener("close", () => { dlgCard = null; $("#mf").innerHTML = ""; $("#mb").innerHTML = ""; if (opener && opener.isConnected) ($(".open", opener) || opener).focus({preventScroll: true}); });
$("#mf").addEventListener("click", e => { if (!e.target.closest(".ph-remove,.ph-mine")) setBack(true); });

/* ---------- delegated card events ---------- */
const fileIn = $("#file"), logoIn = $("#logofile");
let logoTag = null;
logoIn.addEventListener("change", () => { if (logoIn.files[0] && logoTag) addLogo(logoTag, logoIn.files[0]); logoIn.value = ""; });
document.addEventListener("click", e => {
  const a = e.target.closest("[data-logo]"), r = e.target.closest("[data-logorm]");
  if (a){ logoTag = a.dataset.logo; logoIn.click(); } else if (r) removeLogo(r.dataset.logorm);
});
let pickPid = null, lastPid = null;
document.addEventListener("click", e => {
  const slot = e.target.closest(".photo");
  if (slot && slot.closest(".picks, .pk-tile, dialog.pkd, .pfx-root, .blind")) return;
  if (slot){
    if (e.target.closest(".ph-remove")){ removePhoto(slot.dataset.pid); return; }
    if (e.target.closest(".ph-mine")) return;
  }
  if (e.target.closest(".picks, .pk-tile")) return;
  const face = e.target.closest("#main .card > .face");
  if (face) openCard(cardById.get(face.parentNode.dataset.id), face);
});
fileIn.addEventListener("change", () => { if (fileIn.files[0] && pickPid) addPhoto(pickPid, fileIn.files[0]); fileIn.value = ""; });
