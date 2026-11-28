import { HttpAgent } from '@ag-ui/client';
import { CopilotRuntime, createCopilotRuntimeHandler, InMemoryAgentRunner } from '@copilotkit/runtime/v2';

const backend = process.env.OPSAGENT_BACKEND_URL || 'http://127.0.0.1:8000';
const runtime = new CopilotRuntime({
  agents: {
    opsagent: new HttpAgent({
      url: `${backend}/agent`,
      headers: process.env.OPSAGENT_API_TOKEN ? { Authorization: `Bearer ${process.env.OPSAGENT_API_TOKEN}` } : {},
    }),
  },
  runner: new InMemoryAgentRunner(),
});
const handler = createCopilotRuntimeHandler({ runtime, basePath: '/api/copilotkit' });
export const GET = handler;
export const POST = handler;
export const PATCH = handler;
export const DELETE = handler;
