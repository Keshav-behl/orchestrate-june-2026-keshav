import React from 'react';
import { Clock, Shield } from 'lucide-react';

interface Props {
  claimId: string;
}

export function EscalationBanner({ claimId }: Props) {
  return (
    <div className="bg-amber-50 border-2 border-amber-200 rounded-xl p-6">
      <div className="flex items-start gap-4">
        <div className="w-12 h-12 rounded-full bg-amber-100 flex items-center justify-center flex-shrink-0">
          <Shield size={24} className="text-amber-600" />
        </div>
        <div>
          <h3 className="font-semibold text-amber-900 text-lg mb-1">
            Your claim is being reviewed by a specialist
          </h3>
          <p className="text-amber-800 text-sm leading-relaxed">
            We'll be in touch within 24 hours with a decision. Our team will
            carefully review all submitted evidence to ensure a fair and
            accurate assessment.
          </p>
          <div className="flex items-center gap-2 mt-3 text-xs text-amber-600">
            <Clock size={12} />
            <span>Claim ID: {claimId} · Estimated review time: 24 hours</span>
          </div>
        </div>
      </div>
    </div>
  );
}
