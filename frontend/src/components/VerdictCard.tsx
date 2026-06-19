import React from 'react';
import { CheckCircle, XCircle, HelpCircle } from 'lucide-react';
import type { OutputRow } from '../lib/types';

const STATUS_CONFIG = {
  supported: {
    label: 'Supported',
    bg: 'bg-green-50 border-green-200',
    pill: 'bg-green-100 text-green-800',
    icon: <CheckCircle size={28} className="text-green-600" />,
  },
  contradicted: {
    label: 'Contradicted',
    bg: 'bg-red-50 border-red-200',
    pill: 'bg-red-100 text-red-800',
    icon: <XCircle size={28} className="text-red-600" />,
  },
  not_enough_information: {
    label: 'Needs More Information',
    bg: 'bg-yellow-50 border-yellow-200',
    pill: 'bg-yellow-100 text-yellow-800',
    icon: <HelpCircle size={28} className="text-yellow-600" />,
  },
};

const SEV_COLORS: Record<string, string> = {
  high: 'bg-red-100 text-red-800',
  medium: 'bg-orange-100 text-orange-800',
  low: 'bg-blue-100 text-blue-800',
  none: 'bg-gray-100 text-gray-600',
  unknown: 'bg-gray-100 text-gray-500',
};

interface Props {
  row: OutputRow;
}

export function VerdictCard({ row }: Props) {
  const cfg = STATUS_CONFIG[row.claim_status] || STATUS_CONFIG.not_enough_information;
  const evidenceMet = row.evidence_standard_met === 'true';
  const validImage = row.valid_image === 'true';
  const supportingIds = row.supporting_image_ids !== 'none'
    ? row.supporting_image_ids.split(';').filter(Boolean)
    : [];

  return (
    <div className={`rounded-xl border-2 p-6 ${cfg.bg}`}>
      <div className="flex items-center gap-3 mb-4">
        {cfg.icon}
        <div>
          <span className={`badge text-sm px-3 py-1 font-semibold ${cfg.pill}`}>
            {cfg.label}
          </span>
          <p className="text-xs text-gray-500 mt-1">
            {row.claim_object} · {row.issue_type !== 'unknown' ? row.issue_type : 'unspecified issue'} · {row.object_part}
          </p>
        </div>
        <div className="ml-auto">
          <span className={`badge ${SEV_COLORS[row.severity]}`}>
            Severity: {row.severity}
          </span>
        </div>
      </div>

      <p className="text-sm text-gray-700 mb-4 leading-relaxed">
        {row.claim_status_justification}
      </p>

      <div className="grid grid-cols-2 gap-3 mb-4">
        <div className={`rounded-lg p-3 ${evidenceMet ? 'bg-green-50' : 'bg-yellow-50'}`}>
          <p className="text-xs font-semibold text-gray-500 uppercase mb-1">Evidence Standard</p>
          <p className={`text-sm font-medium ${evidenceMet ? 'text-green-700' : 'text-yellow-700'}`}>
            {evidenceMet ? 'Met' : 'Not met'}
          </p>
          <p className="text-xs text-gray-500 mt-1">{row.evidence_standard_met_reason}</p>
        </div>
        <div className={`rounded-lg p-3 ${validImage ? 'bg-green-50' : 'bg-red-50'}`}>
          <p className="text-xs font-semibold text-gray-500 uppercase mb-1">Image Validity</p>
          <p className={`text-sm font-medium ${validImage ? 'text-green-700' : 'text-red-700'}`}>
            {validImage ? 'Valid' : 'Invalid / Non-original'}
          </p>
        </div>
      </div>

      {supportingIds.length > 0 && (
        <div className="mb-3">
          <p className="text-xs font-semibold text-gray-500 uppercase mb-1">Supporting Evidence</p>
          <div className="flex flex-wrap gap-2">
            {supportingIds.map((id) => (
              <span key={id} className="badge bg-blue-100 text-blue-800">{id}</span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
