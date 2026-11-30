// Drop this file into your Lovable project's `src/lib/api.ts`
// Set VITE_API_URL=http://localhost:8000 (or your Render/Railway backend URL)

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export interface LedgerRow {
  id: string;
  item: string;
  qty: number;
  unit_price: number;
  total: number;
  party: string;
  status: 'Paid' | 'Pending';
  mode: 'UPI' | 'Cash' | 'Card' | 'Pending';
  created_at: string;
}

export async function fetchLedger() {
  const res = await fetch(`${API_BASE}/api/rows`);
  if (!res.ok) throw new Error('Failed to load ledger');
  return res.json();
}

export async function sendVoiceCommand(utterance: string) {
  const res = await fetch(`${API_BASE}/api/voice/parse`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ utterance }),
  });
  if (!res.ok) throw new Error('Failed to parse voice command');
  return res.json();
}

export async function deleteLedgerRow(id: string) {
  const res = await fetch(`${API_BASE}/api/rows/${id}`, { method: 'DELETE' });
  if (!res.ok) throw new Error('Failed to delete row');
  return res.json();
}

export function getCsvExportUrl() {
  return `${API_BASE}/api/export/csv`;
}
