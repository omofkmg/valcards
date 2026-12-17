// valcards API (Worker "valcards-votes"): fan picks, Google sign-in, the cards each account owns,
// packs rolled on the server, direct trade offers and the public trade board.
//
// Anonymous:  POST /vote, GET /pairs, GET /health, GET /board, GET /users?q=, GET /users/:id
// Signed in (Authorization: Bearer <token>):
//   POST /auth/google {credential, tz}   -> {token, me}        (credential = Google ID token from Sign in with Google)
//   POST /auth/logout
//   GET  /me                              -> me
//   PATCH /me {handle?, team?}            -> me
//   POST /vote {w, l, pos, day, v}        -> {ok, counted, picks, me}
//   POST /packs/open {kind}               -> {kind, cards: [{id, dupe}], me}   kind: starter | daily | weekly | monthly
//   POST /trades {to, give, get, note}    -> {trade}      give/get: {cardId: count}
//   GET  /trades                          -> {incoming, outgoing, history}
//   POST /trades/:id/accept|decline|cancel
//   POST /board {give, want, note}        -> {listing}
//   POST /board/:id/take | /board/:id/cancel
const BASE_ORIGINS = ["https://valcards.app", "https://www.valcards.app", "https://omofkmg.github.io", "http://localhost:8765", "http://127.0.0.1:8765"];
let ORIGINS = BASE_ORIGINS;   // plus EXTRA_ORIGINS (comma-separated) for local test servers
const POS = new Set(["DUEL", "INIT", "CTRL", "SENTI", "FLEX"]);
const PER_DEVICE_DAY = 20, PER_NETWORK_DAY = 60;
const DAY = 86400000, WEEK = 7 * DAY, MONTH = 30 * DAY, SESSION_TTL = 90 * DAY;
const PICKS_NEEDED = 5, PICKS_MAX = 15;
const MAX_OPEN_OFFERS = 20, MAX_OPEN_LISTINGS = 10, MAX_ITEMS = 6, MAX_QTY = 10;
const SCHEMA = [
  "CREATE TABLE IF NOT EXISTS votes (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, day TEXT NOT NULL, cid TEXT NOT NULL, iph TEXT NOT NULL, w TEXT NOT NULL, l TEXT NOT NULL, pos TEXT NOT NULL, v TEXT)",
  "CREATE UNIQUE INDEX IF NOT EXISTS votes_once ON votes(day, cid, w, l)",
  "CREATE TABLE IF NOT EXISTS limits (day TEXT NOT NULL, k TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (day, k))",
  "CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, gsub TEXT NOT NULL UNIQUE, handle TEXT NOT NULL, created INTEGER NOT NULL, tz INTEGER NOT NULL DEFAULT 0, starter_at INTEGER, weekly_at INTEGER, monthly_at INTEGER, team TEXT)",
  "CREATE UNIQUE INDEX IF NOT EXISTS users_handle ON users(handle COLLATE NOCASE)",
  "CREATE TABLE IF NOT EXISTS sessions (th TEXT PRIMARY KEY, uid TEXT NOT NULL, created INTEGER NOT NULL, expires INTEGER NOT NULL)",
  "CREATE INDEX IF NOT EXISTS sessions_uid ON sessions(uid)",
  "CREATE TABLE IF NOT EXISTS owned (uid TEXT NOT NULL, card TEXT NOT NULL, n INTEGER NOT NULL CHECK (n >= 0), PRIMARY KEY (uid, card))",
  "CREATE TABLE IF NOT EXISTS picks (uid TEXT NOT NULL, day TEXT NOT NULL, w TEXT NOT NULL, l TEXT NOT NULL, ts INTEGER NOT NULL, PRIMARY KEY (uid, day, w, l))",
  "CREATE TABLE IF NOT EXISTS claims (uid TEXT NOT NULL, kind TEXT NOT NULL, k TEXT NOT NULL, ts INTEGER NOT NULL, PRIMARY KEY (uid, kind, k))",
  "CREATE TABLE IF NOT EXISTS packs (id INTEGER PRIMARY KEY AUTOINCREMENT, uid TEXT NOT NULL, kind TEXT NOT NULL, ts INTEGER NOT NULL, cards TEXT NOT NULL)",
  "CREATE INDEX IF NOT EXISTS packs_uid ON packs(uid, ts)",
  "CREATE TABLE IF NOT EXISTS trades (id TEXT PRIMARY KEY, kind TEXT NOT NULL, from_uid TEXT NOT NULL, to_uid TEXT, taker_uid TEXT, give TEXT NOT NULL, get TEXT NOT NULL, note TEXT, status TEXT NOT NULL, created INTEGER NOT NULL, updated INTEGER NOT NULL)",
  "CREATE INDEX IF NOT EXISTS trades_to ON trades(to_uid, status)",
  "CREATE INDEX IF NOT EXISTS trades_from ON trades(from_uid, status)",
  "CREATE INDEX IF NOT EXISTS trades_board ON trades(kind, status, created)",
  "CREATE TABLE IF NOT EXISTS trade_done (id TEXT PRIMARY KEY, ts INTEGER NOT NULL)"
];
let ready = null;
const setup = env => ready || (ready = env.DB.batch(SCHEMA.map(q => env.DB.prepare(q))).catch(e => { ready = null; throw e; }));

