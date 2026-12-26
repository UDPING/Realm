// Node 22+ with REALM_STAGE pointing to the staged directory.
// No installed application, credentials, desktop, browser or API service are used.
import test from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { request } from "node:http";
import { once } from "node:events";
import { createInterface } from "node:readline";
import { pathToFileURL } from "node:url";
import { tmpdir } from "node:os";
import { setTimeout as sleep } from "node:timers/promises";
import { rm } from "node:fs/promises";
import { resolve, join, dirname } from "node:path";
import {
  mkdirSync,
  writeFileSync,
  readFileSync,
  chmodSync,
  statSync,
  renameSync,
  mkdtempSync,
  rmSync,
  readdirSync,
  existsSync,
  copyFileSync,
} from "node:fs";

const win = process.platform === "win32";
const here = import.meta.dirname;
const stage = resolve(process.env.REALM_STAGE || "/tmp/realm-port/build/linux");
const workspaceEmail = "workspace@example.test";
async function until(check, label = "IPC update", timeout = 9000) {
  const end = Date.now() + timeout;
  do {
    const value = check();
    if (value) return value;
    await sleep(12);
  } while (Date.now() < end);
  throw Error("Timeout waiting for " + label);
}
async function setup(t) {
  const base = mkdtempSync(join(tmpdir(), "realm service qa-"));
  const file = (...names) => join(base, ...names);
  const desktop = file(win ? "ChatGPT.exe" : "ChatGPT");
  const root = file("registry");
  const workspace = file("workspace");
  mkdirSync(workspace);
  const original = JSON.stringify({
    tokens: {
      account_id: workspaceEmail,
      access_token: "fixture-only",
      refresh_token: "private-to-workspace",
    },
  });
  const workspaceFile = join(workspace, "auth.json");
  writeFileSync(workspaceFile, original);
  for (const m of ["inspect.mjs", "live-accounts.mjs", "model-gateway.mjs"])
    copyFileSync(join(stage, m), file(m));
  copyFileSync(join(here, "../service.mjs"), file("service.mjs"));
  copyFileSync(join(here, "fixture-upstream.mjs"), file("upstream.mjs"));
  for (const [src, dest] of [
    ["fixture-cli.cjs", file(win ? "codex.exe" : "codex")],
    ["fixture-desktop.cjs", desktop],
  ]) {
    if (win) {
      copyFileSync(join(here, "fixture-windows.exe"), dest);
      copyFileSync(join(here, src), file(src));
    } else copyFileSync(join(here, src), dest);
    chmodSync(dest, 0o700);
  }
  function write(name, data) {
    writeFileSync(file(name + ".tmp"), JSON.stringify(data));
    renameSync(file(name + ".tmp"), file(name));
  }
  const scenario = (opts) => write("scenario", opts);
  let elapsed = 0;
  const advance = (seconds) => write("offset", (elapsed += seconds * 1000));
  advance(0);
  scenario({});
  writeFileSync(file("calls"), "");
  let proc;
  const messages = [];
  const states = [];
  const err = [];
  function send(action, params = {}) {
    proc.stdin.write(JSON.stringify({ action, ...params }) + "\n");
  }
  const state = () => states.at(-1);
  const row = (id) => state().accounts.find((a) => a.id === id);
  function calls(method) {
    return readFileSync(file("calls"), "utf8")
      .split("\n")
      .filter(Boolean)
      .map(JSON.parse)
      .filter((e) => e.method === method);
  }
  async function quit() {
    if (!proc || proc.exitCode !== null || proc.signalCode !== null) return;
    const exited = once(proc, "exit");
    send("quit");
    const timeout = setTimeout(() => proc.kill(), 3000);
    const [code] = await exited;
    clearTimeout(timeout);
    assert.equal(code, 0, err.join(""));
  }
  async function start() {
    states.length = messages.length = 0;
    proc = spawn(
      process.execPath,
      [
        "--import",
        pathToFileURL(file("upstream.mjs")).href,
        file("service.mjs"),
        root,
      ],
      {
        cwd: base,
        env: {
          HOME: base,
          CODEX_HOME: workspace,
          TMPDIR: base,
          LANG: "en_US.UTF-8",
          PATH:
            dirname(process.execPath) +
            (win ? ";" + process.env.PATH : ":/usr/bin:/bin"),
          ...(win
            ? {
                TEMP: base,
                TMP: base,
                USERPROFILE: base,
                SystemRoot: process.env.SystemRoot,
                WINDIR: process.env.WINDIR,
              }
            : {}),
        },
        stdio: "pipe",
      },
    );
    proc.stderr.on("data", (x) => err.push(String(x)));
    createInterface({ input: proc.stdout }).on("line", (line) => {
      const msg = JSON.parse(line);
      messages.push(msg);
      if (msg.accounts) states.push(msg);
    });
    await until(() => {
      if (proc.exitCode != null) throw Error("Service failed: " + err.join(""));
      if (messages.some((m) => m.fatal))
        throw Error(messages.find((m) => m.fatal).fatal);
      return state() && !state().busy;
    }, "initial state");
  }
  async function act(action, params = {}) {
    const n = states.length;
    send(action, params);
    await until(() => states.length > n && !state().busy, "finish " + action);
    return state();
  }
  async function add(email, extra = {}) {
    scenario({ email, ...extra });
    const s = await act("add");
    assert.equal(s.error, "");
    assert.ok(s.accounts.some((a) => a.name === email));
    return s.accounts.find((a) => a.name === email);
  }
  async function poll(seconds = 31) {
    advance(seconds);
    const n = states.length;
    send("poll", { interval: 30 });
    await until(
      () => states.length > n && !state().accounts.some((a) => a.loading),
      "limit reads",
    );
    return state();
  }
  async function close() {
    write("close", true);
    await until(() => state().connection === "closed", "desktop exit");
    rmSync(file("close"));
  }
  t.after(async () => {
    write("close", true);
    try {
      await quit();
      assert.equal(
        readFileSync(workspaceFile, "utf8"),
        original,
        "Workspace auth changed",
      );
      assert.doesNotMatch(
        JSON.stringify(messages) +
          readFileSync(join(root, "launcher.log"), "utf8"),
        /fixture-only|private-to-workspace/,
      );
      assert.equal(err.join(""), "");
    } finally {
      await rm(base, { recursive: true, force: true, maxRetries: 10 });
    }
  });
  await start();
  return {
    state,
    row,
    file,
    root,
    start,
    quit,
    act,
    add,
    messages,
    states,
    send,
    scenario,
    calls,
    poll,
    advance,
    close,
    desktop,
  };
}
test("sign-in, cancellation, URL validation, duplicate login and identity fallback", async (t) => {
  const q = await setup(t);
  assert.equal(q.state().accounts.length, 1);
  q.scenario({ wait: true });
  q.send("add");
  await until(
    () =>
      q.messages.some((m) => m.browser === "https://auth.openai.com/example"),
    "browser request",
  );
  await q.act("cancel");
  assert.deepEqual(readdirSync(join(q.root, "profiles")), []);
  q.scenario({ badHost: true });
  assert.match((await q.act("add")).error, /unexpected sign-in address/);
  assert.equal(q.messages.filter((m) => m.browser).length, 1);
  const a = await q.add("sky@example.test", { local: true });
  assert.equal(a.signInName, "Local Name");
  assert.deepEqual(
    a.limits.map((v) => v.remaining),
    [76, 58],
  );
  assert.equal(a.creditID, "soon");
  q.scenario({ email: "SKY@example.test" });
  assert.match((await q.act("add")).error, /already added/);
  assert.equal(q.state().accounts.length, 2);
  assert.deepEqual(readdirSync(join(q.root, "profiles")), [a.id]);
  q.scenario({ live: true });
  await q.poll();
  assert.equal(q.row(a.id).displayName, "Live Profile");
  assert.equal((await q.act("dismiss")).error, "");
});

