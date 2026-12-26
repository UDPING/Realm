import test from "node:test";
import assert from "node:assert/strict";
import {chmod, link, mkdir, mkdtemp, readFile, rm, stat, symlink, writeFile} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {createLiveAccounts} from "../shared/live-accounts.mjs";

const id = "2235a4e3-44fe-4c74-ab75-2c90628cf45f";
async function fixture(t) {
  const base = await mkdtemp(join(tmpdir(), "realm-private-"));
  t.after(() => rm(base, {recursive:true,force:true}));
  const storage = join(base, "realm");
  const registry = join(storage, "accounts.json");
  const workspaceState = join(base, "workspace");
  await mkdir(storage);
  await mkdir(workspaceState);
  const open = () => createLiveAccounts("unused", {storage, workspaceState});
  return {base, storage, registry, workspaceState, open};
}
test("profile validation rejects invalid paths without overwriting the registry", async t => {
  const {open, registry} = await fixture(t);
  for (const value of ["../outside", null, {}, "first"]) {
    const source = JSON.stringify({accounts:[{id:"first"},{id:value}]});
    await writeFile(registry, source);
    await assert.rejects(open(), /registry/);
    assert.equal(await readFile(registry,"utf8"), source);
  }
  await writeFile(registry, '{"private":"fixture-only"');
  await assert.rejects(open(), e => !String(e).includes("fixture-only"));
});

test("reject linked files without mutating external data", async t => {
  const {open, registry, base} = await fixture(t);
  const outside = join(base, "original");
  await writeFile(outside,"untouched");
  await link(outside,registry);
  await assert.rejects(open(), /Unsafe/);
  await rm(registry);
  const live = await open();
  const dir = await live.prepare(id);
  await link(outside,join(dir,"state","auth.json"));
  await assert.rejects(live.prepare(id),/Unsafe/);
  assert.equal(await readFile(outside,"utf8"),"untouched");
  await assert.rejects(live.prepare("../escape"), /Invalid/);
});

test("private permissions restored while workspace permissions stay unchanged",
  {skip:process.platform === "win32"}, async t => {
    const {storage, registry, workspaceState, open} = await fixture(t);
    const workspace = join(workspaceState, "auth.json");
    const content = JSON.stringify({tokens:{account_id:"fixture",access_token:"test"}});
    await writeFile(workspace,content);
    await chmod(workspace,0o640);
    await writeFile(registry,JSON.stringify({accounts:[{id:"first"},{id}]}));
    await chmod(registry,0o644);
    await chmod(storage,0o755);
    const live = await open();
    const profile = await live.prepare(id);
    const file = join(profile,"state","auth.json");
    await writeFile(file,content);
    await chmod(file,0o644);
    for (const key of [id,"first"]) assert.equal((await live.credentials(key)).account_id,"fixture");
    for (const [p, mode] of [[workspace,0o640],[file,0o600],[registry,0o600],[storage,0o700]])
      assert.equal((await stat(p)).mode & 0o777, mode);
    await rm(file);
    await symlink(workspace,file);
    await assert.rejects(live.credentials(id),/Unsafe/);
  });

test("serialized selection and removal cannot leave a dangling active profile", async t => {
  for (const selectFirst of [true,false]) {
    const {registry, open} = await fixture(t);
    await writeFile(registry, JSON.stringify({accounts:[{id:"first"},{id}]}));
    const live = await open();
    const changes = selectFirst
      ? [live.selectModel(id), live.removeAccount(id)]
      : [live.removeAccount(id), live.selectModel(id)];
    const results = await Promise.allSettled(changes);
    assert.deepEqual(results.map(r=>r.status), ["fulfilled","rejected"]);
    const restarted = await open();
    assert.equal(restarted.modelAccount, selectFirst ? id : "first");
    assert.equal(restarted.snapshot().accounts.some(row=>row.id===id), selectFirst);
  }
});

test("a malformed removal list never resurrects credentials", async t => {
  const {open,registry}=await fixture(t);
  for(const removedAccounts of ["first",["first"],[null],["../bad"]]) {
    await writeFile(registry,JSON.stringify({accounts:[{id:"first"}],removedAccounts}));
    await assert.rejects(open(),/registry/);
  }
});

test("only missing sign-ins request reauthentication, without removing accounts", async t => {
  const {open, registry, workspaceState} = await fixture(t);
  const original = JSON.stringify({accounts:[{id:"first"},{id}], modelAccount:id});
  await writeFile(registry, original);
  const live = await open();
  const secondary = join(await live.prepare(id), "state");
  for (const [key, directory] of [["first", workspaceState], [id, secondary]]) {
    const auth = join(directory, "auth.json");
    await assert.rejects(live.credentials(key), error => error.signInRequired === true);
    await writeFile(auth, '{"broken":"fixture-only"');
    await assert.rejects(live.credentials(key), error =>
      !error.signInRequired && !String(error).includes("fixture-only"));
    await writeFile(auth, JSON.stringify({tokens:{access_token:"fixture", account_id:key}}));
    assert.equal((await live.credentials(key)).account_id, key);
  }
  assert.equal(await readFile(registry, "utf8"), original);
  assert.equal((await open()).modelAccount, id);
});

test("an unavailable CLI reader leaves interrupted sign-ins intact for retry",
  {skip: process.platform === "win32"}, async t => {
    const {storage, workspaceState} = await fixture(t);
    const events = [];
    const live = await createLiveAccounts("/usr/bin/false", {
      storage, workspaceState, onLoginProgress: stage => events.push(stage)
    });
    const profiles = [id, "93357826-3abd-4582-97c1-451defbca446"];
    const contents = JSON.stringify({tokens:{account_id:"sample", access_token:"fixture"}});
    const files = [];
    for (const key of profiles) {
      const path = join(await live.prepare(key), "state", "auth.json");
      await writeFile(path, contents);
      files.push(path);
    }
    assert.equal(await live.recoverLogins(), 0);
    assert.deepEqual(events, profiles.map(() => "profile_recovery_deferred"));
    for (const path of files) assert.equal(await readFile(path, "utf8"), contents);
    assert.deepEqual(live.snapshot().accounts.map(row => row.id), ["first"]);
  });
