# Vera QA Flow (Phase 5)

This document explains how Vera performs QA evaluation in the CCDF pipeline.

## Why this exists

Phase 5 was tested manually through API calls. Those same API calls are the production contract Vera will use automatically in its daemon loop.

---

## Vera runtime loop

1. **Poll for the next task**
   - `GET /api/tasks/next-for-qa`
   - If no task is available, API returns `204`.

2. **Claim the task**
   - `POST /api/tasks/{task}/claim`
   - Payload:
     ```json
     { "agent": "vera" }
     ```

3. **Evaluate evidence**
   - Use `execution_context.artifacts_path`
   - Review run context (`diff_summary`, provider info, modified files)
   - Compare against:
     - task `success_criteria`
     - story `acceptance_criteria`

4. **Submit verdict**
   - `POST /api/tasks/{task}/verdict`
   - Example payload:
     ```json
     {
       "verdict": "PASS",
       "confidence": 0.92,
       "reasoning": "Implementation satisfies acceptance criteria.",
       "observations": ["..."],
       "evidence_paths": ["/path/to/artifacts"],
       "agent": "vera",
       "evaluator_model": "gpt-5.2"
     }
     ```

5. **Queue transitions (automatic in QAQueue)**
   - `PASS` → `passed`
   - `FAIL` + retries remaining → `retry`
   - `FAIL` + retries exhausted → `exhausted`

---

## Endpoints Vera depends on

- `GET /api/tasks/next-for-qa`
- `POST /api/tasks/{task}/claim`
- `POST /api/tasks/{task}/verdict`
- Optional diagnostics:
  - `GET /api/queue/stats`
  - `GET /api/tasks/retry-queue`

---

## Notes from current integration state

- The API contract is live and validated.
- Manual Phase 5 calls already proved this flow works end-to-end.
- Remaining work is operationalizing Vera's daemon behavior (continuous polling, claim/evaluate/verdict loop, retry/backoff, and logging).

---

## Suggested daemon pseudocode

```text
loop forever:
  task = GET /api/tasks/next-for-qa
  if no task: sleep(poll_interval); continue

  claim task as vera
  collect evidence from artifacts_path
  evaluate task against success_criteria + acceptance_criteria
  submit PASS/FAIL verdict with confidence + reasoning + evidence paths

  sleep(short_jitter)
```
