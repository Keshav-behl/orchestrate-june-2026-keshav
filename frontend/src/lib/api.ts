import type { ClaimState, PreflightResult, EscalationItem, Stats } from './types';

const BASE = '/api';

export async function submitClaim(
  claimObject: string,
  userClaim: string,
  images: File[],
  userId?: string,
): Promise<{ claim_id: string; status: string }> {
  const form = new FormData();
  form.append('claim_object', claimObject);
  form.append('user_claim', userClaim);
  if (userId) form.append('user_id', userId);
  images.forEach((img) => form.append('images', img));
  const res = await fetch(`${BASE}/claims`, { method: 'POST', body: form });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getClaim(claimId: string): Promise<ClaimState> {
  const res = await fetch(`${BASE}/claims/${claimId}`);
  if (!res.ok) throw new Error('Claim not found');
  return res.json();
}

export async function preflightPreview(image: File): Promise<PreflightResult> {
  const form = new FormData();
  form.append('image', image);
  const res = await fetch(`${BASE}/preflight/preview`, { method: 'POST', body: form });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getReviewQueue(token: string): Promise<EscalationItem[]> {
  const res = await fetch(`${BASE}/review/queue`, {
    headers: { 'X-Reviewer-Token': token },
  });
  if (!res.ok) throw new Error('Unauthorized');
  return res.json();
}

export async function submitDecision(
  claimId: string,
  decision: string,
  notes: string,
  token: string,
): Promise<void> {
  const form = new FormData();
  form.append('decision', decision);
  form.append('notes', notes);
  const res = await fetch(`${BASE}/review/${claimId}/decision`, {
    method: 'POST',
    headers: { 'X-Reviewer-Token': token },
    body: form,
  });
  if (!res.ok) throw new Error(await res.text());
}

export async function getStats(): Promise<Stats> {
  const res = await fetch(`${BASE}/stats`);
  if (!res.ok) throw new Error('Failed to load stats');
  return res.json();
}
