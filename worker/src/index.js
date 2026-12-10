// valcards-votes: stores the site's daily "who's better" picks and serves the totals for the nightly rating build.
// POST /vote  {w, l, pos, cid, day, v}  (w beat l; both player ids, same role)
// GET  /pairs -> {pairs: [[w, l, votes, voters], ...], total, updated}
// GET  /health
const ORIGINS = ["https://valcards.app", "https://www.valcards.app", "https://omofkmg.github.io", "http://localhost:8765", "http://127.0.0.1:8765"];
const POS = new Set(["DUEL", "INIT", "CTRL", "SENTI", "FLEX"]);
const PER_DEVICE_DAY = 20, PER_NETWORK_DAY = 60;
const SCHEMA = [
  "CREATE TABLE IF NOT EXISTS votes (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, day TEXT NOT NULL, cid TEXT NOT NULL, iph TEXT NOT NULL, w TEXT NOT NULL, l TEXT NOT NULL, pos TEXT NOT NULL, v TEXT)",
  "CREATE UNIQUE INDEX IF NOT EXISTS votes_once ON votes(day, cid, w, l)",
  "CREATE TABLE IF NOT EXISTS limits (day TEXT NOT NULL, k TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (day, k))"
];
let ready = null;
const setup = env => ready || (ready = env.DB.batch(SCHEMA.map(q => env.DB.prepare(q))).catch(e => { ready = null; throw e; }));

function cors(req){
  const o = req.headers.get("Origin") || "";
  return {"Access-Control-Allow-Origin": ORIGINS.includes(o) ? o : ORIGINS[0], "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
          "Access-Control-Allow-Headers": "content-type", "Access-Control-Max-Age": "86400", "Vary": "Origin"};
}
const json = (req, body, status = 200, extra = {}) => new Response(JSON.stringify(body), {status, headers: {"content-type": "application/json", ...cors(req), ...extra}});

async function sha256(s){
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("").slice(0, 32);
}
async function bump(env, day, k, max){
  const r = await env.DB.prepare("INSERT INTO limits (day, k, n) VALUES (?1, ?2, 1) ON CONFLICT(day, k) DO UPDATE SET n = n + 1 RETURNING n").bind(day, k).first();
  return r && r.n <= max;
}

async function vote(req, env){
  const o = req.headers.get("Origin") || "";
  if (!ORIGINS.includes(o)) return json(req, {ok: false, error: "origin"}, 403);
  let b; try { b = await req.json(); } catch(e){ return json(req, {ok: false, error: "json"}, 400); }
  const w = String(b.w || ""), l = String(b.l || ""), pos = String(b.pos || ""), cid = String(b.cid || ""), v = String(b.v || "").slice(0, 32);
  if (!/^\d{1,9}$/.test(w) || !/^\d{1,9}$/.test(l) || w === l || !POS.has(pos) || !/^[A-Za-z0-9-]{8,64}$/.test(cid))
    return json(req, {ok: false, error: "bad vote"}, 400);
  await setup(env);
  const day = new Date().toISOString().slice(0, 10);   // limits run on UTC days
  const ip = req.headers.get("CF-Connecting-IP") || "0";
  const iph = await sha256((env.SALT || "valcards-v1") + "|" + day + "|" + ip);   // never stored raw; the salt changes daily with the day
  if (!(await bump(env, day, "d:" + cid, PER_DEVICE_DAY)) || !(await bump(env, day, "n:" + iph, PER_NETWORK_DAY)))
    return json(req, {ok: false, error: "limit"}, 429);
  const r = await env.DB.prepare("INSERT OR IGNORE INTO votes (ts, day, cid, iph, w, l, pos, v) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)")
    .bind(Date.now(), day, cid, iph, w, l, pos, v).run();
  return json(req, {ok: true, counted: !!(r.meta && r.meta.changes)});
}

async function pairs(req, env){
  await setup(env);
  const r = await env.DB.prepare("SELECT w, l, COUNT(*) AS n, COUNT(DISTINCT cid) AS c FROM votes GROUP BY w, l").all();
  const rows = (r.results || []).map(x => [x.w, x.l, x.n, x.c]);
  return json(req, {pairs: rows, total: rows.reduce((s, x) => s + x[2], 0), updated: new Date().toISOString()}, 200, {"Cache-Control": "public, max-age=300"});
}

export default {
  async fetch(req, env){
    const u = new URL(req.url);
    try {
      if (req.method === "OPTIONS") return new Response(null, {status: 204, headers: cors(req)});
      if (u.pathname === "/vote" && req.method === "POST") return await vote(req, env);
      if (u.pathname === "/pairs" && req.method === "GET") return await pairs(req, env);
      if (u.pathname === "/health" || u.pathname === "/") return json(req, {ok: true, service: "valcards-votes"});
      return json(req, {ok: false, error: "not found"}, 404);
    } catch(e){
      return json(req, {ok: false, error: "server"}, 500);
    }
  }
};
