import { spawn, spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import path from 'node:path';

process.env.COPILOTKIT_TELEMETRY_DISABLED ??= 'true';
process.env.NEXT_TELEMETRY_DISABLED ??= '1';

const python = process.env.OPSAGENT_PYTHON || path.resolve(process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python');
if (!existsSync(python)) {
  console.error('Create .venv and install agent/requirements.txt first. See README.md.');
  process.exit(1);
}
const children = [];
let stopping = false;
function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  for (const child of children) {
    if (child.exitCode === null && child.pid) {
      if (process.platform === 'win32') spawnSync('taskkill', ['/pid', String(child.pid), '/t', '/f'], { windowsHide: true, stdio: 'ignore' });
      else child.kill('SIGTERM');
    }
  }
  process.exitCode = code;
}
const commands = [
  [python, ['-m', 'uvicorn', 'api:app', '--host', '127.0.0.1', '--port', '8000']],
  [process.execPath, ['node_modules/next/dist/bin/next', 'dev', '--webpack', '--hostname', '127.0.0.1']],
];
for (const [exe, args] of (process.argv.includes('--agent-only') ? commands.slice(0, 1) : commands)) {
  const child = spawn(exe, args, { stdio: 'inherit', windowsHide: true });
  children.push(child);
  child.on('error', error => { console.error(error.message); stop(1); });
  child.on('exit', code => { if (!stopping) stop(code || 0); });
}
process.on('SIGINT', () => stop());
process.on('SIGTERM', () => stop());

