# Stage 88: TrialLens live investigation workspace

Source candidate, not a deployed or certified live agent. Companion Studio branch: studio-stage88-agentic-live.

Open /investigation from the signed workspace. Only assigned analysts in the isolated preview can run. The UI reads the actual same-origin broker readiness, requires workbook and both consent statements, and submits the actual file through the existing signed broker. The broker verifies Studio response signature, nonce, workbook digest, distinct metered model receipts, ten ordered durable completed audit events and graph/report digests. No fabricated records or local demo outputs. On HOLD or uncertain outcome, findings remain hidden; no automatic retry. The timeline is the signed returned trace, not a streaming progress feed. The existing anonymous /judges local demo is not connected to this route and must not be represented as the live agent.

## Deployment
Deploy candidate to the isolated TrialLens preview with TL88_INVESTIGATOR_ENABLED unset. Preserve existing authentication, TL82 settings and signed keys. Deploy matching Studio candidate and independently confirm approved release, additional capability policy, two remaining permitted model attempts, recovery verification and signed readiness. Only authorized operator may set TL88_INVESTIGATOR_ENABLED=preview and Studio feature gate. Do not modify shared tenant or reset usage counters. Run only approved synthetic workbook and require independent clinical review; knowledge candidates remain unpublished.

## Tests and known limitations
Receipt negative tests pass; static HTTP route and JavaScript syntax checks pass. Automated browser test is supplied but could not run in development because the installed Chromium launcher has no executable. No actual broker, database or model was invoked in this development session. UI displays final signed trace after execution, not step-by-step streaming. Do not represent source validation as live certification.
