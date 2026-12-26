/* ---------- photo storage, keyed by player ---------- */
const KEY = "vctcards.p.";
const mem = {};
let known = new Set();
try { for (let i = 0; i < localStorage.length; i++){ const k = localStorage.key(i); if (k && k.indexOf(KEY) === 0) known.add(k.slice(KEY.length)); } } catch(e){}
const store = {
  get(pid){
    if (pid in mem) return mem[pid];
    if (!known.has(pid)) return null;
    try { return (mem[pid] = localStorage.getItem(KEY + pid)); } catch(e){ return null; }
  },
  set(pid, v){ mem[pid] = v; try { localStorage.setItem(KEY + pid, v); known.add(pid); return true; } catch(e){ return false; } },
  del(pid){ delete mem[pid]; known.delete(pid); try { localStorage.removeItem(KEY + pid); } catch(e){} }
};
let toastTimer;
const dlg = $("#dlg");
function toast(msg, quiet){          /* quiet: the page already shows it, so only screen readers are told */
  const t = $("#toast"), top = $$("dialog[open]").pop(); (top || document.body).appendChild(t);
  t.classList.toggle("sr", !!quiet); t.textContent = msg; clearTimeout(toastTimer); toastTimer = setTimeout(() => t.textContent = "", 4200);
}
function hideToast(){ clearTimeout(toastTimer); $("#toast").textContent = ""; }
function downscale(file, maxH, maxW){
  maxH = maxH || 420; maxW = maxW || 640;
  return new Promise((resolve, reject) => {
    if (!file || !/^image\//.test(file.type)) return reject(new Error("That file is not an image."));
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      try {
        const s = Math.min(1, maxH / img.naturalHeight, maxW / img.naturalWidth);
        const w = Math.max(1, Math.round(img.naturalWidth * s)), h = Math.max(1, Math.round(img.naturalHeight * s));
        const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
        cv.getContext("2d").drawImage(img, 0, 0, w, h);
        let out = cv.toDataURL("image/webp", 0.82);            /* keeps transparency */
        if (out.indexOf("data:image/webp") !== 0 && out.length > 400000) out = cv.toDataURL("image/jpeg", 0.84);
        resolve(out);
      } catch(e){ reject(new Error("Could not read that image.")); }
      finally { URL.revokeObjectURL(url); }
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("Could not read that image.")); };
    img.src = url;
  });
}
/* ---------- photos: shared ones come from the owner, a visitor's own photo stays in their browser ---------- */
const shared = {db: {}, man: {}, hide: {}};            /* pid -> url; the artifact db wins over the static manifest */
const cloud = {db: null, assets: null};
const cloudIds = {};
let isOwner = false;
/* build.py puts photos/manifest.json and logos/manifest.json into the page. "name" is photos/name.webp; "name+" also has a
   400 pixel copy in photos/s/, which grids on ordinary screens use. The opened card and very sharp phones get the full photo. */
const SMALL = new Set();
Object.entries(LIVE.photos || {}).forEach(([k, v]) => {
  const two = v.endsWith("+"), n = two ? v.slice(0, -1) : v, u = n.includes("/") ? n : "photos/" + n + ".webp";
  shared.man[k] = u; if (two) SMALL.add(u);
});
/* The claude.ai copy may hold 512 files at most, so build.py joins its photos into packs there: LIVE.packs = [[file, [name, bytes, name, bytes, ...]], ...].
   A pack is fetched when one of its photos comes near the screen, and every photo in it gets a blob address. */