/* ---------- http helpers ---------- */
function cors(req){
  const o = req.headers.get("Origin") || "";
  return {"Access-Control-Allow-Origin": ORIGINS.includes(o) ? o : ORIGINS[0], "Access-Control-Allow-Methods": "GET, POST, PATCH, OPTIONS",
          "Access-Control-Allow-Headers": "content-type, authorization", "Access-Control-Max-Age": "86400", "Vary": "Origin"};
}
const json = (req, body, status = 200, extra = {}) => new Response(JSON.stringify(body), {status, headers: {"content-type": "application/json", "Cache-Control": "no-store", ...cors(req), ...extra}});
const fail = (req, status, error, extra = {}) => json(req, {ok: false, error, ...extra}, status);
async function body(req){ try { return await req.json(); } catch(e){ return null; } }
const enc = new TextEncoder();
async function sha256(s, n = 32){
  const b = await crypto.subtle.digest("SHA-256", enc.encode(s));
  return [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("").slice(0, n);
}
const randHex = n => [...crypto.getRandomValues(new Uint8Array(n))].map(x => x.toString(16).padStart(2, "0")).join("");
const rnd = n => Math.floor(crypto.getRandomValues(new Uint32Array(1))[0] / 4294967296 * n);
const rand = () => crypto.getRandomValues(new Uint32Array(1))[0] / 4294967296;
async function bump(env, day, k, max){
  const r = await env.DB.prepare("INSERT INTO limits (day, k, n) VALUES (?1, ?2, 1) ON CONFLICT(day, k) DO UPDATE SET n = n + 1 RETURNING n").bind(day, k).first();
  return r && r.n <= max;
}
const utcDay = (t = Date.now()) => new Date(t).toISOString().slice(0, 10);
const localDay = (u, t = Date.now()) => utcDay(t - (u.tz || 0) * 60000);   // tz = getTimezoneOffset() minutes, fixed at sign-up

/* ---------- Google sign-in ---------- */
let gkeys = null, gkeysAt = 0, gkeysTtl = 3600e3;
async function googleKeys(force){
  if (!force && gkeys && Date.now() - gkeysAt < gkeysTtl) return gkeys;
  const r = await fetch("https://www.googleapis.com/oauth2/v3/certs");
  if (!r.ok) throw new Error("google certs " + r.status);
  const m = /max-age=(\d+)/.exec(r.headers.get("cache-control") || "");
  gkeysTtl = Math.min(6 * 3600e3, Math.max(300e3, m ? +m[1] * 1000 : 3600e3));
  gkeys = (await r.json()).keys || []; gkeysAt = Date.now();
  return gkeys;
}
function b64u(s){ s = s.replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "="; return Uint8Array.from(atob(s), c => c.charCodeAt(0)); }
const b64uJSON = s => JSON.parse(new TextDecoder().decode(b64u(s)));
async function verifyGoogle(token, aud){
  const parts = String(token || "").split(".");
  if (parts.length !== 3) throw new Error("token");
  const head = b64uJSON(parts[0]), claims = b64uJSON(parts[1]);
  if (head.alg !== "RS256") throw new Error("alg");
  let jwk = (await googleKeys()).find(k => k.kid === head.kid);
  if (!jwk) jwk = (await googleKeys(true)).find(k => k.kid === head.kid);
  if (!jwk) throw new Error("kid");
  const key = await crypto.subtle.importKey("jwk", jwk, {name: "RSASSA-PKCS1-v1_5", hash: "SHA-256"}, false, ["verify"]);
  const ok = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, b64u(parts[2]), enc.encode(parts[0] + "." + parts[1]));
  if (!ok) throw new Error("signature");
  const now = Date.now() / 1000;
  if (!["accounts.google.com", "https://accounts.google.com"].includes(claims.iss)) throw new Error("iss");
  if (claims.aud !== aud) throw new Error("aud");
  if (!(claims.exp > now - 60) || (claims.iat && claims.iat > now + 300)) throw new Error("expired");
  if (!claims.sub) throw new Error("sub");
  return claims;
}
function baseHandle(s){
  const h = String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^A-Za-z0-9_]/g, "").slice(0, 12);
  return h.length >= 3 ? h : "player";
}
const HANDLE_RE = /^[A-Za-z0-9_]{3,16}$/;
async function signIn(env, gsub, name, tz){
  let u = await env.DB.prepare("SELECT * FROM users WHERE gsub = ?1").bind(gsub).first();
  if (!u){
    const id = "u" + randHex(8), base = baseHandle(name), t = Date.now();
    const z = Math.max(-840, Math.min(840, Math.round(+tz || 0)));
    for (let i = 0; i < 8 && !u; i++){
      const handle = base + (i ? String(1000 + rnd(9000)) : String(10 + rnd(90)));
      try {
        await env.DB.prepare("INSERT INTO users (id, gsub, handle, created, tz) VALUES (?1, ?2, ?3, ?4, ?5)").bind(id, gsub, handle, t, z).run();
        u = await env.DB.prepare("SELECT * FROM users WHERE id = ?1").bind(id).first();
      } catch(e){ if (!/UNIQUE/i.test(String(e && e.message))) throw e; u = await env.DB.prepare("SELECT * FROM users WHERE gsub = ?1").bind(gsub).first(); }
    }
    if (!u) throw new Error("handle");
  }
  const token = randHex(32), t = Date.now();
  await env.DB.prepare("INSERT INTO sessions (th, uid, created, expires) VALUES (?1, ?2, ?3, ?4)").bind(await sha256(token, 64), u.id, t, t + SESSION_TTL).run();
  return {u, token};
}
async function authUser(req, env){
  const m = /^Bearer ([a-f0-9]{64})$/.exec(req.headers.get("Authorization") || "");
  if (!m) return null;
  const th = await sha256(m[1], 64);
  const u = await env.DB.prepare("SELECT u.* , s.expires AS s_exp FROM sessions s JOIN users u ON u.id = s.uid WHERE s.th = ?1").bind(th).first();
  if (!u || u.s_exp < Date.now()) return null;
  u._th = th;
  return u;
}

