# Stage 43 · One approved metric from Excel and PostgreSQL

## Import into Emergent

Import only `emergent/` from the Stage 43 handoff commit on `emergent-staging`. Keep the existing environment, credentials, data, identity configuration and branding intact. Install the pinned backend dependency `psycopg[binary]==3.2.13`. Restart the preview. Check the Stage 43 files against the pilot manifest with `python staging/pilot/check.py --root /app`. Exit 2 with no mismatches means the files match and hosted probes are pending.

Keep publishing, payments, external actions and paid model calls off. Use synthetic fixtures only. Do not modify an existing customer agent. Without an approved PostgreSQL test environment, leave the connector unconfigured and record the hosted database test as blocked. Never place a password, CA private key, real workbook, database export or temporary download link in a ticket, chat or Git.

## What the connection does

An administrator provisions a fixed study snapshot. An Owner grants the saved agent access. The agent reads the approved version through the existing Dataset Library, published chat and manual workflows. Its only PostgreSQL question is **How many subjects had adverse events by arm?**

The approved ADSL view defines the eligible population, with one row per USUBJID and an assigned ARM. Every matching ADAE row counts as one event. A subject contributes once to the numerator regardless of the number of events. Subjects without an event remain in the denominator. This descriptive calculation makes no judgment on severity, treatment emergence, significance or causality.

## Provisioning for a synthetic pilot

Use an isolated database with network restrictions, a trusted CA and a hostname that matches the server certificate. Configure the approved region, retention and incident procedures before connecting. Record the population, study, snapshot, timestamp, arm definitions, expected counts and minimum cell policy in the source approval. Retain a reproducible immutable snapshot. Count the complete source independently before making the views available.

Provision two ordinary views owned by a separate restricted account. Restrict the views at source to the single approved study and cutoff. The service role must only see these views. Check the view owner's source permissions and row-level security behavior independently. The application cannot certify the semantics of view definitions.

| View | Required columns in order |
| --- | --- |
| `argov43.adsl` | `study_id text, snapshot_id text, cutoff timestamptz, usubjid text, arm text` |
| `argov43.adae` | `study_id text, snapshot_id text, cutoff timestamptz, usubjid text` |

Use a dedicated login with no inherited memberships, administrative privileges, BYPASSRLS or ownership. Grant database CONNECT, schema USAGE and SELECT on only those two views. Remove other data privileges, including grants through PUBLIC. Confirm that writes and raw table access fail under the service identity.

Append a profile to the existing server-only `ARGOV_CONNECTIONS` array. Replace the illustrative identifiers, counts, UTC cutoff and approved limits. Example values reflect the generated fixture. The static date below should fail the freshness check outside its approved window.

```json
{
  "provider": "postgres",
  "id": "lib_safety",
  "label": "Synthetic safety",
  "scope": "org-REPLACE_WITH_ORGANIZATION_UUID",
  "version": 1,
  "host": "postgres.example.invalid",
  "port": 5432,
  "database": "pilot",
  "user": "argov_reader",
  "ca": "/run/secrets/approved-ca.crt",
  "study": "demo",
  "snapshot": "A",
  "cutoff": "2026-01-01T00:00:00Z",
  "subjects": 20,
  "events": 13,
  "min_cell": 4,
  "max_age_hours": 24
}
```

Inject the password separately as `ARGOV_KEY_LIB_SAFETY` using the platform secret manager. Each connection ID must be globally unique. Each scope needs its own restricted credential. Validate TLS with an approved server and confirm that a wrong CA and hostname are refused. Production code requires `verify-full`. Configure no generic connector to this database.

A first successful grant binds the source to a server-side digest of the metric inputs. Changes in per-subject event counts or assigned arm membership require a new approved profile and version even after revocation. The digest covers only the fields used by this metric. For a refresh, revoke the previous grants before replacing the profile, rotate the old credential, approve the new snapshot and version, grant again, relink and republish through the normal review process. Never restore a retired profile to reactivate old grants.

## Hosted acceptance

1. Save a synthetic analyst in an isolated workspace. As Owner open **Apps & Integrations → Connection library**. Check health and grant access to that agent.
2. Select that agent in **Knowledge Base → Dataset Library**. Link the PostgreSQL version to the draft. Check cloud save. Run the suggested question and compare the result with the same approved Excel fixture. Test an unapproved question and confirm refusal without model fallback.
3. Publish the synthetic agent within the pilot workspace if authorized. Select the PostgreSQL source under **Answer from**, reload and ask the same question. Verify the cutoff, source, version, audit record and zero AI cost. Compare filtered CSV and HTML after any required independent approvals.
4. In **Workflows**, add **Adverse events by arm** as the last step and choose the same linked source. Run manually. Create another route with **Owner review** before that step. Confirm that a different eligible Owner must approve, then rerun once. No repeats, schedules, AI steps, model tools or downstream consumers are supported for this calculation.
5. Confirm that Viewer, non-member and wrong-agent requests fail. Revoke access. Retry chat, workflow and a previously authorized export. Each must refuse fresh access. Granting again creates a new link. Existing files already downloaded cannot be recalled.
6. Capture results and versions separately from the source manifest. Keep any evidence and exports outside the project. No external database is provisioned by the import.

## Limits and local evidence

PostgreSQL uses a repeatable-read, read-only transaction, a four-second statement limit, a twelve-second application timeout and at most four concurrent operations per worker. Limits are 100,000 eligible subjects, 1,000,000 events and 20 arms. Reject missing or duplicate subject keys, unmatched events, incomplete counts, stale cutoffs, changed views and unauthorized roles. The database returns arm totals and internal digests only. Withhold the complete PostgreSQL result if any arm has fewer than five subjects or if either affected or unaffected subjects falls below the configured threshold. Neither filters nor downloads trigger alternative subgroup queries. Review cumulative disclosure across separately approved releases and Excel files independently. Existing workbook policies are unchanged.

From `emergent/`, with the backend test dependencies, Playwright, Chromium and PostgreSQL 16 binaries installed, run as an unprivileged local account in a disposable environment.

```sh
export PG_BIN=/path/to/postgresql/bin
export CHROMIUM_PATH=/path/to/chromium
python staging/pilot/postgres43.py
node staging/pilot/postgres43.cjs
node staging/pilot/dataset42.cjs
```

The PostgreSQL drill creates a temporary local cluster on a private Unix socket with TCP disabled. The harness checks the driver's TLS options and substitutes a socket for local testing. It does not establish a live TLS session. The browser harness uses real Studio scripts, the in-process API and a synthetic identity with in-memory application storage. The full backend regression suite uses a separate disposable MongoDB.

Local Excel and PostgreSQL results matched on 20 synthetic subjects, 11 affected (55%), 13 events and nine subjects without events. Pilot had 6/10 (60%) and Reference 5/10 (50%). The SQL drill rejected eleven changes covering data quality, scope, schema and privileges. The browser exercise verified published chat, a saved route and revocation on reload. Hosted sign-in, remote TLS, physical devices, customer infrastructure and clinical use remain outside this evidence.
