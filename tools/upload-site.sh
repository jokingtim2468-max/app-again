#!/usr/bin/env bash
# Upload ONLY changed site files from dist/ into the Worker's KV (keys site:/<path>).
# Compares SHA-256 of each file with the manifest stored in KV (key "sitemanifest"),
# uploads new/changed files, deletes keys for files that no longer exist, then saves the new manifest.
# Usage: tools/upload-site.sh [--dry-run]
set -euo pipefail
export WRANGLER_HIDE_BANNER=true WRANGLER_SEND_METRICS=false
export CLOUDFLARE_API_TOKEN="${CLOUDFLARE_API_TOKEN:-proxy-injected}" CLOUDFLARE_ACCOUNT_ID="${CLOUDFLARE_ACCOUNT_ID:-344863f714cd35e33cf409266342f2f3}"
cd "$(dirname "$0")/.."
DRY="${1:-}"
WORK="$(mktemp -d)"
cd api
npx -y wrangler@4 kv key get sitemanifest --binding DB --remote > "$WORK/old.json" 2>/dev/null || echo '{}' > "$WORK/old.json"
cd ..
python3 - "$WORK" "$DRY" <<'PY'
import os,sys,json,base64,hashlib
work,dry=sys.argv[1],sys.argv[2]
raw=open(f'{work}/old.json').read()
try: old=json.loads(raw[raw.index('{'):raw.rindex('}')+1])
except Exception: old=None
if not isinstance(old,dict) or not old:
  sys.exit('Could not read the uploaded-files list from KV; refusing to re-upload everything. Fix it or seed the manifest first.')
new={};put=[]
for root,_,files in os.walk('dist'):
  for f in files:
    if f in ('_headers','vercel.json'): continue
    p=os.path.join(root,f); k='site:'+p[4:]; b=open(p,'rb').read()
    h=hashlib.sha256(b).hexdigest(); new[k]=h
    if old.get(k)!=h: put.append({"key":k,"value":base64.b64encode(b).decode(),"base64":True})
gone=[k for k in old if k not in new]
print(f"changed/new: {len(put)}  removed: {len(gone)}  unchanged: {len(new)-len(put)}")
for x in put: print('  +',x['key'])
for k in gone: print('  -',k)
json.dump(put,open(f'{work}/put.json','w')); json.dump(gone,open(f'{work}/del.json','w')); json.dump(new,open(f'{work}/new.json','w'))
open(f"{work}/n","w").write(f"{len(put)} {len(gone)}\n")
PY
read NPUT NDEL < "$WORK/n"
if [ "$DRY" = "--dry-run" ]; then rm -rf "$WORK"; exit 0; fi
cd api
if [ "$NPUT" -gt 0 ]; then npx -y wrangler@4 kv bulk put "$WORK/put.json" --binding DB --remote; fi
if [ "$NDEL" -gt 0 ]; then npx -y wrangler@4 kv bulk delete "$WORK/del.json" --binding DB --remote --force; fi
if [ "$NPUT" -gt 0 ] || [ "$NDEL" -gt 0 ]; then
  npx -y wrangler@4 kv key put sitemanifest --path "$WORK/new.json" --binding DB --remote
fi
rm -rf "$WORK"
echo "done"
