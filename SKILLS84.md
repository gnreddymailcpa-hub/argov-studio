# ARGOV Studio · Skills Library

Based on Studio 833553c1c2ca4a0e13971199db2118268180869d. General Studio, Build → Skills Library (#p8). This does not change the separate TrialLens championship setup. Use a normal organisation workspace with an Editor or Owner author and a different Owner for review. A championship Reviewer membership alone does not confer the general Owner role.

## Try the sample

1. Import examples/evidence-check/SKILL.md. Inspect the preview and Save to My Assets. Alternatively use New skill. Import new version or Edit appends a revision when saved.
2. Choose Test skill. Enter "Evidence reference" without quotes as required text and "auto-approve" as excluded text. Run test. Try an absent required phrase for a negative test. The last result and the phrases are shown to reviewers. Use synthetic text only.
3. Submit for review. A different organisation Owner opens Review queue, inspects the body and test, and gives a reason to approve or reject. A rejection requires a new revision to resubmit. Refresh after conflicts. A pending submission from the prior build without a passing test must be rejected and revised.
4. Select an agent draft, open Organization Library and choose Use. Publishing the agent remains separate. Version history shows prior content and decisions. Restore creates another draft. Existing pins stay on their previous versions. Deprecation blocks new attachments and preserves existing copies.
5. Export SKILL.md downloads a single visible revision. Import never transfers release status or identity.

## Boundaries

- Standalone UTF-8 SKILL.md, up to 96,000 bytes, LF or CRLF, YAML name (lowercase hyphenated slug up to 64), description (1–1024 characters), optional metadata.studio-title for original display names, Markdown body up to 16,000 characters. Quote YAML reserved words. Unsupported fields including tool permissions, anchors, tags, companion files and scripts are outside this profile. Export is canonical, not byte preserving.
- Test checks literal, case-sensitive body phrases, canonical import/export and the real prompt builder's separation of references from instructions. It does not execute Markdown, scripts, tools or LLMs and does not measure model performance.
- Review applies to custom organisation library skills. Personal skills remain private and usable without a second person. Built-in starters remain available. Existing unpinned organisation skills stay on their original agent and mode. Migrate them via Save to My Assets, test and approval before new attachments. Existing releases and historical published snapshots retain their previous behaviour. This control covers skill fields, not arbitrary user prompts or notes.
- Tests and decisions use optimistic concurrency on the existing asset document. Decision and release metadata share the atomic update. The existing general audit log is appended separately. Reconcile state if an acknowledgement fails. No database migration, settings, credentials or approval records are supplied.

## Offline verification

Verify SKILLS84.sha256 from repository root. With Studio dependencies, PyYAML, Motor, mongod, Playwright and Chromium installed, run from root:

    MONGOD=/path/to/mongod CHROMIUM=/path/to/chromium SKILLS_BROWSER=1 python tests/skills84.py

The fixture starts its own temporary loopback replica set. The browser renders assembled Studio scripts with fixture identities and routes library requests to real library functions in the disposable database. No hosted authentication or provider call. Stage 83D-3 manifests apply to their own original revision only.
