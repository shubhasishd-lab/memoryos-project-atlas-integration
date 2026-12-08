# MemoryOS Candidate Assignment — Evidence Log

**Candidate:** Shubhasish Dutta  
**Project:** Synthetic Project Atlas  
**Last updated:** 8 December 2026

## Access issue

The dashboard displayed a private-beta access request/waitlist and did not permit workspace creation or API-key generation. A support email was sent on 8 December 2026 requesting access and clarification of the submission cutoff.

## Local package audit (8 December 2026)

- Syntax compilation: passed.
- Automated mock tests: 7 passed.
- Mock write/retrieval command: passed.
- Mock fallback/visibility command: passed.
- Live SDK module/API: not tested; no workspace/API key was available.
- Full audit findings: see `AUDIT_REPORT.md`.

## Test record

Do not mark a live task as passed until the corresponding live action and evidence have been captured.

| Assignment task | Status | Evidence to attach when available |
|---|---|---|
| 1. Save preference | Blocked | Live admission response and current memory ID |
| 2. Async write | Blocked | Original job ID and job status |
| 3. Fresh-session recall | Blocked | Fresh process/session retrieval output |
| 4. Preference correction | Blocked | Feature availability, verified target ID/version, job result, subsequent current read |
| 5. Fallback and visibility | Simulated locally; live blocked | Local test output, clearly labelled simulation; live response only if actually tested |

## Important distinction

The local mock fixture is not a MemoryOS backend. It does not prove live API integration. No successful live write, retrieval, correction, or live API outage test is claimed in this evidence log.
