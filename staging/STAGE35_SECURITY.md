# Stage 35 — Enterprise security review

## Automated assurance

From emergent/backend in an isolated staging test environment, install the backend
and test dependencies including mongomock-motor==0.0.36. Run

    python -m pytest -q tests/test_stage35.py tests/test_release_controls.py

The Stage 35 tests exercise FastAPI responses in process and use synthetic membership,
policy and MFA inputs. The release controls use an in-memory database. Confirm no
skipped cases. These checks do not exercise hosted login, real provider credentials
or replica failover. Run the full suite only on disposable MongoDB. Integration
fixtures drop test databases.

Super Admin → Staging checks → Check deployment requires an elevated session.
The result covers local signals including schema presence, configured revision,
restore status, startup reconciliation, scheduler state, key separation, frame
origins and fallback approval configuration. A configured SHA is self-reported.
A running scheduler task does not prove timely delivery. Inspect the actual allowed
frame domains and verify the signing key was randomly generated and securely stored.
A fallback exception requires explicit review. Passing checks never triggers a publish.

## Independent acceptance record

An independent reviewer should record the exact deployed commit, environment,
UTC time, test role, result, evidence reference, defect owner and retest outcome
for each item. Use synthetic data and redact identifiers, credentials and content.

| Area | Required demonstration |
| --- | --- |
| Tenant boundaries | Two organisations with separate users cannot read each other's chats, documents, approvals or operational exports. Removing membership immediately stops access. |
| Privileged access | A real administrator must complete MFA. Ending the session prevents further access to the deployment report. |
| Governance | A requester and a suspended Owner cannot approve. A different eligible Owner can approve once. The record distinguishes requester, approver and executor. |
| Data protection | Verify actual response headers, permitted frame origins and absence of prompts, keys and document content in logs and evidence. |
| Continuity | Follow STAGE34_RECOVERY.md and verify incident handling, recovery, region, capacity and alert delivery. |
| Release | Match deployed files to GitHub, run the full regression suite, record unresolved risks and require independent sign-off before customer access. |

Status at implementation — independent and hosted review pending. No certification issued.
