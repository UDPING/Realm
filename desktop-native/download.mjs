import { createWriteStream } from "node:fs";
import { rm, rename } from "node:fs/promises";
import { pipeline } from "node:stream/promises";
const [file, format] = process.argv.slice(2);
if (
  !["deb/latest/chatgpt_amd64.deb", "rpm/latest/chatgpt.x86_64.rpm"].includes(
    format,
  )
)
  throw Error("Unsupported package");
const temp = file + ".part";
try {
  const response = await fetch(
    "https://persistent.oaistatic.com/codex-app-prod/linux/" + format,
    { redirect: "error" },
  );
  if (!response.ok) throw Error("Download unavailable");
  await pipeline(
    response.body,
    createWriteStream(temp, { mode: 0o600, flags: "wx" }),
  );
  await rename(temp, file);
} finally {
  await rm(temp, { force: true });
}
