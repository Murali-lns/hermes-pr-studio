# Headless render check

Renders the real `desktop/plugin.js` with real React and React Query against the real
`dashboard/plugin_api.py` and the real findings tool, using synthetic PRs (repo `acme/shop`).
The host SDK is a small stub, so this proves the data flow and click handlers, not the app's
exact look. It needs a Hermes checkout for React, esbuild and Playwright:

    HERMES=~/.hermes/hermes-agent tests/headless/run.sh

Screenshots land in `tests/headless/out/`.
