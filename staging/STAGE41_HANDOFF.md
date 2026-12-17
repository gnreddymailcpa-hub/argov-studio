# Stages 39–41 hosted acceptance

**Status — pending hosted execution.** Candidate a5adeed on emergent-staging includes application source 4e50f0f. Treat the [architecture](../../ENTERPRISE_AGENT_ARCHITECTURE.md) as the design baseline. Do not advance the release based on a local rehearsal or a code review.

## Test boundaries

Use an isolated staging organization and synthetic identities. Preserve existing credentials, users, agents, data and branding. Do not run paid model calls, connect providers, send reports externally or publish the application. Do not commit exports, workbook files, session data or database copies. Record an estimate before paid platform work.

## Reproducible workbook

Run `python staging/pilot/synthetic41.py` from emergent with openpyxl installed. It writes a new temporary XLSX file outside the source directory and prints its location. The fixture includes 20 fictional subjects and 13 events. There are two repeated subjects among the events. One additional sheet should be excluded.

## Acceptance matrix

Record PASS, FAIL, BLOCKED or NOT RUN per row, with candidate SHA, actual outcome, role, environment and sanitized evidence. A material privacy, permission or calculation failure stops the pilot.

|Check|Expected result|
|---|---|
|Source|Import only emergent/ from a5adeed. Run staging/pilot/check.py against the imported source. Verify all 187 files and document any differences. Run the regression suite and retain exact totals and skips.|
|Editor import|In Knowledge Base → Dataset Library preview the workbook. See ADSL 20, ADAE 13 and Exclude 1. Select only ADSL and ADAE. Confirm a private version 1 survives reload.|
|Owner and Editor|Owner cannot see the private version before submission. Editor submits and cannot self-approve. A different Owner reviews and approves version 1.|
|Draft link|Link version 1 to a saved synthetic agent. Reload and verify the same pin. A new private version cannot silently change it.|
|Local calculation|Ask “How many subjects had adverse events by arm?” Verify 11 of 20 (55%), 13 matching event records and no missing or unmatched keys. Check zero AI cost and the execution audit.|
|Chart|Pilot 6 of 10 (60%) and Reference 5 of 10 (50%). Compare with Reference and filter Pilot. Expect +10 percentage points. Count distinct subjects once.|
|Downloads|Filtered CSV contains one data row. HTML preserves the full calculation and source. Confirm dataset version, mode and execution ID. Test a zero-match filter.|
|Roles|Separate Viewer session cannot import or run. A member outside the organization cannot read or use the pin. Revoking membership ends access on the next request.|
|Withdrawal|Withdrawing the synthetic dataset blocks subsequent use of the linked version. Unrelated saves still work. Previously downloaded copies remain outside the application's control.|
|Browser and recovery|Capture desktop and 390 px views, verify keyboard controls and no horizontal overflow. Verify saved state after an authorized preview restart. Mark a physical device separately.|
|Closeout|Record remaining test assets, clean up only authorized synthetic records, and report unresolved differences. Keep payments and external actions disabled.|

## Local rehearsal and remaining scope

The local source check matched all 187 listed files. Twenty-four targeted tests passed. A separate in-process FastAPI rehearsal exercised 13 HTTP requests with synthetic identities, an in-memory MongoDB substitute, an inline parser dispatch and a seeded draft pin. This exercised import, submission, independent approval, denial cases, a zero-cost calculation and withdrawal. It did not exercise real Clerk, hosted database behavior, the Studio link button or restart. Browser sign-in and hosted evidence are required.

## Stage 42 acceptance criteria after this gate

Classify dataset.preview, dataset.calculate, report.export and report.deliver before authorization. Test calculate-allowed and export-denied on the same result. Never let an unrecognized action fall back to ordinary chat. Require fresh approval for altered inputs, scope or recipient. Keep delivery disabled. Browser-visible data can still be copied. Control sensitive data release before sending it to the browser.
