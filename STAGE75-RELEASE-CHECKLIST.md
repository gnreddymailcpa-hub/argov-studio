# Preview import checklist

- Check the signed-in project and confirm synthetic testing, cloud disabled and kill switch on. Record the attempt count. Stop if there is any ambiguity about preview versus production.
- Confirm the pinned commit, compare the SHA-256 manifest and check current workspace SHA-256 against Stage 74 (`e0d7892d83f5d8b83af94a5d8ce8c07576738fe5b62964a603e9be1d8222396c`). Stop for an unexpected difference.
- Back up the existing preview workspace to a unique timestamped file outside the served directory. Verify the copy. Preserve older copies.
- Use a temporary checkout to run the offline checks. Replace only frontend/workspace.html. Refresh preview frontend only. Compare its hash and test all widths with a synthetic analyst session.
- For failures restore only the backup, refresh preview frontend and verify the original hash. Keep test evidence private. Do not remove audit records, rate-limit records or sessions directly.
- Inspect hosting telemetry with synthetic data. Check network destinations and request payloads before and after study actions without saving credentials. Escalate unexpected transfers.
- Resolve hosted checks separately. Require independent security, validation and privacy review before any real clinical data. No production release authorised.
