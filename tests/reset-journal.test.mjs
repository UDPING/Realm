import assert from 'node:assert/strict';
import test from 'node:test';
import { mkdtemp, readdir, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { submitReset } from '../shared/reset-journal.mjs';

test('unconfirmed resets reuse the original key across helper restarts', async t => {
  const root = await mkdtemp(join(tmpdir(), 'realm-reset-'));
  t.after(() => rm(root, { recursive:true, force:true }));
  const input = ['reset@example.test', 'credit', '1'];
  const keys = [];
  const retry = (args, outcome) => submitReset(root, 'first', args, async ([key]) => {
    keys.push(key);
    if (!outcome) throw Error('interrupted');
    return {outcome};
  });
  await assert.rejects(retry(input), /interrupted/);
  const [record] = await readdir(root);
  assert.doesNotMatch(await readFile(join(root, record), 'utf8'), /example|credit/);
  await assert.rejects(retry(input, 'unknown'), /Unconfirmed/);
  await retry([input[0], 'different', '1'], 'reset');
  await retry(input, 'alreadyRedeemed');
  assert.equal(keys[0], keys[1]);
  assert.equal(keys[0], keys[3]);
  assert.notEqual(keys[0], keys[2]);
  assert.deepEqual(await readdir(root), []);
});

test('Mac helper validates the balance and reuses a key after process exit',
  { skip: process.platform === 'win32' }, async t => {
    const { copyFile, chmod, mkdir, writeFile } = await import('node:fs/promises');
    const { spawnSync } = await import('node:child_process');
    const { randomUUID } = await import('node:crypto');
    const home = await mkdtemp(join(tmpdir(), 'realm-usage-'));
    t.after(() => rm(home, { recursive:true, force:true }));
    const cli = join(home, 'fixture.cjs');
    await copyFile(new URL('../desktop-native/tests/fixture-cli.cjs', import.meta.url), cli);
    await chmod(cli, 0o700);
    for (const file of ['inspect.mjs', 'reset-journal.mjs', 'live-accounts.mjs']) {
      await copyFile(new URL('../shared/' + file, import.meta.url), join(home, file));
    }
    const script = await readFile(new URL('../shared/limits.mjs', import.meta.url), 'utf8');
    const local = script.replace(/^const cli = .*;$/m, 'const cli = join(homedir(), "fixture.cjs");');
    assert.ok(!local.includes('/Applications/'));
    const entry = join(home, 'limits.mjs');
    await writeFile(entry, local);
    const id = randomUUID();
    const email = 'fixture@example.test';
    const storage = join(home, 'Library/Application Support/Codex Model Accounts');
    const profile = join(storage, 'profiles', id, 'state');
    await mkdir(profile, {recursive:true});
    await writeFile(join(storage,'accounts.json'), JSON.stringify({accounts:[{id:'first'}, {id,name:email}]}));
    await writeFile(join(profile,'auth.json'), JSON.stringify({tokens:{account_id:email,access_token:'fixture-only'}}));
    const run = (action, input) => spawnSync(process.execPath, [entry, action, id], {
      env:{HOME:home, PATH:process.env.PATH}, encoding:'utf8', timeout:5000, input:JSON.stringify(input)
    });
    const scenario = opts => writeFile(join(home, 'scenario'), JSON.stringify(opts));
    await scenario({uncertain:true});
    const value = JSON.parse(run('limits').stdout);
    assert.equal(value.banked, 2);
    const input = [email, value.creditID, String(value.banked)];
    assert.equal(run('redeem', [email, value.creditID, '1']).status, 1);
    assert.equal(run('redeem', input).status, 1);
    await scenario({});
    assert.equal(JSON.parse(run('redeem', input).stdout).outcome, 'reset');
    assert.equal(JSON.parse(run('limits').stdout).banked, 1);
    const calls = (await readFile(join(home, 'calls'), 'utf8')).trim().split('\n')
      .map(line => JSON.parse(line)).filter(call => call.method.endsWith('/consume'));
    assert.equal(calls.length, 2);
    assert.equal(calls[0].params.idempotencyKey, calls[1].params.idempotencyKey);
  });
