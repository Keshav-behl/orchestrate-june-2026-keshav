import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { Loader } from 'lucide-react';
import { getClaim } from '../lib/api';
import { connectClaimStream } from '../lib/ws';
import { ProgressStepper } from '../components/ProgressStepper';
import { VerdictCard } from '../components/VerdictCard';
import { RiskFlagsRow } from '../components/RiskFlagsRow';
import { EscalationBanner } from '../components/EscalationBanner';
import type { ClaimState, StageEvent, OutputRow } from '../lib/types';

export function ClaimStatus() {
  const { id } = useParams<{ id: string }>();
  const [claim, setClaim] = useState<ClaimState | null>(null);
  const [events, setEvents] = useState<StageEvent[]>([]);
  const [outputRow, setOutputRow] = useState<OutputRow | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;

    getClaim(id)
      .then((c) => {
        setClaim(c);
        setEvents(c.stage_events || []);
        if (c.output_row) setOutputRow(c.output_row as OutputRow);
        setLoading(false);
      })
      .catch(() => setLoading(false));

    const disconnect = connectClaimStream(
      id,
      (event) => {
        setEvents((prev) => [...prev, event]);
        if (event.stage === 'complete' && event.result) {
          setOutputRow(event.result as OutputRow);
          setClaim((prev) => prev ? { ...prev, status: 'completed', output_row: event.result as OutputRow } : prev);
        }
      },
    );
    return disconnect;
  }, [id]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader size={24} className="animate-spin text-blue-600 mr-3" />
        <span className="text-gray-600">Loading claim...</span>
      </div>
    );
  }

  if (!claim) {
    return (
      <div className="max-w-xl mx-auto py-10 px-4 text-center">
        <p className="text-gray-600">Claim not found.</p>
      </div>
    );
  }

  const isEscalated =
    outputRow?.risk_flags?.includes('manual_review_required') ||
    claim.status === 'escalated';

  return (
    <div className="max-w-2xl mx-auto py-10 px-4 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Claim #{id}</h1>
        <p className="text-sm text-gray-500 mt-1">{claim.user_claim}</p>
      </div>

      <div className="card">
        <h2 className="text-sm font-semibold text-gray-700 uppercase mb-4">Pipeline Progress</h2>
        <ProgressStepper events={events} />
      </div>

      {claim.status === 'processing' && !outputRow && (
        <div className="card flex items-center gap-3">
          <Loader size={18} className="animate-spin text-blue-600 flex-shrink-0" />
          <p className="text-sm text-gray-600">
            Analyzing your images with AI forensic vision...
          </p>
        </div>
      )}

      {outputRow && (
        <>
          {isEscalated ? (
            <EscalationBanner claimId={id!} />
          ) : (
            <VerdictCard row={outputRow} />
          )}

          <div className="card">
            <RiskFlagsRow riskFlags={outputRow.risk_flags} />
          </div>
        </>
      )}

      {claim.status === 'error' && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-6">
          <h3 className="font-semibold text-red-800 mb-1">Processing Error</h3>
          <p className="text-sm text-red-700">
            An error occurred while processing your claim. Please try again or contact support.
          </p>
        </div>
      )}
    </div>
  );
}
