# TrialLens 75A | Preview stabilisation

Parent 84ae05037f5b355db3ebf6a3167f8a372106c5b2. Use STAGE75A.sha256 for this version. STAGE75.sha256 describes the parent only.

## Changes verified locally

- O75-1. The preview Node server now treats /login as a valid page. The static build generates login/index.html and login.html. Both serve the existing sign-in HTML. The route test checks query and trailing slash variants, an unrelated 404, existing routes, no-store and framing policy. Hosting redirects must be tested separately.
- O75-2. Show and enable Reference field only for Equals field and Linked to, including editing an existing rule.
- O75-3. Phone headers wrap the organisation name at widths up to 650 px. Tested a 59-character synthetic tenant at 320 and 390 px and moved between desktop and tablet without reloading.

## Offline procedure

Use only the two private synthetic fixtures. Run from a disposable checkout. Keep production, credentials and live databases inaccessible. The test harness uses local browser interception and mocked provider calls. verify.py exercises both switch states inside its isolated mock process. Never change a runtime flag.

```sh
sha256sum -c STAGE75A.sha256
(cd frontend && npm run build)
node tests/kernel74.mjs
python tests/check_hosted75a.py
TL67_KILL_SWITCH=on python tests/stage75a.py "$ORIGINAL" "$REVISED"
python tests/stage75.py "$ORIGINAL" "$REVISED"
python tests/stage74.py "$ORIGINAL" "$REVISED"
python tests/stage73.py "$ORIGINAL" "$REVISED"
PYTHONPATH=backend python tests/verify.py
```

These passed locally, as did separate existing Stage 71 welcome and landing scripts. Stage 75A writes screenshots and measurements.json to SHOTS or /tmp/tl75a. CPVIA 170 profiles, 8 to 5 CNSR matches, 0 to 3 blanks, 8 outstanding, R38/R48/R57, 42/57 safety and 38/60 filter all passed. Independent tests included 25 workbook variants, Lab and Roster, five schema checks and synthetic Inventory data.

## Hosted evidence still required

O75-4. The original total was 179 passes and 11 failures. Record each original failed assertion, expected and observed behaviour, evidence location, supported cause and rerun in a private copy of tests/hosted75a.template.json. Preserve the original report. Unsupported explanations remain open.

O75-5. The two versions of stage73_independent.py were unavailable. Return a sanitised diff for review before adoption. Explain 64 original versus 65 corrected cases. The 75A supplement verifies exact-byte rename, unknown worksheet and unsupported three-condition refusal with no stale answer, plus a supported two-condition query. It does not replace the original suite.

O75-6. Single local run in seconds, including browser overhead, during concurrent tests. Workspace 0.885, original profile 0.647, filter 0.340, distribution 0.411, revision and count 1.357, comparison 0.215, full review 1.187, 20,000-row profile 6.242, grouped mean 0.444. Only mocked workspace, identity and config GETs were observed in this run. Record hosted timings separately and inspect destinations and payloads without collecting raw headers, tokens, study values or customer data.

O75-7. Zero offline model requests. In preview check the effective backend switch value is on without printing other settings. Record only active and attempts from authorised read-only planning status and cloud from analyst configuration, before and after, within one UTC day. A disabled provider alone does not establish the switch value. Stop if status is unsafe or unknown. Report concurrent activity without resetting counters.

Run python tests/hosted75a.py /private/path/report.json on completed redacted evidence. Empty or incomplete evidence should fail. This checks fields, not authenticity. Return redacted supporting artifacts for human review. No production release, model inference, purchases or changes to authentication are authorised.