const packed = {}, blobs = {}, packJobs = {};          /* photo -> {file, from, to}, photo -> blob address, file -> promise */
(LIVE.packs || []).forEach(([file, list]) => { for (let i = 0, at = 0; i < list.length; i += 2) packed["photos/" + list[i] + ".webp"] = {file, from: at, to: at += list[i + 1]}; });
const loadPack = file => packJobs[file] = packJobs[file] || fetch(file).then(r => { if (!r.ok) throw new Error(r.status); return r.arrayBuffer(); }).then(b => {
  Object.keys(packed).forEach(u => { const p = packed[u]; if (p.file === file) blobs[u] = URL.createObjectURL(new Blob([b.slice(p.from, p.to)], {type: "image/webp"})); });
}).catch(() => { delete packJobs[file]; });
const srcAttr = u => packed[u] && !blobs[u] ? `data-want="${esc(u)}"` : `src="${esc(blobs[u] || u)}"`;
const preload = u => { if (packed[u]) loadPack(packed[u].file); else (new Image()).src = u; };
const packEye = LIVE.packs && new IntersectionObserver(es => es.forEach(e => {
  const i = e.target, u = i.dataset.want; if (!e.isIntersecting) return;
  packEye.unobserve(i); if (u && packed[u]) loadPack(packed[u].file).then(() => { if (i.dataset.want === u && blobs[u]){ delete i.dataset.want; i.src = blobs[u]; } });
}), {rootMargin: "1500px 0px"});
if (packEye) new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => { if (n.nodeType === 1) (n.matches("img[data-want]") ? [n] : $$("img[data-want]", n)).forEach(i => packEye.observe(i)); }))).observe(document.documentElement, {childList: true, subtree: true});
function setSrc(img, u){
  if (packed[u] && !blobs[u]){ img.removeAttribute("src"); img.dataset.want = u; packEye.unobserve(img); packEye.observe(img); }
  else { delete img.dataset.want; img.src = blobs[u] || u; }
}
const GRID_SIZES = "(max-width:700px) 46vw, 250px", BIG_SIZES = "(max-width:700px) 94vw, 520px";
const photoSet = u => u.replace("photos/", "photos/s/") + " 400w, " + u + " 600w";
const bigPhoto = html => html.replace('sizes="' + GRID_SIZES + '"', 'sizes="' + BIG_SIZES + '"');
/* A hide flag is {hidden:true, path}. Legacy flags (no path) keep hiding the static photo they were set on,
   but not a newly approved refresh (photos/refresh-...). A flag with a path only hides that exact file,
   so a later replacement shows until the owner removes it too. */
const NEWER = /^photos\/(refresh|action|event|icon)-/;       /* photos found after the owner's own uploads */
const manHidden = pid => {
  const h = shared.hide[pid], m = shared.man[pid];
  if (!h || !m) return false;
  if (h === true) return !NEWER.test(m);
  return h === m;
};
/* Owner-approved refreshes that replace a specific earlier upload. The refresh wins only while that exact
   upload is still the one in the database; any new owner upload (a different id) wins again. */
