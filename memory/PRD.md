# PRD — Argov Studio (Argov Technologies)

## Original problem statement
Complete the existing commercial multi-tenant AI Agent Builder SaaS (repo gnreddymailcpa-hub/argov-studio, v1.9.1) and deploy a staging environment. Preserve the branding, UI and business logic. Work on the `emergent-staging` branch and never touch `main`. Payments stay disabled until Argov approves. Work in incremental stages. Started with Stage 21 (assessment only).

## User choices
- Built-in persistent database (MongoDB) for staging, keeping portability to PostgreSQL
- Connected GitHub (read access used, no writes yet)
- Stage 21: analyse and import only, with no code changes and no deployment

## Done (Dec 2026)
- Stage 21: imported the repo (commit c02db03) into /app/argov-studio unchanged, ran 20 regression suites (all pass), wrote the full assessment in /app/memory/STAGE21_ASSESSMENT.md

## Backlog (see the assessment roadmap)
- P0: Stage 22 FastAPI port with contract parity, branch creation, serving the existing UI
- P0: Stage 23 authentication, RBAC, audit and rate limits. Stage 24 normalized data and SQLite import
- P1: Stages 25 to 28 (multiple AI providers, server-side execution, RAG, versioning, API and webhooks, MCP server)
- P2: Stages 29 to 31 (integrations, sandbox billing and marketplace, staging deploy and docs)
