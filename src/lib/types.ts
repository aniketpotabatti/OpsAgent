export type Severity = 'critical' | 'high' | 'medium' | 'low';
export type Status = 'open' | 'acknowledged' | 'in_progress' | 'resolved';
export interface Incident {
  id: string;
  title: string;
  description: string;
  severity: Severity;
  status: Status;
  source: string;
  category: string;
  timestamp: string;
  created_at: string;
  updated_at: string;
  alert_payload: Record<string, unknown>;
  runbook_id: string | null;
  completed_steps: number[];
  notes: { timestamp: string; text: string }[];
  escalated: boolean;
  triage_summary: string;
  summary: string;
  mode: 'llm' | 'rules';
  warnings: string[];
  timeline: { timestamp: string; event: string; details: unknown }[];
}
export interface BoardState {
  revision: number;
  incidents: Incident[];
  runbooks: Record<string, { title: string; steps: string[] }>;
  thoughts: string[];
  agent_message: string;
}
