# Stage 82-F championship onboarding (management ON, live OFF), 2026-12-31

**Console:** https://argov-staging--40sc7m6l.preview.emergentagent.com/api/championship82/console

First sign in at https://argov-staging--40sc7m6l.preview.emergentagent.com in the same browser, then open the console. Each person signs in only as themselves. For every step: choose the **Action**, type a real **reason** (at least 3 characters), paste the **parameters**, then press **Submit action** and confirm. Press **Refresh state** to read the IDs.

| Person | Account | Clerk ID |
|---|---|---|
| Owner | gnreddymailcpa@gmail.com (Google) | user_3NVIuuBuP1DHamEYrsEfoHRqHwq |
| Reviewer (independent, attested 2026-12-31) | gnreddymail@gmail.com (Google) | user_3NVJ81HKZJRgbVH5wgEXrClJ84V |
| Service Editor | triallens-service@argov.ai (password; verified by email code; platform role user) | user_3OEUQ0XmY6cGtUcAYO6z4mNgoDH |

## Steps
| # | Who | Action | Parameters |
|---|---|---|---|
| 1 | Owner | Join championship | `{}` (creates "TrialLens Championship" org b2fbd189… in Atlas only) |
| 2 | Reviewer | Join championship | `{}` |
| 3 | Service | Join championship | `{}` (Editor) |
| 4 | Owner | Save fixed TrialLens draft | `{}` |
| 5 | Owner | Publish through governance | `{}`. If the result says an approval is pending, continue with step 6 |
| 6 | Reviewer | Review pending publication approval | `{"approval_id":"<id from state>","decision":"approve"}`. Then the Owner repeats step 5 |
| 7 | Owner | Propose capability policy, 15 times | See the policy list below |
| 8 | Reviewer | Review capability policy, 15 times | `{"policy_id":"<id from state>","decision":"approve"}` |
| 9 | Owner | Approve configured budget | `{}` (records USD 1) |
| 10 | Owner | Approve and configure model profile | `{"profile":"triallens82-gpt54mini"}` |
| 11 | Owner | Model release proposal | `{"action":"propose", …}`, using revisions from state and **real evaluation evidence** (evaluator, cohort, baseline score, threshold) |
| 12 | Reviewer | Model release decision | `{"action":"approve", …}`, as the console shows |

Policies for step 7, one submission each:
- These 14 take `{"capability":"triallens.<name>","effect":"MONITOR"}` (or ALLOW):
  - ingest
  - plan
  - quality
  - population
  - safety
  - event_count
  - compare
  - serious_events
  - discontinuation
  - efficacy
  - survival
  - evidence
  - quality_evidence
  - repeat_verification
- Finally `{"capability":"triallens.protected_action","effect":"DENY"}`.

## Pinned-role denial checks (optional, about 2 minutes, change nothing)
These complete the authenticated role tests without generated approvals. Each should show an error and no change:
- Reviewer: "Save fixed TrialLens draft".
- Service: "Propose capability policy".
- Owner: "Review capability policy" on their own proposal.
- Owner: submit "Join championship" a second time. Expect no duplicate membership.