/* ---------- the card pool (from the site build) ---------- */
let POOL = null, poolAt = 0;
async function pool(env){
  if (POOL && Date.now() - poolAt < 300e3) return POOL;
  const url = env.POOL_URL || "https://valcards.app/pool.json";
  const r = await fetch(url, {cf: {cacheTtl: 300}});
  if (!r.ok){ if (POOL) return POOL; throw new Error("pool " + r.status); }
  const d = await r.json();
  const byId = new Map(), alias = d.alias || {};
  const cards = (d.cards || []).map(c => ({...c, pid: String(c.pid || "")}));
  cards.forEach(c => byId.set(c.id, c));
  const coaches = (d.coaches || []).map(c => ({...c, coach: true}));
  coaches.forEach(c => byId.set(c.id, c));
  const RATED = cards.filter(c => c.k === "season" && c.r);
  const PRIMES = cards.filter(c => c.k === "prime");
  POOL = {v: d.v, byId, alias, RATED, PRIMES, PRIME_OF: new Map(PRIMES.map(c => [c.pid, c])),
          EVCARDS: cards.filter(c => ["mvp", "champions", "masters", "icon"].includes(c.k)), COACHES: coaches,
          PICK_PIDS: new Set(RATED.filter(c => !c.fa && !c.pv).map(c => c.pid))};
  poolAt = Date.now();
  return POOL;
}
const resolve = (P, id) => P.byId.has(id) ? id : (P.alias[id] && P.byId.has(P.alias[id]) ? P.alias[id] : null);

/* ---------- pack contents (same odds as the site's "What's in each pack") ---------- */
function weighted(items, w){
  let t = 0; const acc = items.map(x => (t += Math.max(0, w(x))));
  if (!items.length) return null;
  if (!t) return items[rnd(items.length)];
  const r = rand() * t; return items[Math.max(0, acc.findIndex(a => a >= r))];
}
const TIER_ODDS = {bronze: 16, silver: 30, gold: 33, diamond: 16, emerald: 5};
const SPECIAL_ODDS = {masters: 60, champions: 30, mvp: 10}, WEEKLY_SPECIAL = {masters: 55, champions: 30, mvp: 15};
function drawer(P, owned){
  const owns = id => (owned[id] || 0) > 0;
  const freshFirst = list => { const f = list.filter(c => !owns(c.id)); return f.length ? f : list; };
  const D = {
    normal(taken){
      const pool = freshFirst(P.RATED.filter(c => !taken.has(c.pid)));
      if (!pool.length) return null;
      const tier = weighted(Object.keys(TIER_ODDS).filter(t => pool.some(c => c.t === t)), t => TIER_ODDS[t]);
      return weighted(pool.filter(c => c.t === tier), c => c.fa ? 0.3 : 1);
    },
    prime(taken, pending){   // only for a player whose season card you own (or who came out earlier in this pack)
      const have = new Set(P.RATED.filter(c => owns(c.id) || pending.has(c.id)).map(c => c.pid));
      const pool = freshFirst(P.PRIMES.filter(c => have.has(c.pid) && !taken.has(c.pid)));
      return pool.length ? pool[rnd(pool.length)] : null;
    },
    event(odds, taken){
      const ok = P.EVCARDS.filter(c => odds[c.k] && !taken.has(c.pid));
      const kind = weighted(Object.keys(odds).filter(k => ok.some(c => c.k === k)), k => odds[k]);
      const pool = freshFirst(ok.filter(c => c.k === kind));
      return pool.length ? pool[rnd(pool.length)] : null;
    },
    coach(skip){ const pool = freshFirst(P.COACHES.filter(c => !skip.has(c.id))); return pool.length ? pool[rnd(pool.length)] : null; }
  };
  return D;
}
function buildPack(kind, P, owned){
  const D = drawer(P, owned), out = [];
  if (kind === "starter"){
    const taken = new Set();
    const sp = D.event(SPECIAL_ODDS, taken); if (sp){ out.push(sp); taken.add(sp.pid); }
    const withPrime = P.RATED.filter(c => P.PRIME_OF.has(c.pid) && !c.fa && !taken.has(c.pid));
    const tier = weighted(["gold", "diamond", "emerald"].filter(t => withPrime.some(c => c.t === t)), t => ({gold: 45, diamond: 40, emerald: 15})[t]);
    const cand = withPrime.filter(c => c.t === tier), base = cand[rnd(cand.length)];
    if (base){ out.push(base, P.PRIME_OF.get(base.pid)); taken.add(base.pid); }
    for (let i = 0; i < 6; i++){ const c = D.normal(taken); if (c){ out.push(c); taken.add(c.pid); } }
    const k = D.coach(new Set()); if (k) out.push(k);
  } else if (kind === "daily"){
    const taken = new Set(), pending = new Set(), skip = new Set();
    for (let i = 0; i < 3; i++){
      const r = rand(); let c = null;
      if (r < 0.02) c = D.event(SPECIAL_ODDS, taken);
      else if (r < 0.10) c = D.prime(taken, pending);
      else if (r < 0.15) c = D.coach(skip);
      if (!c) c = D.normal(taken);
      if (!c) continue;
      out.push(c); pending.add(c.id); if (c.coach) skip.add(c.id); else taken.add(c.pid);
    }
  } else if (kind === "weekly"){
    const taken = new Set(), pending = new Set();
    for (let i = 0; i < 2; i++){ const c = D.prime(taken, pending) || D.normal(taken); if (c){ out.push(c); taken.add(c.pid); pending.add(c.id); } }
    const sp = D.event(WEEKLY_SPECIAL, taken); if (sp) out.push(sp);
  } else if (kind === "monthly"){
    const taken = new Set();
    for (let i = 0; i < 2; i++){ const c = D.event({icon: 1}, taken); if (c){ out.push(c); taken.add(c.pid); } }
    const m = D.event({mvp: 1}, taken); if (m) out.push(m);
  }
  return out;
}

