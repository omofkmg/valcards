"""Apply a designer's CHANGES.md (Before/After fenced blocks, each Before occurring exactly once) to a built template."""
import os, re, sys
md_path, target = sys.argv[1], sys.argv[2]
md = open(md_path, encoding="utf-8").read()
pairs = re.findall(r'Before[^\n]*:\n\n```[a-z]*\n(.*?)\n```\n\nAfter:\n\n```[a-z]*\n(.*?)\n```', md, re.S)
t = open(target, encoding="utf-8").read()
for b, a in pairs:
    n = t.count(b)
    assert n == 1, (os.path.basename(md_path), n, b[:100])
    t = t.replace(b, a)
open(target, "w", encoding="utf-8").write(t)
print(os.path.basename(md_path), "applied:", len(pairs), "changes")