test("parallel polling, throttle, retry, and two-step sign-out removal", async (t) => {
  const q = await setup(t);
  const users = [];
  for (let i = 0; i < 5; i++)
    users.push(await q.add("u" + i + "@example.test"));
  const [a, b] = users;
  assert.equal(b.displayName, "Example User");
  q.scenario({ delay: 100, fail: a.name });
  const n = q.states.length;
  await q.poll();
  assert.equal(
    Math.max(
      ...q.states
        .slice(n)
        .map((s) => s.accounts.filter((a) => a.loading).length),
    ),
    3,
  );
  assert.ok(q.states.length - n <= 8, "coalesce simultaneous loading frames");
  assert.equal(q.row(a.id).stale, true);
  assert.equal(q.row(a.id).limits[0].remaining, 76);
  assert.equal(q.row("first").updated, undefined);
  const count = q.calls("account/rateLimits/read").length;
  q.send("poll", { interval: 30 });
  await sleep(100);
  assert.equal(q.calls("account/rateLimits/read").length, count);
  q.scenario({ expired: b.name });
  await q.poll(61);
  await q.poll();
  assert.equal(q.row(b.id).signedIn, false);
  q.scenario({ revoked: b.name });
  await q.poll(61);
  assert.ok(!q.row(a.id).stale);
  assert.equal(q.row(b.id).signedIn, false);
  assert.ok(q.row(b.id));
  await q.poll();
  await until(() => !q.row(b.id), "automatic removal");
  await q.quit();
  await q.start();
  assert.equal(q.row(b.id), undefined);
  assert.ok(q.row(a.id));
});

