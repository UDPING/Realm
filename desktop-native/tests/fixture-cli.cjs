#!/usr/bin/env node
// Stdio peer for the account RPCs Realm actually issues. Only works inside the test sandbox.
const fs = require("node:fs");
const path = require("node:path");
const readline = require("node:readline");
const assert = require("node:assert/strict");
const home = fs.realpathSync(process.env.CODEX_HOME);
assert.ok(home.startsWith(fs.realpathSync(__dirname) + path.sep));
const auth = path.join(home, "auth.json");
function write(event) {
  process.stdout.write(JSON.stringify(event) + "\n");
}
function record(event) {
  fs.appendFileSync(
    path.join(__dirname, "calls"),
    JSON.stringify(event) + "\n",
  );
}
const lines = readline.createInterface({ input: process.stdin });
lines.on("line", (line) => {
  const { method, id, params } = JSON.parse(line);
  const reply = (result) => write({ id, result });
  const error = (message) => write({ id, error: { code: -32000, message } });
  const opts = JSON.parse(
    fs.readFileSync(path.join(__dirname, "scenario"), "utf8"),
  );
  const tokens = fs.existsSync(auth)
    ? JSON.parse(fs.readFileSync(auth)).tokens
    : null;
  const email = tokens?.account_id;
  switch (method) {
    case "initialize":
      return reply({ userAgent: "fixture" });
    case "initialized":
      return;
    case "account/login/start": {
      assert.equal(params.type, "chatgpt");
      const loginId = "fixture";
      reply({
        loginId,
        authUrl: opts.badHost
          ? "https://example.invalid/"
          : "https://auth.openai.com/example",
      });
      if (opts.wait || opts.badHost) return;
      const claims = Buffer.from(
        JSON.stringify({ email: opts.email, name: "Local Name" }),
      ).toString("base64url");
      fs.writeFileSync(
        auth,
        JSON.stringify({
          tokens: {
            access_token: "fixture-only",
            account_id: opts.email,
            id_token: "fake." + claims + ".test",
          },
        }),
      );
      return write({
        method: "account/login/completed",
        params: { loginId, success: true },
      });
    }
    case "account/read": {
      if (email === "workspace@example.test")
        assert.equal(tokens.refresh_token, "");
      if (email && opts.expired === email) return error("Session has expired");
      if (email && opts.revoked === email) return error("Refresh token revoked");
      if (!email || opts.signedOut === email) return reply({ account: null });
      const account = { type: "chatgpt", email, planType: "plus" };
      if (opts.live) account.displayName = "Live Profile";
      return reply({ account });
    }
    case "accountSession/list":
      return reply({
        sessions: opts.local
          ? []
          : [{ isActive: true, email, displayName: "Example User" }],
      });
    case "model/list":
      return reply({
        data: opts.emptyCatalog ? [] : [{ id: "visible", hidden: false }],
      });
    case "account/rateLimits/read": {
      record({ method, email });
      if (opts.fail === email) return error("transient network failure");
      const banked = opts.banked ?? 2;
      const expires = Math.floor(Date.now() / 1000) + 86400;
      const credit = (id, expiresAt) => ({
        id,
        status: "available",
        resetType: "codexRateLimits",
        expiresAt,
      });
      const result = {
        rateLimitsByLimitId: {
          codex: {
            primary: {
              windowDurationMins: 300,
              usedPercent: 24,
              resetsAt: opts.soon ? Math.floor(Date.now() / 1000) + 5 : expires,
            },
            secondary: {
              windowDurationMins: 10080,
              usedPercent: 42,
              resetsAt: expires + 86400,
            },
          },
        },
        rateLimitResetCredits: {
          availableCount: banked,
          ...(!opts.balanceOnly && {
            credits: banked
              ? [
                  credit("later", expires + 10),
                  credit("expired", 1),
                  credit("soon", expires),
                ]
              : [],
          }),
        },
      };
      if (opts.slow === email) return setTimeout(() => reply(result), 2500);
      if (opts.delay) return setTimeout(() => reply(result), opts.delay);
      return reply(result);
    }
    case "account/rateLimitResetCredit/consume": {
      record({ method, email, params });
      if (opts.uncertain) return error("server did not confirm");
      if (!opts.outcome || opts.outcome === "reset") {
        opts.banked = (opts.banked ?? 2) - 1;
        fs.writeFileSync(
          path.join(__dirname, "scenario"),
          JSON.stringify(opts),
        );
      }
      return reply({ outcome: opts.outcome || "reset" });
    }
    default:
      return error("unimplemented test request: " + method);
  }
});
