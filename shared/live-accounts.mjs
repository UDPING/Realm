import { spawn, execFile } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { lstat, mkdir, mkdtemp, open, readdir, readFile, rename, rm, writeFile } from 'node:fs/promises';
import { constants } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';
import { promisify } from 'node:util';

const run = promisify(execFile);
const defaultRoot = join(homedir(), 'Library/Application Support/Realm Codex Account Test');

export function profileEnvironment(directory) {
  const profileHome = join(directory, 'home');
  const tmp = join(directory, 'tmp');
  const env = Object.fromEntries(
    ['PATH', 'USER', 'LOGNAME', 'LANG', 'LC_CTYPE', 'SHELL', 'CODEX_CA_CERTIFICATE', 'SSL_CERT_FILE']
      .filter(key => process.env[key]).map(key => [key, process.env[key]])
  );
  if (process.platform === 'win32') {
    for (const key of ['SystemRoot', 'ComSpec', 'PATHEXT', 'WINDIR']) {
      if (process.env[key]) env[key] = process.env[key];
    }
    Object.assign(env, { USERPROFILE: profileHome, APPDATA: profileHome, LOCALAPPDATA: profileHome, TEMP: tmp, TMP: tmp });
  }
  return {
    ...env,
    HOME: profileHome,
    CODEX_HOME: join(directory, 'state'),
    TMPDIR: tmp,
    XDG_CONFIG_HOME: profileHome,
    XDG_DATA_HOME: profileHome,
    XDG_CACHE_HOME: tmp,
    SPARKLE_UPDATE_INTERVAL_MINUTES: '0'
  };
}

async function openServer(cli, directory, overrides = [], environment = profileEnvironment(directory)) {
  const child = spawn(cli, ['app-server', '--listen', 'stdio://', ...overrides], {
    env: environment, cwd: directory, windowsHide: true, stdio: ['pipe', 'pipe', 'ignore']
  });
  const lines = createInterface({ input: child.stdout });
  const pending = new Map();
  let nextId = 0;
  let loginCompleted;
  let loginNotification;
  let closed = false;
  const requestError = new Error('Codex could not complete the account request.');

  function close() {
    if (closed) return;
    closed = true;
    for (const entry of pending.values()) entry.reject(requestError);
    pending.clear();
    loginCompleted?.(null);
    lines.close();
    child.kill();
  }

  child.once('error', close);
  child.once('exit', close);
  child.stdin.on('error', close);
  lines.on('line', line => {
    let message;
    try { message = JSON.parse(line); } catch { return; }
    if (message.method === 'account/login/completed') {
      loginNotification = message.params;
      loginCompleted?.(loginNotification);
    }
    if (message.method || !pending.has(message.id)) return;
    const entry = pending.get(message.id);
    pending.delete(message.id);
    if (message.error) {
      const error = new Error('Codex account request failed (' + String(message.error.code ?? 'unknown') + ').');
      error.code = message.error.code;
      error.signInRequired = /refresh.token.{0,50}(revoked|expired|reused|invalidated)|session has expired|refresh_token_(?:expired|revoked|reused)|not signed in|login required/i.test(message.error.message ?? '');
      error.revoked = /refresh.token.{0,50}(revoked|reused|invalidated)/i.test(message.error.message ?? '');
      entry.reject(error);
    }
    else entry.resolve(message.result);
  });

  async function request(method, params) {
    if (closed) throw requestError;
    const id = ++nextId;
    let timer;
    try {
      return await new Promise((resolve, reject) => {
        pending.set(id, { resolve, reject });
        timer = setTimeout(() => reject(requestError), method === 'accountSession/list' ? 1500 : 12_000);
        child.stdin.write(JSON.stringify({ id, method, params }) + '\n');
      });
    } finally {
      clearTimeout(timer);
      pending.delete(id);
    }
  }

  try {
    await request('initialize', {
      capabilities: { experimentalApi: true },
      clientInfo: { name: 'realm_codex_account_test', title: 'Codex Account Switcher Test', version: '0.1.0' }
    });
    child.stdin.write('{"method":"initialized"}\n');
  } catch (error) {
    close();
    throw error;
  }

  return {
    request,
    close,
    waitForLogin: () => loginNotification
      ? Promise.resolve(loginNotification)
      : new Promise(resolve => { loginCompleted = resolve; })
  };
}

