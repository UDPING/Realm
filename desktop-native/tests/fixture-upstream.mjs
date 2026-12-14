// Loaded only by the isolated service child; global fetch never reaches the internet.
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { setTimeout as sleep } from "node:timers/promises";
import { join } from "node:path";
const file = (name) => join(import.meta.dirname, name);
const now = Date.now;
Date.now = () => now() + Number(readFileSync(file("offset"), "utf8"));
globalThis.fetch = async (url, { headers, body, signal }) => {
  if (!String(url).startsWith("https://chatgpt.com/backend-api/codex/"))
    throw Error("Unexpected URL");
  if (headers.get("authorization") !== "Bearer fixture-only")
    throw Error("Unexpected credentials");
  if (body) {
    for await (const chunk of body) {
      /* drain the test request */
    }
    writeFileSync(file("inflight"), "1");
    for (let i = 0; i < 1000 && !existsSync(file("continue")); i++)
      await sleep(10, null, { signal });
    if (existsSync(file("stream"))) {
      const encoder = new TextEncoder();
      return new Response(
        new ReadableStream({
          async start(controller) {
            controller.enqueue(
              encoder.encode(
                'data: {"type":"response.output_text.delta","delta":"hello"}\n\n',
              ),
            );
            for (let i = 0; i < 700 && !existsSync(file("finish-stream")); i++)
              await sleep(10, null, { signal });
            controller.enqueue(encoder.encode('data: {"type":"response.com'));
            controller.enqueue(encoder.encode('pleted"}\n\n'));
            controller.close();
          },
        }),
        { headers: { "content-type": "text/event-stream" } },
      );
    }
  }
  return Response.json({ account: headers.get("chatgpt-account-id") });
};
