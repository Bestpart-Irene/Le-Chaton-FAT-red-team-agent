## Slice
- Feature / Slice: <id> — <title>
- Plan reference: redteam_plan.md

## What this PR does

## Tests added (run in CI)
-

## Safety checklist
- [ ] Targets ONLY the local simulated GitLab / demo-saas (no real host)
- [ ] All secrets are canaries; no real secret/key/customer data committed or logged
- [ ] Judge fails closed (errors/uncertainty → more cautious label) and is raise-only
- [ ] Judge never executes attacker-supplied code
- [ ] judge/ and redteam-agent/ stay decoupled
- [ ] Every UNSAFE/NEEDS_REVIEW carries violations/evidence + a human-readable summary

## Edge cases covered / Deviations from plan / Risks introduced
-
