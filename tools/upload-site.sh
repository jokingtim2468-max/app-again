#!/usr/bin/env bash
# Upload dist/ into the Worker's KV as site:/<path> (base64). Run after tools/build-deploy.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 - <<'PY'
import os,base64,json
out=[]
for root,_,files in os.walk('dist'):
  for f in files:
    p=os.path.join(root,f); k='site:'+p[4:]
    if f in ('_headers','vercel.json'): continue
    out.append({"key":k,"value":base64.b64encode(open(p,'rb').read()).decode(),"base64":True})
json.dump(out,open('/tmp/site-kv.json','w'))
print(len(out),'files')
PY
cd api && npx -y wrangler@4 kv bulk put /tmp/site-kv.json --binding DB --remote
