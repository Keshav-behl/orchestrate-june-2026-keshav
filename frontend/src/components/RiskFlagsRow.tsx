import React, { useState } from 'react';
import { AlertTriangle, Info } from 'lucide-react';

const FLAG_DESCRIPTIONS: Record<string, string> = {
  blurry_image: 'One or more images are blurry or low-resolution, making damage assessment difficult.',
  cropped_or_obstructed: 'The damaged area is partially cut off or obstructed in the image.',
  low_light_or_glare: 'Poor lighting or glare affects image quality.',
  wrong_angle: 'The camera angle does not show the claimed damage clearly.',
  wrong_object: 'The submitted images show a different object than what was claimed.',
  wrong_object_part: 'The images show a different part of the object than what was claimed.',
  damage_not_visible: 'No damage is visible in the submitted images despite the claim.',
  claim_mismatch: 'Damage is visible but on a different part than what was claimed.',
  possible_manipulation: 'Image analysis detected potential signs of digital manipulation.',
  non_original_image: 'The image appears to be a screenshot or a photo of a screen rather than the actual object.',
  text_instruction_present: 'Text overlays were detected on the image, which may indicate staging.',
  user_history_risk: 'This user has a history that warrants additional scrutiny.',
  manual_review_required: 'This claim has been routed for human review before a final decision.',
};

const FLAG_SEVERITY: Record<string, 'red' | 'orange' | 'yellow' | 'gray'> = {
  possible_manipulation: 'red',
  non_original_image: 'red',
  manual_review_required: 'orange',
  user_history_risk: 'orange',
  wrong_object: 'red',
  claim_mismatch: 'orange',
  damage_not_visible: 'yellow',
  blurry_image: 'yellow',
  low_light_or_glare: 'yellow',
  text_instruction_present: 'yellow',
  wrong_angle: 'gray',
  cropped_or_obstructed: 'gray',
  wrong_object_part: 'gray',
};

const SEVERITY_STYLES = {
  red: 'bg-red-100 text-red-800 border-red-200',
  orange: 'bg-orange-100 text-orange-800 border-orange-200',
  yellow: 'bg-yellow-100 text-yellow-800 border-yellow-200',
  gray: 'bg-gray-100 text-gray-600 border-gray-200',
};

interface Props {
  riskFlags: string;
}

export function RiskFlagsRow({ riskFlags }: Props) {
  const [tooltip, setTooltip] = useState<string | null>(null);

  if (!riskFlags || riskFlags === 'none') {
    return (
      <div className="flex items-center gap-2 text-sm text-green-600">
        <Info size={14} />
        <span>No risk flags detected</span>
      </div>
    );
  }

  const flags = riskFlags.split(';').filter((f) => f && f !== 'none');

  return (
    <div className="space-y-2">
      <p className="text-xs font-semibold text-gray-500 uppercase">Risk Flags</p>
      <div className="flex flex-wrap gap-2">
        {flags.map((flag) => {
          const sev = FLAG_SEVERITY[flag] || 'gray';
          const style = SEVERITY_STYLES[sev];
          return (
            <div key={flag} className="relative">
              <button
                className={`badge border ${style} cursor-help flex items-center gap-1`}
                onMouseEnter={() => setTooltip(flag)}
                onMouseLeave={() => setTooltip(null)}
                onFocus={() => setTooltip(flag)}
                onBlur={() => setTooltip(null)}
              >
                {sev === 'red' || sev === 'orange' ? <AlertTriangle size={10} /> : null}
                {flag.replace(/_/g, ' ')}
              </button>
              {tooltip === flag && (
                <div className="absolute bottom-full left-0 mb-2 w-64 bg-gray-900 text-white text-xs rounded-lg p-3 z-10 shadow-lg">
                  {FLAG_DESCRIPTIONS[flag] || 'Risk indicator detected during claim analysis.'}
                  <div className="absolute -bottom-1 left-3 w-2 h-2 bg-gray-900 rotate-45" />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
