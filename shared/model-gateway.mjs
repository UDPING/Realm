import { createServer } from 'node:http';
import { randomBytes, timingSafeEqual } from 'node:crypto';
import { readFile, rename, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { Readable, Transform } from 'node:stream';
import { pipeline } from 'node:stream/promises';

const backend = 'https://chatgpt.com/backend-api/codex';
const configMarker = '# realm isolated model-account gateway';
const requestHeaders = new Set([
  'accept', 'content-type', 'content-encoding', 'originator', 'user-agent',
  'session-id', 'conversation-id', 'openai-beta', 'x-client-request-id'
]);

function observeCompletion(onCompleted) {
  let prefix = '';
  let completed = false;
  const stream = new Transform({
    transform(chunk, _encoding, done) {
      // Only inspect the first part of SSE lines. Never retain response content.
      const lines = chunk.toString().split('\n');
      for (const [index, line] of lines.entries()) {
        prefix += line.slice(0, Math.max(0, 96 - prefix.length));
        if (index === lines.length - 1) break;
        if (!completed && (/^event:\s*response\.completed\s*$/.test(prefix) ||
          /^data:\s*\{\s*"type"\s*:\s*"response\.completed"/.test(prefix))) {
          completed = true;
          onCompleted();
        }
        prefix = '';
      }
      done(null, chunk);
    }
  });
  return stream;
}

export async function startModelGateway({ selected, credentials, onResponse, onCompleted }) {
  const secret = randomBytes(24).toString('hex');
  const mount = '/' + secret;
  let inFlight = 0;
  function reject(res, status, message) {
    res.writeHead(status, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ error: { message } }));
  }

  const server = createServer(async (req, res) => {
    // Accept only local origin-form targets, before attempting URL parsing.
    // Browser requests and malformed targets must never reach the account reader.
    if (req.headers.origin || req.headers['sec-fetch-site'] === 'cross-site' ||
        !req.url?.startsWith('/') || req.url.startsWith('//') || req.url.includes('\\')) {
      return reject(res, 404, 'Unknown endpoint.');
    }
    let url;
    try { url = new URL(req.url, 'http://127.0.0.1'); }
    catch { return reject(res, 400, 'Invalid request target.'); }
    const supplied = Buffer.from(url.pathname.slice(1, secret.length + 1));
    if (supplied.length !== secret.length || !timingSafeEqual(supplied, Buffer.from(secret))) {
      return reject(res, 404, 'Unknown endpoint.');
    }
    const route = url.pathname.slice(mount.length);
    const inference = req.method === 'POST' && ['/responses', '/responses/compact'].includes(route);
    if (!inference && !(req.method === 'GET' && route === '/models')) {
      return reject(res, 404, 'Unknown Codex model endpoint.');
    }

    // Capture the account once per request. A retry after an explicit switch
    // must use the new account even when Codex reuses its turn ID.
    const id = selected();
    const controller = new AbortController();
    req.on('aborted', () => controller.abort());
    res.on('close', () => controller.abort());
    if (inference) inFlight++;
    try {
      const headers = new Headers();
      for (const [name, value] of Object.entries(req.headers)) {
        if (value && (requestHeaders.has(name) || name.startsWith('x-codex-'))) headers.set(name, value);
      }
      const tokens = await credentials(id);
      headers.set('authorization', 'Bearer ' + tokens.access_token);
      headers.set('chatgpt-account-id', tokens.account_id);
      const upstream = await fetch(backend + route + url.search, {
        method: req.method, headers, redirect: 'error', signal: controller.signal,
        ...(inference ? { body: req, duplex: 'half' } : {})
      });
      onResponse?.({ id, route, status: upstream.status });
      const returned = {};
      for (const [name, value] of upstream.headers) {
        if (name === 'content-type' || name === 'retry-after' || name === 'x-request-id' ||
          name.startsWith('x-ratelimit-') || name.startsWith('x-codex-')) returned[name] = value;
      }
      res.writeHead(upstream.status, returned);
      if (onCompleted && upstream.body && upstream.ok && route === '/responses') {
        await pipeline(Readable.fromWeb(upstream.body), observeCompletion(() => onCompleted?.({ id })), res);
      } else if (upstream.body) {
        await pipeline(Readable.fromWeb(upstream.body), res);
      } else res.end();
    } catch {
      if (res.headersSent) res.destroy();
      else if (!res.destroyed) reject(res, 502, 'Could not reach Codex using the selected model account.');
    } finally {
      if (inference) inFlight--;
    }
  });
  server.on('upgrade', (_req, socket) => {
    // The desktop client falls back to Responses streaming over HTTP.
    socket.end('HTTP/1.1 426 Upgrade Required\r\nConnection: close\r\n\r\n');
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  return {
    url: `http://127.0.0.1:${server.address().port}${mount}`,
    busy: () => inFlight > 0,
    close() { server.close(); server.closeAllConnections(); }
  };
}

export async function configureModelGateway(directory, url) {
  const configPath = join(directory, 'state', 'config.toml');
  const prefix = new RegExp('^openai_base_url\\s*=.*' + configMarker + '\\n', 'm');
  async function replace(update) {
    const current = await readFile(configPath, 'utf8');
    const next = update(current.replace(prefix, ''));
    if (next === current) return;
    const temporary = configPath + '.realm-' + randomBytes(6).toString('hex');
    await writeFile(temporary, next, { flag: 'wx', mode: 0o600 });
    await rename(temporary, configPath);
  }
  await replace(current => {
    if (/^openai_base_url\s*=/m.test(current)) throw new Error('The test profile already has a model endpoint configured.');
    return `openai_base_url = ${JSON.stringify(url)} ${configMarker}\n` + current;
  });
  return () => replace(current => current);
}
