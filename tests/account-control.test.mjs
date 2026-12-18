import test from 'node:test';
import assert from 'node:assert/strict';
import { createConnection } from 'node:net';
import { once } from 'node:events';
import { createInterface } from 'node:readline';
import { mkdtemp, rm } from 'node:fs/promises';
import { join } from 'node:path';
import { serveAccountControl } from '../shared/account-control.mjs';

test('private sign-in events only go to the requester and disconnect aborts the worker',
  { skip: process.platform === 'win32', timeout: 5000 }, async t => {
    const dir = await mkdtemp('/tmp/realm-control-');
    const path = join(dir, 'test.sock');
    const cancelled = Promise.withResolvers();
    const close = await serveAccountControl(async (request, signal, present) => {
      if (request.action !== 'add') throw new SyntaxError('private fixture');
      if (!present) return 'legacy';
      present('https://auth.openai.com/example');
      await once(signal, 'abort');
      cancelled.resolve();
    }, path);
    t.after(async () => {
      await close();
      await rm(dir, { recursive: true, force: true });
    });
    async function read(request) {
      const client = createConnection(path);
      const lines = createInterface({ input: client });
      try {
        client.write(JSON.stringify(request) + '\n');
        return JSON.parse((await once(lines, 'line'))[0]);
      } finally {
        lines.close();
        client.destroy();
      }
    }
    assert.deepEqual(await read({action:'add'}), {result:'legacy'});
    assert.deepEqual(await read({action:'add', streamLogin:true}), {browser:'https://auth.openai.com/example'});
    await cancelled.promise;
    assert.doesNotMatch((await read({action:'limits', streamLogin:true})).error, /private fixture/);
  });
