import re,sys
md=open(__import__('os').path.join(__import__('os').path.dirname(__file__),'banner_changes.md')).read()
pairs=re.findall(r'Before[^\n]*:\n\n```\n(.*?)\n```\n\nAfter:\n\n```\n(.*?)\n```',md,re.S)
assert len(pairs)==7,len(pairs)
p=sys.argv[1]; t=open(p).read()
for b,a in pairs:
    n=t.count(b); assert n==1,(n,b[:80]); t=t.replace(b,a)
open(p,'w').write(t); print('banner applied')
