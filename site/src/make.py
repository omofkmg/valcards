"""Joins the page's source files into site/template.html:  python3 site/src/make.py
  page.html      the markup; {{css}}, {{app}} and {{packfx}} mark where the rest goes
  css/*.css      one stylesheet, joined in name order
  js/NN-*.js     one private function, joined in name order (01 opens it, 13 closes it), so a single file does not parse alone
  js/packfx.js   the pack opening, a script of its own
  pages/         privacy.html, terms.html and 404.html, written to the top folder in the same look
With node and esbuild at hand the result is minified, otherwise it is only joined (it works the same, just bigger).
Then run site/build.py, which puts the card data in and writes index.html."""
import glob, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "..", "template.html")
rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()
css = "".join(rd(f) for f in sorted(glob.glob(os.path.join(HERE, "css", "*.css"))))
app = "".join(rd(f) for f in sorted(glob.glob(os.path.join(HERE, "js", "[0-9]*.js")))); fx = rd("js", "packfx.js"); page = rd("page.html")
assert "</style" not in css and "</script" not in app + fx
assert "@media (prefers-reduced-motion" not in css.replace("  ", " "), "use html[data-motion], set in the head of page.html, not the media query"
# one type scale, one set of colours: a size or a colour that is not on the list stops the build (the cards and the pack art have their own)
SIZES = {13, 14, 15, 16, 18, 20, 22, 26, 30, 40, 48, 54, 72, 96}
def check_theme():
    bad = []
    for f in sorted(glob.glob(os.path.join(HERE, "css", "*.css"))) + [os.path.join(HERE, "pages", "pages.css")]:
        name = os.path.basename(f)
        if name.startswith(("02-", "06-")): continue
        for n, line in enumerate(rd(f).split("\n"), 1):
            code = re.sub(r"/\*.*?\*/|url\([^)]*\)", "", line)
            for m in re.finditer(r"font(?:-size)?:([^;}]+)", code):
                for x in re.findall(r"(?<![\w.(-])(\d+(?:\.\d+)?)px(?=[/ ;}]|$)", m.group(1)):
                    if float(x) not in SIZES: bad.append("%s:%d text size %spx" % (name, n, x))
            if re.search(r"border-radius:(?!0|50%)", code): bad.append("%s:%d rounded corner" % (name, n))
            if not name.startswith("01-"):
                for x in re.findall(r"color:(#[0-9a-fA-F]{3,8})\b", re.sub(r"background-color:", "bg:", code)):
                    if x.lower() not in OWN: bad.append("%s:%d text colour %s" % (name, n, x))
    if bad: sys.exit("not in the theme (see css/01-tokens.css):\n  " + "\n  ".join(bad))
OWN = {"#fff", "#231603", "#062016", "#060606", "#2a1d08", "#202124", "#7ff0c2", "#f0cf6a", "#cfd6de", "#d59a6c", "#e2bd5c", "#9d8cff"}      # white on red, card kinds, medals, trophies, Google's G
check_theme()
ES = os.environ.get("ESBUILD") or next((p for p in (shutil.which("esbuild"), "/home/claude/audit/node_modules/esbuild/bin/esbuild") if p and os.path.exists(p)), None)
def small(code, kind):
    if kind == "css": code = touch_safe(re.sub(r"/\*.*?\*/", "", code, flags=re.S))
    if not ES or "--plain" in sys.argv: return code
    r = subprocess.run([ES, "--loader=" + kind, "--minify", "--charset=utf8", "--log-level=warning"] + (["--target=es2020"] if kind == "js" else []), input=code, capture_output=True, text=True, encoding="utf-8")
    if r.returncode or r.stderr.strip(): sys.exit("esbuild (%s):\n%s" % (kind, r.stderr[-3000:]))
    return r.stdout.strip()
