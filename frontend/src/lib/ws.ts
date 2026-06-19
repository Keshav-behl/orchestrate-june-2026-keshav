import type { StageEvent } from './types';

export function connectClaimStream(
  claimId: string,
  onEvent: (event: StageEvent) => void,
  onClose?: () => void,
): () => void {
  const protocol = window.location.protocol === 'https:' ? 'wss' : 'ws';
  const wsUrl = `${protocol}://${window.location.host}/api/claims/${claimId}/stream`;
  const ws = new WebSocket(wsUrl);

  ws.onmessage = (e) => {
    try {
      const event: StageEvent = JSON.parse(e.data);
      onEvent(event);
    } catch {
      // ignore malformed frames
    }
  };

  ws.onclose = () => onClose?.();
  ws.onerror = () => onClose?.();

  return () => ws.close();
}
