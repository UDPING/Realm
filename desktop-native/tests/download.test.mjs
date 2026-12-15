import test from "node:test";
import assert from "node:assert/strict";
import { mkdtemp, rm, readFile, readdir, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";

test("download enforces architecture, size and atomic replacement", async () => {
  const temp = await mkdtemp(join(tmpdir(), "realm-download-"));
  const path = join(temp, "package.deb");
  const format =
    process.arch === "arm64"
      ? "deb/latest/chatgpt_arm64.deb"
      : "deb/latest/chatgpt_amd64.deb";
  const argv = process.argv;
  const original = global.fetch;
  try {
    await writeFile(path, "old");
    process.argv = ["node", "download.mjs", path, "unknown"];
    global.fetch = () => {
      throw Error("Unexpected request");
    };
    await assert.rejects(
      import("../download.mjs?invalid"),
      /Unsupported package/,
    );
    process.argv[3] = format;
    for (const size of ["1", "9", "0", "not-a-number", "1073741825", "4"]) {
      global.fetch = async (url, opt) => {
        assert.equal(
          url,
          "https://persistent.oaistatic.com/codex-app-prod/linux/" + format,
        );
        assert.equal(opt.redirect, "error");
        return new Response("test", { headers: { "Content-Length": size } });
      };
      const transfer = import("../download.mjs?size=" + size);
      if (size === "4") {
        await transfer;
        assert.equal(await readFile(path, "utf8"), "test");
      } else {
        await assert.rejects(transfer, /package/);
        assert.equal(await readFile(path, "utf8"), "old");
      }
      assert.deepEqual(await readdir(temp), ["package.deb"]);
    }
  } finally {
    process.argv = argv;
    global.fetch = original;
    await rm(temp, { recursive: true, force: true });
  }
});
