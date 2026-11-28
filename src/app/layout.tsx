import './globals.css';
import type { Metadata } from 'next';
import Shell from '@/components/layout/shell';
import Providers from './providers';

export const metadata: Metadata = {
  title: 'OpsAgent — AI-Powered Incident Triage',
  description: 'AI-powered incident triage and runbook assistant powered by LangGraph',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-[#0f1117] text-slate-100 min-h-screen">
        <Providers><Shell>{children}</Shell></Providers>
      </body>
    </html>
  );
}