/* ---------- account state ---------- */
async function ownedOf(env, uid){
  const r = await env.DB.prepare("SELECT card, n FROM owned WHERE uid = ?1 AND n > 0").bind(uid).all();
  const o = {}; (r.results || []).forEach(x => { o[x.card] = x.n; }); return o;
}
async function picksToday(env, u){
  const r = await env.DB.prepare("SELECT COUNT(*) AS n FROM picks WHERE uid = ?1 AND day = ?2").bind(u.id, localDay(u)).first();
  return r ? r.n : 0;
}
function nextLocalMidnight(u, t = Date.now()){ const z = (u.tz || 0) * 60000, l = t - z; return Math.floor(l / DAY) * DAY + DAY + z; }
async function meOf(env, u){
  const t = Date.now(), day = localDay(u, t);
  const [owned, picks, dailyClaim, inc] = await Promise.all([
    ownedOf(env, u.id), picksToday(env, u),
    env.DB.prepare("SELECT 1 AS x FROM claims WHERE uid = ?1 AND kind = 'daily' AND k = ?2").bind(u.id, day).first(),
    env.DB.prepare("SELECT COUNT(*) AS n FROM trades WHERE to_uid = ?1 AND status = 'open'").bind(u.id).first()
  ]);
  const st = !!u.starter_at;
  const timer = (at, gap) => { const next = at ? at + gap : 0; return {ready: st && (!at || t >= next), next: at ? next : null, last: at || null}; };
  let team = null; try { team = u.team ? JSON.parse(u.team) : null; } catch(e){}
  return {
    user: {id: u.id, handle: u.handle, created: u.created},
    owned, team, now: t,
    packs: {
      starter: {ready: !st, opened: u.starter_at || null},
      daily: {day, picks, need: PICKS_NEEDED, max: PICKS_MAX, opened: !!dailyClaim, ready: st && !dailyClaim && picks >= PICKS_NEEDED, next: nextLocalMidnight(u, t)},
      weekly: timer(u.weekly_at, WEEK),
      monthly: timer(u.monthly_at, MONTH)
    },
    trades: {incoming: inc ? inc.n : 0}
  };
}

/* ---------- picks ---------- */
async function vote(req, env){
  const o = req.headers.get("Origin") || "";
  if (!ORIGINS.includes(o)) return fail(req, 403, "origin");
  const b = await body(req); if (!b) return fail(req, 400, "json");
  await setup(env);
  const u = await authUser(req, env);
  const w = String(b.w || ""), l = String(b.l || ""), pos = String(b.pos || ""), v = String(b.v || "").slice(0, 32);
  const cid = u ? "u:" + u.id : String(b.cid || "");
  if (!/^\d{1,9}$/.test(w) || !/^\d{1,9}$/.test(l) || w === l || !POS.has(pos) || !/^[A-Za-z0-9:-]{8,64}$/.test(cid))
    return fail(req, 400, "bad vote");
  const day = utcDay();   // rating limits run on UTC days
  const ip = req.headers.get("CF-Connecting-IP") || "0";
  const iph = await sha256((env.SALT || "valcards-v1") + "|" + day + "|" + ip);   // never stored raw; the salt changes daily with the day
  if (!(await bump(env, day, "d:" + cid, PER_DEVICE_DAY)) || !(await bump(env, day, "n:" + iph, PER_NETWORK_DAY)))
    return fail(req, 429, "limit");
  const r = await env.DB.prepare("INSERT OR IGNORE INTO votes (ts, day, cid, iph, w, l, pos, v) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)")
    .bind(Date.now(), day, cid, iph, w, l, pos, v).run();
  const out = {ok: true, counted: !!(r.meta && r.meta.changes)};
  if (u){
    const P = await pool(env);
    if (P.PICK_PIDS.has(w) && P.PICK_PIDS.has(l)){
      const n = await picksToday(env, u);
      if (n < PICKS_MAX){
        const [a, c] = [w, l].sort();   // one pick per pair per day, whichever way it went
        await env.DB.prepare("INSERT OR IGNORE INTO picks (uid, day, w, l, ts) VALUES (?1, ?2, ?3, ?4, ?5)").bind(u.id, localDay(u), a, c, Date.now()).run();
      }
    }
    out.me = await meOf(env, u);
    out.picks = out.me.packs.daily.picks;
  }
  return json(req, out);
}

