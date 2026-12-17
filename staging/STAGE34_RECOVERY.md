# Stage 34 — Service continuity

## Configure monitoring

Use GET /api/healthz for process liveness and GET /api/readyz for traffic readiness.
The latter requires completed startup reconciliation, a running scheduler task and
a readable MongoDB maintenance gate with no pending restore. A 503 asks the
caller to retry after 10 seconds. The database check has a two-second deadline.
When readiness fails, stop sending new traffic. Do not restart every replica on
a database outage. Alert the operator after three consecutive failed checks at
10-second intervals. Configure this in the host monitor. The endpoint alone
does not deliver alerts or prove the scheduler is making progress.

Check database availability, maintenance state and startup logs. If a restore
was interrupted, keep traffic stopped and use the existing restore rollback
procedure with the verified target name. Never clear the journal by hand.
Restart the application after rollback or skipped startup reconciliation.
Confirm readiness, then check an authenticated workspace and review paused
schedules before resuming. Reconcile uncertain charges before retrying paid work.

## Recovery rehearsal

Run from backend with isolated credentials and restricted storage outside Git.
Quiesce application and background writes during backup. The export reads
collections sequentially. It excludes connection vault, rate limits, leases and
in-flight requests. Maintain a separate credential recovery plan.

1. Run python scripts/backup.py --out /secure/offline and record the returned folder.
2. Supply ARGOV_TRANSFER_KEY through the secret manager. Use python scripts/portable.py seal SOURCE SEALED.
   Store the sealed copy independently. Keep the key separate and remove transient
   plaintext according to retention policy.
3. On a restricted recovery host, run python scripts/portable.py unseal SEALED RESTORED.
   Set ARGOV_DRILL_MONGO_URL to a disposable isolated instance. Verify the destination
   independently since URI comparisons cannot identify aliases. Never use production.
4. Run python scripts/recovery_drill.py RESTORED. Require exit 0 and ok true.
   Record the generated database, restore and validation duration, backup timestamp,
   expected organisation and asset revisions. Verify critical records against the source.
   Inspect and retire the generated database and any temporary copies under the data
   retention policy. The drill does not delete them.
5. Measure total recovery time through verified login and last recoverable write.
   Compare with customer recovery objectives. Script duration excludes failover,
   DNS, decryption and sign-in. A passing drill alone cannot establish these objectives.

## Hosted acceptance still required

Record release SHA, host region, managed backup retention and restore permissions.
Check preview mongod limits after restart with scripts/check_mongo_limit.py PID.
Test representative concurrency on isolated staging with synthetic accounts, recording
throughput, p95 latency, errors, connection usage and provider limits. Confirm alerts
fire and recover. Obtain platform evidence where managed metrics are unavailable.
No hosted capacity, regional residency, backup guarantees or production approval
are inferred from the local test suite.

## Local verification record

The integration run on disposable MongoDB passed 59 of 60 tests, including
the encrypted recovery rehearsal and rejection of a corrupted archive. The
readiness test lost the startup flag during test cleanup. After correcting
that fixture, the same test function passed separately against the FastAPI
application using HTTPX ASGITransport and mongomock_motor with simulated
startup and scheduler state. A stopped scheduler also returned 503.
A single full run on MongoDB after the fixture correction remains outstanding.
