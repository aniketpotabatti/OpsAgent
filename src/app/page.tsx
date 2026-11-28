'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { useAgent } from '@copilotkit/react-core/v2';
import IncidentBoard from '@/components/incident-board';
import RunbookPanel from '@/components/runbook-panel';
import AgentReasoning from '@/components/agent-reasoning';
import Chat from '@/components/chat';
import type { BoardState, Status } from '@/lib/types';

export default function Home() {
  const { agent, isReady } = useAgent({ agentId: 'opsagent' });
  const [activeId, setActiveId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const inFlight = useRef(false);
  const pendingAlertId = useRef<string | null>(null);
  const [error, setError] = useState('');
  const [loaded, setLoaded] = useState(false);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [severity, setSeverity] = useState('medium');
  const state = agent.state as Partial<BoardState>;
  const incidents = state.incidents || [];
  const active = incidents.find(i => i.id === activeId) || incidents[0] || null;

  const run = useCallback(async (command: Record<string, unknown>) => {
    if (inFlight.current || !isReady) return false;
    inFlight.current = true;
    setBusy(true);
    setError('');
    try {
      let failed = false;
      await agent.runAgent({ forwardedProps: { ...command, revision: agent.state?.revision } }, {
        onRunErrorEvent: ({ event }) => { failed = true; setError(event.message); },
      });
      return !failed;
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Request failed');
      return false;
    } finally {
      setBusy(false);
      inFlight.current = false;
    }
  }, [agent, isReady]);

  useEffect(() => {
    if (!isReady) return;
    let cancelled = false;
    fetch('/api/backend/state', { cache: 'no-store' }).then(async response => {
      const body = await response.json();
      if (!response.ok) throw new Error(body.detail || 'Cannot load board');
      if (!cancelled) { agent.setState(body); setLoaded(true); }
    }).catch(e => { if (!cancelled) setError(e.message); });
    return () => { cancelled = true; };
  }, [agent, isReady]);

  const update = (id: string, patch: Record<string, unknown>) => run({ operation: 'update', incident_id: id, patch });
  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    pendingAlertId.current ||= crypto.randomUUID();
    if (await run({ operation: 'ingest', alerts: [{ id: pendingAlertId.current, title, description, source: 'manual', severity }] })) {
      pendingAlertId.current = null;
      setTitle(''); setDescription('');
    }
  };
  const disabled = busy || !loaded || !isReady;

  return (
    <div className="flex flex-col h-[calc(100vh-64px)] overflow-hidden">
      <form onSubmit={submit} className="flex flex-wrap gap-2 p-3 border-b border-slate-700 bg-[#161b27]">
        <input aria-label="Alert title" required maxLength={300} value={title} onChange={e => setTitle(e.target.value)} placeholder="Alert title" className="bg-slate-800 rounded p-2 text-sm flex-1 min-w-36" />
        <input aria-label="Alert description" required maxLength={10000} value={description} onChange={e => setDescription(e.target.value)} placeholder="What happened?" className="bg-slate-800 rounded p-2 text-sm flex-[2] min-w-48" />
        <select aria-label="Alert severity" value={severity} onChange={e => setSeverity(e.target.value)} className="bg-slate-800 rounded p-2 text-sm">
          {['critical', 'high', 'medium', 'low'].map(s => <option key={s}>{s}</option>)}
        </select>
        <button disabled={disabled} className="bg-indigo-600 rounded px-3 text-sm disabled:opacity-40">Triage alert</button>
        <button type="button" disabled={disabled} onClick={() => run({ operation: 'samples' })} className="bg-slate-700 rounded px-3 py-2 text-sm disabled:opacity-40">Load sample alerts</button>
        <button type="button" disabled={busy || !isReady} onClick={async () => { if (await run({ operation: 'refresh' })) setLoaded(true); }} className="bg-slate-700 rounded px-3 py-2 text-sm">Refresh</button>
      </form>
      {error && <div role="alert" className="bg-red-950 text-red-200 p-3 text-sm">{error}</div>}
      <div role="status" className="px-4 py-2 text-sm text-slate-400">{busy ? 'Processing…' : loaded ? state.agent_message : 'Connecting to backend…'}</div>
      <div className="flex flex-col xl:flex-row flex-1 min-h-0 overflow-auto">
        <aside className="w-full xl:w-80 h-80 xl:h-auto shrink-0 border-r border-slate-700 bg-[#161b27]">
          <IncidentBoard incidents={incidents} activeIncidentId={active?.id || null} onSelect={setActiveId} disabled={disabled}
            onStatusChange={(id: string, status: Status) => { void update(id, { status }); }} />
        </aside>
        <main className="flex-1 min-h-96 xl:min-h-0 shrink-0 flex flex-col">
          <AgentReasoning thoughts={state.thoughts || []} />
          <div className="flex-1 overflow-y-auto">
            <RunbookPanel key={active?.id || 'empty'} incident={active} runbook={active?.runbook_id ? state.runbooks?.[active.runbook_id] || null : null}
              disabled={disabled} onUpdate={patch => active ? update(active.id, patch) : Promise.resolve(false)} />
          </div>
        </main>
        <aside className="w-full xl:w-80 h-96 xl:h-auto shrink-0 border-l border-slate-700 bg-[#161b27]">
          <Chat messages={agent.messages} disabled={disabled} onSend={async text => {
            agent.addMessage({ id: crypto.randomUUID(), role: 'user', content: text });
            await run({ operation: 'chat', text, incident_id: active?.id });
          }} />
        </aside>
      </div>
    </div>
  );
}
