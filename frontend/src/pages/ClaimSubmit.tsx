import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Car, Monitor, Package, ChevronRight, ChevronLeft } from 'lucide-react';
import { ImageDropzone } from '../components/ImageDropzone';
import { submitClaim } from '../lib/api';
import type { ClaimObject } from '../lib/types';

const OBJECTS: { id: ClaimObject; label: string; icon: React.ReactNode; desc: string }[] = [
  { id: 'car', label: 'Car', icon: <Car size={32} />, desc: 'Vehicle body, glass, or parts' },
  { id: 'laptop', label: 'Laptop', icon: <Monitor size={32} />, desc: 'Screen, keyboard, casing' },
  { id: 'package', label: 'Package', icon: <Package size={32} />, desc: 'Shipping damage, contents' },
];

export function ClaimSubmit() {
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [claimObject, setClaimObject] = useState<ClaimObject | null>(null);
  const [userClaim, setUserClaim] = useState('');
  const [images, setImages] = useState<File[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canProceedStep1 = claimObject !== null && userClaim.trim().length > 10;
  const canProceedStep2 = images.length > 0;

  const handleSubmit = async () => {
    if (!claimObject) return;
    setSubmitting(true);
    setError(null);
    try {
      const { claim_id } = await submitClaim(claimObject, userClaim, images);
      navigate(`/claims/${claim_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Submission failed');
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto py-10 px-4">
      <div className="mb-8">
        <div className="flex items-center justify-between mb-2">
          {[1, 2, 3].map((s) => (
            <div key={s} className="flex items-center">
              <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold ${
                step >= s ? 'bg-blue-600 text-white' : 'bg-gray-200 text-gray-500'
              }`}>{s}</div>
              {s < 3 && <div className={`h-1 w-24 sm:w-40 mx-1 ${step > s ? 'bg-blue-600' : 'bg-gray-200'}`} />}
            </div>
          ))}
        </div>
        <div className="flex justify-between text-xs text-gray-500 mt-1">
          <span>What happened?</span>
          <span>Upload evidence</span>
          <span>Review & submit</span>
        </div>
      </div>

      {step === 1 && (
        <div className="space-y-6">
          <div>
            <h2 className="text-xl font-bold text-gray-900 mb-1">What was damaged?</h2>
            <p className="text-sm text-gray-500">Select the item type, then describe the damage below.</p>
          </div>

          <div className="grid grid-cols-3 gap-3">
            {OBJECTS.map(({ id, label, icon, desc }) => (
              <button
                key={id}
                onClick={() => setClaimObject(id)}
                className={`rounded-xl p-4 text-center border-2 transition-all ${
                  claimObject === id
                    ? 'border-blue-600 bg-blue-50'
                    : 'border-gray-200 hover:border-gray-300 bg-white'
                }`}
              >
                <div className={`mx-auto mb-2 ${claimObject === id ? 'text-blue-600' : 'text-gray-400'}`}>
                  {icon}
                </div>
                <p className="font-medium text-sm">{label}</p>
                <p className="text-xs text-gray-400 mt-0.5">{desc}</p>
              </button>
            ))}
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Describe the damage
            </label>
            <p className="text-xs text-gray-400 mb-2 italic">
              Tip: Tell us what's damaged and where. Be specific — our system reads the images, not just the words.
            </p>
            <textarea
              value={userClaim}
              onChange={(e) => setUserClaim(e.target.value)}
              placeholder="e.g. My car has a large dent on the front bumper from a parking lot collision..."
              rows={4}
              className="w-full border border-gray-300 rounded-xl p-3 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
            />
            <p className="text-xs text-gray-400 mt-1">{userClaim.length}/500 characters</p>
          </div>

          <button
            disabled={!canProceedStep1}
            onClick={() => setStep(2)}
            className="btn-primary w-full flex items-center justify-center gap-2"
          >
            Next: Upload Evidence <ChevronRight size={16} />
          </button>
        </div>
      )}

      {step === 2 && (
        <div className="space-y-6">
          <div>
            <h2 className="text-xl font-bold text-gray-900 mb-1">Upload evidence</h2>
            <p className="text-sm text-gray-500">
              Upload photos of the damage. Each image is analyzed in real time.
            </p>
          </div>

          <ImageDropzone onImagesChange={setImages} />

          <div className="flex gap-3">
            <button onClick={() => setStep(1)} className="btn-secondary flex items-center gap-2">
              <ChevronLeft size={16} /> Back
            </button>
            <button
              disabled={!canProceedStep2}
              onClick={() => setStep(3)}
              className="btn-primary flex-1 flex items-center justify-center gap-2"
            >
              Next: Review <ChevronRight size={16} />
            </button>
          </div>
        </div>
      )}

      {step === 3 && (
        <div className="space-y-6">
          <div>
            <h2 className="text-xl font-bold text-gray-900 mb-1">Review your claim</h2>
            <p className="text-sm text-gray-500">Confirm the details before submitting.</p>
          </div>

          <div className="card space-y-3">
            <div>
              <p className="text-xs text-gray-500 uppercase font-semibold">Object</p>
              <p className="text-sm font-medium capitalize">{claimObject}</p>
            </div>
            <div>
              <p className="text-xs text-gray-500 uppercase font-semibold">Your Description</p>
              <p className="text-sm">{userClaim}</p>
            </div>
            <div>
              <p className="text-xs text-gray-500 uppercase font-semibold">Images ({images.length})</p>
              <div className="flex gap-2 flex-wrap mt-1">
                {images.map((f, i) => (
                  <span key={i} className="text-xs bg-gray-100 rounded px-2 py-0.5">{f.name}</span>
                ))}
              </div>
            </div>
          </div>

          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <div className="flex gap-3">
            <button onClick={() => setStep(2)} className="btn-secondary flex items-center gap-2">
              <ChevronLeft size={16} /> Back
            </button>
            <button
              onClick={handleSubmit}
              disabled={submitting}
              className="btn-primary flex-1 flex items-center justify-center gap-2"
            >
              {submitting ? 'Submitting...' : 'Submit Claim'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
