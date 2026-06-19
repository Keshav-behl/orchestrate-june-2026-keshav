import React from 'react';
import { CheckCircle, Circle, Loader, XCircle } from 'lucide-react';
import type { StageEvent } from '../lib/types';

const STAGES = [
  { id: 'preflight', label: 'Image Preflight', desc: 'Blur, EXIF, forensics' },
  { id: 'triage', label: 'Quick Triage', desc: 'Object & quality check' },
  { id: 'vision', label: 'Forensic Vision', desc: 'Deep damage analysis' },
  { id: 'ensemble', label: 'Self-Consistency', desc: 'Multi-pass verification' },
  { id: 'adjudication', label: 'Adjudication', desc: 'Final deterministic decision' },
];

interface Props {
  events: StageEvent[];
}

export function ProgressStepper({ events }: Props) {
  const stageStatus: Record<string, string> = {};
  for (const e of events) {
    stageStatus[e.stage] = e.status;
  }

  return (
    <div className="space-y-3">
      {STAGES.map((stage, i) => {
        const status = stageStatus[stage.id];
        const isSkipped = status === 'skipped';
        const isDone = status === 'done' || isSkipped;
        const isRunning = status === 'running' || status === 'checking';
        const isError = status === 'error';

        return (
          <div key={stage.id} className="flex items-start gap-3">
            <div className="flex flex-col items-center">
              <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
                isDone ? 'text-green-600' :
                isRunning ? 'text-blue-600' :
                isError ? 'text-red-600' :
                'text-gray-300'
              }`}>
                {isError ? <XCircle size={20} /> :
                 isDone ? <CheckCircle size={20} /> :
                 isRunning ? <Loader size={20} className="animate-spin" /> :
                 <Circle size={20} />}
              </div>
              {i < STAGES.length - 1 && (
                <div className={`w-0.5 h-6 mt-1 ${isDone ? 'bg-green-300' : 'bg-gray-200'}`} />
              )}
            </div>
            <div className="pb-4">
              <p className={`text-sm font-medium ${
                isSkipped ? 'text-gray-400 line-through' :
                isDone ? 'text-green-700' :
                isRunning ? 'text-blue-700' :
                isError ? 'text-red-700' :
                'text-gray-400'
              }`}>
                {stage.label}
                {isSkipped && <span className="ml-2 text-xs">(skipped)</span>}
              </p>
              <p className="text-xs text-gray-400">{stage.desc}</p>
            </div>
          </div>
        );
      })}
    </div>
  );
}
