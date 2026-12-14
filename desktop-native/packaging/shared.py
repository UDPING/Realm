"""Link the Mac account operations without AppKit, macOS paths or command line input."""

from pathlib import Path
import shutil, sys


def shared(mac, out, windows=False):
    def replace(text, pattern, replacement):
        if text.count(pattern) != 1:
            raise ValueError(
                f"Unexpected Mac source around {pattern!r}. Recheck the adapter."
            )
        return text.replace(pattern, replacement)

    script = (mac / "limits.mjs").read_text()
    rpc = script[script.index("async function profileName") : script.index("\ntry {")]
    rpc = replace(
        rpc,
        "async function inspect(server)",
        "export async function inspect(server,action,input)",
    )
    rpc = rpc[: rpc.index("    let input =")] + rpc[rpc.index("    const [key") :]
    rpc = replace(rpc, "JSON.parse(input)", "input")
    rpc = replace(
        rpc,
        "signedIn: true, email,",
        "signedIn: true, plan: identity.account.planType, email,",
    )
    if "process.stdin" in rpc:
        raise ValueError("Unexpected stdin reference")
    (out / "inspect.mjs").write_text(
        "import {usageWindow} from './live-accounts.mjs';\n" + rpc
    )

    # Reuse the identity update from readActive without a second CLI process per read.
    src = (mac / "live-accounts.mjs").read_text()
    update = src[
        src.index("        const account = state.accounts.find") : src.index(
            "        const result = await server.request('account/rateLimits/read')"
        )
    ]
    anchor = "    async readActive(id = state.active) {"
    src = replace(
        src,
        anchor,
        """    async remember(id,name,plan) {
        if (!name || typeof name !== 'string') return;
        const identity={name,plan:typeof plan==='string'?plan:''};
"""
        + update
        + "    },\n"
        + anchor,
    )
    if windows:
        # Windows can briefly hold the CLI's working directory after cancellation.
        src = replace(
            src,
            "rm(directory(attempt.id), { recursive: true, force: true })",
            "rm(directory(attempt.id), { recursive: true, force: true, maxRetries: 8, retryDelay: 85 })",
        )
    (out / "live-accounts.mjs").write_text(src)
    shutil.copy2(mac / "model-gateway.mjs", out)


if __name__ == "__main__":
    shared(
        Path(__file__).resolve().parents[2] / "shared",
        Path(sys.argv[1]),
        windows="--windows" in sys.argv,
    )