const REFRESH_OVER = {"ivy-masters": "c21a545eec7aca263d905f8f11722815", "lukxo-champions": "cb7f463a891e435d87563766f6bdde53", "kingg-masters": "c75c889b1a52539f172dac0d45dc1836", "blowz-masters": "deacd58b72f3ed1d36a190e314b32a9a", "sato-masters": "1e2eef6dffbedb034a3ed039448b0643", "neon-mvp": "b295a1eba7378a89249d6511b16fa87c", "spike-masters": "25a1a2aef6e6994892ee7cf329d7ff2a", "50025": "84469e02b9d92c53f738299231f8c538", "54487": "96b360cec354da032e12936a7a8d5d06", "c1030": "e1656c7a20ac040f205423d342cfc507"};
Object.assign(REFRESH_OVER, LIVE.over || {});          /* the claude.ai copy: build.py lists the uploads that a newer event photo replaces */
const dbWins = pid => !!shared.db[pid] && !(REFRESH_OVER[pid] && REFRESH_OVER[pid] === cloudIds[pid] && NEWER.test(shared.man[pid] || ""));
const sharedOf = pid => (dbWins(pid) ? shared.db[pid] : null) || (manHidden(pid) ? null : shared.man[pid]) || null;
const photoOf = pid => store.get(pid) || sharedOf(pid);
const REPO_ISSUES = "https://github.com/omofkmg/valcards/issues/new";
function suggestURL(c){
  return REPO_ISSUES + "?title=" + encodeURIComponent(`Photo suggestion: ${c.ign} (${c.team})`) +
    "&body=" + encodeURIComponent(`Player: ${c.ign}\nTeam: ${c.team}\nCard: ${c.id}\nvlr id: ${c.pid}\nPhoto key: ${pkey(c)}\n\nDrag the photo into this box, then submit.`) + "&labels=photo-suggestion";
}
/* ---------- team logos: added by the owner, read by everyone ---------- */
const logos = {db: {}, man: Object.assign({}, LIVE.logos), hide: {}}, logoIds = {};
const logoOf = tag => logos.db[tag] || (logos.hide[tag] ? null : logos.man[tag]) || null;
const logoImg = (tag, cls) => { const u = logoOf(tag); return u ? `<img class="${cls}" src="${esc(u)}" alt="${esc(tag)}" draggable="false">` : ""; };
const tagHTML = c => `<span class="tag" data-tm="${esc(c.team)}" title="${esc(c.team_full)}">${logoImg(c.team, "lg") || esc(c.team)}</span>`;
const headLogo = tag => `<span class="t-logo" data-teamlogo="${esc(tag)}">${logoImg(tag, "lgh")}</span>`;
const logoCtl = tag => `<span class="lg-ctl"><button type="button" data-logo="${esc(tag)}">${logoOf(tag) ? "Change logo" : "Add logo"}</button><button type="button" data-logorm="${esc(tag)}"${logoOf(tag) ? "" : " hidden"}>Remove logo</button></span>`;
function showLogo(tag){
  $$("[data-tm]").forEach(el => { if (el.dataset.tm === tag) el.innerHTML = logoImg(tag, "lg") || esc(tag); });
  $$("[data-teamlogo]").forEach(el => { if (el.dataset.teamlogo === tag) el.innerHTML = logoImg(tag, "lgh"); });
  $$("[data-logo]").forEach(el => { if (el.dataset.logo === tag) el.textContent = logoOf(tag) ? "Change logo" : "Add logo"; });
  $$("[data-logorm]").forEach(el => { if (el.dataset.logorm === tag) el.hidden = !logoOf(tag); });
}
function showAllLogos(){ new Set($$("[data-tm]").map(e => e.dataset.tm).concat($$("[data-teamlogo]").map(e => e.dataset.teamlogo))).forEach(showLogo); }
async function addLogo(tag, file){
  if (!isOwner || !cloud.db || !cloud.assets) return toast("Only the site owner can add logos.");
  try {
    const data = await downscale(file, 128, 256);
    const up = await cloud.assets.upload(dataURLtoBlob(data)), old = logoIds[tag];
    await cloud.db.doc("logos/" + tag).set({id: up.id, url: up.url});
    logoIds[tag] = up.id; logos.db[tag] = up.url; showLogo(tag);
    if (old && old !== up.id){ try { await cloud.assets.delete(old); } catch(e){} }
    toast("Logo saved for everyone.");
  } catch(e){ toast(e && e.message && /image/.test(e.message) ? e.message : "Could not save that logo."); }
}
async function removeLogo(tag){
  if (!isOwner || !cloud.db || !logoOf(tag)) return;
  const id = logoIds[tag]; delete logoIds[tag]; delete logos.db[tag];
  if (logos.man[tag]) logos.hide[tag] = true;
  showLogo(tag);
  try { if (logos.man[tag]) await cloud.db.doc("logos/" + tag).set({hidden: true}); else await cloud.db.doc("logos/" + tag).delete(); } catch(e){}
  try { if (cloud.assets && id) await cloud.assets.delete(id); } catch(e){}
  toast("Logo removed.");
}
/* markup shared by every card face */
/* special cards (MVP, Champions, Masters) keep their own photo; base and 2027 cards share the player's */
/* PRIME: its own photo if one is added (pr-<id>), else his best event photo already on the site, else his portrait */
const PHOTO_ALT = {};   /* the player's event photos, his PRIME year first */
const EV_OF = {}; EVCARDS.forEach(c => { (EV_OF[c.pid] = EV_OF[c.pid] || []).push(c); });
PRIMES.forEach(p => { PHOTO_ALT[p.pid] = (EV_OF[p.pid] || []).sort((a, b) => (b.year === p.prime_year) - (a.year === p.prime_year) || (b.year || 0) - (a.year || 0)).map(c => (c.pk || [c.id])[0]); });
const pkeys = c => c.pk || (c.kind === "prime" ? [c.id].concat(PHOTO_ALT[c.pid] || [], [c.pid]) : [c._sp ? c.id : c.pid]);
const pkey = c => { const ks = pkeys(c); return ks.find(k => store.get(k) || sharedOf(k)) || ks[0]; };
/* event shots fill the card. --fy says how far down the picture the frame starts, so the face is in it */
const SHOT = /\/(icon-|event-|[\w-]+-(mvp|champions|masters)\.)/;
const SHOT_Y = {"icon-lockinsaopaulo2023-1380": 6, "icon-masterscopenhagen2022-4147": 4, "refresh-ns-santiago-dambi-mvp": 0, "icon-mastersshanghai2024-9196": 48, "icon-mastersreykjavik2022-4545": 36, "icon-masterstokyo2023-4164": 48,
  "icon-masterscopenhagen2022-312": 30, "icon-masterscopenhagen2022-98": 32, "icon-mastersmadrid2024-2408": 30, "icon-champions2024-15559": 60, "refresh-darker-champions": 100};
