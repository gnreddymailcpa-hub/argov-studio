FROM node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8 AS build
WORKDIR /src
COPY . .
RUN npm test && node ops/check.mjs
FROM node:24-bookworm-slim@sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8
WORKDIR /app
RUN mkdir /data /backups && chown node:node /data /backups
COPY --chown=node:node --from=build /src/dist/server /app/dist/server
COPY --chown=node:node --from=build /src/ops /app/ops
COPY --chown=node:node package.json ./
USER node
ENV NODE_ENV=production
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 CMD ["node","ops/health.mjs"]
CMD ["node","ops/server.mjs"]
