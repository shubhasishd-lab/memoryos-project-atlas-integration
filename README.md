# MemoryOS Project Atlas — Candidate Assignment

A small Python adapter/demo for the MemoryOS integration assignment.

## Evidence boundary

This repository separates **local mock behavior** from **live MemoryOS behavior**.

- Mock mode uses deterministic local fixtures. It does not contact MemoryOS and cannot prove authentication, ingestion, backend retrieval, model behavior, or live conflict resolution.
- Live mode requires a MemoryOS workspace, tenant API key, and successful SDK calls.
- No live MemoryOS test is claimed as completed in this starter package.
- Project Atlas data is synthetic.

## Requirements

- Python 3.10+
- `memoryo-sdk==0.1.2` for live integration
- A MemoryOS tenant API key for live integration

## Setup

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

Copy `.env.example` to `.env`, then set these variables in your local environment:

- `MEMORYOS_API_KEY`
- `MEMORYOS_API_URL` (`https://api.memoryo.dev` for hosted API; use the API root without a trailing `/v1`)
- `MEMORYOS_TEST_OWNER` (stable synthetic owner ID)

Do not commit `.env` or credentials. The sample app reads environment variables; it does not automatically load `.env`.

## Run local mock demonstration

```bash
python app.py --mode mock --action all
python app.py --mode mock --action fallback
python -m pytest -q
```

The mock output is local simulation only. Preserve its label in any evidence submitted.

## Run against a live MemoryOS workspace

After receiving a workspace and API key:

```bash
python app.py --mode live --action write
python app.py --mode live --action retrieve
```

The write submits the synthetic Project Atlas preference as a typed scoped preference claim and waits for the original job with a bounded 120-second setup/debug timeout. The backend must have `EXPLICIT_PREFERENCE_CLAIMS_ENABLED` enabled for this typed claim path; if the backend rejects it as unavailable (HTTP 409 `PREF_409`), preserve the error and record the typed preference task as blocked rather than silently switching contracts. Do not use this polling loop inside a live chat response. The client is opened and closed using the SDK's context-manager pattern.

A completed write job is not proof that the new preference is already visible. The retrieve step checks the current read response and visibility signals.

## Preference correction

The documented explicit replacement path requires:
1. Backend feature `EXPLICIT_PREFERENCE_CLAIMS_ENABLED`.
2. An authorized current record for the same property and applicability.
3. The current record ID and opaque `provenance.preference_version`.
4. The user's explicit replacement statement.

Only after obtaining those verified bindings can the correction command be run:

```bash
python app.py --mode live --action correction \
  --current-memory-id "<verified-memory-id>" \
  --current-version "<opaque-preference-version>"
```

Do not guess either value. If explicit preference claims are not enabled, record the correction as blocked and use only a conflict path the backend actually returns. After the correction job, retrieve again; do not treat a queued/completed job alone as proof of correction.

## Architecture / safety

1. Capture completed turns outside the interactive reply path using a durable background worker in production.
2. Retrieve current memory before a response that depends on it.
3. Apply the gate in `memory_gate()` before constructing an LLM request:
   - `memory_visibility` present → stop dependent answer.
   - `preference_scope_request` present → obtain explicit scope.
   - `preference_decisions` nonempty → obtain explicit choice.
   - passthrough/empty → no-memory path only for questions answerable without memory.
4. On retrieval exception/timeout, do not reuse cached or historical memory. Return a clear unavailable/unknown response for memory-dependent questions.

This demo intentionally does not make an LLM call. In a real chatbot, call the existing model only after the gate allows it.

## Assignment status (initial)

| Task | Current status | Evidence / limitation |
|---|---|---|
| 1. Save Project Atlas preference | Blocked for live API | Local mock can demonstrate intended flow; workspace/API key unavailable at build time. |
| 2. Async write and job outcome | Blocked for live API | Code retains and prints admission/job identifiers when run; no live job ID exists yet. |
| 3. Fresh-session recall | Blocked for live API | Must verify with a subsequent authorized live read using the same synthetic owner. |
| 4. Preference correction | Blocked for live API | Requires feature enablement plus verified memory ID/version binding; no live target available. |
| 5. Fallback and visibility | Local simulation available; live API blocked | Mock timeout/visibility tests are labelled simulated; live API failure not induced or claimed. |

Update this table only from actual run evidence. Do not mark a task Pass based on code existing.

## Audit result

The local package audit passed: syntax check, seven automated mock tests, mock write/retrieval, mock timeout fallback, visibility hold, and missing-configuration handling. See [`AUDIT_REPORT.md`](AUDIT_REPORT.md) for defects fixed and remaining limitations. This is not evidence of a successful live MemoryOS integration.

## Known access blocker

The dashboard showed a private-beta “Request access” waitlist and did not allow workspace/API-key creation. Support was emailed on 8 December 2026 requesting activation or a test workspace/API key and confirmation of the cut-off time. Attach the sent email as evidence if appropriate, with personal contact details redacted.

## Documentation used

- Quickstart: https://docs.memoryo.dev/quickstart
- Chat lifecycle: https://docs.memoryo.dev/guides/chat-lifecycle
- Conflict handling: https://docs.memoryo.dev/concepts/conflict-handling
- Explicit scoped preferences: https://docs.memoryo.dev/guides/scoped-preferences
- Visibility and fallback: https://docs.memoryo.dev/concepts/degradation

## Runtime / SDK

- Python used for this audit: `3.13.5`
- MemoryOS Python SDK target: `memoryo-sdk==0.1.2` (not installed or exercised in this audit because live credentials were unavailable)
- Test framework: pytest; `7 passed` in the local mock suite during this audit
- Syntax check: `python -m py_compile app.py tests/test_local_demo.py` passed
