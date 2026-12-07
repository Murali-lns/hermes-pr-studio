#!/usr/bin/env bash
# Build the harness bundle, start the synthetic server, drive it with Playwright, stop the server.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
HERMES="${HERMES:-$HOME/.hermes/hermes-agent}"
PORT="${PORT:-8791}"
W="$(mktemp -d)"; mkdir -p "$HERE/out"
cp "$HERE"/{server.py,sdk.jsx,main.jsx,index.html,av.svg} "$W/"
sed "s#'@hermes/plugin-sdk'#'./sdk.jsx'#" "$ROOT/desktop/plugin.js" > "$W/plugin.js"
cp "$HERE/drive.cjs" "$W/drive.cjs"
(cd "$HERMES" && NODE_PATH="$HERMES/node_modules" node_modules/.bin/esbuild "$W/main.jsx" --bundle --outfile="$W/bundle.js" \
  --jsx=automatic --resolve-extensions=.jsx,.js --define:process.env.NODE_ENV='"development"' >/dev/null)
PRS_ROOT="$ROOT" PORT="$PORT" python3 "$W/server.py" & SERVER=$!
trap 'kill $SERVER 2>/dev/null || true' EXIT
sleep 2
(cd "$HERMES" && SHOTS="$HERE/out" PORT="$PORT" NODE_PATH="$HERMES/node_modules" node "$W/drive.cjs")