const frameOf = url => { if (!SHOT.test(url || "")) return ""; const y = SHOT_Y[url.split("/").pop().replace(".webp", "")]; return (y == null ? 18 : y) + "%"; };
const isAction = url => /\/action-/.test(url || "");          /* cut out of an event photo and framed for the card's window */
function photoHTML(c, lazy){
  const k = pkey(c), local = store.get(k), url = local || sharedOf(k);   /* ICON cards only show their own event photo */
  const fy = frameOf(url);
  return `<div class="photo${url ? " has-img" : ""}${fy ? " is-shot" : ""}${isAction(url) ? " is-action" : ""}${local ? " is-local" : ""}${local || (isOwner && sharedOf(k)) ? " can-rm" : ""}" data-pid="${esc(k)}"${pkeys(c).length > 1 ? ` data-pk="${esc(pkeys(c).join("|"))}"` : ""}${fy ? ` style="--fy:${fy}"` : ""}>
      <div class="ph-empty">${SILHOUETTE}<b>No photo</b></div>
      ${url ? `<img alt="" draggable="false" decoding="async"${lazy ? ' loading="lazy"' : ""}${SMALL.has(url) ? ` sizes="${GRID_SIZES}" srcset="${esc(photoSet(url))}"` : ""} ${srcAttr(url)}>` : ""}
      <button type="button" class="ph-remove">Remove</button>
      <div class="ph-mine"><span>Only you see this photo</span><a href="${esc(suggestURL(c))}" target="_blank" rel="noopener" title="Opens a GitHub issue. Drag your photo into the issue, then submit.">Suggest it</a></div>
    </div>`;
}
/* the first screen loads first; after that photos load about two screens ahead, so none is missing when you scroll to it. Data Saver keeps them on demand */
let pageLoaded = document.readyState === "complete";
const ahead = "IntersectionObserver" in window && !(navigator.connection && navigator.connection.saveData) ? new IntersectionObserver(es => es.forEach(e => {
  if (!e.isIntersecting) return;
  ahead.unobserve(e.target); const i = $('img[loading="lazy"]', e.target); if (i) setTimeout(() => { i.loading = "eager"; }, 0);
}), {rootMargin: "2200px 0px"}) : null;
function wakePhotos(){ if (!pageLoaded || !ahead) return; ahead.disconnect(); $$("#main .card").forEach(c => ahead.observe(c)); }
window.addEventListener("load", () => { pageLoaded = true; setTimeout(wakePhotos, 80); });
document.addEventListener("error", e => {
  const i = e.target, box = i && i.tagName === "IMG" && i.closest(".photo"); if (!box) return;
  if (i.hasAttribute("srcset")) i.removeAttribute("srcset"); else box.classList.remove("has-img");
}, true);
function showPhoto(pid){
  const local = store.get(pid), url = local || sharedOf(pid);
  $$(".photo").forEach(slot => {
    if (slot.dataset.pid !== pid) return;
    let img = $("img", slot);
    if (url){
      if (!img){ img = document.createElement("img"); img.alt = ""; img.draggable = false; img.decoding = "async"; $(".ph-empty", slot).after(img); }
      const now = img.dataset.want || img.getAttribute("src");
      if (now !== url && now !== blobs[url]){
        if (SMALL.has(url)){ img.sizes = slot.closest("#mf") ? BIG_SIZES : GRID_SIZES; img.srcset = photoSet(url); } else img.removeAttribute("srcset");
        setSrc(img, url);
      }
    } else if (img) img.remove();
    const fy = frameOf(url); slot.classList.toggle("is-shot", !!fy); slot.classList.toggle("is-action", isAction(url)); slot.style.setProperty("--fy", fy || "18%");
    slot.classList.toggle("has-img", !!url); slot.classList.toggle("is-local", !!local);
    slot.classList.toggle("can-rm", !!(local || (isOwner && sharedOf(pid))));
  });
}
function showAllPhotos(){
  /* a card with fallbacks (data-pk) takes the first key that has a photo, once the photo list has loaded */
  $$(".photo[data-pk]").forEach(s => { const k = s.dataset.pk.split("|").find(x => store.get(x) || sharedOf(x)); if (k && k !== s.dataset.pid) s.dataset.pid = k; });
  new Set($$(".photo").map(s => s.dataset.pid)).forEach(showPhoto);
}
function dataURLtoBlob(u){
  const i = u.indexOf(","), meta = u.slice(5, i), bin = atob(u.slice(i + 1));
  const arr = new Uint8Array(bin.length); for (let k = 0; k < bin.length; k++) arr[k] = bin.charCodeAt(k);
  return new Blob([arr], {type: meta.split(";")[0] || "image/webp"});
}
/* the claude.ai copy: its own photo store, and who the owner is */
(async () => {
  try {
    if (!window.claude || typeof window.claude.use !== "function") return;
    try { const u = await window.claude.use("user"); isOwner = !!(u && await u.isOwner()); } catch(e){ isOwner = false; }
    document.body.classList.toggle("is-owner", isOwner);
    const [db, assets] = await Promise.all([window.claude.use("db"), isOwner ? window.claude.use("assets") : null]);
    if (!db) return;
    cloud.db = db; cloud.assets = assets;
    db.collection("photos").onSnapshot(snap => {
      snap.docChanges().forEach(ch => {
        const pid = ch.doc.id;
        if (ch.type === "removed"){ delete cloudIds[pid]; delete shared.db[pid]; delete shared.hide[pid]; showPhoto(pid); return; }
        const d = ch.doc.data() || {};
        if (d.hidden){ delete cloudIds[pid]; delete shared.db[pid]; shared.hide[pid] = (typeof d.path === "string" && d.path) ? d.path : true; showPhoto(pid); return; }
        const url = d.url || (d.id ? "/_blob/" + d.id : null);
        if (url){ cloudIds[pid] = d.id; shared.db[pid] = url; delete shared.hide[pid]; showPhoto(pid); }
      });
    }, () => {});
    try {
      db.collection("logos").onSnapshot(snap => {
        snap.docChanges().forEach(ch => {
          const tag = ch.doc.id;
          if (ch.type === "removed"){ delete logoIds[tag]; delete logos.db[tag]; delete logos.hide[tag]; showLogo(tag); return; }
          const d = ch.doc.data() || {};
          if (d.hidden){ delete logoIds[tag]; delete logos.db[tag]; logos.hide[tag] = true; showLogo(tag); return; }
          const url = d.url || (d.id ? "/_blob/" + d.id : null);
          if (url){ logoIds[tag] = d.id; logos.db[tag] = url; delete logos.hide[tag]; showLogo(tag); }
        });
      }, () => {});
    } catch(e){}
    showAllPhotos();
  } catch(e){}
})();
async function saveCloud(pid, data){
  if (!isOwner || !cloud.db || !cloud.assets) return false;
  try {
    const up = await cloud.assets.upload(dataURLtoBlob(data));
    const old = cloudIds[pid];
    await cloud.db.doc("photos/" + pid).set({id: up.id, url: up.url});
    cloudIds[pid] = up.id; shared.db[pid] = up.url; delete shared.hide[pid];
    if (old && old !== up.id){ try { await cloud.assets.delete(old); } catch(e){} }
    return true;
  } catch(e){ return false; }
}
async function removePhoto(pid){
  if (store.get(pid)){            /* a visitor's own photo: drop it, the shared one shows again */
    store.del(pid); showPhoto(pid);
    return toast(sharedOf(pid) ? "Your photo is removed. The site's photo is back." : "Your photo is removed.");
  }
  if (isOwner && cloud.db && dbWins(pid)){
    const id = cloudIds[pid]; delete cloudIds[pid]; delete shared.db[pid];
    /* if the static list also has a photo for this card, hide that exact file too so the card ends up blank */
    const m = shared.man[pid];
    if (m) shared.hide[pid] = m;
    showPhoto(pid);
    try { if (m) await cloud.db.doc("photos/" + pid).set({hidden: true, path: m}); else await cloud.db.doc("photos/" + pid).delete(); } catch(e){}
    try { if (cloud.assets && id) await cloud.assets.delete(id); } catch(e){}
    return toast("Photo removed for everyone.");
  }
  if (isOwner && cloud.db && shared.man[pid] && !manHidden(pid)){
    const m = shared.man[pid], was = shared.hide[pid];
    /* the old upload under a refresh is left in place, untouched; the hide flag replaces the doc */
    delete shared.db[pid]; delete cloudIds[pid];
    shared.hide[pid] = m; showPhoto(pid);
    try { await cloud.db.doc("photos/" + pid).set({hidden: true, path: m}); toast("Photo removed for everyone."); }
    catch(e){ if (was) shared.hide[pid] = was; else delete shared.hide[pid]; showPhoto(pid); toast("Could not remove that photo."); }
  }
}
function addPhoto(pid, file){
  downscale(file).then(async data => {
    if (isOwner && await saveCloud(pid, data)){ store.del(pid); showPhoto(pid); return toast("Photo saved for everyone."); }
    const kept = store.set(pid, data); showPhoto(pid);
    toast(kept ? "Only you see this photo. Use Suggest it to send it in." : "Photo added for this session only. Browser storage is full or blocked.");
  }).catch(e => toast(e.message));
}

