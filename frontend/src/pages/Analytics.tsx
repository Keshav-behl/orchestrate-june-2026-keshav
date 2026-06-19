import React, { useEffect, useState } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell,
} from 'recharts';
import { getStats } from '../lib/api';
import type { Stats } from '../lib/types';

const COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6'];

export function Analytics() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getStats()
      .then((s) => { setStats(s); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="max-w-5xl mx-auto py-20 text-center text-gray-500">
        Loading analytics...
      </div>
    );
  }

  if (!stats) {
    return (
      <div className="max-w-5xl mx-auto py-20 text-center text-gray-500">
        No analytics data yet. Submit some claims to see metrics.
      </div>
    );
  }

  const verdictData = Object.entries(stats.verdict_breakdown || {}).map(([k, v]) => ({
    name: k.replace(/_/g, ' '),
    value: v,
  }));

  const cacheData = [
    { name: 'L1 (LRU)', hits: stats.cache_stats.l1_hits || 0 },
    { name: 'L2 (Disk)', hits: stats.cache_stats.l2_hits || 0 },
    { name: 'L3 (pHash)', hits: stats.cache_stats.phash_hits || 0 },
    { name: 'Misses', hits: stats.cache_stats.misses || 0 },
  ];

  const flagData = (stats.top_risk_flags || []).map(([name, count]) => ({
    name: name.replace(/_/g, ' '),
    count,
  }));

  return (
    <div className="max-w-5xl mx-auto py-10 px-4 space-y-8">
      <h1 className="text-2xl font-bold text-gray-900">Analytics Dashboard</h1>

      {/* KPI cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { label: 'Total Claims', value: stats.total_claims },
          { label: 'Escalated', value: stats.escalation_stats?.pending || 0 },
          { label: 'Cache Hits', value: (stats.cache_stats.l1_hits || 0) + (stats.cache_stats.l2_hits || 0) },
          { label: 'Resolved Reviews', value: stats.escalation_stats?.resolved || 0 },
        ].map(({ label, value }) => (
          <div key={label} className="card text-center">
            <p className="text-3xl font-bold text-blue-600">{value}</p>
            <p className="text-xs text-gray-500 mt-1">{label}</p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Verdict breakdown pie */}
        <div className="card">
          <h2 className="text-sm font-semibold text-gray-700 uppercase mb-4">Verdict Breakdown</h2>
          {verdictData.length === 0 ? (
            <p className="text-sm text-gray-400 text-center py-6">No verdicts yet</p>
          ) : (
            <ResponsiveContainer width="100%" height={220}>
              <PieChart>
                <Pie data={verdictData} dataKey="value" nameKey="name" outerRadius={80} label={(e) => e.name}>
                  {verdictData.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Cache performance */}
        <div className="card">
          <h2 className="text-sm font-semibold text-gray-700 uppercase mb-4">Three-Tier Cache Performance</h2>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={cacheData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="hits" fill="#3b82f6" radius={4} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Top risk flags */}
      {flagData.length > 0 && (
        <div className="card">
          <h2 className="text-sm font-semibold text-gray-700 uppercase mb-4">Top Risk Flags</h2>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={flagData} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tick={{ fontSize: 11 }} />
              <YAxis dataKey="name" type="category" tick={{ fontSize: 11 }} width={160} />
              <Tooltip />
              <Bar dataKey="count" fill="#f59e0b" radius={4} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Escalation status */}
      <div className="card">
        <h2 className="text-sm font-semibold text-gray-700 uppercase mb-4">Escalation Queue</h2>
        <div className="grid grid-cols-3 gap-4 text-center">
          <div>
            <p className="text-2xl font-bold text-gray-800">{stats.escalation_stats?.total || 0}</p>
            <p className="text-xs text-gray-500">Total Escalated</p>
          </div>
          <div>
            <p className="text-2xl font-bold text-orange-600">{stats.escalation_stats?.pending || 0}</p>
            <p className="text-xs text-gray-500">Pending Review</p>
          </div>
          <div>
            <p className="text-2xl font-bold text-green-600">{stats.escalation_stats?.resolved || 0}</p>
            <p className="text-xs text-gray-500">Resolved</p>
          </div>
        </div>
      </div>

      <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 text-xs text-blue-800">
        <p className="font-semibold mb-1">Design Principles</p>
        <p>Images are the primary source of truth — claim text and history shape what we check and who reviews it, but they cannot flip a visual verdict. When the model is not confident, the case leaves automated handling entirely — a human is the only acceptable fallback for a damage decision we cannot defend pixel-by-pixel.</p>
      </div>
    </div>
  );
}
