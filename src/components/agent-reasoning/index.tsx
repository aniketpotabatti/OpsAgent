'use client';
import { useState } from 'react';
export default function AgentReasoning({ thoughts }: { thoughts: string[] }) {
  const [expanded, setExpanded] = useState(false);
  return <section className="px-4 py-3 border-b border-slate-700">
    <div className="flex justify-between"><h2 className="text-sm font-semibold">Agent activity</h2>
      {thoughts.length > 2 && <button className="text-sm text-indigo-300" onClick={() => setExpanded(!expanded)}>{expanded ? 'Show less' : 'Show all'}</button>}</div>
    {(expanded ? thoughts : thoughts.slice(-2)).map((text, i) => <p key={i} className="text-sm text-slate-400 mt-2">{text}</p>)}
    {!thoughts.length && <p className="text-sm text-slate-500 mt-2">No alerts processed yet.</p>}
  </section>;
}
