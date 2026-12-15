# Argov Studio

Private source for Argov Technologies’ AI agent builder. This repository starts with a clean 1.9.1 staging snapshot. It contains the application and deployment tooling, with no customer database or deployment credentials.

## Start here

| Goal | Guide |
| --- | --- |
| Review the release and remaining production checks | [Audit](AUDIT.md) |
| Install on a staging host | [Deployment](START-HERE.md) |
| Manage organizations, access and recovery | [Administrator manual](ADMIN.md) |
| Build a first agent and get help | [Customer manual](CUSTOMER.md) |
| Review privacy and access boundaries | [Security](SECURITY.md) |

## Build and verify

Use Node.js 24. The runtime uses built-in modules and requires no third-party npm dependencies.

```sh
npm test
node ops/check.mjs
docker compose --env-file .env.example config --quiet
```

Tests build the application into dist/server and exercise synthetic accounts and local data. Use the deployment guide for authenticated staging. The developer server is a local shell without production identity or storage.

## Layout

- index.html, brand.css and browser scripts implement Studio, the agent editor and administration.
- welcome.html and support.js provide the website, onboarding and ticket desk.
- build.mjs assembles the browser assets and server modules into the worker.
- ops/ contains the Node server, Cloudflare Access adapter, SQLite store, recovery, monitoring and tests.
- Dockerfile, compose.yaml and the shell scripts support single-server deployment.

Run `python3 ops/package.py` to produce the deployment ZIP, then `npm test` to check the packaged build. Never commit secrets, tenant data, generated builds or backup archives. Use .env.example only as a reference. Keep access restricted and live payment approval unset during testing.
