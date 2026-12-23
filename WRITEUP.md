# Write-up: close the prior-auth safety gates

## Why this project

I looked through the public repos at [github.com/aitmai](https://github.com/aitmai) and chose `prior-auth-prep-agent`. Several of the other projects are useful demos, but this one has a real control-flow claim: agents may extract, check policy, and draft, yet **nothing reaches a payer until a human approves**, and any failed or malformed policy result is supposed to escalate in plain Python rather than by model judgment.

That claim is the product. If it does not hold, the rest of the UI is decoration.

## The problem

Two gaps let a case move forward without the review the README describes.

1. **The policy gate trusted a partial answer.** `any_rule_failed()` only asked whether any *returned* rule failed, or whether the list was empty. If a payer had two rules and the model returned one passing rule, the pipeline treated that as a full pass, drafted the request, and moved the case to `needs_review`. A string such as `"passed": "false"` was also truthy in Python, so it counted as a pass.

2. **Status changes were enforced in the template, not on the server.** The case page hid some buttons, but every POST route updated status without checking the current one. The template's fallback branch also showed **Approve and submit** for `escalated` cases. A direct POST could submit a pending, escalated, or already-submitted case.

In a prior-auth workflow those are silent failures: the queue still looks orderly, and a request can leave without a complete policy check.

## Approach

I kept the change inside the existing architecture: plain Python gates, thin routes, no new services.

- `agents/policy_gate.py` requires **exactly one boolean result per expected rule**. Missing, duplicate, unknown, or non-boolean results escalate. Valid partial rows are still stored so a reviewer can see what the model returned.
- `agents/lifecycle.py` lists the statuses each action may run from. Approve also requires a draft and a passing result for every required policy.
- The pipeline, routes, and case page all use those helpers. An escalated case no longer offers Submit.
- Seed data for D. Nguyen now includes the draft and policy rows that `needs_review` implies, so the demo queue still has a second reviewable case.

## Trade-offs

- **Fail closed on extra or malformed rules.** Ignoring an unknown rule name would be more tolerant of messy model output, but it would also hide a contract break. Escalation is the existing pattern for unusable agent output.
- **Approve re-checks stored policy results**, not only the current status. That blocks a `needs_review` row that was seeded or edited without a complete check. It also means a case cannot be submitted until those rows exist.
- **Escalated cases still have no "return to review" path.** Adding one would be a new workflow, not a fix to the current invariant. I left that out.
- **Tests use an in-memory `query()` fake.** They prove the gates without Postgres or Claude. They do not replace a live end-to-end run against the real schema.

## How to verify

```bash
pip install -r requirements.txt
pytest -q
```

The suite covers the old silent-pass cases (omitted rule, `"false"` string), illegal approve/process transitions, and the pipeline refusing to draft after an incomplete policy check.
