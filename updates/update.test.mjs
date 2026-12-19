import { test } from "node:test";
import assert from "node:assert/strict";
import { generateKeyPairSync, sign, createHash } from "node:crypto";
import {
  mkdtemp,
  writeFile,
  readFile,
  readdir,
  rm,
  stat,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Readable } from "node:stream";
import {
  authenticate,
  pending,
  saveReceipt,
  newer,
  receive,
  replaceImage,
  verified,
  latest,
} from "./update.mjs";
const { publicKey, privateKey } = generateKeyPairSync("ed25519");
const payload = Buffer.from("sample download");
const asset = {
  size: payload.length,
  sha256: createHash("sha256").update(payload).digest("hex"),
};
function envelope(data) {
  const bytes = Buffer.from(JSON.stringify(data));
  return JSON.stringify({
    data: bytes.toString("base64"),
    signature: sign(null, bytes, privateKey).toString("base64"),
  });
}
const doc = {
  version: "1.7.1",
  product: "UDPING/Realm",
  assets: { appimage: asset },
};
test("strict version comparison prevents downgrade and path substitution", () => {
  assert.equal(newer("1.12.0", "1.9.9"), true);
  assert.equal(newer("1.6.0", "1.6.0"), false);
  assert.equal(newer("1.5.9", "1.6.0"), false);
  for (const x of ["../1.7.0", "1.7", "01.7.0", "1.7.0-preview", "v1.9.4"])
    assert.throws(() => newer(x, "1.6.0"));
});
test("reject substituted content, wrong public key, product and architecture", () => {
  const valid = envelope(doc);
  assert.equal(
    authenticate(valid, "appimage", publicKey).name,
    "Realm-1.7.1-Linux-amd64.AppImage",
  );
  assert.throws(() => authenticate(valid, "appimage"));
  assert.throws(() => authenticate(valid, "windows", publicKey));
  assert.throws(() =>
    authenticate(envelope({ ...doc, product: "other" }), "appimage", publicKey),
  );
  const changed = JSON.parse(valid);
  changed.data = Buffer.from("{}").toString("base64");
  assert.throws(() =>
    authenticate(JSON.stringify(changed), "appimage", publicKey),
  );
});
test("only pinned HTTPS release hosts may serve redirects", async (t) => {
  const original = global.fetch;
  t.after(() => {
    global.fetch = original;
  });
  let requests = 0;
  global.fetch = async () => {
    requests++;
    return Response.redirect("https://example.invalid/payload", 302);
  };
  await assert.rejects(latest("deb"));
  assert.equal(requests, 1);
});
test("corrupt or truncated downloads leave the original AppImage intact", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "realm updates "));
  t.after(() => rm(dir, { recursive: true, force: true }));
  const old = join(dir, "Realm.AppImage"),
    next = join(dir, "next");
  await writeFile(old, "previous");
  for (const input of [
    payload.subarray(1),
    Buffer.alloc(asset.size + 1),
    Buffer.alloc(asset.size),
  ]) {
    await assert.rejects(receive(Readable.from([input]), next, asset));
    assert.deepEqual(await readdir(dir), ["Realm.AppImage"]);
  }
  await receive(Readable.from([payload]), next, asset);
  assert.ok(await verified(next, asset));
  await assert.rejects(
    replaceImage(old, next, { ...asset, sha256: "0".repeat(64) }),
  );
  assert.equal(await readFile(old, "utf8"), "previous");
  await replaceImage(old, next, asset);
  assert.deepEqual(await readFile(old), payload);
  if (process.platform !== "win32")
    assert.equal((await stat(old)).mode & 0o777, 0o755);
});

test("Linux release entries bind architecture and package format independently", () => {
  const arm = envelope({ ...doc, assets: { armimage: asset, armdeb: asset } });
  assert.equal(authenticate(arm, "armimage", publicKey).name, "Realm-1.7.1-Linux-arm64.AppImage");
  assert.equal(authenticate(arm, "armdeb", publicKey).name, "Realm-1.7.1-Linux-arm64.deb");
  for (const target of ["appimage", "deb", "mac", "windows", "__proto__"])
    assert.throws(() => authenticate(arm, target, publicKey));
});

test("deferred updates require a newer signed receipt and matching local payload", async t => {
  const cache = await mkdtemp(join(tmpdir(), "realm-pending-"));
  t.after(() => rm(cache, { recursive: true, force: true }));
  const receipt = join(cache, "appimage.json");
  const path = join(cache, "Realm-1.7.1-Linux-amd64.AppImage");
  const check = () => pending(cache, "appimage", publicKey);
  assert.deepEqual(await check(), { state: "none" });
  await writeFile(receipt, envelope(doc));
  assert.deepEqual(await check(), { state: "none" });
  await writeFile(path, payload);
  assert.deepEqual(await check(), { state: "ready", version: doc.version });
  assert.deepEqual(await pending(cache, "appimage"), { state: "none" });
  await writeFile(path, Buffer.alloc(payload.length));
  assert.deepEqual(await check(), { state: "none" });
  await writeFile(receipt, envelope({ ...doc, version: "1.6.1" }));
  await writeFile(join(cache, "Realm-1.6.1-Linux-amd64.AppImage"), payload);
  assert.deepEqual(await check(), { state: "none" });
});

test("a newer verified receipt supersedes only the previous target", async t => {
  const cache = await mkdtemp(join(tmpdir(), "realm-receipt-"));
  t.after(() => rm(cache, { recursive: true, force: true }));
  const next = { ...doc, version: "1.7.2" };
  const save = release => saveReceipt(cache, "appimage", envelope(release), publicKey);
  const file = release => join(cache, "Realm-" + release.version + "-Linux-amd64.AppImage");
  const other = join(cache, "Realm-1.7.1-Linux-arm64.AppImage");
  for (const path of [file(doc), file(next), other]) await writeFile(path, payload);
  await save(doc);
  await assert.rejects(saveReceipt(cache, "appimage", envelope(next)));
  assert.deepEqual(await readFile(file(doc)), payload);
  await save(next);
  await assert.rejects(readFile(file(doc)), { code: "ENOENT" });
  await assert.rejects(save(doc));
  assert.deepEqual(await readFile(other), payload);
  assert.deepEqual(await pending(cache, "appimage", publicKey), {
    state: "ready", version: next.version,
  });
});