async function pairs(req, env){
  await setup(env);
  const r = await env.DB.prepare("SELECT w, l, COUNT(*) AS n, COUNT(DISTINCT cid) AS c FROM votes GROUP BY w, l").all();
  const rows = (r.results || []).map(x => [x.w, x.l, x.n, x.c]);
  return json(req, {pairs: rows, total: rows.reduce((s, x) => s + x[2], 0), updated: new Date().toISOString()}, 200, {"Cache-Control": "public, max-age=300"});
}

/* ---------- packs ---------- */
const credit = (env, uid, card, q) => env.DB.prepare("INSERT INTO owned (uid, card, n) VALUES (?1, ?2, ?3) ON CONFLICT(uid, card) DO UPDATE SET n = n + excluded.n").bind(uid, card, q);
// a debit of a card the account does not hold (or not enough copies) breaks CHECK (n >= 0) and rolls the whole batch back
// (SQLite checks CHECK before it looks for a conflict, so the row is made first with 0 and then lowered)
const debit = (env, uid, card, q) => [
  env.DB.prepare("INSERT OR IGNORE INTO owned (uid, card, n) VALUES (?1, ?2, 0)").bind(uid, card),
  env.DB.prepare("UPDATE owned SET n = n - ?3 WHERE uid = ?1 AND card = ?2").bind(uid, card, q)];

async function openPack(req, env, u){
  const b = await body(req) || {}, kind = String(b.kind || "");
  if (!["starter", "daily", "weekly", "monthly"].includes(kind)) return fail(req, 400, "kind");
  const t = Date.now(), me = await meOf(env, u), st = me.packs[kind];
  if (kind !== "starter" && !u.starter_at) return fail(req, 409, "starter first");
  if (!st.ready) return fail(req, 409, kind === "daily" && !st.opened ? "picks" : "not ready", {me});
  const key = kind === "starter" ? "-" : kind === "daily" ? me.packs.daily.day : String((kind === "weekly" ? u.weekly_at : u.monthly_at) || 0);
  const P = await pool(env);
  const cards = buildPack(kind, P, me.owned);
  if (!cards.length) return fail(req, 500, "empty pack");
  const ids = cards.map(c => c.id);
  const stmts = [env.DB.prepare("INSERT INTO claims (uid, kind, k, ts) VALUES (?1, ?2, ?3, ?4)").bind(u.id, kind, key, t)];
  if (kind === "starter") stmts.push(env.DB.prepare("UPDATE users SET starter_at = ?2 WHERE id = ?1").bind(u.id, t));
  if (kind === "weekly") stmts.push(env.DB.prepare("UPDATE users SET weekly_at = ?2 WHERE id = ?1").bind(u.id, t));
  if (kind === "monthly") stmts.push(env.DB.prepare("UPDATE users SET monthly_at = ?2 WHERE id = ?1").bind(u.id, t));
  stmts.push(env.DB.prepare("INSERT INTO packs (uid, kind, ts, cards) VALUES (?1, ?2, ?3, ?4)").bind(u.id, kind, t, JSON.stringify(ids)));
  const add = {}; ids.forEach(id => { add[id] = (add[id] || 0) + 1; });
  Object.entries(add).forEach(([id, q]) => stmts.push(credit(env, u.id, id, q)));
  try { await env.DB.batch(stmts); }
  catch(e){ if (/UNIQUE|constraint/i.test(String(e && e.message))) return fail(req, 409, "already opened"); throw e; }
  const u2 = await env.DB.prepare("SELECT * FROM users WHERE id = ?1").bind(u.id).first();
  return json(req, {ok: true, kind, cards: ids.map(id => ({id, dupe: (me.owned[id] || 0) > 0})), me: await meOf(env, u2)});
}

