# Damage Claim Verification System

An end-to-end AI-powered damage claim verification pipeline with a customer-facing web UI.

## Core Principle

> **Images are the primary source of truth.** Claim text and user history shape what we check and who reviews it, but they cannot flip a visual verdict. When the model is not confident, the case leaves automated handling entirely — a human is the only acceptable fallback.

---

## Quick Start (Under 5 Minutes)

### Prerequisites
- Python 3.11+
- Node.js 18+
- Anthropic API key

### 1. Clone and install

```bash
git clone https://github.com/Keshav-behl/orchestrate-june-2026-keshav.git
cd orchestrate-june-2026-keshav
pip install -r requirements.txt
```

### 2. Set your API key

```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

### 3. Run the CSV pipeline (smoke test on 5 rows)

```bash
python code/main.py \
  --input dataset/sample_claims.csv \
  --output /tmp/sample_out.csv \
  --image-root dataset/images/sample \
  --limit 5
```

### 4. Run the full submission

```bash
python code/main.py \
  --input dataset/claims.csv \
  --output output.csv \
  --image-root dataset/images/sample
```

### 5. Start the web UI

```bash
# Terminal 1: Start FastAPI backend
uvicorn code.server:app --reload --host 0.0.0.0 --port 8000

# Terminal 2: Start React frontend
cd frontend
npm install
npm run dev
```

Then open http://localhost:5173 in your browser.

---

## Architecture

```
claims.csv / HTTP request
        │
        ▼
┌─────────────────────────────────────────────────────┐
│  Stage 1: Preflight (deterministic, cached on SHA256)│
│  · Blur, brightness, resolution checks              │
│  · EXIF coherence & screenshot detection            │
│  · FFT-based Moiré/screen-recapture detector        │
│  · ELA manipulation detection                       │
│  · pHash near-duplicate cache registration          │
│  · History risk scoring (never flips status)        │
│  · Evidence requirements lookup                     │
└──────────────────┬──────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────┐
│  Stage 2: Triage (Haiku 4.5, 512px thumbs)         │
│  · Quick object identity & quality gate             │
│  · Early exit if wrong object (high confidence)    │
│  · Early exit if all images unusable               │
└──────────────────┬──────────────────────────────────┘
                   │ (if not early-exited)
                   ▼
┌─────────────────────────────────────────────────────┐
│  Stage 3: Forensic Vision (Sonnet 4.6, full-res)   │
│  · Per-image: parts, issues, quality flags         │
│  · Aggregate: evidence components present/missing  │
│  · Extended thinking on cars + high-severity       │
│  · System prompt anchors "pixels > claim text"     │
└──────────────────┬──────────────────────────────────┘
                   │ (if hard case)
                   ▼
┌─────────────────────────────────────────────────────┐
│  Stage 4: Self-Consistency Ensemble                 │
│  · Variant B: Reversed framing ("assume FALSE")    │
│  · Variant C: Shuffled images, T=0.4               │
│  · Per-field majority vote (2/3 agreement)         │
│  · 3-way disagreement → escalation                 │
└──────────────────┬──────────────────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────────────────┐
│  Stage 5: Adjudicator (pure Python, deterministic) │
│  · valid_image (recapture is fatal)                │
│  · evidence_standard_met                           │
│  · claim_status decision tree (see spec.md)        │
│  · History NEVER changes status; only adds flags   │
│  · Supporting image IDs, severity, justification   │
└──────────────────┬──────────────────────────────────┘
                   │
          ┌────────┴────────┐
          ▼                 ▼
    output.csv        HTTP response
    (CSV mode)       + WebSocket stream
                       (UI mode)
```

## Three-Tier Cache

| Tier | Type | Scope | Key |
|---|---|---|---|
| L1 | In-memory LRU (1024 entries) | One run | `(sha256s, op, model, prompt_version)` |
| L2 | diskcache (4 GB) | Cross-run | Same key |
| L3 | pHash near-duplicate | Cross-run | `phash → canonical_sha256` (Hamming ≤4) |

Cache key includes `prompt_version` — bumping it invalidates only that prompt's cache.

## Escalation System

When confidence is insufficient, the case leaves automation entirely:

- An `OutputRow` is still produced (CSV requires exactly 1 row per input)
- `risk_flags` includes `manual_review_required`
- Row queued in SQLite (`.cache/escalation.db`) with full pipeline trace
- Customer sees: *"Your claim is being reviewed by a specialist. We'll be in touch within 24 hours."*
- Reviewer sees the full trace at `/review` (token: `REVIEWER_TOKEN` env var)

## Web UI Routes

| Route | Description |
|---|---|
| `/submit` | 3-step claim submission wizard |
| `/claims/{id}` | Live pipeline progress + verdict |
| `/review` | Human reviewer queue (token-gated) |
| `/analytics` | Operational dashboard |

## Running Tests

```bash
python -m pytest code/tests/ -v
```

## Running Evaluation

```bash
python -m code.evaluation.main \
  --sample dataset/sample_claims.csv \
  --image-root dataset/images/sample
```

Report is written to `evaluation/evaluation_report.md`.

## Output Format

`output.csv` has exactly 14 columns in this order:
`user_id, image_paths, user_claim, claim_object, evidence_standard_met, evidence_standard_met_reason, risk_flags, issue_type, object_part, claim_status, claim_status_justification, supporting_image_ids, valid_image, severity`

Column order is validated programmatically before write — if wrong, the program exits with an error.

## Key Design Decisions

1. **Pixels > claim text > user history** — history raises risk flags and routes to human review; it never flips `claim_status`.
2. **Screen-recapture is fatal** — a photo of a screen is always `valid_image = false`, regardless of what the VLM sees in the image.
3. **Ensemble only on hard cases** — `is_hard_case()` gates the expensive 3-call ensemble, keeping typical cost to 1 Haiku + 1 Sonnet per row.
4. **Tool-use forces JSON** — all LLM calls use `tool_choice={"type": "tool"}`. No free-text parsing, no regex fragility.
5. **Cache key includes prompt version** — editing a prompt bumps `PROMPT_VERSION` in `vision/prompts.py`, cleanly invalidating only that prompt's cache without touching others.
