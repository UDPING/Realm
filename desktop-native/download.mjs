import { randomUUID } from "node:crypto";
import { createWriteStream } from "node:fs";
import { rm, rename } from "node:fs/promises";
import { pipeline } from "node:stream/promises";
import { Transform } from "node:stream";

const [file, format] = process.argv.slice(2);
const packages = {
  x64: ["deb/latest/chatgpt_amd64.deb", "rpm/latest/chatgpt.x86_64.rpm"],
  arm64: ["deb/latest/chatgpt_arm64.deb", "rpm/latest/chatgpt.aarch64.rpm"],
};
if (!packages[process.arch]?.includes(format))
  throw Error("Unsupported package");

const maxBytes = 1024 ** 3;
const temp = file + "." + randomUUID() + ".part";
try {
  const response = await fetch(
    "https://persistent.oaistatic.com/codex-app-prod/linux/" + format,
    { redirect: "error", signal: AbortSignal.timeout(840000) },
  );
  const expected = Number(response.headers.get("content-length"));
  if (
    response.status !== 200 ||
    !Number.isSafeInteger(expected) ||
    expected < 1 ||
    expected > maxBytes
  )
    throw Error("Invalid package response");
  let received = 0;
  await pipeline(
    response.body,
    new Transform({
      transform(chunk, _, done) {
        received += chunk.length;
        if (received > expected) return done(Error("Oversized package"));
        done(null, chunk);
      },
    }),
    createWriteStream(temp, { mode: 0o600, flags: "wx" }),
  );
  if (received !== expected) throw Error("Incomplete package");
  await rename(temp, file);
} finally {
  await rm(temp, { force: true });
}
