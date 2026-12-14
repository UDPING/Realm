import { homedir } from 'node:os';
import { join } from 'node:path';
import { createLiveAccounts, usageWindow } from './live-accounts.mjs';

const [action, id] = process.argv.slice(2);
const cli = '/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex';
const storage = join(homedir(), 'Library/Application Support/Codex Model Accounts');

async function profileName(server, identity) {
  const { email, displayName } = identity.account;
  if (typeof displayName === 'string' && displayName.trim()) return displayName.trim();
  if (!email) return;
  try {
    const { sessions } = await server.request('accountSession/list', { refreshWorkspaceMetadata: false });
    const profile = sessions.find(item => item.isActive && item.email === email &&
      (!identity.userId || item.userId === identity.userId));
    return profile?.displayName?.trim() || undefined;
  } catch {
    // Older versions do not provide profile metadata.
    return undefined;
  }
}

async function inspect(server) {
  const identity = await server.request('account/read', { refreshToken: false });
  if (identity?.account === null) return { signedIn: false, limits: [] };
  if (identity?.account?.type !== 'chatgpt') throw Error('Unsupported account.');
  const result = await server.request('account/rateLimits/read');
  const limits = result?.rateLimitsByLimitId?.codex ?? result?.rateLimits;
  const summary = result?.rateLimitResetCredits;
  const count = summary?.availableCount;
  const credits = (summary?.credits ?? []).filter(c => c.status === 'available' &&
    c.resetType === 'codexRateLimits' && (!c.expiresAt || c.expiresAt > Date.now() / 1000))
    .sort((a,b) => (a.expiresAt ?? Infinity) - (b.expiresAt ?? Infinity));
  const email = identity.account.email;
  if (action === 'redeem') {
    let input = '';
    for await (const chunk of process.stdin) input += chunk;
    const [key, expected, creditID, balance] = JSON.parse(input);
    if (String(count) !== balance || !expected || email !== expected || !/^[a-f0-9-]{36}$/i.test(key) ||
        !(count > 0) || (creditID ? !credits.some(c => c.id === creditID) : summary.credits != null)) {
      throw Error('Account or balance changed.');
    }
    return server.request('account/rateLimitResetCredit/consume', {
      idempotencyKey: key, ...(creditID ? { creditId: creditID } : {})
    });
  }
  return {
    signedIn: true, email, displayName: await profileName(server, identity), limits: [limits?.primary, limits?.secondary].map(usageWindow).filter(Boolean),
    banked: Number.isSafeInteger(count) && count >= 0 ? count : null,
    creditID: credits[0]?.id, expiresAt: credits[0]?.expiresAt,
    canRedeem: Boolean(email && count > 0 && (summary.credits == null || credits.length))
  };
}

try {
  if (!['limits','redeem'].includes(action)) throw Error();
  const live = await createLiveAccounts(cli, { storage, workspaceState: join(homedir(), '.codex') });
  const result = await live.withAccountReader(id, [], inspect);
  if (action === 'limits' && result.signedIn && !result.displayName) {
    result.signInName = await live.signInName(id, result.email);
  }
  console.log(JSON.stringify(result));
} catch (error) {
  if (action === 'limits' && error.signInRequired) {
    console.log(JSON.stringify({signedIn:false, limits:[]}));
  } else {
    console.error(action === 'redeem' ? 'Could not confirm the reset. Check the balance before retrying.' : 'Limits unavailable.');
    process.exitCode = 1;
  }
}