def split_top(s, sep=","):
    out, d, cur = [], 0, ""
    for ch in s:
        d += ch in "([" ; d -= ch in ")]"
        if ch == sep and not d: out.append(cur); cur = ""
        else: cur += ch
    return out + [cur]
def touch_safe(css, guarded=False):
    """A tap leaves :hover on a touch screen until the next tap, and the button looks pressed. So every :hover rule goes into @media (hover:hover)."""
    out, i, n = [], 0, len(css)
    while i < n:
        j = i
        while j < n and css[j] not in "{;}": j += 1
        if j >= n or css[j] != "{": out.append(css[i:j + 1]); i = j + 1; continue
        k, d = j + 1, 1
        while d: d += (css[k] == "{") - (css[k] == "}"); k += 1
        pre, body = css[i:j].strip(), css[j + 1:k - 1]; i = k
        if pre.startswith("@"):
            nested = pre.startswith(("@media", "@supports", "@container", "@layer"))
            out.append(pre + "{" + (touch_safe(body, guarded or "hover:hover" in pre.replace(" ", "")) if nested else body) + "}"); continue
        if guarded or ":hover" not in pre: out.append(pre + "{" + body + "}"); continue
        sels = []
        for s in split_top(pre):          # :is(:hover,:focus-visible) is two selectors here
            m = re.search(r":is\(([^()]*:hover[^()]*)\)", s)
            sels += [s[:m.start()] + x.strip() + s[m.end():] for x in m.group(1).split(",")] if m else [s]
        calm = [s.strip() for s in sels if ":hover" not in s]; hov = [s.strip() for s in sels if ":hover" in s]
        if calm: out.append(",".join(calm) + "{" + body + "}")
        out.append("@media (hover:hover){" + ",".join(hov) + "{" + body + "}}")
    return "".join(out)
def squeeze(h):
    """comments and line indents out of the markup (nothing in it depends on them)"""
    h = re.sub(r"<!--.*?-->", "", h, flags=re.S); keep = re.split(r"(<pre.*?</pre>)", h, flags=re.S)
    return "".join(k if k.startswith("<pre") else re.sub(r"\n\s+", "\n", k) for k in keep)
if ES and "--plain" not in sys.argv: page = squeeze(page)
for mark, code, kind in (("{{css}}", css, "css"), ("{{app}}", app, "js"), ("{{packfx}}", fx, "js")):
    assert page.count(mark) == 1, mark
    page = page.replace(mark, small(code, kind) + "\n")
open(OUT, "w", encoding="utf-8").write(page)
print("template.html %d bytes (css %d, scripts %d before)%s" % (len(page.encode()), len(css.encode()), len((app + fx).encode()), "" if ES else ", not minified: esbuild not found"))
# ---- the small pages, in the same colours, type and background
pcss = small(rd("css", "01-tokens.css") + rd("pages", "pages.css"), "css"); shell = rd("pages", "shell.html"); ROOT = os.path.join(HERE, "..", "..")
for name, title, kind, about in (("privacy", "Privacy", "doc", "What valcards.app keeps about you, and why."), ("terms", "Terms", "doc", "The rules of valcards.app, a free VALORANT card fan project."), ("404", "Page not found", "lost", "This page does not exist.")):
    h = shell
    for k, v in (("css", pcss), ("title", title), ("kind", kind), ("about", about), ("robots", '<meta name="robots" content="noindex">\n' if name == "404" else ""), ("body", rd("pages", name + ".html").strip()),
                 ("cur-privacy", ' aria-current="page"' if name == "privacy" else ""), ("cur-terms", ' aria-current="page"' if name == "terms" else "")): h = h.replace("{{%s}}" % k, v)
    assert "{{" not in h, name
    open(os.path.join(ROOT, name + ".html"), "w", encoding="utf-8").write(h)
print("privacy.html, terms.html, 404.html: %d bytes each or less" % max(os.path.getsize(os.path.join(ROOT, n + ".html")) for n in ("privacy", "terms", "404")))
