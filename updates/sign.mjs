import { createHash, sign } from "node:crypto";
import { createReadStream } from "node:fs";
import { writeFile, readFile, stat } from "node:fs/promises";
import { join } from "node:path";
import { targets, current, filename, authenticate } from "./update.mjs";
const [dir, keyPath] = process.argv.slice(2);
const assets = {};
for (const target of Object.keys(targets)) {
  const file = join(dir, filename(current, target));
  const hash = createHash("sha256");
  for await (const chunk of createReadStream(file)) hash.update(chunk);
  assets[target] = {
    size: (await stat(file)).size,
    sha256: hash.digest("hex"),
  };
}
const bytes = Buffer.from(
  JSON.stringify({ product: "UDPING/Realm", version: current, assets }),
);
const signature = sign(null, bytes, await readFile(keyPath)).toString("base64");
const envelope =
  JSON.stringify({ data: bytes.toString("base64"), signature }) + "\n";
for (const target of Object.keys(targets)) authenticate(envelope, target);
await writeFile(join(dir, "realm-update.json"), envelope);
