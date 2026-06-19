# Decision Spec — Multi-Modal Damage Claim Verification

## Mantra (engraved into every stage, every prompt, every UI copy block)

> Images are the primary source of truth.
> Claim text and user history shape what we check and who reviews it,
> but they CANNOT flip a visual verdict.
> When the model is not confident, the case leaves automated handling entirely.
> A human is the only acceptable fallback for a decision we cannot defend pixel-by-pixel.

---

## 1. Inputs per Row

| Field | Type | Source |
|---|---|---|
| `user_id` | str | claims.csv |
| `image_paths` | str (semicolon-separated) | claims.csv |
| `user_claim` | str | claims.csv |
| `claim_object` | enum: car\|laptop\|package | claims.csv |
| history | lookup | user_history.csv[user_id] |
| evidence requirements | lookup | evidence_requirements.csv[claim_object, issue_family] |

---

## 2. Stage 1 — Preflight (deterministic, no LLM, cached on SHA256)

### Per-image checks
| Check | Method | Threshold | Flag |
|---|---|---|---|
| Blur | Laplacian variance | < 60 | `blurry_image` |
| Brightness | Mean luminance | < 40 or > 220 | `low_light_or_glare` |
| Resolution | min(w, h) | < 256px | `blurry_image` |
| EXIF presence | Make/Model/DateTimeOriginal | absent | (informational) |
| Screenshot | No camera EXIF + known device dims | match | `non_original_image` |
| Screen-recapture | FFT Moiré + saturation + aspect + grey-blacks | score ≥ 3/5 | `non_original_image` |
| ELA anomaly | JPEG re-save diff stdev | > 12 | `possible_manipulation` |
| pHash | imagehash.phash | — | (cache key) |
| Text overlay | Canny density in top/bottom 15% strips | 0.04–0.25 | `text_instruction_present` |

### Row-level
| Check | Source | Output |
|---|---|---|
| History risk tier | user_history.csv | `low\|medium\|high` (never a claim_status) |
| Required components | evidence_requirements.csv + claim text | list of canonical component labels |

---

## 3. Stage 2 — Triage (Haiku 4.5, 512px thumbs, single forced-JSON call)

### Early-exit branches (skips Stages 3 & 4)
| Condition | Result |
|---|---|
| `object_visible ≠ claim_object` AND `confidence = high` | `claim_status = contradicted`, flag `wrong_object`, skip stages 3+4 |
| `image_quality_ok = false` AND all images already flagged blurry/low_light/under-res | `valid_image = false`, `claim_status = not_enough_information`, skip stages 3+4 |

---

## 4. Stage 3 — Forensic Vision (Sonnet 4.6, full-res ≤1568px, tool_use)

One call with all images. Extended thinking enabled when:
- `claim_object = car`
- Any preflight `non_original_image` or `possible_manipulation` flag
- `user_claim` contains: "totaled", "shattered", "destroyed"

System prompt anchors the mantra: "Images are the primary source of truth. History is not provided to you."

---

## 5. Stage 4 — Self-Consistency Ensemble (hard cases only)

### Hard case definition (ANY of)
- `vision.aggregate.overall_quality_ok = false`
- Any visible issue with `confidence = low`
- `evidence_components_missing ≠ []`
- Claim asserts damage but `visible_issues = []`
- Claim asserts no damage but `visible_issues ≠ []`
- `possible_manipulation` flag raised in Stage 1

### Ensemble process
Run 2 additional Sonnet calls in parallel:
- **Variant B**: Reversed framing ("assume claim is FALSE unless evidence forces support")
- **Variant C**: Temperature 0.4 + image order shuffled (deterministically by SHA256)

Per-field majority vote (≥2/3). 3-way disagreement on `claim_status` → `manual_review_required`.

---

## 6. Stage 5 — Adjudicator (pure Python, deterministic)

### Step A: valid_image
```
valid_image = preflight.has_any_usable_image
           AND vision.aggregate.overall_quality_ok
           AND NOT has_screen_recapture_or_screenshot
```
Screen recapture is **fatal** to `valid_image`, regardless of VLM output.

### Step B: evidence_standard_met
```
missing = required_components − vision.evidence_components_present
evidence_met = (missing is empty) AND valid_image
```

### Step C: Parse claim
Extract `asserted_issue_type`, `asserted_object_part`, `asserts_no_damage`, `severity_hint` from claim text via keyword rules.

### Step D: issue_type and object_part
- If no visible issues and `asserts_no_damage` and `valid_image` → `none`
- Otherwise: pick highest-severity visible issue matching claimed part (fallback: any part)

### Step E: claim_status decision tree
```
if wrong_object_detected:
    → contradicted

elif asserts_no_damage:
    if visible_issues empty AND valid_image → supported
    elif visible_issues non-empty → contradicted
    else → not_enough_information

else:  # asserts damage
    relevant = issues where (part matches claimed OR claimed_part in {unknown, body})
               AND (issue_type matches OR claimed_type in {unknown, none})
    if relevant:
        → supported
    elif visible_issues exist but none match claimed part AND valid_image:
        → not_enough_information + flag claim_mismatch
    elif no visible_issues AND valid_image AND claimed_part visible:
        → contradicted
    else:
        → not_enough_information
```

### Step F: History soft-override (NEVER changes claim_status)
```
if history_risk = high AND claim_status = supported:
    ADD flag manual_review_required
    → enqueue in escalation queue
    # claim_status REMAINS supported
```

### Step G: Compound fraud signal
```
if non_original_image AND possible_manipulation:
    claim_status = not_enough_information  # override
    ADD manual_review_required
```

### Step H: supporting_image_ids
- `supported`: image_ids with matching issues
- `contradicted`: image_ids showing contradicting evidence (wrong object or undamaged part)
- `not_enough_information`: "none"

### Step I: severity
- `issue_type = none` → `none`
- `issue_type = unknown` or `not_enough_information` → `unknown`
- Otherwise: max severity among supporting images for the identified issue_type

### Step J: Justification template
```
supported:      "{img_ids} show a {issue_type} on the {object_part}, matching the user's claim."
contradicted:   "Submitted images depict [wrong object / undamaged part]."
not_enough:     "Image set does not provide a clear view of {object_part}; missing: {components}."
```
Always append image_ids. If escalated: "Routed for human review."

---

## 7. Escalation Triggers (case exits automated handling entirely)

| Trigger | Reason code |
|---|---|
| Ensemble 3-way disagreement | `ensemble_disagreement` |
| ELA manipulation flag | `possible_manipulation` |
| Screen recapture / screenshot | `non_original_image` |
| High-risk user + supported claim | `high_risk_user_supported_claim` |
| High-severity claim on car or laptop | `high_severity_claim` |
| Non-original AND manipulation (compound) | `compound_fraud_signal` |

On escalation: OutputRow is still produced (CSV requires one row per input), but:
- `risk_flags` includes `manual_review_required`
- `claim_status_justification` ends with "Routed for human review."
- Row is enqueued in SQLite escalation queue for human reviewer

---

## 8. Output Columns (exact order, 14 columns)

1. user_id
2. image_paths
3. user_claim
4. claim_object
5. evidence_standard_met
6. evidence_standard_met_reason
7. risk_flags
8. issue_type
9. object_part
10. claim_status
11. claim_status_justification
12. supporting_image_ids
13. valid_image
14. severity
