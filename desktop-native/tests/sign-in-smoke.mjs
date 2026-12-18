// Run explicitly with the packaged Node runtime and a staged service directory.
// A real CLI generates the URL. No browser, account credentials or clipboard are used.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdtemp, readFile, readdir, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { createInterface } from 'node:readline';

const entry = resolve(process.argv[2], 'service.mjs');
const home = await mkdtemp(join(tmpdir(), 'realm-login-'));
const root = join(home, 'realm');
const env = { HOME:home, USERPROFILE:home, APPDATA:home, LOCALAPPDATA:home,
  CODEX_HOME:join(home, 'empty'), TMPDIR:home, TEMP:home, TMP:home };
for (const key of ['PATH','SystemRoot','WINDIR','ComSpec','PATHEXT','LANG']) {
  if (process.env[key]) env[key] = process.env[key];
}
const child = spawn(process.execPath, [entry, root], { env, cwd:home, stdio:'pipe' });
const exit = once(child, 'close');
const timeout = setTimeout(() => child.kill(), 45000);
const send = action => child.stdin.write(JSON.stringify({action}) + '\n');
let step = 'startup';
let leaked = false;
let errors = '';
child.stderr.setEncoding('utf8');
child.stderr.on('data', chunk => { errors += chunk; });
try {
  for await (const line of createInterface({input:child.stdout})) {
    const message = JSON.parse(line);
    assert.ok(!message.fatal && !message.error, 'Service failed during ' + step);
    if (message.browser) {
      assert.equal(step, 'add');
      const url = URL.parse(message.browser);
      assert.ok(url && url.protocol === 'https:' && !url.username && !url.password && !url.port &&
        ['auth.openai.com','auth0.openai.com','chatgpt.com'].includes(url.hostname));
      step = 'cancel';
      send('cancel');
      continue;
    }
    leaked ||= line.includes('https://');
    if (message.accounts && !message.busy) {
      assert.equal(message.accounts.length, 1);
      if (step === 'startup') {
        step = 'add';
        send('add');
      } else if (step === 'cancel') {
        step = 'quit';
        send('quit');
        child.stdin.end();
      }
    }
  }
  assert.equal((await exit)[0], 0);
  assert.equal(step, 'quit');
  const log = await readFile(join(root, 'launcher.log'), 'utf8');
  assert.ok(!leaked && !errors.includes('https://') && !log.includes('https://'));
  assert.equal((await readdir(join(root, 'profiles'))).length, 0);
  console.log('PASS: real sign-in link, cancellation, profile cleanup and log privacy');
} finally {
  clearTimeout(timeout);
  if (child.exitCode == null && child.signalCode == null) child.kill();
  await exit;
  await rm(home, { recursive:true, force:true, maxRetries:6 });
}
