"""Shrink showcase/work under the artifact's 512-file limit.
Moves each site's vendor/, service-game.js and fonts/ into showcase/shared/ (one copy per
content hash) and rewrites the html/css paths; merges img/CREDITS.md into shared/CREDITS.md.
Run from the repo root after copying examples/* into showcase/work/."""
import os, hashlib, re, shutil, glob
os.chdir('showcase'); os.makedirs('shared', exist_ok=True)
h = lambda p: hashlib.md5(open(p, 'rb').read()).hexdigest()[:10]
def share(p):
    b, e = os.path.splitext(os.path.basename(p)); dst = f'shared/{b}-{h(p)}{e}'
    if not os.path.exists(dst): shutil.copy(p, dst)
    os.remove(p); return dst
credits = ['# Photo credits for every example site']
for site in sorted(os.listdir('work')):
    d = f'work/{site}'; rep = {}
    for p in glob.glob(d+'/vendor/*')+glob.glob(d+'/service-game.js')+glob.glob(d+'/fonts/*.woff2')+glob.glob(d+'/fonts/*.txt'):
        rep[os.path.relpath(p, d)] = '../../' + share(p)
    c = f'{d}/img/CREDITS.md'
    if os.path.exists(c): credits += ['', f'## {site}', open(c).read()]; os.remove(c)
    for f in glob.glob(d+'/*.html')+glob.glob(d+'/*.css')+glob.glob(d+'/*.js'):
        t = o = open(f).read()
        for k, v in rep.items(): t = re.sub(r'(?<=["(\'])'+re.escape(k)+r'(?=["\')?#])', v, t)
        t = t.replace('img/CREDITS.md', '../../shared/CREDITS.md')
        if t != o: open(f, 'w').write(t)
    for sub in ('vendor', 'fonts'):
        if os.path.isdir(f'{d}/{sub}') and not os.listdir(f'{d}/{sub}'): os.rmdir(f'{d}/{sub}')
open('shared/CREDITS.md', 'w').write('\n'.join(credits) + '\n') if len(credits) > 1 else None
print(sum(len(fs) for _, _, fs in os.walk('.')), 'files (limit 512)')
