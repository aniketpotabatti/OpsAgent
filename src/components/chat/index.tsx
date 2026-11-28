'use client';
import { useEffect, useRef, useState } from 'react';

export default function Chat({ messages, disabled, onSend }: {
  messages: readonly { id: string; role: string; content?: unknown }[];
  disabled: boolean;
  onSend: (text: string) => Promise<void>;
}) {
  const [input, setInput] = useState('');
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages]);
  return <div className="flex flex-col h-full">
    <div className="p-4 border-b border-slate-700">
      <h2 className="text-sm font-bold">OpsAgent Chat</h2>
      <p className="text-sm text-slate-400 mt-2">Try “summarize”, “acknowledge all”, “resolve low severity”, or “escalate selected”.</p>
    </div>
    <div className="flex-1 overflow-y-auto p-3 space-y-3" aria-live="polite">
      {messages.filter(m => typeof m.content === 'string').map(m => <div key={m.id} className={m.role === 'user' ? 'bg-indigo-800 p-3 rounded text-sm' : 'bg-slate-800 p-3 rounded text-sm'}>
        <strong>{m.role === 'user' ? 'You' : 'OpsAgent'}</strong><p className="mt-1 whitespace-pre-wrap">{m.content as string}</p>
      </div>)}
      <div ref={end} />
    </div>
    <form className="flex gap-2 p-3 border-t border-slate-700" onSubmit={async e => {
      e.preventDefault(); const text = input.trim(); if (!text || disabled) return; setInput(''); await onSend(text);
    }}>
      <input aria-label="Message OpsAgent" maxLength={4000} value={input} onChange={e => setInput(e.target.value)} placeholder="Ask about incidents" className="min-w-0 flex-1 p-2 rounded bg-slate-800 text-sm" />
      <button disabled={disabled || !input.trim()} className="rounded px-3 bg-indigo-600 disabled:opacity-40 text-sm">Send</button>
    </form>
  </div>;
}
