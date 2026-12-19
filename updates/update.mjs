// Realm release protocol. A signed manifest binds every target to a version, size and digest.
import { createHash, randomUUID, verify } from "node:crypto";
import { createReadStream, createWriteStream } from "node:fs";
import {
  access,
  chmod,
  copyFile,
  mkdir,
  mkdtemp,
  readFile,
  realpath,
  rename,
  rm,
  stat,
  writeFile,
  constants,
} from "node:fs/promises";
import { join, dirname, basename, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { execFile, spawn } from "node:child_process";
import { promisify } from "node:util";
import { pipeline } from "node:stream/promises";
import { Transform } from "node:stream";
const run = promisify(execFile);
export const current = "1.6.2";
export const base = "https://github.com/UDPING/Realm/releases/";
export const targets = {
  mac: "macOS-universal.dmg",
  windows: "Windows-x64.exe",
  deb: "Linux-amd64.deb",
  appimage: "Linux-amd64.AppImage",
  armdeb: "Linux-arm64.deb",
  armimage: "Linux-arm64.AppImage",
};
export const publicKey = await readFile(
  new URL("./public.pem", import.meta.url),
);
export const filename = (v, k) => "Realm-" + v + "-" + targets[k];
function requireValid(ok) {
  if (!ok) throw Error("Invalid release");
}
export function newer(a, b) {
  const parse = (v) => {
    requireValid(
      typeof v === "string" &&
        /^(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})$/.test(v),
    );
    return v.split(".").map(Number);
  };
  const x = parse(a),
    y = parse(b);
  return (x[0] - y[0] || x[1] - y[1] || x[2] - y[2]) > 0;
}
export function authenticate(envelope, target, key = publicKey) {
  const { data, signature } = JSON.parse(envelope);
  const bytes = Buffer.from(data, "base64");
  requireValid(verify(null, bytes, key, Buffer.from(signature, "base64")));
  const { version, assets, product } = JSON.parse(bytes);
  requireValid(product === "UDPING/Realm" && Object.hasOwn(targets, target));
  newer(version, current);
  const { sha256, size } = assets[target];
  requireValid(
    /^[\da-f]{64}$/.test(sha256) &&
      Number.isSafeInteger(size) &&
      size > 0 &&
      size < 1024 ** 3,
  );
  return { version, sha256, size, name: filename(version, target) };
}
async function request(url, ms) {
  const signal = AbortSignal.timeout(ms);
  for (let n = 0; n < 6; n++) {
    const u = new URL(url);
    requireValid(
      u.protocol === "https:" &&
        !u.username &&
        !u.password &&
        !u.port &&
        [
          "github.com",
          "release-assets.githubusercontent.com",
          "objects.githubusercontent.com",
        ].includes(u.hostname),
    );
    const response = await fetch(u, {
      signal,
      redirect: "manual",
      headers: {
        "User-Agent": "Realm-Updates/" + current,
        "Cache-Control": "no-cache",
      },
    });
    if (response.status === 200) return response;
    await response.body?.cancel();
    if (
      ![301, 302, 303, 307, 308].includes(response.status) ||
      !response.headers.has("location")
    )
      throw Error("Release unavailable");
    url = new URL(response.headers.get("location"), u);
  }
  throw Error("Too many redirects");
}
export async function latest(target) {
  const res = await request(base + "latest/download/realm-update.json", 30000);
  const chunks = [];
  let length = 0;
  for await (const part of res.body) {
    length += part.length;
    requireValid(length <= 32768);
    chunks.push(part);
  }
  const envelope = Buffer.concat(chunks);
  return { envelope, asset: authenticate(envelope, target) };
}
export async function verified(file, asset) {
  const hash = createHash("sha256");
  if ((await stat(file)).size !== asset.size) return false;
  for await (const chunk of createReadStream(file)) hash.update(chunk);
  return hash.digest("hex") === asset.sha256;
}
export async function receive(body, path, asset, progress = () => {}) {
  const tmp = path + "." + randomUUID() + ".part";
  let size = 0,
    prev = 0;
  const hash = createHash("sha256");
  try {
    await pipeline(
      body,
      new Transform({
        transform(chunk, _, done) {
          size += chunk.length;
          if (size > asset.size) return done(Error("Oversize package"));
          const percent = Math.floor((size * 100) / asset.size);
          if (percent >= prev + 5) {
            prev = percent;
            progress(percent);
          }
          hash.update(chunk);
          done(null, chunk);
        },
      }),
      createWriteStream(tmp, { flags: "wx", mode: 0o600 }),
    );
    requireValid(size === asset.size && hash.digest("hex") === asset.sha256);
    await rename(tmp, path);
  } finally {
    await rm(tmp, { force: true });
  }
}
async function macInstall(file, version, cache) {
  const app = resolve(dirname(process.execPath), "../..");
  requireValid(
    basename(app) === "Realm.app" &&
      !app.startsWith("/Volumes/") &&
      !app.includes("/AppTranslocation/"),
  );
  const parent = dirname(app);
  await access(parent, constants.W_OK);
  const work = await mkdtemp(join(parent, ".realm-update-"));
  const mount = await mkdtemp(join(cache, "volume-"));
  const next = join(work, "Realm.app"),
    old = join(work, "Previous.app");
  let attached = false,
    restoreNeeded = false;
  try {
    await run("/usr/bin/hdiutil", [
      "attach",
      "-readonly",
      "-nobrowse",
      "-noautoopen",
      "-mountpoint",
      mount,
      file,
    ]);
    attached = true;
    await run("/usr/bin/ditto", [join(mount, "Realm.app"), next]);
    await run("/usr/bin/codesign", ["--verify", "--strict", "--deep", next]);
    for (const [k, v] of [
      ["CFBundleIdentifier", "local.realm.codex-model-accounts"],
      ["CFBundleShortVersionString", version],
    ]) {
      const { stdout } = await run("/usr/bin/plutil", [
        "-extract",
        k,
        "raw",
        join(next, "Contents/Info.plist"),
      ]);
      requireValid(stdout.trim() === v);
    }
    await rename(app, old);
    restoreNeeded = true;
    try {
      await rename(next, app);
      restoreNeeded = false;
    } catch (e) {
      await rename(old, app);
      restoreNeeded = false;
      throw e;
    }
  } finally {
    if (attached)
      await run("/usr/bin/hdiutil", ["detach", mount]).catch(() => {});
    await import("node:fs/promises")
      .then((fs) => fs.rmdir(mount))
      .catch(() => {});
    if (!restoreNeeded) await rm(work, { recursive: true, force: true });
  }
}
export async function replaceImage(path, file, asset) {
  const original = await realpath(path);
  requireValid(
    original.toLowerCase().endsWith(".appimage") &&
      (await stat(original)).isFile(),
  );
  const stage = original + "." + randomUUID() + ".new";
  try {
    await copyFile(file, stage, constants.COPYFILE_EXCL);
    requireValid(await verified(stage, asset));
    await chmod(stage, 0o755);
    await rename(stage, original);
  } finally {
    await rm(stage, { force: true });
  }
}
// Restore a deferred update offline. Never trust a cached filename or a
// previous successful download without rechecking its signature and bytes.
export async function pending(cache, target, key = publicKey) {
  requireValid(Object.hasOwn(targets, target));
  const receipt = join(cache, target + ".json");
  try {
    const asset = authenticate(await readFile(receipt), target, key);
    if (newer(asset.version, current) && await verified(join(cache, asset.name), asset))
      return { state: "ready", version: asset.version };
  } catch {
    // A missing or unusable cache should not block the next online check.
  }
  return { state: "none" };
}
export async function saveReceipt(cache, target, envelope, key = publicKey) {
  const next = authenticate(envelope, target, key);
  const receipt = join(cache, target + ".json");
  const previous = await readFile(receipt).then(data => authenticate(data, target, key)).catch(() => null);
  if (previous) requireValid(!newer(previous.version, next.version));
  const tmp = receipt + "." + randomUUID();
  try {
    await writeFile(tmp, envelope, { mode: 0o600, flag: "wx" });
    await rename(tmp, receipt);
  } finally {
    await rm(tmp, { force: true });
  }
  if (previous && previous.name !== next.name) {
    await rm(join(cache, previous.name), { force: true }).catch(() => {});
  }
}
const emit = (message) => console.log(JSON.stringify(message));
async function main() {
  const [target, root, action, expectedVersion] = process.argv.slice(2);
  requireValid(
    Object.hasOwn(targets, target) &&
      root &&
      (["pending", "check", "apply"].includes(action) || (action === "restart" && target === "windows")),
  );
  const allowed = process.platform === "linux"
    ? (process.arch === "arm64" ? ["armimage", "armdeb"] : ["appimage", "deb"])
    : process.platform === "darwin" ? ["mac"] : process.platform === "win32" ? ["windows"] : [];
  requireValid(allowed.includes(target));
  const cache = join(root, "updates");
  if (action === "pending") return emit(await pending(cache, target));
  await mkdir(cache, { recursive: true, mode: 0o700 });
  const receipt = join(cache, target + ".json");
  const envelope =
    action === "check"
      ? (await latest(target)).envelope
      : await readFile(receipt);
  const asset = authenticate(envelope, target);
  const { name, version } = asset;
  // A second copy may share the download cache. Never install a different
  // signed release from the one the user just approved.
  if (action !== "check") requireValid(version === expectedVersion);
  const path = join(cache, name);
  // After a successful upgrade the previous receipt has the now-current version.
  // Discard only its authenticated package. Never remove a pending newer one.
  if (action === "check") {
    const previous = await readFile(receipt).then(data => authenticate(data, target)).catch(() => null);
    if (previous && !newer(previous.version, current)) {
      await rm(join(cache, previous.name), {force: true});
      await rm(receipt, {force: true});
    }
  }
  if (!newer(version, current)) {
    return emit({ state: "current", version: current });
  }
  if (action === "check") {
    if (!(await verified(path, asset).catch(() => false))) {
      const response = await request(
        base + "download/v" + version + "/" + name,
        900000,
      );
      await receive(response.body, path, asset, (p) =>
        emit({ state: "downloading", percent: p }),
      );
    }
    await saveReceipt(cache, target, envelope);
    return emit({ state: "ready", version });
  }
  requireValid(await verified(path, asset));
  if (target === "mac" && process.platform === "darwin")
    await macInstall(path, version, cache);
  else if (["appimage", "armimage"].includes(target) && process.platform === "linux")
    await replaceImage(process.env.APPIMAGE, path, asset);
  else if (["deb", "armdeb"].includes(target) && process.platform === "linux") {
    requireValid(import.meta.dirname === "/opt/realm-desktop");
    await run("/usr/bin/pkcon", ["-y", "install-local", path], {
      timeout: 900000,
    });
    const { stdout } = await run("/usr/bin/dpkg-query", [
      "-W",
      "-f=${Version}",
      "realm-desktop",
    ]);
    requireValid(stdout.trim() === version);
  } else if (target === "windows" && process.platform === "win32") {
    const args = ["/S", "/UPDATE"];
    if (action === "restart") args.push("/RELAUNCH");
    const child = spawn(path, args, {
      stdio: "ignore",
      detached: true,
      windowsHide: true,
    });
    await new Promise((res, rej) => {
      child.once("spawn", res);
      child.once("error", rej);
    });
    child.unref();
  } else throw Error("Unsupported target");
  emit({ state: "installed", version });
}
if (
  process.argv[1] &&
  resolve(process.argv[1]) === fileURLToPath(import.meta.url)
) {
  main().catch(() => {
    emit({ state: "failed" });
    process.exitCode = 1;
  });
}
