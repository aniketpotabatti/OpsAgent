import { NextRequest } from 'next/server';

export async function GET(request: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  const path = (await params).path.join('/');
  if (!['state', 'settings', 'health'].includes(path)) return new Response('Not found', { status: 404 });
  try {
    const response = await fetch(`${process.env.OPSAGENT_BACKEND_URL || 'http://127.0.0.1:8000'}/${path}`, {
      cache: 'no-store',
      headers: process.env.OPSAGENT_API_TOKEN ? { Authorization: `Bearer ${process.env.OPSAGENT_API_TOKEN}` } : {},
      signal: AbortSignal.timeout(5000),
    });
    return new Response(response.body, { status: response.status, headers: { 'Content-Type': 'application/json' } });
  } catch {
    return Response.json({ detail: 'Backend unavailable. Start the Python API.' }, { status: 503 });
  }
}
