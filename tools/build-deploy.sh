#!/usr/bin/env bash
# Builds the studio site into dist/ ready to upload (Cloudflare Pages or Vercel).
# Usage: ORIGIN=https://yourdomain.com tools/build-deploy.sh
set -euo pipefail
: "${ORIGIN:?Set ORIGIN, e.g. ORIGIN=https://yourdomain.com}"
case "$ORIGIN" in https://*) ;; *) echo "ORIGIN must start with https://" >&2; exit 1;; esac
ORIGIN="${ORIGIN%/}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/dist"
mkdir -p "$OUT"
# Copy the site, leaving out internal pages and templates.
(cd "$ROOT/showcase" && find . -type f ! -name golive.html ! -name llms.template.txt -print0 |
  while IFS= read -r -d '' f; do mkdir -p "$OUT/$(dirname "$f")"; cp "$f" "$OUT/$f"; done)
cp "$ROOT/templates/deploy/_headers" "$ROOT/templates/deploy/vercel.json" "$ROOT/templates/deploy/robots.txt" "$ROOT/templates/deploy/sitemap.xml" "$OUT/"
# Fill {{ORIGIN}} in every text file.
grep -rlF '{{ORIGIN}}' "$OUT" | while IFS= read -r f; do
  sed -i "s#{{ORIGIN}}#${ORIGIN//&/\\&}#g" "$f"
done
if grep -rqF '{{ORIGIN}}' "$OUT"; then echo "Unfilled {{ORIGIN}} left in dist/" >&2; exit 1; fi
echo "Built $OUT for $ORIGIN"
