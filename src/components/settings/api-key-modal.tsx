'use client';
import { useEffect, useState } from 'react';
export default function APIKeyModal({ isOpen, onClose }: { isOpen: boolean; onClose: () => void }) {
  const [settings, setSettings] = useState<{ provider: string; configured: boolean; mode: string } | null>(null);
  const [error, setError] = useState('');
  const [cleared, setCleared] = useState(false);
  useEffect(() => {
    if (!isOpen) return;
    const controller = new AbortController();
    fetch('/api/backend/settings', { signal: controller.signal }).then(async response => {
      const body = await response.json(); if (!response.ok) throw new Error(body.detail || 'Cannot read configuration');
      setSettings(body); setError('');
    }).catch(e => { if (e.name !== 'AbortError') setError(e.message); });
    return () => controller.abort();
  }, [isOpen]);
  if (!isOpen) return null;
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4" onKeyDown={e => {
    if (e.key === 'Escape') onClose();
    if (e.key === 'Tab') {
      const buttons = e.currentTarget.querySelectorAll<HTMLButtonElement>('button');
      const first = buttons[0], last = buttons[buttons.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
  }}>
    <div role="dialog" aria-modal="true" aria-labelledby="settings-title" className="bg-slate-900 border border-slate-700 rounded-xl p-6 w-full max-w-lg space-y-4">
      <h2 id="settings-title" className="font-semibold">Agent configuration</h2>
      {error && <p role="alert" className="text-red-300 text-sm">{error}</p>}
      {settings && <p className="text-sm text-slate-300">Provider: {settings.provider} · Mode: {settings.mode} · API key {settings.configured ? 'configured on server' : 'not configured'}</p>}
      <p className="text-sm text-slate-400">Set LLM_PROVIDER and the provider API key in the server’s .env file, then restart the application. Without a key, triage uses deterministic rules. Credentials stay on the server.</p>
      <p className="text-sm text-slate-400">This installation uses a shared local incident board. User accounts and team permissions are planned.</p>
      <p className="text-sm text-slate-400">After migrating any previously saved keys to your server .env, you can clear the old browser settings.</p>
      <button className="text-sm text-slate-300 underline" onClick={() => {
        try {
          ['opsagent_openai_key', 'opsagent_anthropic_key', 'opsagent_gemini_key', 'opsagent_llm_provider'].forEach(key => localStorage.removeItem(key));
          setCleared(true);
        } catch { setError('Browser storage is unavailable.'); }
      }}>{cleared ? 'Old browser settings cleared' : 'Clear old browser settings'}</button>
      <button autoFocus onClick={onClose} className="bg-indigo-600 rounded px-4 py-2 text-sm">Close</button>
    </div>
  </div>;
}
