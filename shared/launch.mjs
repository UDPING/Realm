import { execFileSync, spawn } from "node:child_process";
import { homedir } from "node:os";
import { appendFile, readFile, rm, writeFile } from "node:fs/promises";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { createLiveAccounts } from "./live-accounts.mjs";

import { startModelGateway } from "./model-gateway.mjs";
import { serveAccountControl } from "./account-control.mjs";
const realHome = homedir();
const mainBundle = "/Applications/ChatGPT.app";
const mainState = join(realHome, ".codex");
const mainStorage = join(
  realHome,
  "Library/Application Support/Codex Model Accounts",
);
const readyPath = join(mainStorage, "launcher.ready");
const bundledCLI = "Contents/Resources/codex-cli/bin/codex";
const [previewScript, stylesheet, catalogScript] = await Promise.all(
  ["account-menu.js", "account-menu.css", "model-catalog.js"].map((name) =>
    readFile(new URL(name, import.meta.url), "utf8"),
  ),
);
const liveBundle = mainBundle;
{
  const running = execFileSync("/bin/ps", ["-ax", "-o", "comm="], {
    encoding: "utf8",
  });
  if (
    running
      .split("\n")
      .some(
        (path) => path.trim() === join(mainBundle, "Contents/MacOS/ChatGPT"),
      )
  ) {
    console.error(
      "Quit ChatGPT with Command-Q, then open the Model Accounts launcher again.",
    );
    process.exit(1);
  }
  const auth = await readFile(join(mainState, "auth.json"), "utf8")
    .then(JSON.parse)
    .catch(() => null);
  if (!auth?.tokens?.access_token || !auth.tokens.account_id) {
    console.error(
      "This launcher needs a ChatGPT sign-in in the main Codex profile. Open Codex normally to sign in first.",
    );
    process.exit(1);
  }
}
let loginStatus = "";
const loginStages = {
  starting: "Starting sign-in…",
  requesting_browser_login: "Opening browser sign-in…",
  waiting_for_browser: "Complete sign-in in your browser.",
  reading_signed_in_account: "Finishing sign-in…",
  saving_account: "Saving account…",
  account_added: "Account added.",
  browser_login_failed: "Browser sign-in failed. Try Add account again.",
  browser_login_timed_out: "Sign-in timed out. Try Add account again.",
  credentials_preserved: "Sign-in saved. Click Add account to recover it.",
};
let publishLoginProgress;
const live = await createLiveAccounts(join(liveBundle, bundledCLI), {
  ...{ storage: mainStorage, workspaceState: mainState },
  onLoginProgress(stage) {
    if (loginStages[stage]) loginStatus = loginStages[stage];
    void publishLoginProgress?.(loginStatus);
    void appendFile(
      join(mainStorage, "account-events.log"),
      new Date().toISOString() + " login " + stage + "\n",
      { mode: 0o600 },
    ).catch(() => {});
  },
});
const unlock = await live.lock();

function connect(child, onEvent) {
  const [writePipe, readPipe] = child.stdio.slice(3);
  const pending = new Map();
  let sequence = 0;
  let buffer = "";
  let failure;

  function fail(error) {
    failure ??= error;
    for (const { reject, timer } of pending.values()) {
      clearTimeout(timer);
      reject(failure);
    }
    pending.clear();
  }

  function call(method, params = {}, sessionId) {
    if (failure) return Promise.reject(failure);
    const id = ++sequence;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(
        () => {
          pending.delete(id);
          reject(new Error(method + " timed out"));
        },
        method === "Target.getTargets" ? 20_000 : 7_000,
      );
      pending.set(id, { resolve, reject, timer });
      writePipe.write(JSON.stringify({ id, method, params, sessionId }) + "\0");
    });
  }

  readPipe.setEncoding("utf8");
  readPipe.on("data", (chunk) => {
    buffer += chunk;
    let end;
    while ((end = buffer.indexOf("\0")) !== -1) {
      const message = JSON.parse(buffer.slice(0, end));
      buffer = buffer.slice(end + 1);
      const request = pending.get(message.id);
      if (!request) {
        if (message.method) onEvent(message);
        continue;
      }
      clearTimeout(request.timer);
      pending.delete(message.id);
      if (message.error) request.reject(new Error(message.error.message));
      else request.resolve(message.result);
    }
  });
  for (const pipe of [readPipe, writePipe]) pipe.on("error", fail);
  child.once("error", fail);
  child.once("exit", () => {
    fail(new Error("Codex preview exited"));
    writePipe.destroy();
    readPipe.destroy();
  });
  return call;
}

