# Support request: persistent MongoDB open-file limit (preview)

**To:** support@emergent.sh
**Subject:** Persistent MongoDB `nofile` limit of at least 64,000 for the preview environment of the Argov Studio staging job

Hello Emergent Support,

Please make a permanent increase to the MongoDB process open-file limit in our preview environment.

- **Project:** Argov Studio staging (Argov Technologies)
- **Preview:** `https://argov-staging--40sc7m6l.preview.emergentagent.com`

## Observed behaviour
- **Default limit:** after every MongoDB restart, `mongod` runs with a soft `nofile` limit of **1024** (hard limit 1048576). Our check script `scripts/check_mongo_limit.py <pid>` reports "Below 64000".
- **Usage:** our regression suite reaches about 1,090–1,100 open file descriptors through WiredTiger collections and indexes across disposable test databases.
- **Crashes:** with the 1,024 limit, `mongod` has crashed several times, on 15–17 Dec 2026, during these runs. These were WiredTiger panics or abrupt restarts. MongoDB then restarts at 1,024 again.
- **Temporary workaround:** we currently run `prlimit --pid <mongod> --nofile=65536:1048576`. This is lost on every restart.

## Request
1. Configure the preview `mongod` service with a persistent `LimitNOFILE`/`ulimit -n` of **at least 64,000**. The MongoDB production notes recommend this value.
2. Confirm the equivalent connection, open-file and storage limits for the **Emergent-managed MongoDB Atlas** database used when the app is published.
3. Confirm the managed database's data region, backup retention, point-in-time restore procedure and how a restore is requested.

## Not requested
- No change to data, credentials or application configuration.
- No dedicated database purchase.

Thank you,
Argov Technologies