test("workspace protection, managed desktop routing, in-flight switching, persistence and standard launch", async (t) => {
  const q = await setup(t);
  const a = await q.add("blue@example.test");
  const b = await q.add("green@example.test");
  assert.match((await q.act("select", { id: a.id })).error, /switcher/i);
  assert.ok((await q.act("remove", { id: "first" })).error);
  assert.ok((await q.act("open", { path: q.file("absent") })).error);
  assert.equal(
    (await q.act("open", { path: q.desktop })).connection,
    "connected",
  );
  const info = () => JSON.parse(readFileSync(q.file("ready"), "utf8"));
  const { url, args } = info();
  assert.equal(new URL(url).hostname, "127.0.0.1");
  const endpoint = new URL(url);
  assert.equal((await fetch(endpoint.origin + "/models")).status, 404);
  assert.equal(
    (
      await fetch(url + "/models", {
        headers: { origin: "https://example.test" },
      })
    ).status,
    404,
  );
  await new Promise((resolve, reject) => {
    const probe = request(
      { hostname: endpoint.hostname, port: endpoint.port, path: "//[" },
      (res) => {
        res.resume();
        if (![400, 404].includes(res.statusCode))
          reject(Error("Unexpected response"));
        else resolve();
      },
    );
    probe.on("error", reject);
    probe.end();
  });
  assert.ok(args.includes("--user-data-dir=" + join(q.root, "desktop")));
  await q.poll();
  assert.equal(q.row("first").name, workspaceEmail);
  assert.equal(
    (await fetch(url + "/models").then((r) => r.json())).account,
    workspaceEmail,
  );
  q.scenario({ emptyCatalog: true });
  assert.ok((await q.act("select", { id: a.id })).error);
  assert.equal(q.state().selected, "first");
  q.scenario({});
  const beforeSwitch = q.calls("account/rateLimits/read").length;
  assert.equal((await q.act("select", { id: a.id })).selected, a.id);
  assert.equal(q.calls("account/rateLimits/read").length, beforeSwitch);
  assert.ok((await q.act("remove", { id: a.id })).error);
  const pending = fetch(url + "/responses", {
    method: "POST",
    body: "{}",
  }).then((r) => r.json());
  await until(() => existsSync(q.file("inflight")), "active response");
  assert.match((await q.act("select", { id: b.id })).error, /response/);
  writeFileSync(q.file("continue"), "");
  assert.equal((await pending).account, a.name);
  writeFileSync(q.file("stream"), "1");
  const response = await fetch(url + "/responses", {
    method: "POST",
    body: "{}",
  });
  assert.match(response.headers.get("content-type"), /event-stream/);
  const parts = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let events = "";
  while (!events.includes("\n\n")) {
    const chunk = await parts.read();
    assert.equal(chunk.done, false);
    events += chunk.value;
  }
  assert.match(events, /"delta":"hello"/);
  assert.doesNotMatch(events, /response.completed/);
  assert.match((await q.act("select", { id: b.id })).error, /response/);
  writeFileSync(q.file("finish-stream"), "1");
  for (;;) {
    const chunk = await parts.read();
    if (chunk.done) break;
    events += chunk.value;
  }
  assert.match(events, /response\.completed/);
  assert.equal((await q.act("select", { id: b.id })).selected, b.id);
  assert.equal(
    (await fetch(url + "/models").then((r) => r.json())).account,
    b.name,
  );
  assert.ok((await q.act("remove", { id: "first" })).error);
  assert.equal((await q.act("remove", { id: a.id })).error, "");
  assert.ok(existsSync(join(q.root, "profiles", a.id, "state", "auth.json")));
  await q.close();
  await q.quit();
  await q.start();
  assert.equal(q.state().selected, b.id);
  assert.equal(q.row(a.id), undefined);
  assert.equal(
    (await q.act("standard", { path: q.desktop })).connection,
    "standard",
  );
  assert.equal(info().url, undefined);
  await q.close();
});

