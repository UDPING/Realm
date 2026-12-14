#!/usr/bin/env node
// Stays alive until the test tells it to exit. No network clients or GUI.
const fs = require("node:fs");
const path = require("node:path");
if (!fs.existsSync(path.join(__dirname, "scenario"))) process.exit(2);
fs.writeFileSync(
  path.join(__dirname, "ready"),
  JSON.stringify({
    url: process.env.CODEX_APP_SERVER_OPENAI_BASE_URL,
    args: process.argv.slice(2),
  }),
);
const timer = setInterval(() => {
  if (fs.existsSync(path.join(__dirname, "close"))) clearInterval(timer);
}, 25);
setTimeout(() => process.exit(2), 20000).unref();