function normalizeAccount(result) {
  const account = result?.account;
  if (account?.type !== 'chatgpt') return null;
  return {
    name: typeof account.email === 'string' && account.email ? account.email : 'ChatGPT account',
    plan: typeof account.planType === 'string' ? account.planType : ''
  };
}

export function usageWindow(window) {
  if (!window || !Number.isFinite(window.usedPercent)) return null;
  const minutes = window.windowDurationMins;
  const reset = Number.isFinite(window.resetsAt) && window.resetsAt > 0 &&
    window.resetsAt <= 8.64e12 ? window.resetsAt : undefined;
  return {
    remaining: Math.round(Math.max(0, Math.min(100, 100 - window.usedPercent))),
    label: minutes === 300 ? '5-hour' : minutes === 10080 ? 'Weekly' :
      Number.isFinite(minutes) ? (minutes % 60 === 0 ? minutes / 60 + '-hour' : minutes + '-minute') : 'Usage',
    resetsAt: reset,
    reset: reset ? new Date(reset * 1000).toLocaleString(undefined, {
      weekday: 'short', hour: 'numeric', minute: '2-digit'
    }) : ''
  };
}

// Only Realm-owned files are normalized. The workspace login is read-only.
async function privateDirectory(path) {
  await mkdir(path, { recursive: true, mode: 0o700 });
  const info = await lstat(path);
  if (!info.isDirectory()) throw Error('Unsafe Realm profile directory.');
  if (process.platform === 'win32') return;
  if (info.uid !== process.getuid()) throw Error('Unexpected Realm profile owner.');
  if (info.mode & 0o077) {
    const handle = await open(path, constants.O_RDONLY | constants.O_DIRECTORY | constants.O_NOFOLLOW);
    try { await handle.chmod(0o700); } finally { await handle.close(); }
  }
}

async function privateFile(path, parse = true) {
  const info = await lstat(path);
  if (!info.isFile() || info.nlink !== 1) throw Error('Unsafe Realm profile file.');
  const handle = await open(path, constants.O_RDONLY | (constants.O_NOFOLLOW ?? 0));
  try {
    const current = await handle.stat();
    if (current.ino !== info.ino || current.dev !== info.dev || current.nlink !== 1)
      throw Error('Realm profile file changed.');
    if (process.platform !== 'win32') {
      if (current.uid !== process.getuid()) throw Error('Unexpected Realm file owner.');
      if (current.mode & 0o077) await handle.chmod(0o600);
    }
    if (parse) {
      const raw = await handle.readFile('utf8');
      try { return JSON.parse(raw); }
      catch { throw Error('Unable to read saved Realm account data.'); }
    }
  } finally { await handle.close(); }
}

const validID = id => typeof id === 'string' && (id === 'first' || /^[a-f0-9-]{36}$/i.test(id));
function binding(tokens) {
  if (!tokens?.account_id || typeof tokens.account_id !== 'string') throw Error('Sign in to this account again.');
  return createHash('sha256').update(tokens.account_id).digest('hex');
}

function missingOnly(error) {
  if (error.code !== 'ENOENT') throw error;
}

