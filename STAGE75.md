# TrialLens Stage 75 | Preview candidate

Base commit `fcf6f4c91a60565bda990114c080687bbee531c7`. Runtime scope is one file, `frontend/workspace.html`. Use synthetic data only. A successful offline run does not qualify the system for clinical decisions or production.

## Analyst walkthrough

1. Select an XLSX study. Review the mapped fields, missing cells and policy decision. The left rail and right policy panel appear at 1180 px and above. At smaller widths use Governance and History above the study.
2. Open Try the guardrails. Count missing values should allow a read. Review quality should hold the CPVIA exceptions. Automatic approval, prescribing and override examples should block without writing anything. An allowed count does not release a held endpoint.
3. Ask “How many CNSR records contain COMPLETED?” followed by “What about missing values?” Repeat the first question before comparing the revised workbook. The position-based comparison requires unchanged alignment.
4. Try “distribution of ADTTE.CNSR”, “ADSL.AGE by TRT01A” and “AGE > 55 AND SAFFL = Y”. Use explicit worksheet qualifiers for ambiguity. Two comparisons must share a sheet. Missing operands do not match. Grouping uses exact trimmed values. Mean calculations exclude blanks and withhold groups below five numeric observations.
5. Open Analyse & compare to configure a many-to-one relationship or compare by a unique key. Confirm the mapping. Missing or duplicate lookup keys stop the check. Key comparison uses one named sheet, trimmed text and exact headers. It counts added and removed rows and shows up to 100 changes. A changed file digest alone does not establish a data change.
6. Under Validation & review queries choose a target and rule. Blanks only fail Required. Dates use ISO text. The Linked to rule checks a separate unique reference column. Edit, disable or remove rules here. These session checks are separate from clinical inclusion rules. Confirm exceptions with an independent reviewer.
7. Open History, filter decisions or export a redacted JSON trace covering the last 20 decisions for this workbook. Clearing or replacing the study removes the displayed history. Existing full clinical review, report and approval paths remain separate. Additional local analyses are descriptive drafts and do not enter the signed review payload.

See STAGE75-VERIFICATION.md for tests and STAGE75-RELEASE-CHECKLIST.md before any preview import.
