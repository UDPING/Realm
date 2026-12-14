import { createServer, createConnection } from 'node:net';
import { chmod, rm } from 'node:fs/promises';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { createLiveAccounts } from './live-accounts.mjs';

const root = join(homedir(), 'Library/Application Support/Codex Model Accounts');
const socket = join(root, 'control.sock');
const cli = '/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex';

export async function serveAccountControl(handle) {
  await rm(socket, { force: true });
  const server = createServer(connection => {
    let buffer = '';
    connection.setEncoding('utf8');
    connection.on('error', () => {});
    connection.on('data', chunk => {
      buffer += chunk;
      if (buffer.length > 4096) return connection.destroy();
      const end = buffer.indexOf('\n');
      if (end < 0) return;
      connection.pause();
      let request;
      try { request = JSON.parse(buffer.slice(0, end)); } catch { return connection.destroy(); }
      const lifetime = new AbortController();
      const cancel = () => lifetime.abort();
      connection.once('end', cancel);
      connection.once('close', cancel);
      Promise.resolve().then(() => handle(request, lifetime.signal)).then(
        result => connection.end(JSON.stringify({ result }) + '\n'),
        error => connection.end(JSON.stringify({ error: error.message }) + '\n')
      );
    });
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(socket, resolve);
  });
  await chmod(socket, 0o600);
  return async () => {
    server.close();
    await rm(socket, { force: true });
  };
}

function remote(request, signal) {
  return new Promise((resolve, reject) => {
    signal?.throwIfAborted();
    const connection = createConnection({ path: socket, signal });
    let text = '';
    connection.setEncoding('utf8');
    connection.setTimeout(11 * 60_000, () => connection.destroy(new Error('Account request timed out.')));
    connection.on('connect', () => connection.write(JSON.stringify(request) + '\n'));
    connection.on('data', data => { text += data; });
    connection.on('error', reject);
    connection.on('end', () => {
      try {
        const response = JSON.parse(text);
        response.error ? reject(new Error(response.error)) : resolve(response.result);
      } catch (error) { reject(error); }
    });
  });
}

if (process.argv[1]?.endsWith('/account-control.mjs')) {
  const [action, id] = process.argv.slice(2);
  const lifetime = new AbortController();
  const watchInput = action === 'add' && process.argv.includes('--watch-input');
  if (watchInput) {
    process.stdin.once('end', () => lifetime.abort());
    process.stdin.resume();
  }
  let unlock;
  try {
    let result;
    try { result = await remote({ action, id }, lifetime.signal); }
    catch (error) {
      if (!['ENOENT', 'ECONNREFUSED'].includes(error.code)) throw error;
      const live = await createLiveAccounts(cli, {
        storage: root, workspaceState: join(homedir(), '.codex')
      });
      unlock = await live.lock();
      if (action === 'limits') result = await live.readActive(id);
      else if (action === 'add') {
        lifetime.signal.throwIfAborted();
        const cancel = () => live.cancel();
        lifetime.signal.addEventListener('abort', cancel, { once: true });
        try { await live.add(); result = live.snapshot(); }
        finally { lifetime.signal.removeEventListener('abort', cancel); }
      }
      else if (action === 'remove') { await live.removeAccount(id); result = live.snapshot(); }
      else throw new Error('Open Codex with Realm before switching accounts.');
    }
    console.log(JSON.stringify(result));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  } finally { if (watchInput) process.stdin.destroy(); await unlock?.(); }
}