test("banked reset validation, changed balance, failed redemption, durable idempotency and confirmation", async (t) => {
  const q = await setup(t);
  const a = await q.add("credits@example.test");
  const request = {
    id: a.id,
    email: a.name,
    creditID: a.creditID,
    banked: a.banked,
  };
  const attempts = () => q.calls("account/rateLimitResetCredit/consume");
  for (const change of [
    { banked: 9 },
    { email: "changed@example.test" },
    { creditID: "later" },
  ]) {
    assert.ok((await q.act("redeem", { ...request, ...change })).error);
  }
  const pending = join(q.root, "reset-" + a.id + ".json");
  const damaged = JSON.stringify({ ...request, key: "invalid" });
  writeFileSync(pending, damaged);
  assert.match((await q.act("redeem", request)).error, /last reset/);
  assert.equal(readFileSync(pending, "utf8"), damaged);
  rmSync(pending);
  q.scenario({ banked: 0 });
  await q.act("redeem", request);
  assert.equal(attempts().length, 0);
  assert.equal(q.row(a.id).canRedeem, false);
  q.scenario({ uncertain: true });
  await q.poll();
  await q.act("redeem", request);
  assert.match(q.row(a.id).notice, /unconfirmed/);
  const key = attempts()[0].params.idempotencyKey;
  assert.match(key, /^[0-9a-f-]{36}$/);
  assert.equal(attempts()[0].params.creditId, "soon");
  await q.quit();
  await q.start();
  q.scenario({});
  await q.poll();
  await q.act("redeem", request);
  assert.equal(attempts()[1].params.idempotencyKey, key);
  assert.equal(q.row(a.id).notice, "Limits reset");
  assert.equal(q.row(a.id).banked, 1);
  assert.ok(!existsSync(join(q.root, "reset-" + a.id + ".json")));
  assert.ok((await q.act("redeem", request)).error);
  q.scenario({ balanceOnly: true, banked: 1 });
  await q.poll();
  await q.act("redeem", { ...request, creditID: "", banked: 1 });
  assert.equal(attempts()[2].params.creditId, undefined);
  assert.equal(q.row(a.id).banked, 0);
});

