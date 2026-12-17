# Stage 42 Published Agent Chat Verification: commit `8f670eb` (17 Dec 2026, UTC 13:20–13:36)

## Setup
- **Source:** `emergent-staging` `8f670ebb5d272aa2aef30d996c9c550baac5fc49`, which includes `fd7a463`. `emergent/` imported (12 files).
- **Preserved:** agents, datasets, links and settings. Preview rebuilt and restarted. Nothing was deployed or pushed.
- **Code check:** `test_stage40.py` received the same comment-only `# noqa: F811` markers. Six test files are now marked.
- **Regression:** 80 passed and 1 failed on the second full run.
  - The first run lost MongoDB mid-suite. mongod had restarted with a **1024** open-file limit, which was raised again temporarily.
  - The remaining failure is **flaky**: `test_stage39.py:59` asserts `"001" not in json.dumps(review)`, and a random UUID (`c8210010…`) contained "001". On rerun the file passed 3/3 and the affected tests passed.
- **Synthetic setup:**
  - Organisation "Stage 42 Chat" (`474cfe40…`).
  - Roles: Owner alice, Owner sa-verify, Editor bob.
  - Fresh agent "Published analyst" with goal, step and notes.
  - Workbook from `synthetic41.py`, stored in `/root/s42c`.
  - The ADSL and ADAE dataset (`#c001b22c`) was imported by the Editor, approved by an Owner and linked.
  - The agent was published **inside the test workspace** (agent publication, not app deployment).

## Results
| # | Check | Result | Evidence |
|---|---|---|---|
| C1 | My Agents → Run: Answer from = "Argov-41-synthetic.xlsx · v1 · #c001b22c"; "Published · No AI charge…" | PASS | `s42c_published_chat_desktop.jpeg` |
| C2 | "Average AGE in ADSL" returns **mean 30.5, 20 of 20 rows, 0 missing**, Source `…xlsx v1` | PASS | same |
| C3 | "How many subjects had adverse events by arm?" returns **11 of 20 (55 %), 13 event rows, Pilot 6 of 10, Reference 5 of 10**, Source `…xlsx v1` | PASS | same |
| C4 | Published `dataset.calculate` audit records (`mode: published`, `agent_version: 1`) | PASS | `s42c_published_chat.json` |
| C5 | Unsupported question returns guidance (400) with no model request | PASS | same |
| C6 | Editor requests a report from the published chat: "Download pending…"; another Owner approves; the retry returns the file | PASS | same |
| C7 | A draft-only link cannot be used by the published agent (409) | PASS | same |
| C8 | An approved v2 linked to the draft leaves the published answer on v1; a v2 request is refused (409) | PASS | same |
| C9 | Two published datasets: the UI defaults to "Choose a linked dataset — Choose one dataset before sending." A withdrawn dataset is labelled "Withdrawn" | PASS | `s42c_two_datasets_choose.jpeg` |
| C10 | A calculate block in Governance denies the published chat (403) with **no AI fallback** (0 usage) | PASS | `s42c_rerun.txt` |
| C11 | A withdrawn published dataset is refused (409) with no AI fallback | PASS | same |
| C12 | Dataset answers are transient: they disappear after reload and are not stored in remembered chat | PASS | `s42c_after_reload.jpeg`; JSON |
| C13 | 390 px and desktop: no horizontal overflow | PASS (emulated) | `s42c_published_chat_390.jpeg` |
| C14 | **After reload, the message box shows the literal text "undefined"** instead of being empty or showing the agent's example prompt. Seen for Owner and Editor | FAIL (UI) | `s42c_after_reload.jpeg`, `s42c_two_datasets_choose.jpeg` |
| C15 | Physical device | NOT RUN | — |

**Totals: 13 PASS, 1 FAIL (UI text), 1 NOT RUN.**

## Unplanned AI charge (disclosed)
One test API request was sent **without a `dataset` field**. The API treats that as the explicit "AI chat" option, so it made one model call:
- Model: `openai:gpt-4.1-mini`
- Tokens: 134 in, 35 out
- Cost: **$0.00011**

This came from my test script, not from the UI. The UI requires an explicit choice (C9), and every other check recorded 0 AI usage.

## Differences for Codex
1. **C14:** the chat message box is set to `undefined` after reload. This is likely an undefined example or prompt value assigned to `$('message').value`.
2. **API-only:** a published run with no `dataset` field falls through to AI chat. If explicit selection should also be enforced server-side when the published snapshot has dataset links, require `dataset` or `ai: true`.
3. **Flaky test:** `test_stage39.py:59`. The `"001"` substring assertion can collide with random UUIDs.
4. **Preview MongoDB:** the open-file limit is back at 1,024 after restart. The support request is pending.

## Test records left
- Organisation "Stage 42 Chat", agent "Published analyst".
- Dataset `#c001b22c` (v1 and v2 approved).
- Dataset `#5d2d3b15`, withdrawn.
- Two disabled "S42c block calculate" policies.
- Local files in `/root/s42c`.

All earlier organisations, agents and datasets are untouched.