let gateway;
let lastModelReply;
let refreshPicker;
let controlMutation = false;
let pickerMutation = false;

async function switchModelAccount(id, catalog) {
  if (gateway.busy())
    throw new Error("Wait for the current response to finish.");
  await live.credentials(id);
  const models = await catalog(id);
  if (gateway.busy())
    throw new Error("Wait for the current response to finish.");
  await live.selectModel(id);
  console.log(
    `Model account selected: ${id === "first" ? "workspace login" : "alternate login"}`,
  );
  return models;
}

async function launch() {
  const executable = join(mainBundle, "Contents/MacOS/ChatGPT");
  const child = spawn(
    executable,
    ["--remote-debugging-pipe", "--no-first-run"],
    {
      env: {
        ...process.env,
        CODEX_HOME: mainState,
        HOME: realHome,
        CODEX_APP_SERVER_OPENAI_BASE_URL: gateway.url,
      },
      cwd: realHome,
      detached: true,
      stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"],
    },
  );
  child.on("error", () => console.error("Unable to start the desktop app."));
  let handleEvent = () => {};
  const exited = new Promise((resolve) => child.once("close", resolve));
  const call = connect(child, (message) => handleEvent(message));

  let actionInProgress;
  let readinessPublished = false;
  let adding = false;
  const catalogs = new Map();
  const getCatalog = (id) => {
    if (!catalogs.has(id)) {
      const pending = live.listModels(id).catch((error) => {
        catalogs.delete(id);
        throw error;
      });
      catalogs.set(id, pending);
      // Only share simultaneous lookups. A later switch must recheck access.
      void pending.then(() => catalogs.delete(id), () => {});
    }
    return catalogs.get(id);
  };
  let selectedCatalog;
  let catalogAccount;
  let retryCatalogAt = 0;
  const startupAccount = live.modelAccount;
  void getCatalog(startupAccount)
    .then((catalog) => {
      if (live.modelAccount === startupAccount) {
        selectedCatalog = catalog;
        catalogAccount = startupAccount;
      }
    })
    .catch(() => {});
  const limitReads = new Map();
  const recentLimits = new Map();
  const cachedLimits = (id) => recentLimits.get(id) ?? null;
  const pickerState = () => ({
    ...live.snapshot(),
    active: live.modelAccount,
    workspace: "first",
    lastModelReply,
  });
  const attached = new Map();
  const worldName = "realm-codex-account-preview";
  function readLimits(id, update) {
    if (limitReads.has(id)) return;
    const read = live
      .readActive(id)
      .then((info) => {
        recentLimits.set(id, info.limits);
        if (live.modelAccount === id) return update({ limits: info.limits });
      })
      .catch(() => {
        if (live.modelAccount === id && !recentLimits.has(id))
          return update({ limits: [] });
      })
      .finally(() => limitReads.delete(id));
    limitReads.set(id, read);
  }
  handleEvent = (message) => {
    if (
      message.method !== "Runtime.bindingCalled" ||
      message.params.name !== "realmAccountAction" ||
      ![...attached.values()].includes(message.sessionId)
    )
      return;
    const update = (detail) =>
      call(
        "Runtime.evaluate",
        {
          contextId: message.params.executionContextId,
          expression: `window.realmAccountUpdate?.(${JSON.stringify({ ...pickerState(), ...detail })})`,
        },
        message.sessionId,
      ).catch(() => {});
    let payload;
    try {
      payload = JSON.parse(message.params.payload);
    } catch {
      return;
    }
    refreshPicker = (refreshLimits = false) => {
      const id = live.modelAccount;
      const result = update({ limits: cachedLimits(id) });
      if (refreshLimits) readLimits(id, update);
      return result;
    };
    publishLoginProgress = (status) => update({ status });
    if (payload?.action === "cancel") {
      live.cancel();
      return;
    }
    if (payload?.action === "read") {
      if (!actionInProgress) {
        void update({
          busy: false,
          pending: null,
          status: loginStatus,
          limits: cachedLimits(live.modelAccount),
        });
        readLimits(live.modelAccount, update);
      } else {
        void update({ busy: adding, status: loginStatus });
      }
      return;
    }
    if (!["add", "select"].includes(payload?.action)) return;
    if (actionInProgress || controlMutation) {
      if (payload.action === "select") void update({ pending: null });
      return;
    }
    pickerMutation = true;
    actionInProgress = (async () => {
      if (payload.action === "add") {
        await update({
          busy: true,
          status: "Complete sign-in in your browser.",
        });
        adding = true;
        try {
          const recovered = await live.recoverLogins();
          if (!recovered) await live.add();
        } finally {
          adding = false;
        }
        await update({ busy: false, status: "Account added." });
      } else if (
        live.snapshot().accounts.some((account) => account.id === payload.id)
      ) {
        const catalog = await switchModelAccount(payload.id, getCatalog);
        selectedCatalog = catalog;
        catalogAccount = payload.id;
        await update({
          pending: null,
          status:
            "Selected for the next request. A previous limit message stays in the chat history.",
          limits: cachedLimits(payload.id),
        });
        readLimits(payload.id, update);
      }
    })()
      .catch((error) => {
        loginStatus = error.message;
        void appendFile(
          join(mainStorage, "account-events.log"),
          new Date().toISOString() +
            " error " +
            String(error.message).replace(/[\r\n]/g, " ") +
            "\n",
          { mode: 0o600 },
        ).catch(() => {});
        return update({ pending: null, busy: false, status: error.message });
      })
      .finally(() => {
        actionInProgress = undefined;
        pickerMutation = false;
      });
  };

  async function installPicker(sessionId, register = false) {
    const source = `(() => {
        if (window.realmAccountMenuInstalled && document.getElementById("realm-account-menu-style")) return;
        ${previewScript}
        const install = () => {
          mountAccountMenu(0, ${JSON.stringify(stylesheet)}, null, ${JSON.stringify(pickerState())});
          window.realmAccountMenuInstalled = true;
        };
        if (document.body) install();
        else document.addEventListener("DOMContentLoaded", install, { once: true });
      })()`;
    if (register)
      await call(
        "Page.addScriptToEvaluateOnNewDocument",
        { source, worldName },
        sessionId,
      );
    const { frameTree } = await call("Page.getFrameTree", {}, sessionId);
    const { executionContextId } = await call(
      "Page.createIsolatedWorld",
      {
        frameId: frameTree.frame.id,
        worldName,
      },
      sessionId,
    );
    const injected = await call(
      "Runtime.evaluate",
      { expression: source, contextId: executionContextId },
      sessionId,
    );
    if (injected.exceptionDetails)
      throw new Error(
        injected.exceptionDetails.exception?.description ??
          "Could not install picker",
      );
  }
  const startupDeadline = Date.now() + 45_000;
  try {
    while (child.exitCode === null && child.signalCode === null) {
      try {
        const { targetInfos } = await call("Target.getTargets");
        const pages = targetInfos.filter(
          (target) =>
            target.type === "page" &&
            target.url.startsWith("app://-/index.html"),
        );
        for (const id of attached.keys()) {
          if (!pages.some((target) => target.targetId === id))
            attached.delete(id);
        }
        for (const page of pages) {
          let sessionId = attached.get(page.targetId);
          if (!sessionId) {
            ({ sessionId } = await call("Target.attachToTarget", {
              targetId: page.targetId,
              flatten: true,
            }));
            await call("Page.enable", {}, sessionId);
            await call("Runtime.enable", {}, sessionId);
            await call(
              "Runtime.addBinding",
              { name: "realmAccountAction", executionContextName: worldName },
              sessionId,
            );
            await installPicker(sessionId, true);
            attached.set(page.targetId, sessionId);
            if (attached.size === 1)
              console.log("Codex model account picker attached.");
          }
          const { result: pickerStyle } = await call(
            "Runtime.evaluate",
            {
              expression:
                'Boolean(document.getElementById("realm-account-menu-style"))',
              returnByValue: true,
            },
            sessionId,
          );
          if (!pickerStyle.value) await installPicker(sessionId);
          if (!readinessPublished) {
            const { result } = await call(
              "Runtime.evaluate",
              {
                expression: `Boolean(document.getElementById("realm-account-menu-style") &&
                  document.querySelector('button[aria-label="Open profile menu"], button[aria-label="Open settings menu"]'))`,
                returnByValue: true,
              },
              sessionId,
            );
            if (result.value) {
              await writeFile(readyPath, String(child.pid), { mode: 0o600 });
              readinessPublished = true;
            }
          }
          const requested = live.modelAccount;
          if (catalogAccount !== requested && Date.now() >= retryCatalogAt) {
            try {
              const catalog = await getCatalog(requested);
              if (live.modelAccount !== requested) continue;
              selectedCatalog = catalog;
              catalogAccount = requested;
              retryCatalogAt = 0;
            } catch {
              // A transient catalog error must not detach the picker.
              retryCatalogAt = Date.now() + 15000;
            }
          }
          if (selectedCatalog && catalogAccount === live.modelAccount) {
            const accountId = live.modelAccount;
            const { result, exceptionDetails } = await call(
              "Runtime.evaluate",
              {
                returnByValue: true,
                awaitPromise: true,
                expression: `(async () => {
                  if (!document.querySelector('button[aria-label="Open profile menu"], button[aria-label="Open settings menu"]')) return null;
                  if (window.realmModelCatalog?.accountId === ${JSON.stringify(accountId)}) return null;
                  ${catalogScript}
                  return applyModelCatalog(${JSON.stringify(selectedCatalog)}, ${JSON.stringify(accountId)});
                })()`,
              },
              sessionId,
            );
          }
        }
      } catch (error) {
        if (child.exitCode !== null || child.signalCode !== null) break;
        if (
          !/Session with given id|No target with given id|Cannot find context|Execution context was destroyed|Target closed|timed out/i.test(
            error.message,
          )
        )
          throw error;
        attached.clear();
      }
      if (Date.now() > startupDeadline && !attached.size) {
        throw new Error("Codex did not open the account picker.");
      }
      await Promise.race([exited, delay(1200)]);
    }
  } catch (error) {
    console.error(
      "The account menu is unavailable. The switcher will wait for the desktop to exit.",
    );
    await exited;
  } finally {
    if (adding) live.cancel();
    await actionInProgress;
    await Promise.allSettled(limitReads.values());
  }
}
let closeControl;
try {
  gateway = await startModelGateway({
    selected: () => live.modelAccount,
    credentials: (id) => live.credentials(id),
    onCompleted: ({ id }) => {
      lastModelReply = id;
      void refreshPicker?.();
    },
    onResponse: ({ id, route, status }) => {
      if (status >= 400 && route.startsWith("/responses")) {
        console.log(
          `Model gateway: ${route} → ${id === "first" ? "workspace login" : "alternate login"} (${status})`,
        );
      }
    },
  });
  closeControl = await serveAccountControl(async ({ action, id }, signal, presentLogin) => {
    if (action === "limits") return live.readActive(id);
    if (controlMutation || pickerMutation)
      throw new Error("An account change is already in progress.");
    controlMutation = true;
    try {
      if (action === "add") {
        signal.throwIfAborted();
        const cancel = () => live.cancel();
        signal.addEventListener("abort", cancel, { once: true });
        try {
          await live.add(presentLogin);
        } finally {
          signal.removeEventListener("abort", cancel);
        }
      } else if (action === "select") {
        await switchModelAccount(id, (account) => live.listModels(account));
      } else if (action === "remove") {
        if (gateway.busy() && live.modelAccount === id)
          throw new Error("Wait for the current response to finish.");
        await live.removeAccount(id);
      } else throw new Error("Unknown account action.");
      void refreshPicker?.(true);
      return live.snapshot();
    } finally {
      controlMutation = false;
    }
  });
  await launch();
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
} finally {
  gateway?.close();
  await closeControl?.();
  await rm(readyPath, { force: true });
  await unlock();
}
