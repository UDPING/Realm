// Private, newline-delimited IPC. Only display fields cross the UI boundary.
import { createInterface } from "node:readline";
import { join } from "node:path";
import {
  access,
  appendFile,
  chmod,
  lstat,
  mkdir,
  readFile,
  rename,
  writeFile,
  rm,
} from "node:fs/promises";
import { spawn } from "node:child_process";
import { randomUUID } from "node:crypto";
import { homedir } from "node:os";
import { createLiveAccounts } from "./live-accounts.mjs";
import { inspect } from "./inspect.mjs";
import { startModelGateway } from "./model-gateway.mjs";

const [root] = process.argv.slice(2);
const cli = join(
  import.meta.dirname,
  process.platform === "win32" ? "codex.exe" : "codex",
);
const workspaceState = process.env.CODEX_HOME || join(homedir(), ".codex");
const log = (stage) =>
  appendFile(
    join(root, "launcher.log"),
    new Date().toISOString() + " " + stage + "\n",
    { mode: 0o600 },
  ).catch(() => {});
const send = (data) => process.stdout.write(JSON.stringify(data) + "\n");
let live,
  gateway,
  desktop,
  busy = "",
  error = "",
  batch,
  exiting = false;
const status = new Map(),
  reading = new Map();
const rows = () => live.snapshot().accounts;
// Several readers can start and finish within a single UI frame. Avoid
// serializing and repainting every row once for each individual transition.
let frame;
function queuePublish() {
  frame ??= setTimeout(publish, 16);
}
function publish() {
  clearTimeout(frame);
  frame = undefined;
  send({
    accounts: rows().map((a) => {
      const u = status.get(a.id) || {};
      return {
        id: a.id,
        ...u,
        name: u.email || a.name,
        plan: u.plan || a.plan,
        loading: reading.has(a.id),
      };
    }),
    selected: live.modelAccount,
    connection: desktop ? (gateway ? "connected" : "standard") : "closed",
    busy,
    error,
  });
}
function fail(message) {
  error = message;
  publish();
}
async function refresh(id) {
  if (reading.has(id)) return reading.get(id);
  const previous = status.get(id) || {};
  const task = (async () => {
    try {
      const data = await live.withAccountReader(id, [], (server) =>
        inspect(server, "limits"),
      );
      if (!data.signedIn) return logout();
      if (!data.limits.length && data.banked == null) throw Error();
      await live.remember(id, data.email, data.plan);
      if (!data.displayName)
        data.signInName = await live.signInName(id, data.email);
      status.set(id, { ...data, updated: Date.now(), notice: previous.notice });
    } catch (e) {
      if (e.signInRequired)
        return logout(e.revoked === true);
      status.set(id, {
        ...previous,
        outSince: undefined,
        stale: true,
        retry: Date.now() + (previous.stale ? 180000 : 60000),
      });
      await log("Limit read failed. Automatic retry scheduled.");
    }
    function logout(revoked = false) {
      status.set(id, {
        signedIn: false,
        limits: [],
        outSince: revoked ? previous.outSince || Date.now() : undefined,
        retry: Date.now() + 30000,
      });
    }
  })();
  reading.set(id, task);
  queuePublish();
  try {
    await task;
  } finally {
    reading.delete(id);
    if (reading.size) queuePublish();
    else publish();
  }
}
function fresh(usage, seconds, now = Date.now()) {
  if (!usage) return false;
  // A reset or an expiring credit can invalidate a long polling interval.
  // Only cross each deadline once, even if the server still reports the old date.
  if (usage.retry) return now < usage.retry && usage.retry - now <= 180000;
  if (!(now >= usage.updated && now - usage.updated < seconds * 1000)) return false;
  const due = epoch => epoch * 1000 > usage.updated && epoch * 1000 <= now;
  return !due(usage.expiresAt) && !usage.limits.some(window => due(window.resetsAt));
}
async function poll(seconds) {
  const ids = rows()
    .map((a) => a.id)
    .filter((id) => {
      const u = status.get(id);
      return (
        !(id === "first" && !gateway) &&
        !fresh(u, seconds)
      );
    })
    .sort(
      (a, b) =>
        Number(b === live.modelAccount) - Number(a === live.modelAccount),
    );
  await Promise.all(
    Array.from({ length: Math.min(3, ids.length) }, async () => {
      while (!busy && !exiting && ids.length) {
        const id = ids.shift();
        await refresh(id);
        const u = status.get(id);
        if (
          !busy &&
          !exiting &&
          id !== "first" &&
          id !== live.modelAccount &&
          u?.signedIn === false && u.outSince != null &&
          Date.now() - u.outSince >= 30000
        ) {
          await live.removeAccount(id);
          status.delete(id);
          publish();
        }
      }
    }),
  );
}
async function launch(path, standard) {
  if (desktop) {
    send({ focus: desktop.pid });
    return;
  }
  if (!path) throw Error("Locate ChatGPT in Settings.");
  await access(path);
  const env = { ...process.env };
  const args = [];
  if (!standard) {
    gateway = await startModelGateway({
      selected: () => live.modelAccount,
      credentials: (id) => live.credentials(id),
    });
    env.CODEX_HOME = workspaceState;
    env.CODEX_APP_SERVER_OPENAI_BASE_URL = gateway.url;
    args.push("--user-data-dir=" + join(root, "desktop"));
  }
  try {
    const child = spawn(path, args, {
      env,
      cwd: homedir(),
      stdio: "ignore",
      detached: true,
    });
    desktop = child;
    void log(
      standard ? "Opening standard ChatGPT" : "Opening ChatGPT with switcher",
    );
    const release = () => {
      if (desktop !== child) return;
      desktop = null;
      gateway?.close();
      gateway = null;
      publish();
      if (exiting) void finishWhenIdle();
    };
    child.once("exit", release);
    child.once("error", release);
    await new Promise((resolve, reject) => {
      const timer = setTimeout(resolve, 1800);
      const early = () => {
        clearTimeout(timer);
        reject(
          Error(
            "ChatGPT closed during launch. Close other instances and try again.",
          ),
        );
      };
      child.once("error", early);
      child.once("exit", early);
    });
    child.unref();
  } catch (e) {
    gateway?.close();
    gateway = null;
    desktop = null;
    throw e;
  }
}
async function redeem({ id, email, creditID, banked }) {
  const u = status.get(id);
  if (
    !u?.canRedeem ||
    u.stale ||
    !email ||
    u.email !== email ||
    u.banked !== banked ||
    (u.creditID || "") !== creditID ||
    (u.expiresAt && u.expiresAt * 1000 <= Date.now())
  )
    throw Error("Account or balance changed. Check your balance.");
  const pending = join(root, "reset-" + id + ".json");
  let key = randomUUID();
  try {
    const saved = JSON.parse(await readFile(pending, "utf8"));
    if (
      saved.banked === banked &&
      saved.creditID === creditID &&
      saved.email === email
    ) {
      if (typeof saved.key !== "string" || !/^[0-9a-f-]{36}$/i.test(saved.key))
        throw Error();
      key = saved.key;
    }
  } catch (e) {
    if (e.code !== "ENOENT")
      throw Error("Check the last reset before retrying.");
  }
  // Persist the idempotency key before submitting, even if Realm crashes.
  const temporary = pending + "." + randomUUID();
  try {
    await writeFile(
      temporary,
      JSON.stringify({ key, creditID, banked, email }),
      {
        mode: 0o600,
        flag: "wx",
        flush: true,
      },
    );
    await rename(temporary, pending);
  } finally {
    await rm(temporary, { force: true });
  }
  try {
    const result = await live.withAccountReader(id, [], (server) =>
      inspect(server, "redeem", [key, email, creditID, String(banked)]),
    );
    u.notice = {
      reset: "Limits reset",
      nothingToReset: "Nothing to reset",
      noCredit: "No reset available",
      alreadyRedeemed: "Reset already used",
    }[result.outcome];
    if (!u.notice) throw Error();
    await rm(pending);
  } catch {
    u.notice = "Reset unconfirmed. Check your balance.";
  }
  u.stale = true;
  await refresh(id);
  const notice = status.get(id)?.notice;
  setTimeout(() => {
    const current = status.get(id);
    if (current && notice && current.notice === notice) {
      delete current.notice;
      publish();
    }
  }, 12000).unref();
}
async function finishWhenIdle() {
  // Let active reads close their helpers and clean up temporary directories.
  if (batch) await batch.catch(() => {});
  if (!busy && !gateway) process.exit(0);
}
async function handle(msg) {
  if (!msg || typeof msg.action !== "string") return;
  const { action, id } = msg;
  if (
    ![
      "dismiss",
      "cancel",
      "quit",
      "poll",
      "select",
      "remove",
      "redeem",
      "add",
      "open",
      "standard",
    ].includes(action)
  )
    return;
  if (action === "select" && (typeof id !== "string" || !id)) return;
  if (action === "dismiss") {
    error = "";
    return publish();
  }
  if (action === "cancel" && busy === "add") {
    busy = "cancelling";
    live.cancel();
    return publish();
  }
  if (action === "quit") {
    exiting = true;
    live.cancel();
    return finishWhenIdle();
  }
  if (busy || exiting) return;
  if (action === "poll") {
    if (!batch)
      batch = poll(
        [30, 60, 300].includes(msg.interval) ? msg.interval : 60,
      ).finally(() => (batch = null));
    return batch;
  }
  busy = action === "select" ? id : action;
  error = "";
  publish();
  try {
    // An unrelated account may be offline. Only serialize a mutation
    // against a read of the same profile. Add can repair any existing row.
    if (action === "add") await batch;
    else if (id) await reading.get(id);
    if (exiting) return;
    if (
      ["select", "remove", "redeem"].includes(action) &&
      !rows().some((a) => a.id === id)
    )
      throw Error("Account unavailable.");
    switch (action) {
      case "add": {
        const ids = rows().map((a) => a.id);
        if (busy === "cancelling") break;
        await live.add();
        for (const id of ids) if (!rows().some(a => a.id === id)) status.delete(id);
        for (const a of rows()) if (!ids.includes(a.id)) await refresh(a.id);
        break;
      }
      case "remove":
        if (id === live.modelAccount || id === "first")
          throw Error("Switch accounts before removing this one.");
        await live.removeAccount(id);
        status.delete(id);
        break;
      case "select":
        if (status.get(id)?.signedIn === false)
          throw Error("Sign in to this account again.");
        if (!gateway)
          throw Error("Open Codex with the switcher first.");
        if (gateway.busy())
          throw Error("Wait for the current response to finish.");
        await live.credentials(id);
        await live.listModels(id);
        if (!gateway || gateway.busy())
          throw Error("Check Codex and try again.");
        await live.selectModel(id);
        // The catalog check already verified the session. Reuse fresh display
        // data without restarting the CLI or extending its refresh deadline.
        const cached = status.get(id);
        if (cached?.stale || !fresh(cached, 30)) await refresh(id);
        break;
      case "redeem":
        await redeem(msg);
        break;
      case "open":
      case "standard":
        await launch(msg.path, action === "standard");
        // A previous workspace logout must not delay a new login.
        if (gateway && status.get("first")?.signedIn === false) status.delete("first");
        break;
    }
  } catch (e) {
    // JSON parse errors can include fragments of auth.json. Neither those
    // nor filesystem errors should cross the process boundary.
    if (action === "select" && e.signInRequired) {
      status.set(id, { signedIn: false, limits: [], retry: Date.now() + 30000 });
    }
    error = e.signInRequired ? "Sign in to this account again." :
      e.code != null || e instanceof SyntaxError || e instanceof TypeError
        ? "Could not complete the request. Check your connection and app location."
        : e.message;
    await log("Action failed: " + action);
  } finally {
    busy = "";
    publish();
    if (exiting) await finishWhenIdle();
  }
}
try {
  if (process.platform !== "win32") process.umask(0o077);
  await mkdir(root, { recursive: true, mode: 0o700 });
  const dir = await lstat(root);
  if (!dir.isDirectory()) throw Error();
  if (process.platform !== "win32") {
    if (dir.uid !== process.getuid()) throw Error();
    if ((dir.mode & 0o777) !== 0o700) await chmod(root, 0o700);
  }
  await access(cli);
  live = await createLiveAccounts(cli, {
    storage: root,
    workspaceState,
    onLoginProgress: log,
    openBrowser: async (url) => {
      const login = new URL(url);
      if (login.username || login.password || login.port)
        throw Error("Codex returned an unexpected sign-in address.");
      send({ browser: url });
    },
  });
  if (
    !Array.isArray(rows()) ||
    !rows().some((a) => a.id === "first") ||
    !rows().some((a) => a.id === live.modelAccount) ||
    new Set(rows().map((a) => a.id)).size !== rows().length ||
    rows().some(
      (a) =>
        typeof a.name !== "string" ||
        !a.name ||
        typeof a.plan !== "string" ||
        typeof a.id !== "string" ||
        (a.id !== "first" && !/^[a-f0-9-]{36}$/i.test(a.id)),
    )
  )
    throw Error();
  busy = "recover";
  await log("Realm started");
  publish();
  const input = createInterface({ input: process.stdin });
  input.on("line", (line) => {
    try {
      handle(JSON.parse(line)).catch(() => fail("Could not update accounts."));
    } catch {}
  });
  input.on("close", () => {
    exiting = true;
    live.cancel();
    void finishWhenIdle();
  });
  await live.recoverLogins().catch(() => log("Profile recovery unavailable"));
  busy = "";
  if (exiting) await finishWhenIdle();
  publish();
} catch {
  send({
    fatal:
      "Realm could not load its account service. Check the installation and saved account registry.",
  });
  process.exitCode = 1;
}
