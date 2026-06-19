import React, { useEffect, useState } from 'react';
import { Clock, CheckCircle, XCircle, HelpCircle } from 'lucide-react';
import { getReviewQueue, submitDecision } from '../lib/api';
import type { EscalationItem } from '../lib/types';

export function HumanReviewQueue() {
  const [token, setToken] = useState(localStorage.getItem('reviewer_token') || '');
  const [authed, setAuthed] = useState(false);
  const [queue, setQueue] = useState<EscalationItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const items = await getReviewQueue(token);
      setQueue(items);
      setAuthed(true);
    } catch {
      setError('Invalid reviewer token or connection error.');
    } finally {
      setLoading(false);
    }
  };

  const decide = async (claimId: string, decision: string) => {
    await submitDecision(claimId, decision, notes[claimId] || '', token);
    setQueue((q) => q.filter((i) => i.claim_id !== claimId));
  };

  if (!authed) {
    return (
      <div className="max-w-md mx-auto py-20 px-4">
        <h1 className="text-2xl font-bold mb-6">Reviewer Login</h1>
        <div className="card space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Reviewer Token</label>
            <input
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
              placeholder="Enter reviewer token"
            />
          </div>
          {error && <p className="text-sm text-red-600">{error}</p>}
          <button
            onClick={() => { localStorage.setItem('reviewer_token', token); load(); }}
            disabled={!token}
            className="btn-primary w-full"
          >
            {loading ? 'Connecting...' : 'Access Queue'}
          </button>
          <p className="text-xs text-gray-400">
            Default dev token: <code className="bg-gray-100 px-1 rounded">dev-reviewer-token</code>
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto py-10 px-4 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Human Review Queue</h1>
        <div className="flex gap-3">
          <span className="badge bg-orange-100 text-orange-800">{queue.length} pending</span>
          <button onClick={load} className="btn-secondary text-sm">Refresh</button>
        </div>
      </div>

      {queue.length === 0 && (
        <div className="card text-center py-10">
          <CheckCircle size={32} className="text-green-500 mx-auto mb-3" />
          <p className="text-gray-600">No pending reviews. Queue is empty.</p>
        </div>
      )}

      {queue.map((item) => {
        const reasons: string[] = JSON.parse(item.reasons || '[]');
        const flags: string[] = JSON.parse(item.flags || '[]');
        const outputRow = item.output_row ? JSON.parse(item.output_row) : null;
        const isExpanded = expandedId === item.claim_id;

        return (
          <div key={item.id} className="card border border-orange-100">
            <div className="flex items-start justify-between mb-3">
              <div>
                <p className="font-semibold text-gray-900">Claim {item.claim_id}</p>
                <p className="text-xs text-gray-500">User: {item.user_id}</p>
              </div>
              <div className="flex items-center gap-2 text-xs text-gray-400">
                <Clock size={12} />
                {new Date(item.created_at * 1000).toLocaleString()}
              </div>
            </div>

            <div className="flex flex-wrap gap-2 mb-3">
              {reasons.map((r) => (
                <span key={r} className="badge bg-orange-100 text-orange-800 border border-orange-200">
                  {r.replace(/_/g, ' ')}
                </span>
              ))}
            </div>

            {outputRow && (
              <div className="bg-gray-50 rounded-lg p-3 mb-3 text-xs">
                <p><span className="font-medium">Claim:</span> {outputRow.user_claim}</p>
                <p><span className="font-medium">AI Verdict:</span> {outputRow.claim_status} · {outputRow.issue_type} on {outputRow.object_part}</p>
                <p><span className="font-medium">Justification:</span> {outputRow.claim_status_justification}</p>
              </div>
            )}

            <button
              onClick={() => setExpandedId(isExpanded ? null : item.claim_id)}
              className="text-xs text-blue-600 hover:underline mb-3"
            >
              {isExpanded ? 'Hide' : 'Show'} full pipeline trace
            </button>

            {isExpanded && (
              <pre className="bg-gray-900 text-green-400 text-xs rounded-lg p-4 overflow-auto max-h-64 mb-3">
                {JSON.stringify(item, null, 2)}
              </pre>
            )}

            <textarea
              value={notes[item.claim_id] || ''}
              onChange={(e) => setNotes((n) => ({ ...n, [item.claim_id]: e.target.value }))}
              placeholder="Reviewer notes (optional)..."
              rows={2}
              className="w-full border border-gray-200 rounded-lg px-3 py-2 text-xs mb-3 resize-none"
            />

            <div className="flex gap-2">
              <button
                onClick={() => decide(item.claim_id, 'approved')}
                className="flex items-center gap-1 px-3 py-1.5 bg-green-100 text-green-800 rounded-lg text-xs font-medium hover:bg-green-200 transition-colors"
              >
                <CheckCircle size={12} /> Approve
              </button>
              <button
                onClick={() => decide(item.claim_id, 'rejected')}
                className="flex items-center gap-1 px-3 py-1.5 bg-red-100 text-red-800 rounded-lg text-xs font-medium hover:bg-red-200 transition-colors"
              >
                <XCircle size={12} /> Reject
              </button>
              <button
                onClick={() => decide(item.claim_id, 'request_more_info')}
                className="flex items-center gap-1 px-3 py-1.5 bg-yellow-100 text-yellow-800 rounded-lg text-xs font-medium hover:bg-yellow-200 transition-colors"
              >
                <HelpCircle size={12} /> Request More Info
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
