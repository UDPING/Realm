import { createServer, createConnection } from 'node:net';
import { chmod, rm } from 'node:fs/promises';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { createLiveAccounts } from './live-accounts.mjs';

const root = join(homedir(), 'Library/Application Support/Codex Model Accounts');
const socket = join(root, 'control.sock');
const cli = '/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex';

function safeMessage(error) {
  // JSON parse errors can contain raw credentials and filesystem errors can
  // contain personal paths. Neither belongs in a dialog or launch log.
  return error.code != null || error instanceof SyntaxError || error instanceof TypeError
    ? 'Could not complete the account request. Check the session and try again.'
    : error.message;
}

export async function serveAccountControl(handle, path = socket) {
  await rm(path, { force: true });
  const server = createServer(connection => {
    let buffer = '';
    connection.setEncoding('utf8');
    connection.on('error', () => {});
    connection.on('data', chunk => {
      buffer += chunk;
      if (buffer.length > 4096) return connection.destroy();
      const end = buffer.indexOf('\n');
      if (end < 0) return;
      connection.removeAllListeners('data');
      // Keep consuming EOF so cancellation reaches a pending browser login.
      connection.resume();
      let request;
      try { request = JSON.parse(buffer.slice(0, end)); } catch { return connection.destroy(); }
      const lifetime = new AbortController();
      const cancel = () => lifetime.abort();
      connection.once('end', cancel);
      connection.once('close', cancel);
      Promise.resolve().then(() => handle(request, lifetime.signal,
        request.action === 'add' && request.streamLogin === true
          ? url => connection.write(JSON.stringify({ browser: url }) + '\n')
          : undefined)).then(
        result => connection.end(JSON.stringify({ result }) + '\n'),
        error => connection.end(JSON.stringify({ error: safeMessage(error) }) + '\n')
      );
    });
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(path, resolve);
  });
  await chmod(path, 0o600);
  return async () => {
    server.close();
    await rm(path, { force: true });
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
    connection.on('data', data => {
      text += data;
      if (text.length > 1_048_576) return connection.destroy(new Error('Account response too large.'));
      while (text.includes('\n')) {
        const end = text.indexOf('\n');
        let message;
        try { message = JSON.parse(text.slice(0, end)); }
        catch { return connection.destroy(new Error('Invalid account response.')); }
        if (!request.streamLogin || typeof message.browser !== 'string') break;
        process.stdout.write(JSON.stringify({ browser: message.browser }) + '\n');
        text = text.slice(end + 1);
      }
    });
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
    try { result = await remote({ action, id, streamLogin: watchInput }, lifetime.signal); }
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
        try {
          await live.add(watchInput ? url => console.log(JSON.stringify({ browser: url })) : undefined);
          result = live.snapshot();
        } finally {
          lifetime.signal.removeEventListener('abort', cancel);
        }
      }
      else if (action === 'remove') { await live.removeAccount(id); result = live.snapshot(); }
      else throw new Error('Open Codex with Realm before switching accounts.');
    }
    console.log(JSON.stringify(result));
  } catch (error) {
    if (!lifetime.signal.aborted) console.error(safeMessage(error));
    process.exitCode = 1;
  } finally { if (watchInput) process.stdin.destroy(); await unlock?.(); }
}