export async function createLiveAccounts(cli, {
  storage = defaultRoot, workspaceState, onLoginProgress = () => {},
  openBrowser = url => run('/usr/bin/open', [url]).catch(() => {
    throw Error('Could not open the browser. Try Add Account in Realm.');
  })
} = {}) {
  const root = storage;
  await privateDirectory(root);
  await privateDirectory(join(root, 'profiles'));
  const registry = join(root, 'accounts.json');
  let state;
  try { state = await privateFile(registry); }
  catch (error) {
    if (error.code !== 'ENOENT') throw error;
    state = { active: 'first', accounts: [{ id: 'first', name: 'ChatGPT account', plan: '' }] };
  }
  if (!Array.isArray(state?.accounts) || !state.accounts.some(row => row?.id === 'first') ||
      (state.removedAccounts !== undefined && (!Array.isArray(state.removedAccounts) ||
        state.removedAccounts.some(id => !validID(id) || id === 'first'))) ||
      state.accounts.some(row => !validID(row?.id)) ||
      new Set(state.accounts.map(row => row.id)).size !== state.accounts.length ||
      !state.accounts.some(row => row.id === (state.modelAccount ?? 'first')))
    throw Error('Invalid Realm account registry.');
  const directory = id => {
    if (!validID(id)) throw Error('Invalid Realm profile.');
    return join(root, 'profiles', id);
  };
  let login;
  let pendingSave = Promise.resolve();
  const refreshes = new Map();
  const limitReads = new Map();

  async function prepare(id) {
    const dir = directory(id);
    const env = profileEnvironment(dir);
    await privateDirectory(dir);
    await Promise.all([env.HOME, env.CODEX_HOME, env.TMPDIR, join(dir, 'app')]
      .map(privateDirectory));
    await Promise.all(['config.toml', 'auth.json'].map(name =>
      privateFile(join(env.CODEX_HOME, name), false).catch(missingOnly)));
    await writeFile(join(env.CODEX_HOME, 'config.toml'),
      'cli_auth_credentials_store = "file"\n[analytics]\nenabled = false\n', { mode: 0o600, flag: 'wx' })
      .catch(error => { if (error.code !== 'EEXIST') throw error; });
    return dir;
  }

  function save(change) {
    const commit = pendingSave.then(async () => {
      const next = change(state);
      const temporary = registry + '.' + randomUUID();
      try {
        const file = await open(temporary, 'wx', 0o600);
        try {
          await file.writeFile(JSON.stringify(next));
          await file.sync();
        } finally { await file.close(); }
        await rename(temporary, registry);
        state = next;
      } finally {
        await rm(temporary, { force: true });
      }
    });
    pendingSave = commit.catch(() => {});
    return commit;
  }

  function snapshot() {
    return { active: state.active, accounts: state.accounts.map(({ id, name, plan }) => ({ id, name, plan })) };
  }

  function needsLogin() {
    return Object.assign(new Error('Sign in to this account again.'), { signInRequired: true });
  }

  async function workspaceAuth() {
    const raw = await readFile(join(workspaceState, 'auth.json'), 'utf8').catch(error => {
      if (error.code === 'ENOENT') throw needsLogin();
      throw error;
    });
    try { return JSON.parse(raw); }
    catch { throw Error('Unable to read the Codex workspace sign-in.'); }
  }

  async function storedTokens(id, prepared) {
    const auth = workspaceState && id === 'first'
      ? await workspaceAuth()
      : await privateFile(join(prepared ?? await prepare(id), 'state', 'auth.json')).catch(error => {
          if (error.code === 'ENOENT') throw needsLogin();
          throw error;
        });
    if (!auth.tokens?.access_token || !auth.tokens?.account_id) throw needsLogin();
    const expected = state.accounts.find(row => row.id === id)?.binding;
    if (expected && expected !== binding(auth.tokens)) throw Error('Account identity changed. Sign in again.');
    return auth.tokens;
  }

  // Local display metadata only. Never use these claims to authorize actions.
  async function signInName(id, email) {
    if (!email || !state.accounts.some(row => row.id === id && row.name === email)) return;
    try {
      const { id_token } = await storedTokens(id);
      const payload = id_token?.split('.')[1];
      if (!payload) return;
      const claims = JSON.parse(Buffer.from(payload, 'base64url').toString('utf8'));
      if (claims.email !== email || typeof claims.name !== 'string') return;
      const name = claims.name.trim();
      if (name && name !== email && !/[\p{Cc}]/u.test(name)) return name;
    } catch {
      // Some sign-in methods provide no local profile.
    }
  }

  async function withAccountReader(id, overrides, read) {
    if (!state.accounts.some(account => account.id === id)) throw new Error('Unknown model account.');
    const workspace = workspaceState && id === 'first';
    const dir = workspace ? await mkdtemp(join(tmpdir(), 'realm-account-reader-')) : await prepare(id);
    if (!workspace) {
      await storedTokens(id, dir);
    }
    let server;
    try {
      const environment = profileEnvironment(dir);
      if (workspace) {
        await Promise.all([environment.HOME, environment.CODEX_HOME, environment.TMPDIR]
          .map(path => mkdir(path, { mode: 0o700 })));
        const auth = await workspaceAuth();
        // This read-only helper must neither join the desktop enrollment nor rotate its OAuth session.
        if (auth.tokens) auth.tokens.refresh_token = '';
        await writeFile(join(environment.CODEX_HOME, 'auth.json'), JSON.stringify(auth), { mode: 0o600 });
        await writeFile(join(environment.CODEX_HOME, 'config.toml'),
          'cli_auth_credentials_store = "file"\n', { mode: 0o600 });
      }
      server = await openServer(cli, dir, overrides, environment);
      return await read(server);
    } finally {
      server?.close();
      if (workspace) await rm(dir, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 });
    }
  }

  async function remember(id, name, plan) {
    const account = state.accounts.find(row => row.id === id);
    if (!account || !name || typeof name !== 'string') return;
    const identity = { name, plan: typeof plan === 'string' ? plan : '' };
    if (identity.name !== account.name || identity.plan !== account.plan) {
      await save(current => ({
        ...current,
        accounts: current.accounts.map(row => row.id === id ? { ...row, ...identity } : row)
      }));
    }
  }

  return {
    remember,
    prepare,
    withAccountReader,
    signInName,
    snapshot,
    async readActive(id = state.active) {
      if (limitReads.has(id)) return limitReads.get(id);
      const pending = withAccountReader(id, [], async server => {
        const identity = normalizeAccount(await server.request('account/read', { refreshToken: false }));
        if (!identity) return { limits: [], signedIn: false };
        await remember(id, identity.name, identity.plan);
        const result = await server.request('account/rateLimits/read');
        const limits = result?.rateLimitsByLimitId?.codex ?? result?.rateLimits;
        return { limits: [usageWindow(limits?.primary), usageWindow(limits?.secondary)].filter(Boolean), signedIn: true };
      }).finally(() => limitReads.delete(id));
      limitReads.set(id, pending);
      return pending;
    },
    get modelAccount() {
      return state.modelAccount ?? 'first';
    },
    async credentials(id) {
      if (!state.accounts.some(account => account.id === id)) throw new Error('Unknown model account.');
      const tokens = await storedTokens(id);
      let expiration;
      try {
        const claims = JSON.parse(Buffer.from(tokens.access_token.split('.')[1], 'base64url'));
        expiration = claims.exp;
      } catch {}
      // The desktop owns the workspace login and refreshes it itself.
      if ((workspaceState && id === 'first') ||
          !Number.isFinite(expiration) || expiration * 1000 > Date.now() + 60_000) return tokens;
      if (!refreshes.has(id)) {
        refreshes.set(id, (async () => {
          const server = await openServer(cli, await prepare(id));
          try {
            const account = await server.request('account/read', { refreshToken: true });
            if (!normalizeAccount(account)) throw new Error('Sign in to the selected model account again.');
            return await storedTokens(id);
          } finally {
            server.close();
          }
        })().finally(() => refreshes.delete(id)));
      }
      return refreshes.get(id);
    },
    async listModels(id) {
      return withAccountReader(id, [
        '-c', 'openai_base_url="https://chatgpt.com/backend-api/codex"'
      ], async server => {
        const catalog = await server.request('model/list', { includeHidden: true, limit: 100 });
        if (!Array.isArray(catalog?.data) || !catalog.data.some(model => !model.hidden)) {
          throw new Error('Codex returned an empty model catalog.');
        }
        return catalog;
      });
    },
    async selectModel(id) {
      await save(current => {
        if (!current.accounts.some(account => account.id === id)) throw new Error('Account is unavailable.');
        return { ...current, modelAccount: id };
      });
    },
    async removeAccount(id) {
      await save(current => {
        if (id === 'first') throw new Error('The workspace account stays connected to Codex.');
        if (current.modelAccount === id) throw new Error('Switch accounts before removing this one.');
        if (!current.accounts.some(account => account.id === id)) throw new Error('Account is unavailable.');
        return {
          ...current,
          accounts: current.accounts.filter(account => account.id !== id),
          removedAccounts: [...new Set([...(current.removedAccounts ?? []), id])]
        };
      });
    },
    async recoverLogins() {
      const profiles = join(root, 'profiles');
      const entries = await readdir(profiles, { withFileTypes: true }).catch(error => {
        if (error.code === 'ENOENT') return [];
        throw error;
      });
      let recovered = 0;
      for (const entry of entries) {
        if (!entry.isDirectory() || !/^[a-f0-9-]{36}$/i.test(entry.name) ||
          state.accounts.some(account => account.id === entry.name) || state.removedAccounts?.includes(entry.name)) continue;
        const dir = await prepare(entry.name).catch(() => null);
        if (!dir) continue;
        const authenticated = await privateFile(join(dir, 'state', 'auth.json'))
          .then(auth => Boolean(auth.tokens?.access_token)).catch(() => false);
        if (!authenticated) continue;
        let server;
        try {
          server = await openServer(cli, dir);
          const identity = normalizeAccount(await server.request('account/read', { refreshToken: false }));
          if (!identity || state.accounts.some(account => account.name.toLowerCase() === identity.name.toLowerCase())) continue;
          const hash = binding(await storedTokens(entry.name, dir));
          await save(current => ({ ...current, accounts: [...current.accounts, { id: entry.name, ...identity, binding: hash }] }));
          recovered++;
        } catch (error) {
          // One interrupted or unreadable profile must not prevent recovery
          // of another. Preserve the original files for a later retry.
          if (!error.signInRequired) onLoginProgress('profile_recovery_deferred');
        } finally {
          server?.close();
        }
      }
      return recovered;
    },
    async add(presentLogin = openBrowser) {
      if (login) throw new Error('A sign-in is already in progress.');
      const attempt = { id: randomUUID(), cancelled: false };
      const progress = stage => onLoginProgress(stage);
      login = attempt;
      let server, timer, saved = false;
      try {
        progress('starting');
        server = await openServer(cli, await prepare(attempt.id));
        attempt.close = server.close;
        if (attempt.cancelled) return;
        const completed = server.waitForLogin();
        progress('requesting_browser_login');
        const result = await server.request('account/login/start', { type: 'chatgpt' });
        const url = URL.parse(result?.authUrl);
        if (!url || url.href.length > 16384) throw new Error('Codex returned an unexpected sign-in address.');
        if (url.username || url.password || url.port || url.protocol !== 'https:' || !['auth.openai.com', 'chatgpt.com', 'auth0.openai.com'].includes(url.hostname)) {
          throw new Error('Codex returned an unexpected sign-in address.');
        }
        if (attempt.cancelled) return;
        await presentLogin(url.href);
        progress('waiting_for_browser');
        const notification = await Promise.race([completed, new Promise(resolve => {
          timer = setTimeout(() => resolve(null), 10 * 60_000);
        })]);
        if (attempt.cancelled) return;
        if (!notification?.success) {
          progress(notification ? 'browser_login_failed' : 'browser_login_timed_out');
          throw new Error('Browser sign-in did not finish. Try Add account again.');
        }
        if (notification.loginId && notification.loginId !== result.loginId) {
          throw new Error('Codex returned a different sign-in session. Try Add account again.');
        }
        progress('reading_signed_in_account');
        let identity;
        for (let attempt = 0; attempt < 3 && !identity; attempt++) {
          identity = normalizeAccount(await server.request('account/read', { refreshToken: false }));
          if (!identity) await new Promise(resolve => setTimeout(resolve, 150));
        }
        if (attempt.cancelled) return;
        if (!identity) throw new Error('Codex did not return a ChatGPT account.');
        const hash = binding(await storedTokens(attempt.id));
        const existing = identity.name !== 'ChatGPT account' && state.accounts.find(
          row => row.name?.toLowerCase() === identity.name.toLowerCase());
        if (existing) {
          // A new login may repair an expired profile, never replace a healthy
          // session or move a workspace to a different account.
          let expired = false;
          if (existing.id !== 'first' && (!existing.binding || existing.binding === hash)) {
            try {
              expired = await withAccountReader(existing.id, [], async reader =>
                (await reader.request('account/read', { refreshToken: false }))?.account === null);
            } catch (error) {
              if (!error.signInRequired) throw error;
              expired = true;
            }
          }
          if (!expired) {
            attempt.discard = true;
            throw new Error('That account is already added. Choose a different account in the browser.');
          }
        }
        if (attempt.cancelled) return;
        progress('saving_account');
        await save(current => {
          const row = { id: attempt.id, ...identity, binding: hash };
          if (!existing) return { ...current, accounts: [...current.accounts, row] };
          if (!current.accounts.some(a => a.id === existing.id)) throw Error('Account changed. Try again.');
          return {
            ...current,
            accounts: current.accounts.map(a => a.id === existing.id ? row : a),
            modelAccount: current.modelAccount === existing.id ? row.id : current.modelAccount,
            removedAccounts: [...new Set([...(current.removedAccounts ?? []), existing.id])]
          };
        });
        saved = true;
        progress('account_added');
      } catch (error) {
        if (attempt.cancelled) return;
        progress('failed');
        throw error;
      } finally {
        clearTimeout(timer);
        server?.close();
        login = undefined;
        if (!saved) {
          // Preserve completed credentials so a transient account/read or save
          // failure can be recovered instead of silently discarding the login.
          let authenticated = false;
          try {
            const auth = await privateFile(join(directory(attempt.id), 'state', 'auth.json'));
            authenticated = Boolean(auth.tokens?.access_token);
          } catch {}
          if (attempt.cancelled || attempt.discard || !authenticated) {
            // Windows can briefly hold the CLI working directory after exit.
            await rm(directory(attempt.id), { recursive: true, force: true, maxRetries: 8, retryDelay: 85 });
          }
          else progress('credentials_preserved');
        }
      }
    },
    cancel() {
      if (!login) return;
      login.cancelled = true;
      login.close?.();
    },
    async lock() {
      const path = join(root, 'launcher.lock');
      const acquire = () => open(path, 'wx', 0o600);
      let handle;
      try { handle = await acquire(); } catch (error) {
        if (error.code !== 'EEXIST') throw error;
        const pid = Number(await readFile(path, 'utf8'));
        if (!Number.isSafeInteger(pid) || pid <= 1) throw new Error('The account switcher launcher is starting.');
        try {
          process.kill(pid, 0);
        } catch (signalError) {
          if (signalError.code !== 'ESRCH') throw signalError;
          await rm(path);
          handle = await acquire();
        }
        if (!handle) throw new Error('The account switcher is already running.');
      }
      await handle.writeFile(String(process.pid));
      await handle.close();
      return () => rm(path, { force: true });
    }
  };
}
