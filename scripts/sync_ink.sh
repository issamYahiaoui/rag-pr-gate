#!/usr/bin/env bash
# Download the shared black and white design system into the web app, unchanged.
# The stylesheet and fonts are bundled from web/styles/ink; ink.js is served as a static file.
set -euo pipefail
BASE=https://raw.githubusercontent.com/issamYahiaoui/agent-stack/main/site
WEB="$(cd "$(dirname "$0")/../web" && pwd)"
mkdir -p "$WEB/styles/ink/fonts" "$WEB/public/ink"
curl -fsSL -o "$WEB/styles/ink/ink.css" "$BASE/ink.css"
curl -fsSL -o "$WEB/public/ink/ink.js" "$BASE/ink.js"
for font in OFL.txt dm-sans-400.woff2 dm-sans-500.woff2 jetbrains-mono-400.woff2 outfit-500.woff2 outfit-600.woff2; do
  curl -fsSL -o "$WEB/styles/ink/fonts/$font" "$BASE/fonts/$font"
done
echo "ink design system synced into $WEB"
