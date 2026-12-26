import test from 'node:test';
import assert from 'node:assert/strict';
import { inspect } from '../shared/inspect.mjs';

test('usage follows window durations regardless of Pro plan or slot', async () => {
  const weekly = { windowDurationMins: 10080, usedPercent: 39, resetsAt: 1900000000 };
  const hourly = { windowDurationMins: 300, usedPercent: 100, resetsAt: 1800000000 };
  for (const [primary, secondary, expected] of [
    [weekly, null, [['Weekly', 61]]],
    [null, weekly, [['Weekly', 61]]],
    [hourly, weekly, [['5-hour', 0], ['Weekly', 61]]],
    [hourly, null, [['5-hour', 0]]],
    [null, null, []]
  ]) {
    const server = {
      async request(method) {
        if (method === 'account/read') return { account: { type: 'chatgpt', planType: 'pro', displayName: 'Test' } };
        assert.equal(method, 'account/rateLimits/read');
        return { rateLimitsByLimitId: { codex: { primary, secondary } } };
      }
    };
    const usage = await inspect(server, 'limits');
    assert.deepEqual(usage.limits.map(w => [w.label, w.remaining]), expected);
    assert.deepEqual(usage.limits.map(w => w.resetsAt), [primary, secondary].filter(Boolean).map(w => w.resetsAt));
  }
});

test('metadata and limits overlap, malformed dates and reset balances are unavailable', async () => {
  let metadata;
  const server = {async request(method) {
    if (method === 'account/read') return {account:{type:'chatgpt',email:'sample@example.test'}};
    if (method === 'accountSession/list') return new Promise(resolve => {metadata=resolve});
    assert.equal(typeof metadata,'function');
    metadata({sessions:[]});
    return {rateLimits:{primary:{windowDurationMins:300, usedPercent:0, resetsAt:1e24}},
      rateLimitResetCredits:{availableCount:'3',credits:[null]}};
  }};
  const result=await inspect(server,'limits');
  assert.equal(result.limits[0].reset,'');
  assert.equal(result.banked,null);
  assert.equal(result.canRedeem,false);
});