test("interrupted login recovery and automatic removal exemptions", async (t) => {
  const q = await setup(t);
  const id = "d9a1148f-8540-4f85-93be-8d7d2dcd72aa";
  const email = "saved@example.test";
  await q.quit();
  const profile = join(q.root, "profiles", id, "state");
  mkdirSync(profile, { recursive: true });
  writeFileSync(
    join(profile, "auth.json"),
    JSON.stringify({
      tokens: { account_id: email, access_token: "fixture-only" },
    }),
  );
  await q.start();
  await until(() => q.row(id), "recovered sign-in");
  assert.equal(q.row(id).name, email);
  assert.equal(
    (await q.act("open", { path: q.desktop })).connection,
    "connected",
  );
  assert.equal((await q.act("select", { id })).selected, id);
  q.scenario({ signedOut: workspaceEmail, revoked: email });
  await q.poll();
  await q.poll();
  assert.equal(q.row("first").signedIn, false);
  assert.equal(q.row(id).signedIn, false);
  assert.equal(q.state().accounts.length, 2);
  q.scenario({});
  await q.poll();
  assert.equal(q.row("first").signedIn, true);
  assert.equal(q.row(id).signedIn, true);
  await q.close();
});

test("service interprets reset responses and suppresses redemption against stale usage", async (t) => {
  const q = await setup(t);
  const a = await q.add("stale@example.test");
  const request = {
    id: a.id,
    email: a.name,
    creditID: a.creditID,
    banked: a.banked,
  };
  q.scenario({ fail: a.name });
  await q.poll();
  assert.ok((await q.act("redeem", request)).error);
  assert.equal(q.calls("account/rateLimitResetCredit/consume").length, 0);
  q.scenario({});
  await q.poll(61);
  for (const [outcome, notice] of Object.entries({
    nothingToReset: "Nothing to reset",
    alreadyRedeemed: "Reset already used",
    noCredit: "No reset available",
    unknown: "Reset unconfirmed. Check your balance.",
  })) {
    q.scenario({ outcome });
    await q.act("redeem", request);
    assert.equal(q.row(a.id).notice, notice);
  }
});

test("a damaged registry is preserved and startup recovers after repair", async (t) => {
  const q = await setup(t);
  await q.quit();
  const registry = join(q.root, "accounts.json");
  const damaged = '{"accounts":[{"id":"first"';
  writeFileSync(registry, damaged);
  await assert.rejects(q.start(), /account service|Service failed/);
  await until(() => q.messages.some((m) => m.fatal), "error report");
  assert.equal(readFileSync(registry, "utf8"), damaged);
  await sleep(150);
  writeFileSync(
    registry,
    JSON.stringify({
      active: "first",
      accounts: [{ id: "first", name: workspaceEmail, plan: "Plus" }],
    }),
  );
  await q.start();
  assert.equal(q.row("first").name, workspaceEmail);
});

test("private service files, registry projection and malformed credentials", async (t) => {
  const q = await setup(t);
  const a = await q.add("private@example.test");
  await q.quit();
  const registry = join(q.root, "accounts.json");
  const state = JSON.parse(readFileSync(registry, "utf8"));
  state.accounts[1].tokens = { access_token: "fixture-only" };
  writeFileSync(registry, JSON.stringify(state));
  const auth = join(q.root, "profiles", a.id, "state", "auth.json");
  if (!win) {
    assert.equal(statSync(auth).mode & 0o077, 0);
    chmodSync(q.root, 0o755);
  }
  await q.start();
  assert.equal(q.row(a.id).tokens, undefined);
  if (!win) assert.equal(statSync(q.root).mode & 0o777, 0o700);
  await q.act("open", { path: q.desktop });
  writeFileSync(auth, "fixture-only");
  assert.ok((await q.act("select", { id: a.id })).error);
  assert.equal(q.state().selected, "first");
  await q.close();
});

