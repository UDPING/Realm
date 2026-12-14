import { homedir } from 'node:os';
import { join } from 'node:path';
import { execFileSync, spawn } from 'node:child_process';
import { open, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const mainExecutable = '/Applications/ChatGPT.app/Contents/MacOS/ChatGPT';
const running = execFileSync('/bin/ps', ['-ax', '-o', 'comm='], { encoding: 'utf8' });
if (running.split('\n').some(path => path.trim() === mainExecutable)) {
  console.error('Quit ChatGPT with Command-Q, then open Codex Model Accounts again.');
  process.exit(1);
}

const root = join(homedir(), 'Library/Application Support/Codex Model Accounts');
await mkdir(root,{recursive:true,mode:0o700});
const log = await open(join(root,'launcher.log'), 'a', 0o600);
try {
  const child = spawn(process.execPath, [
    fileURLToPath(new URL('./launch.mjs', import.meta.url)), '--main-accounts'
  ], { detached: true, stdio: ['ignore', log.fd, log.fd] });
  await new Promise((resolve, reject) => {
    child.once('spawn', resolve);
    child.once('error', reject);
  });
  child.unref();
  console.log('Starting Codex Model Accounts in the background. You can close Terminal.');
} finally {
  await log.close();
}
