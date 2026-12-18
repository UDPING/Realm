// The helper can be relaunched between retries. Only a confirmed outcome
// retires the key, so interrupted submissions can be replayed safely.
import { createHash, randomUUID } from 'node:crypto';
import { open, rm } from 'node:fs/promises';
import { constants } from 'node:fs';
import { join } from 'node:path';

export async function submitReset(storage, id, input, submit) {
  if (id !== 'first' && !/^[a-f0-9-]{36}$/i.test(id)) throw Error('Invalid profile.');
  if (!Array.isArray(input) || input.length !== 3 || !input.every(v => typeof v === 'string'))
    throw Error('Invalid reset request.');
  const fingerprint = createHash('sha256').update(JSON.stringify([id, ...input])).digest('hex');
  const file = join(storage, 'reset-' + fingerprint + '.json');
  let key;
  try {
    const handle = await open(file, constants.O_RDONLY | constants.O_NOFOLLOW);
    try {
      const info = await handle.stat();
      if (!info.isFile() || info.nlink !== 1 || info.size > 100) throw Error('Invalid reset record.');
      key = JSON.parse(await handle.readFile('utf8')).key;
      if (typeof key !== 'string' || !/^[0-9a-f-]{36}$/i.test(key)) throw Error('Invalid reset key.');
    } finally { await handle.close(); }
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    key = randomUUID();
    const handle = await open(file, 'wx', 0o600);
    try {
      await handle.writeFile(JSON.stringify({ key }));
      await handle.sync();
    } finally { await handle.close(); }
  }
  const result = await submit([key, ...input]);
  if (!['reset', 'nothingToReset', 'noCredit', 'alreadyRedeemed'].includes(result?.outcome))
    throw Error('Unconfirmed reset.');
  await rm(file, { force: true });
  return result;
}
