# Stage 25 • Document retrieval

Sync the reviewed emergent-staging commit, install the updated backend requirements in the Linux application environment and restart the preview. The isolated parser uses the same Python installation with -I, so install dependencies into its environment rather than a custom PYTHONPATH. No embedding API key, separate vector store or database migration is required.

## Walkthrough

1. Open Knowledge Base → Document library. Import a synthetic PDF, DOCX, XLSX, CSV, TXT or Markdown file. Use Read version to check the extracted text.
2. Search the selected version. For example, a CSV with columns Topic and Days and a row Returns,30 should match a search for refund.
3. Personal documents can be linked directly. In an organization, an Editor or Owner submits a version. Another Owner reads it and approves or rejects it. Organization members can access approved text. Keep confidential material outside shared documents.
4. Choose an agent and Link to draft. Wait for Cloud saved. Ask a related question. The backend retrieves from the saved draft or the verified published snapshot. Source labels identify the version and the page, paragraph, table, sheet or row. They list retrieved passages and do not verify model claims.
5. Upload a replacement version and repeat review. Update the draft link and republish deliberately. Earlier approved versions stay available. Restore creates a new revision. Withdrawal blocks new retrieval across versions, including already linked agents. Unlink and republish to resume affected agents. Withdrawal does not erase backups, previous replies or independently copied notes.

## Scope and limits

- Two million bytes per upload, 100,000 extracted characters, 1,500 passages, ten revisions and five documents per agent. PDF limit 150 pages. No OCR, encrypted PDFs, legacy DOC/XLS or macro execution. XLSX uses visible sheets and cached cell values. The first spreadsheet or CSV row supplies column labels. Review extraction before approval.
- Only text passages and metadata persist in the asset register. Parsing uses a time- and memory-limited child process. File limits and credential checks do not constitute malware scanning or data-loss prevention.
- Local ranking uses word overlap, a small English concept dictionary and latent semantic analysis on a shortlist of up to 48 passages. At least one term or concept must match. No neural embeddings. Up to four passages enter the configured model request as untrusted references. This increases input token usage. Existing chat memory and pasted notes remain separate.
- No customer data is needed for validation. Run tests/test_stage22a.py and tests/test_document_formats.py against isolated MongoDB with synthetic identities. Run tests/knowledge_browser.cjs with the Stage 23 disposable harness. Verify hosted import, model replies and access rules separately before customer use.
