import { homedir } from 'node:os';
import { join } from 'node:path';
import { submitReset } from './reset-journal.mjs';
import { inspect } from './inspect.mjs';
import { createLiveAccounts } from './live-accounts.mjs';

const [action, id] = process.argv.slice(2);
const cli = '/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex';
const storage = join(homedir(), 'Library/Application Support/Codex Model Accounts');

try {
  if (!['limits','redeem'].includes(action)) throw Error();
  const live = await createLiveAccounts(cli, { storage, workspaceState: join(homedir(), '.codex') });
  let input;
  if (action === 'redeem') {
    let payload = '';
    for await (const chunk of process.stdin) payload += chunk;
    input = JSON.parse(payload);
  }
  const run = args => live.withAccountReader(id, [], server => inspect(server, action, args));
  const result = action === 'redeem' ? await submitReset(storage, id, input, run) : await run();
  if (action === 'limits' && result.signedIn && !result.displayName) {
    result.signInName = await live.signInName(id, result.email);
  }
  console.log(JSON.stringify(result));
} catch (error) {
  if (action === 'limits' && error.signInRequired) {
    console.log(JSON.stringify({signedIn:false, revoked:error.revoked === true, limits:[]}));
  } else {
    console.error(action === 'redeem' ? 'Could not confirm the reset. Check the balance before retrying.' : 'Limits unavailable.');
    process.exitCode = 1;
  }
}
