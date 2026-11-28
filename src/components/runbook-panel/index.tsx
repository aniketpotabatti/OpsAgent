'use client';
import { useState } from 'react';
import type { Incident } from '@/lib/types';

export default function RunbookPanel({ incident, runbook, disabled, onUpdate }: {
  incident: Incident | null;
  runbook: { title: string; steps: string[] } | null;
  disabled: boolean;
  onUpdate: (patch: Record<string, unknown>) => Promise<boolean>;
}) {
  const [note, setNote] = useState('');
  if (!incident) return <p className="p-6 text-slate-400">Select an incident to view its runbook.</p>;
  const completed = incident.completed_steps || [];
  return <div className="p-6 space-y-5">
    <div>
      <h2 className="font-semibold">{incident.title}</h2>
      <p className="text-sm text-slate-400 mt-2">{incident.description}</p>
      <p className="text-sm mt-3">{incident.triage_summary}</p>
      <p className="text-sm text-slate-400 mt-2">Triage: {incident.mode === 'llm' ? 'LLM assisted' : 'Rule based'} · {incident.category}</p>
      {incident.escalated && <p className="text-orange-300 text-sm mt-2">Flagged for escalation. External notifications are not connected.</p>}
      {incident.warnings.length > 0 && <details className="text-sm text-amber-300 mt-2"><summary>Fallback details</summary>{incident.warnings.map((w, i) => <p key={i}>{w}</p>)}</details>}
      <button disabled={disabled} onClick={() => onUpdate({ escalate: true })} className="mt-3 bg-orange-900 rounded px-3 py-2 text-sm disabled:opacity-40">Flag for escalation</button>
    </div>
    {runbook ? <section>
      <h3 className="font-semibold mb-2">{runbook.title} · {completed.length}/{runbook.steps.length}</h3>
      <p className="text-sm text-slate-400 mb-3">Suggested commands are shown for engineer review. Checking a step records completion; it does not execute the command.</p>
      <div className="space-y-2">{runbook.steps.map((step, index) => <label key={index} className="flex gap-3 p-3 border border-slate-700 rounded cursor-pointer">
        <input type="checkbox" disabled={disabled} checked={completed.includes(index)} onChange={e => onUpdate({ step: index, completed: e.target.checked })} />
        <span className={'text-sm whitespace-pre-wrap break-all ' + (completed.includes(index) ? 'line-through text-slate-500' : '')}>{step}</span>
      </label>)}</div>
    </section> : <p className="text-amber-300 text-sm">No relevant runbook found. Investigate manually.</p>}
    <section><h3 className="font-semibold mb-2">Current summary</h3><p className="text-sm text-slate-300">{incident.summary}</p></section>
    <form onSubmit={async e => { e.preventDefault(); if (await onUpdate({ note })) setNote(''); }} className="flex gap-2">
      <input aria-label="Incident note" required maxLength={4000} value={note} onChange={e => setNote(e.target.value)} className="flex-1 min-w-0 bg-slate-800 rounded p-2 text-sm" placeholder="Add an investigation note" />
      <button disabled={disabled || !note.trim()} className="bg-indigo-600 rounded px-3 text-sm disabled:opacity-40">Save note</button>
    </form>
    <section><h3 className="font-semibold mb-2">Notes</h3>{incident.notes.map((n, i) => <p key={i} className="text-sm text-slate-300 my-2">{n.text}</p>)}</section>
    <details><summary className="text-sm cursor-pointer">Incident timeline ({incident.timeline.length})</summary>{incident.timeline.map((entry, i) => <p className="text-sm text-slate-400 my-2" key={i}>{entry.timestamp} · {entry.event} · {typeof entry.details === 'string' ? entry.details : JSON.stringify(entry.details)}</p>)}</details>
  </div>;
}