/* ---------- trades ---------- */
function items(P, x){   // {cardId: count} -> normalised, or null if invalid
  if (!x || typeof x !== "object" || Array.isArray(x)) return null;
  const out = {}; let k = 0;
  for (const [id0, q0] of Object.entries(x)){
    const id = resolve(P, String(id0)), q = Math.floor(+q0);
    if (!id || !(q >= 1 && q <= MAX_QTY)) return null;
    out[id] = (out[id] || 0) + q; if (++k > MAX_ITEMS) return null;
  }
  return out;
}
const has = (owned, need) => Object.entries(need).every(([id, q]) => (owned[id] || 0) >= q);
const note = s => String(s || "").replace(/[\u0000-\u001f]/g, " ").trim().slice(0, 140);
async function handleOf(env, uid){ const r = await env.DB.prepare("SELECT handle FROM users WHERE id = ?1").bind(uid).first(); return r ? r.handle : null; }
function tradeOut(r, names){
  return {id: r.id, kind: r.kind, status: r.status, created: r.created, updated: r.updated, note: r.note || "",
          from: {id: r.from_uid, handle: names[r.from_uid] || null}, to: r.to_uid ? {id: r.to_uid, handle: names[r.to_uid] || null} : null,
          taker: r.taker_uid ? {id: r.taker_uid, handle: names[r.taker_uid] || null} : null,
          give: JSON.parse(r.give), get: JSON.parse(r.get)};
}
async function names(env, rows){
  const ids = [...new Set(rows.flatMap(r => [r.from_uid, r.to_uid, r.taker_uid]).filter(Boolean))];
  const out = {};
  for (let i = 0; i < ids.length; i += 50){
    const chunk = ids.slice(i, i + 50);
    const r = await env.DB.prepare(`SELECT id, handle FROM users WHERE id IN (${chunk.map((_, j) => "?" + (j + 1)).join(",")})`).bind(...chunk).all();
    (r.results || []).forEach(x => { out[x.id] = x.handle; });
  }
  return out;
}
async function findUser(env, to){
  const s = String(to || "").trim();
  if (/^u[a-f0-9]{16}$/.test(s)) return env.DB.prepare("SELECT * FROM users WHERE id = ?1").bind(s).first();
  if (HANDLE_RE.test(s)) return env.DB.prepare("SELECT * FROM users WHERE handle = ?1 COLLATE NOCASE").bind(s).first();
  return null;
}
async function createOffer(req, env, u){
  const b = await body(req) || {}, P = await pool(env);
  if (!(await bump(env, utcDay(), "t:" + u.id, 100))) return fail(req, 429, "limit");
  const to = await findUser(env, b.to);
  if (!to) return fail(req, 404, "no such user");
  if (to.id === u.id) return fail(req, 400, "that's you");
  const give = items(P, b.give || {}), get = items(P, b.get || {});
  if (!give || !get || (!Object.keys(give).length && !Object.keys(get).length)) return fail(req, 400, "cards");
  if (!Object.keys(give).length || !Object.keys(get).length) return fail(req, 400, "both sides need a card");
  const open = await env.DB.prepare("SELECT COUNT(*) AS n FROM trades WHERE from_uid = ?1 AND status = 'open'").bind(u.id).first();
  if (open && open.n >= MAX_OPEN_OFFERS + MAX_OPEN_LISTINGS) return fail(req, 409, "too many open trades");
  const [mine, theirs] = await Promise.all([ownedOf(env, u.id), ownedOf(env, to.id)]);
  if (!has(mine, give)) return fail(req, 409, "you don't have those cards");
  if (!has(theirs, get)) return fail(req, 409, "they don't have those cards");
  const id = "t" + randHex(8), t = Date.now();
  await env.DB.prepare("INSERT INTO trades (id, kind, from_uid, to_uid, give, get, note, status, created, updated) VALUES (?1, 'offer', ?2, ?3, ?4, ?5, ?6, 'open', ?7, ?7)")
    .bind(id, u.id, to.id, JSON.stringify(give), JSON.stringify(get), note(b.note), t).run();
  const r = await env.DB.prepare("SELECT * FROM trades WHERE id = ?1").bind(id).first();
  return json(req, {ok: true, trade: tradeOut(r, await names(env, [r]))});
}
async function listTrades(req, env, u){
  const [open, hist] = await Promise.all([
    env.DB.prepare("SELECT * FROM trades WHERE status = 'open' AND (to_uid = ?1 OR from_uid = ?1) ORDER BY created DESC LIMIT 100").bind(u.id).all(),
    env.DB.prepare("SELECT * FROM trades WHERE status != 'open' AND (to_uid = ?1 OR from_uid = ?1 OR taker_uid = ?1) ORDER BY updated DESC LIMIT 30").bind(u.id).all()
  ]);
  const rows = (open.results || []).concat(hist.results || []), nm = await names(env, rows);
  const o = (open.results || []).map(r => tradeOut(r, nm));
  return json(req, {ok: true, incoming: o.filter(x => x.kind === "offer" && x.to && x.to.id === u.id), outgoing: o.filter(x => x.from.id === u.id && x.kind === "offer"),
                    listings: o.filter(x => x.kind === "listing" && x.from.id === u.id), history: (hist.results || []).map(r => tradeOut(r, nm))});
}
// the swap itself: one batch, so it all happens or none of it does
async function swap(env, tr, aId, bId){
  const give = JSON.parse(tr.give), get = JSON.parse(tr.get), t = Date.now();
  const st = [env.DB.prepare("INSERT INTO trade_done (id, ts) VALUES (?1, ?2)").bind(tr.id, t)];
  Object.entries(give).forEach(([id, q]) => { st.push(...debit(env, aId, id, q)); st.push(credit(env, bId, id, q)); });
  Object.entries(get).forEach(([id, q]) => { st.push(...debit(env, bId, id, q)); st.push(credit(env, aId, id, q)); });
  st.push(env.DB.prepare("UPDATE trades SET status = 'accepted', updated = ?2, taker_uid = ?3 WHERE id = ?1").bind(tr.id, t, bId));
  st.push(env.DB.prepare("DELETE FROM owned WHERE uid IN (?1, ?2) AND n = 0").bind(aId, bId));
  await env.DB.batch(st);
}
async function actOn(req, env, u, id, act){
  const tr = await env.DB.prepare("SELECT * FROM trades WHERE id = ?1").bind(id).first();
  if (!tr) return fail(req, 404, "no such trade");
  if (tr.status !== "open") return fail(req, 409, "trade is " + tr.status);
  const t = Date.now();
  const setStatus = s => env.DB.prepare("UPDATE trades SET status = ?2, updated = ?3 WHERE id = ?1 AND status = 'open'").bind(id, s, t).run();
  if (act === "cancel"){
    if (tr.from_uid !== u.id) return fail(req, 403, "not yours");
    await setStatus("cancelled");
  } else if (act === "decline"){
    if (tr.kind !== "offer" || tr.to_uid !== u.id) return fail(req, 403, "not yours");
    await setStatus("declined");
  } else if (act === "accept" || act === "take"){
    if (act === "accept" && (tr.kind !== "offer" || tr.to_uid !== u.id)) return fail(req, 403, "not yours");
    if (act === "take" && (tr.kind !== "listing" || tr.from_uid === u.id)) return fail(req, 403, tr.from_uid === u.id ? "that's your listing" : "not a listing");
    try { await swap(env, tr, tr.from_uid, u.id); }
    catch(e){
      const msg = String(e && e.message);
      if (/trade_done|UNIQUE/i.test(msg)) return fail(req, 409, "already done");
      if (/CHECK|constraint/i.test(msg)){
        const [a, b] = await Promise.all([ownedOf(env, tr.from_uid), ownedOf(env, u.id)]);
        const fromOk = has(a, JSON.parse(tr.give)), meOk = has(b, JSON.parse(tr.get));
        if (!fromOk) await setStatus("failed");   // the offer can never go through now
        return fail(req, 409, !fromOk ? "they no longer have those cards" : !meOk ? "you don't have the cards they want" : "cards changed, try again");
      }
      throw e;
    }
  } else return fail(req, 404, "not found");
  const r = await env.DB.prepare("SELECT * FROM trades WHERE id = ?1").bind(id).first();
  const u2 = await env.DB.prepare("SELECT * FROM users WHERE id = ?1").bind(u.id).first();
  return json(req, {ok: true, trade: tradeOut(r, await names(env, [r])), me: await meOf(env, u2)});
}
async function createListing(req, env, u){
  const b = await body(req) || {}, P = await pool(env);
  if (!(await bump(env, utcDay(), "t:" + u.id, 100))) return fail(req, 429, "limit");
  const give = items(P, b.give || {}), want = items(P, b.want || {});
  if (!give || !want || !Object.keys(give).length || !Object.keys(want).length) return fail(req, 400, "both sides need a card");
  const open = await env.DB.prepare("SELECT COUNT(*) AS n FROM trades WHERE from_uid = ?1 AND kind = 'listing' AND status = 'open'").bind(u.id).first();
  if (open && open.n >= MAX_OPEN_LISTINGS) return fail(req, 409, "too many listings");
  if (!has(await ownedOf(env, u.id), give)) return fail(req, 409, "you don't have those cards");
  const id = "t" + randHex(8), t = Date.now();
  await env.DB.prepare("INSERT INTO trades (id, kind, from_uid, give, get, note, status, created, updated) VALUES (?1, 'listing', ?2, ?3, ?4, ?5, 'open', ?6, ?6)")
    .bind(id, u.id, JSON.stringify(give), JSON.stringify(want), note(b.note), t).run();
  const r = await env.DB.prepare("SELECT * FROM trades WHERE id = ?1").bind(id).first();
  return json(req, {ok: true, listing: tradeOut(r, await names(env, [r]))});
}
async function board(req, env, url){
  await setup(env);
  const card = url.searchParams.get("card"), pid = url.searchParams.get("pid"), side = url.searchParams.get("side"), by = url.searchParams.get("by");
  let q = "SELECT * FROM trades WHERE kind = 'listing' AND status = 'open'", args = [];
  if (card && /^[A-Za-z0-9-]{2,64}$/.test(card)){ args.push(`%"${card}"%`); q += side === "give" ? ` AND give LIKE ?${args.length}` : side === "want" ? ` AND get LIKE ?${args.length}` : ` AND (give LIKE ?${args.length} OR get LIKE ?${args.length})`; }
  if (pid && /^c?\d{1,9}$/.test(pid)){ args.push(`%-${pid}"%`); q += side === "give" ? ` AND give LIKE ?${args.length}` : side === "want" ? ` AND get LIKE ?${args.length}` : ` AND (give LIKE ?${args.length} OR get LIKE ?${args.length})`; }
  if (by && /^u[a-f0-9]{16}$/.test(by)){ args.push(by); q += ` AND from_uid = ?${args.length}`; }
  q += " ORDER BY created DESC LIMIT 60";
  const r = await env.DB.prepare(q).bind(...args).all();
  const rows = r.results || [], nm = await names(env, rows);
  return json(req, {ok: true, listings: rows.map(x => tradeOut(x, nm))});
}
async function users(req, env, url, id){
  await setup(env);
  if (id){
    const u = await env.DB.prepare("SELECT id, handle, created FROM users WHERE id = ?1").bind(id).first();
    if (!u) return fail(req, 404, "no such user");
    return json(req, {ok: true, user: u, owned: await ownedOf(env, u.id)});
  }
  const q = String(url.searchParams.get("q") || "").replace(/[^A-Za-z0-9_]/g, "").slice(0, 16);
  if (q.length < 2) return json(req, {ok: true, users: []});
  const r = await env.DB.prepare("SELECT u.id, u.handle, (SELECT COALESCE(SUM(n), 0) FROM owned o WHERE o.uid = u.id) AS cards FROM users u WHERE u.handle LIKE ?1 ESCAPE '\\' ORDER BY length(u.handle) LIMIT 10")
    .bind(q.replace(/_/g, "\\_") + "%").all();
  return json(req, {ok: true, users: r.results || []});
}
async function patchMe(req, env, u){
  const b = await body(req) || {};
  if (b.handle != null){
    const h = String(b.handle).trim();
    if (!HANDLE_RE.test(h)) return fail(req, 400, "handle: 3 to 16 letters, numbers or _");
    try { await env.DB.prepare("UPDATE users SET handle = ?2 WHERE id = ?1").bind(u.id, h).run(); }
    catch(e){ if (/UNIQUE/i.test(String(e && e.message))) return fail(req, 409, "that name is taken"); throw e; }
  }
  if (b.team !== undefined){
    const s = b.team === null ? null : JSON.stringify(b.team);
    if (s && s.length > 4000) return fail(req, 400, "team too big");
    await env.DB.prepare("UPDATE users SET team = ?2 WHERE id = ?1").bind(u.id, s).run();
  }
  const u2 = await env.DB.prepare("SELECT * FROM users WHERE id = ?1").bind(u.id).first();
  return json(req, {ok: true, me: await meOf(env, u2)});
}

