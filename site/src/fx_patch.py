"""FX layer build step (runs last, on the fully patched template):  python3 fx_patch.py template.html

1. Motion setting. The page no longer asks the device directly whether to animate. A tiny script in <head> sets
   html[data-motion="full" | "reduced"]: the device's reduced-motion preference is the default and the person's own
   choice on the site (localStorage "vctcards.motion") wins. Every existing
       @media (prefers-reduced-motion: reduce | no-preference) { ... }
   block is rewritten to the same rules scoped to that attribute (zero added specificity, via :where), and the two
   scripts that read the media query read window.__motionMQ instead.
2. Inlines fx.css (after the base styles) and fx.js (after the base scripts).
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
path = sys.argv[1]
s = open(path, encoding="utf-8").read()


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:100])
    s = s.replace(a, b)


# ---------------------------------------------------------------- 1a. head bootstrap (before first paint)
BOOT = '''<script>/* Motion setting: the device's reduced-motion preference is the default; the person's own choice on this site wins. */
(function(){var d=document.documentElement,v=null;try{v=localStorage.getItem("vctcards.motion")}catch(e){}
var os=!!(window.matchMedia&&window.matchMedia("(prefers-reduced-motion: reduce)").matches),mine=v==="full"||v==="reduced";
d.setAttribute("data-motion",mine?v:(os?"reduced":"full"));d.setAttribute("data-motion-by",mine?"you":"device");d.setAttribute("data-motion-os",os?"reduced":"full");
window.__motionMQ={get matches(){return d.getAttribute("data-motion")==="reduced"},addEventListener:function(){},removeEventListener:function(){},addListener:function(){},removeListener:function(){}};
/* fx-hold keeps the intro on its first frame until the display fonts are in (fx.js lifts it; this timer is the safety net) */
if(d.getAttribute("data-motion")==="full"){d.className+=" fx-hold";setTimeout(function(){d.classList.remove("fx-hold")},1500)}})();</script>
'''
VP = '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
rep(VP, VP + BOOT)


# after the font stylesheet: the intro starts when the two display faces are in (or after 700 ms, whichever is first)
FONTS = '</style><!-- fonts -->\n'
GO = '''<script>(function(){var d=document.documentElement;if(!/\\bfx-hold\\b/.test(d.className))return;
function go(){d.classList.remove("fx-hold")}
try{Promise.all([document.fonts.load('900 48px "Big Shoulders Display"'),document.fonts.load('700 16px "Sofia Sans Condensed"')]).then(go,go)}catch(e){go()}
setTimeout(go,700)})();</script>
'''
rep(FONTS, FONTS + GO)

# photos decode off the main thread, so a batch of them arriving does not stall the card animations
rep('<img alt="" draggable="false"${url ? ` src="${esc(url)}"` : ""}>', '<img alt="" draggable="false" decoding="async"${url ? ` src="${esc(url)}"` : ""}>')

# ---------------------------------------------------------------- 1b. CSS: media blocks -> attribute scope
def match_brace(t, j):
    """index of the } that closes the { at t[j]"""
    d = 0
    for k in range(j, len(t)):
        c = t[k]
        if c == "{": d += 1
        elif c == "}":
            d -= 1
            if d == 0: return k
    raise ValueError("unbalanced")


def split_top(t, sep=","):
    out, d, cur = [], 0, ""
    for c in t:
        if c in "([": d += 1
        elif c in ")]": d -= 1
        if c == sep and d == 0: out.append(cur); cur = ""
        else: cur += c
    out.append(cur)
    return out


def scope(prelude, mode):
    sels = []
    for sel in split_top(prelude):
        sel = sel.strip()
        if not sel: continue
        m = re.match(r"(html|:root)(?![\w-])", sel)
        if m: sels.append('%s:where([data-motion="%s"])%s' % (m.group(1), mode, sel[m.end():]))
        else: sels.append(':where(:root[data-motion="%s"]) %s' % (mode, sel))
    return ",".join(sels)


count = {"rules": 0}


def transform(body, mode):
    out, i, n = [], 0, len(body)
    ws = re.compile(r"\s+")
    while i < n:
        m = ws.match(body, i)
        if m: out.append(m.group(0)); i = m.end(); continue
        if body.startswith("/*", i):
            j = body.index("*/", i) + 2; out.append(body[i:j]); i = j; continue
        j = body.index("{", i); k = match_brace(body, j)
        prelude, inner = body[i:j], body[j + 1:k]
        if prelude.lstrip().startswith("@"):
            name = re.match(r"\s*(@[\w-]+)", prelude).group(1)
            if name in ("@supports", "@media", "@container", "@layer"): out.append(prelude + "{" + transform(inner, mode) + "}")
            else: out.append(body[i:k + 1])     # @keyframes and the like: nothing to scope
        else:
            assert "/*" not in prelude, prelude
            out.append(scope(prelude, mode) + "{" + inner + "}"); count["rules"] += 1
        i = k + 1
    return "".join(out)


MQ = re.compile(r"@media\s*\(\s*prefers-reduced-motion\s*:\s*(reduce|no-preference)\s*\)\s*\{")
blocks = 0
while True:
    m = MQ.search(s)
    if not m: break
    j = m.end() - 1; k = match_brace(s, j)
    mode = "reduced" if m.group(1) == "reduce" else "full"
    s = s[:m.start()] + "/* motion: %s */" % mode + transform(s[j + 1:k], mode) + s[k + 1:]
    blocks += 1
assert blocks >= 12, blocks

# ---------------------------------------------------------------- 1c. scripts read the site setting
rep('const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");',
    'const reduce = window.__motionMQ || window.matchMedia("(prefers-reduced-motion: reduce)");')
rep('var mq = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;',
    'var mq = window.__motionMQ || (window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null);')
assert not MQ.search(s) and "@media (prefers-reduced-motion" not in s      # no CSS is left asking the device directly

# ---------------------------------------------------------------- 2. inline the FX layer
css = open(os.path.join(HERE, "fx.css"), encoding="utf-8").read()
js = open(os.path.join(HERE, "fx.js"), encoding="utf-8").read()
assert "</style" not in css and "</script" not in js
assert "prefers-reduced-motion" not in css, "fx.css must use html[data-motion], not the media query"
rep("</head>", '<style id="fx-css">\n' + css + "\n</style>\n</head>")
# fx.js goes INSIDE the page script (which is one private function), just before its first render(), so it can wrap
# render(), toast() and openCard() by name. It sits in a try block: if it fails at run time the page still renders.
ANCHOR = "\nreadHash(); renderFilters(); render();\n})();\n</script>"
rep(ANCHOR, "\n/* ==== FX layer (fx.js) ==== */\ntry {\n" + js + "\n} catch (e) { try { console.warn(\"fx\", e); } catch (_) {} }" + ANCHOR)

# a syntax error in fx.js would stop the whole page script, so the build checks it with node
import subprocess, tempfile, shutil
if shutil.which("node"):
    a = s.index("<script>\nconst LIVE = JSON.parse("); b = s.index("</script>", a)
    code = s[a + len("<script>"):b]
    for ph, val in (("/*__VOTE_URL__*/;", '"";'),):     # the placeholder that stands alone as a value
        code = code.replace(ph, val)
    import re as _re
    assert not _re.search(r"=\s*/\*__\w+__\*/\s*;", code), "unknown placeholder in the page script"
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f: f.write(code)
    r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
    os.unlink(f.name)
    assert r.returncode == 0, "page script does not parse with fx.js inside:\n" + r.stderr[-1500:]
else:
    print("warning: node not found, page script syntax not checked")

open(path, "w", encoding="utf-8").write(s)
print("fx layer applied: %d motion blocks (%d rules) rescoped, fx.css %d bytes, fx.js %d bytes" % (blocks, count["rules"], len(css), len(js)))
