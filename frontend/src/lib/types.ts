export type ClaimObject = 'car' | 'laptop' | 'package';
export type ClaimStatus = 'supported' | 'contradicted' | 'not_enough_information';
export type IssueType =
  | 'dent' | 'scratch' | 'crack' | 'glass_shatter' | 'broken_part'
  | 'missing_part' | 'torn_packaging' | 'crushed_packaging'
  | 'water_damage' | 'stain' | 'none' | 'unknown';
export type Severity = 'none' | 'low' | 'medium' | 'high' | 'unknown';

export interface OutputRow {
  user_id: string;
  image_paths: string;
  user_claim: string;
  claim_object: ClaimObject;
  evidence_standard_met: string;
  evidence_standard_met_reason: string;
  risk_flags: string;
  issue_type: IssueType;
  object_part: string;
  claim_status: ClaimStatus;
  claim_status_justification: string;
  supporting_image_ids: string;
  valid_image: string;
  severity: Severity;
}

export interface ClaimState {
  claim_id: string;
  user_id: string;
  user_claim: string;
  claim_object: ClaimObject;
  image_paths: string;
  status: 'processing' | 'completed' | 'error' | 'escalated';
  output_row: OutputRow | null;
  stage_events: StageEvent[];
  error?: string;
}

export interface StageEvent {
  claim_id: string;
  stage: string;
  status: string;
  details?: Record<string, unknown>;
  result?: OutputRow;
}

export interface PreflightResult {
  image_id: string;
  path: string;
  sha256: string;
  blurry: boolean;
  low_light: boolean;
  resolution_ok: boolean;
  is_screenshot: boolean;
  is_screen_recapture: boolean;
  moire_score: number;
  ela_anomaly: boolean;
  text_overlay: boolean;
  exif_present: boolean;
  width: number;
  height: number;
  flags: string[];
}

export interface EscalationItem {
  id: number;
  claim_id: string;
  user_id: string;
  reasons: string;
  image_sha256s: string;
  flags: string;
  output_row: string;
  created_at: number;
  human_decision: string | null;
  reviewer_notes: string | null;
}

export interface Stats {
  total_claims: number;
  status_breakdown: Record<string, number>;
  verdict_breakdown: Record<string, number>;
  escalation_stats: { total: number; pending: number; resolved: number };
  cache_stats: Record<string, number>;
  top_risk_flags: [string, number][];
}