test("missing login is retained, reauthentication replaces only that profile", async (t) => {
  const q = await setup(t);
  const a = await q.add("repair@example.test");
  const old = join(q.root, "profiles", a.id, "state", "auth.json");
  rmSync(old);
  q.scenario({});
  await q.poll();
  await q.poll();
  assert.equal(q.row(a.id).signedIn, false);
  const next = await q.add(a.name);
  assert.notEqual(next.id, a.id);
  assert.equal(q.row(a.id), undefined);
  await q.quit();
  await q.start();
  assert.equal(q.state().accounts.length, 2);
  assert.ok(q.row(next.id));
});

test("a substituted profile cannot change identity on the next poll", async (t) => {
  const q = await setup(t);
  const a = await q.add("one@example.test");
  const b = await q.add("two@example.test");
  const auth = id => join(q.root, "profiles", id, "state", "auth.json");
  copyFileSync(auth(b.id), auth(a.id));
  await q.poll();
  assert.equal(q.row(a.id).stale, true);
  assert.equal(q.row(a.id).name, a.name);
  assert.equal(q.row(a.id).binding, undefined);
});

test("warm switches share fresh limits and expired data is fetched again", async t => {
  const q = await setup(t);
  const a = await q.add("studio@example.test");
  const b = await q.add("personal@example.test");
  assert.equal((await q.act("open", { path:q.desktop })).connection, "connected");
  const reads = () => q.calls("account/rateLimits/read").length;
  const before = reads();
  const times = [];
  for (let i = 0; i < 12; i++) {
    const id = i % 2 ? b.id : a.id;
    const start = performance.now();
    assert.equal((await q.act("select", {id})).selected, id);
    times.push(performance.now() - start);
  }
  times.sort((x,y) => x-y);
  t.diagnostic("Median fixture switch " + ((times[5] + times[6]) / 2).toFixed(1)
    + " ms, extra limit reads " + (reads() - before));
  assert.equal(reads(), before);
  q.advance(31);
  assert.equal((await q.act("select", {id:a.id})).selected, a.id);
  assert.equal(reads(), before + 1);
  await q.close();
});

test("an unrelated slow account cannot stall switching or duplicate a read", async t => {
  const q = await setup(t);
  const slow = await q.add("slow@example.test");
  await q.act("open", {path:q.desktop});
  q.advance(31);
  const fast = await q.add("fast@example.test");
  q.scenario({slow:slow.name});
  q.send("poll",{interval:30});
  await until(() => q.row(slow.id).loading, "slow account pending");
  const start = performance.now();
  q.send("select",{id:fast.id});
  await until(() => q.state().selected === fast.id && !q.state().busy,"selection");
  t.diagnostic("Switch with unrelated 2500ms read " + Math.round(performance.now()-start) + " ms");
  assert.ok(q.row(slow.id).loading);
  await until(() => !q.row(slow.id).loading, "read finishes");
  assert.equal(q.calls("account/rateLimits/read").filter(x=>x.email===slow.name).length,2);
  await q.close();
});

test("crossing a reset deadline refreshes before the interval and only once", async t => {
  const q = await setup(t);
  const a = await q.add("reset@example.test",{soon:true});
  const before = q.calls("account/rateLimits/read").length;
  await q.poll(10);
  assert.equal(q.calls("account/rateLimits/read").length,before+1);
  q.send("poll",{interval:300});
  await sleep(150);
  assert.equal(q.calls("account/rateLimits/read").length,before+1);
  assert.equal(q.row(a.id).signedIn,true);
});

test("missing secondary credentials stay recoverable without resurrecting the old profile", async t => {
  const q = await setup(t);
  const a = await q.add("recover@example.test");
  rmSync(join(q.root,"profiles",a.id,"state","auth.json"));
  await q.poll();
  assert.equal(q.row(a.id).signedIn,false);
  const repaired = await q.add(a.name);
  assert.notEqual(repaired.id,a.id);
  assert.equal(q.row(a.id),undefined);
  await q.quit();
  await q.start();
  assert.ok(q.row(repaired.id));
  assert.equal(q.row(a.id),undefined);
});
