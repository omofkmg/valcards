"""Builds index.html (repo root) from site/template.html plus pipeline/live.json.
Data is read at build time; nothing is hand-edited. Re-run after the JSON changes."""
import base64, json, os, re, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.environ.get('VALCARDS_DATA') or os.path.join(HERE, '..', 'pipeline') + os.sep
OUT = os.environ.get('VALCARDS_OUT') or os.path.join(HERE, '..', 'index.html')

data = json.load(open(R + 'live.json', encoding='utf-8'))
VOTE_URL = os.environ.get('VALCARDS_VOTE_URL', '')
GOOGLE_CLIENT_ID = os.environ.get('VALCARDS_GOOGLE_CLIENT_ID', '')
try: GOOGLE_CLIENT_ID = GOOGLE_CLIENT_ID or open(os.path.join(HERE, 'google_client_id.txt')).read().strip()
except OSError: pass
try: VOTE_URL = VOTE_URL or open(os.path.join(HERE, 'vote_url.txt')).read().strip()
except OSError: pass
flags = json.load(open(R + 'flags.json', encoding='utf-8'))
tpl = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()

# flags: one CSS class per country, embedded once
css, codes = [], []
for code, uri in sorted(flags.items()):
    code = code.lower()
    if not re.fullmatch(r'[a-z0-9-]+', code) or not uri.startswith('data:image/svg+xml'):
        continue
    head, body = uri.split(',', 1)
    raw = base64.b64decode(body) if ';base64' in head else urllib.parse.unquote(body).encode('utf-8')
    raw = re.sub(rb'>\s+<', b'><', raw.strip())
    css.append('.fl-%s{background-image:url(data:image/svg+xml;base64,%s)}' % (code, base64.b64encode(raw).decode()))
    codes.append(code)

js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
for ph in ('/*__LIVE__*/', '/*__FLAGS_CSS__*/', '/*__FLAG_CODES__*/', '/*__VOTE_URL__*/'):
    assert tpl.count(ph) == 1, ph
out = (tpl.replace('/*__FLAGS_CSS__*/', '\n'.join(css))
          .replace('/*__FLAG_CODES__*/', json.dumps(codes))
          .replace('/*__VOTE_URL__*/', json.dumps(VOTE_URL))
          .replace('/*__GOOGLE_CLIENT_ID__*/""', json.dumps(GOOGLE_CLIENT_ID))
          .replace('/*__LIVE__*/', js))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, 'w', encoding='utf-8').write(out)
nats = {(c.get('nat') or '').lower() for c in data['cards'] if c.get('nat')}
print('ok %d bytes, %d cards, %d coaches, %d teams, %d events, %d flags, nat codes without a flag: %s'
      % (len(out.encode()), len(data['cards']), len(data['coaches']), len(data['teams']), len(data['events']), len(codes), sorted(nats - set(codes)) or 'none'))
print('vote url:', VOTE_URL or '(none yet)')

# pool.json: the card list the accounts Worker draws packs from (kept in step with index.html)
def _pc(c):
    d = {"id": c["id"], "pid": str(c.get("pid") or ""), "k": c.get("kind") or "season", "t": c.get("tier") or "", "o": c.get("ovr") or 0, "pos": c.get("pos") or ""}
    if c.get("team") == "FA": d["fa"] = 1
    if c.get("provisional"): d["pv"] = 1
    if (c.get("kind") == "season") and not c.get("unrated") and c.get("attrs"): d["r"] = 1
    return d
pool = {"v": data.get("updated") or data.get("as_of") or "", "cards": [_pc(c) for c in data["cards"]],
        "coaches": [{"id": c["id"], "k": "coach"} for c in data.get("coaches", [])], "alias": data.get("alias", {})}
open(os.path.join(os.path.dirname(OUT), 'pool.json'), 'w', encoding='utf-8').write(json.dumps(pool, separators=(",", ":")))
print('pool.json', len(pool["cards"]), 'cards', len(pool["coaches"]), 'coaches')
