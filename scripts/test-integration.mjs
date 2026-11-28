import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { mkdtemp, readdir, unlink, rmdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import net from 'node:net';
import { once } from 'node:events';
import { HttpAgent } from '@ag-ui/client';

async function port() {
  const server = net.createServer();
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  const value = server.address().port;
  await new Promise(resolve => server.close(resolve));
  return value;
}
const dir = await mkdtemp(path.join(tmpdir(), 'opsagent-integration-'));
const backendPort = await port();
const webPort = await port();
const token = crypto.randomUUID();
const env = { ...process.env, OPENAI_API_KEY: '', ANTHROPIC_API_KEY: '', GEMINI_API_KEY: '', GOOGLE_API_KEY: '',
  LANGSMITH_TRACING: 'false', LANGCHAIN_TRACING_V2: 'false', OPSAGENT_API_TOKEN: token,
  COPILOTKIT_TELEMETRY_DISABLED: 'true', NEXT_TELEMETRY_DISABLED: '1',
  OPSAGENT_DB: path.join(dir, 'board.sqlite3'), OPSAGENT_BACKEND_URL: 'http://127.0.0.1:' + backendPort };
const python = process.env.OPSAGENT_PYTHON || path.resolve(process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python');
const children = [];
let output = '';
function start(exe, args) {
  const child = spawn(exe, args, { env, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] });
  children.push(child);
  child.stdout.on('data', data => { output += data; });
  child.stderr.on('data', data => { output += data; });
  return child;
}
async function ready(url) {
  for (let attempt = 0; attempt < 90; attempt++) {
    if (children.some(child => child.exitCode !== null)) throw new Error('Server exited during startup.\n' + output);
    try { if ((await fetch(url, { signal: AbortSignal.timeout(1500) })).ok) return; } catch {}
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  throw new Error('Server did not become ready.\n' + output);
}
try {
  start(python, ['-m', 'uvicorn', 'api:app', '--host', '127.0.0.1', '--port', String(backendPort)]);
  await ready(env.OPSAGENT_BACKEND_URL + '/health');
  start(process.execPath, ['node_modules/next/dist/bin/next', 'start', '--hostname', '127.0.0.1', '--port', String(webPort)]);
  const web = 'http://127.0.0.1:' + webPort;
  await ready(web + '/api/backend/health');
  assert.equal((await fetch(web)).status, 200);
  const info = await fetch(web + '/api/copilotkit/info');
  assert.equal(info.status, 200, await info.text().then(text => text.slice(0, 1000)));
  const agent = new HttpAgent({ url: web + '/api/copilotkit/agent/opsagent/run', agentId: 'opsagent', threadId: crypto.randomUUID() });
  let runError;
  const subscriber = { onRunErrorEvent: ({ event }) => { runError = event.message; } };
  await agent.runAgent({ forwardedProps: { operation: 'samples', revision: 0 } }, subscriber);
  assert.equal(runError, undefined);
  assert.equal(agent.state.incidents.length, 5);
  const incident = agent.state.incidents[0];
  await agent.runAgent({ forwardedProps: { operation: 'update', revision: agent.state.revision, incident_id: incident.id, patch: { step: 0, completed: true, note: 'Integration check' } } }, subscriber);
  assert.equal(runError, undefined);
  assert.deepEqual(agent.state.incidents[0].completed_steps, [0]);
  agent.addMessage({ id: crypto.randomUUID(), role: 'user', content: 'resolve low severity' });
  await agent.runAgent({ forwardedProps: { operation: 'chat', revision: agent.state.revision, text: 'resolve low severity' } }, subscriber);
  assert.equal(runError, undefined);
  assert(agent.state.incidents.filter(i => i.severity === 'low').every(i => i.status === 'resolved'));
  const saved = await (await fetch(web + '/api/backend/state')).json();
  assert.equal(saved.incidents.length, 5);
  assert.deepEqual(saved.incidents[0].completed_steps, [0]);
  assert.equal(saved.incidents[0].notes[0].text, 'Integration check');
  assert.equal((await fetch(env.OPSAGENT_BACKEND_URL + '/state')).status, 401);
  console.log('PASS: production page, runtime discovery, AG-UI triage, step/note persistence, chat mutation, proxy authentication.');
} catch (error) {
  console.error(output);
  throw error;
} finally {
  for (const child of children.reverse()) {
    if (child.exitCode === null && child.pid) {
      if (process.platform === 'win32') spawnSync('taskkill', ['/pid', String(child.pid), '/t', '/f'], { windowsHide: true, stdio: 'ignore' });
      else { child.kill('SIGTERM'); await once(child, 'exit'); }
    }
  }
  // Delete only this test's files inside its freshly created temporary directory.
  for (const file of await readdir(dir)) await unlink(path.join(dir, file));
  await rmdir(dir);
}

