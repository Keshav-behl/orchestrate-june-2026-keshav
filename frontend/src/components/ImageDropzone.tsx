import React, { useCallback, useRef, useState } from 'react';
import { Upload, X, CheckCircle, AlertTriangle, Loader } from 'lucide-react';
import { preflightPreview } from '../lib/api';
import type { PreflightResult } from '../lib/types';

interface ImageItem {
  file: File;
  preview: string;
  preflight: PreflightResult | null;
  loading: boolean;
  error?: string;
}

interface Props {
  onImagesChange: (files: File[]) => void;
}

export function ImageDropzone({ onImagesChange }: Props) {
  const [items, setItems] = useState<ImageItem[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFiles = useCallback(async (files: FileList | File[]) => {
    const newItems: ImageItem[] = Array.from(files).map((f) => ({
      file: f,
      preview: URL.createObjectURL(f),
      preflight: null,
      loading: true,
    }));

    setItems((prev) => {
      const next = [...prev, ...newItems];
      onImagesChange(next.map((i) => i.file));
      return next;
    });

    for (const item of newItems) {
      try {
        const pf = await preflightPreview(item.file);
        setItems((prev) =>
          prev.map((i) => i.file === item.file ? { ...i, preflight: pf, loading: false } : i)
        );
      } catch {
        setItems((prev) =>
          prev.map((i) => i.file === item.file ? { ...i, loading: false, error: 'Preview failed' } : i)
        );
      }
    }
  }, [onImagesChange]);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    if (e.dataTransfer.files) handleFiles(e.dataTransfer.files);
  }, [handleFiles]);

  const removeItem = (idx: number) => {
    setItems((prev) => {
      const next = prev.filter((_, i) => i !== idx);
      onImagesChange(next.map((i) => i.file));
      return next;
    });
  };

  const isRecaptured = (pf: PreflightResult | null) =>
    pf && (pf.is_screenshot || pf.is_screen_recapture);

  return (
    <div className="space-y-4">
      <div
        onDrop={handleDrop}
        onDragOver={(e) => e.preventDefault()}
        onClick={() => inputRef.current?.click()}
        className="border-2 border-dashed border-gray-300 rounded-xl p-10 text-center cursor-pointer hover:border-blue-400 hover:bg-blue-50/50 transition-colors"
      >
        <Upload size={32} className="mx-auto mb-3 text-gray-400" />
        <p className="font-medium text-gray-700">Drop images here or click to upload</p>
        <p className="text-sm text-gray-400 mt-1">JPEG, PNG · Multiple files supported</p>
        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          multiple
          className="hidden"
          onChange={(e) => e.target.files && handleFiles(e.target.files)}
        />
      </div>

      {items.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {items.map((item, idx) => (
            <div key={idx} className={`border rounded-xl overflow-hidden ${
              isRecaptured(item.preflight) ? 'border-red-300 bg-red-50' : 'border-gray-200 bg-white'
            }`}>
              <div className="relative aspect-video bg-gray-100">
                <img
                  src={item.preview}
                  alt={item.file.name}
                  className="w-full h-full object-cover"
                />
                <button
                  onClick={(e) => { e.stopPropagation(); removeItem(idx); }}
                  className="absolute top-2 right-2 bg-gray-800/70 text-white rounded-full p-1 hover:bg-gray-900/80"
                >
                  <X size={14} />
                </button>
              </div>
              <div className="p-3">
                <p className="text-xs font-medium text-gray-700 truncate mb-2">{item.file.name}</p>

                {item.loading && (
                  <div className="flex items-center gap-2 text-xs text-blue-600">
                    <Loader size={12} className="animate-spin" />
                    <span>Analyzing image...</span>
                  </div>
                )}

                {item.preflight && !item.loading && (
                  <div className="space-y-1">
                    {isRecaptured(item.preflight) && (
                      <div className="flex items-start gap-2 text-xs text-red-700 bg-red-100 rounded p-2">
                        <AlertTriangle size={12} className="flex-shrink-0 mt-0.5" />
                        <span>This looks like a photo of a screen rather than the actual object. Please retake with your camera pointed directly at the item.</span>
                      </div>
                    )}
                    <div className="grid grid-cols-2 gap-1">
                      {[
                        { label: 'Blur', ok: !item.preflight.blurry },
                        { label: 'Lighting', ok: !item.preflight.low_light },
                        { label: 'Resolution', ok: item.preflight.resolution_ok },
                        { label: 'Original', ok: !isRecaptured(item.preflight) },
                      ].map(({ label, ok }) => (
                        <div key={label} className={`flex items-center gap-1 text-xs ${ok ? 'text-green-600' : 'text-red-600'}`}>
                          {ok ? <CheckCircle size={10} /> : <AlertTriangle size={10} />}
                          {label}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
