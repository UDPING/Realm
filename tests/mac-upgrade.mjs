// Usage: node tests/mac-upgrade.mjs <older Realm.app> <candidate DMG> <candidate Realm.app> [signed manifest]
// The updater runs only under a temporary copy of the old bundle.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash, generateKeyPairSync, sign } from 'node:crypto';
import { mkdtemp, realpath, mkdir, copyFile, readFile, writeFile, rm } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { tmpdir } from 'node:os';

assert.equal(process.platform, 'darwin');
const [previous, disk, candidate, manifest] = process.argv.slice(2).map(arg => resolve(arg));
const run = (program, ...args) => execFileSync(program, args, { encoding:'utf8', timeout:120000 }).trim();
const versionOf = app => run('/usr/bin/plutil', '-extract', 'CFBundleShortVersionString', 'raw',
  join(app, 'Contents/Info.plist'));
const version = versionOf(candidate);
const old = versionOf(previous);
assert.ok(/^\d+\.\d+\.\d+$/.test(version));
assert.ok(version.localeCompare(old, 'en', { numeric:true }) > 0);
for (const app of [previous, candidate]) run('/usr/bin/codesign', '--verify', '--deep', '--strict', app);

const root = await mkdtemp(join(await realpath(tmpdir()), 'realm-upgrade-'));
try {
  const app = join(root, 'Realm.app');
  const cache = join(root, 'cache');
  const updates = join(cache, 'updates');
  const resources = join(app, 'Contents/Resources');
  const node = join(app, 'Contents/MacOS/node');
  const receipt = join(updates, 'mac.json');
  const apply = () => JSON.parse(run(node, join(resources, 'update.mjs'), 'mac', cache, 'apply', version));
  await mkdir(updates, {recursive:true});
  run('/usr/bin/ditto', previous, app);
  // The fixture must never follow an app symlink back to a real installation.
  for (const file of [node, join(resources, 'update.mjs'), join(resources, 'public.pem')]) {
    assert.equal(await realpath(file), file);
  }
  const bytes = await readFile(disk);
  if (manifest) {
    // Exercise the shipping trust chain with the previous release's unmodified key.
    await copyFile(manifest, receipt);
  } else {
    const { privateKey, publicKey } = generateKeyPairSync('ed25519');
    await writeFile(join(resources, 'public.pem'), publicKey.export({type:'spki', format:'pem'}));
    const sha256 = createHash('sha256').update(bytes).digest('hex');
    const data = Buffer.from(JSON.stringify({
      product:'UDPING/Realm', version, assets:{mac:{size:bytes.length, sha256}}
    }));
    await writeFile(receipt, JSON.stringify({
      data:data.toString('base64'), signature:sign(null, data, privateKey).toString('base64')
    }));
  }
  const target = join(updates, 'Realm-' + version + '-macOS-universal.dmg');
  await writeFile(target, bytes.subarray(0, 1024));
  assert.throws(apply, error => error.status === 1 && JSON.parse(error.stdout).state === 'failed');
  assert.equal(versionOf(app), old);
  await copyFile(disk, target);
  assert.equal(apply().state, 'installed');
  run('/usr/bin/codesign', '--verify', '--deep', '--strict', app);
  assert.equal(versionOf(app), version);
  for (const path of ['MacOS/ModelAccounts','Resources/public.pem','Resources/live-accounts.mjs','Resources/inspect.mjs']) {
    run('/usr/bin/cmp', join(app, 'Contents', path), join(candidate, 'Contents', path));
  }
  console.log('Verified truncated package rejection and isolated upgrade', old, 'to', version);
} finally {
  await rm(root, { recursive:true, force:true });
}