/* ---------- router ---------- */
export default {
  async fetch(req, env){
    const url = new URL(req.url), p = url.pathname, m = req.method;
    ORIGINS = env.EXTRA_ORIGINS ? BASE_ORIGINS.concat(String(env.EXTRA_ORIGINS).split(",").map(x => x.trim()).filter(Boolean)) : BASE_ORIGINS;
    try {
      if (m === "OPTIONS") return new Response(null, {status: 204, headers: cors(req)});
      if (p === "/health" || p === "/") return json(req, {ok: true, service: "valcards-votes", accounts: !!env.GOOGLE_CLIENT_ID});
      if (p === "/vote" && m === "POST") return await vote(req, env);
      if (p === "/pairs" && m === "GET") return await pairs(req, env);
      if (p === "/board" && m === "GET") return await board(req, env, url);
      if (p === "/users" && m === "GET") return await users(req, env, url, null);
      let mm = /^\/users\/(u[a-f0-9]{16})$/.exec(p);
      if (mm && m === "GET") return await users(req, env, url, mm[1]);
      if (m !== "GET" && !ORIGINS.includes(req.headers.get("Origin") || "")) return fail(req, 403, "origin");
      await setup(env);
      if (p === "/auth/google" && m === "POST"){
        if (!env.GOOGLE_CLIENT_ID) return fail(req, 503, "sign-in not set up");
        const b = await body(req) || {};
        let claims; try { claims = await verifyGoogle(b.credential, env.GOOGLE_CLIENT_ID); } catch(e){ return fail(req, 401, "google: " + e.message); }
        if (!(await bump(env, utcDay(), "s:" + claims.sub, 50))) return fail(req, 429, "limit");
        const {u, token} = await signIn(env, "g:" + claims.sub, claims.given_name || claims.name || "", b.tz);
        return json(req, {ok: true, token, me: await meOf(env, u)});
      }
      if (p === "/auth/dev" && m === "POST" && env.DEV_LOGIN === "1"){   // local tests only; never set in production
        const b = await body(req) || {}, n = String(b.name || "tester").replace(/[^A-Za-z0-9_]/g, "").slice(0, 12) || "tester";
        const {u, token} = await signIn(env, "dev:" + n, n, b.tz);
        if (b.clock && env.DEV_LOGIN === "1") await env.DB.prepare("UPDATE users SET weekly_at = ?2, monthly_at = ?3 WHERE id = ?1").bind(u.id, b.clock.weekly_at ?? u.weekly_at, b.clock.monthly_at ?? u.monthly_at).run();
        const u2 = await env.DB.prepare("SELECT * FROM users WHERE id = ?1").bind(u.id).first();
        return json(req, {ok: true, token, me: await meOf(env, u2)});
      }
      const u = await authUser(req, env);
      if (!u) return fail(req, 401, "sign in");
      if (p === "/auth/logout" && m === "POST"){ await env.DB.prepare("DELETE FROM sessions WHERE th = ?1").bind(u._th).run(); return json(req, {ok: true}); }
      if (p === "/me" && m === "GET") return json(req, {ok: true, me: await meOf(env, u)});
      if (p === "/me" && m === "PATCH") return await patchMe(req, env, u);
      if (p === "/packs/open" && m === "POST") return await openPack(req, env, u);
      if (p === "/trades" && m === "POST") return await createOffer(req, env, u);
      if (p === "/trades" && m === "GET") return await listTrades(req, env, u);
      if (p === "/board" && m === "POST") return await createListing(req, env, u);
      mm = /^\/(trades|board)\/(t[a-f0-9]{16})\/(accept|decline|cancel|take)$/.exec(p);
      if (mm && m === "POST") return await actOn(req, env, u, mm[2], mm[3]);
      return fail(req, 404, "not found");
    } catch(e){
      return fail(req, 500, "server");
    }
  }
};
