# Build stage: install all dependencies, compile TypeScript, then drop dev dependencies.
FROM node:24.23.0-alpine3.24 AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY tsconfig.json tsconfig.build.json ./
COPY src ./src
RUN npm run build && npm prune --omit=dev

# Runtime stage: compiled JavaScript + production node_modules only.
FROM node:24.23.0-alpine3.24
# Security fixes (ADR-066): Alpine 3.24 packages newer than the base image
# (busybox, openssl), and no npm, npx or corepack: the container runs only
# "node", and npm's bundled packages (its own copy of tar) had HIGH findings.
# Jenkins passes today's date: a new value makes Docker run the upgrade again
# instead of reusing a cached layer with older packages.
ARG SECURITY_UPDATES_DATE
RUN apk upgrade --no-cache \
 && rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack \
           /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack
ENV NODE_ENV=production
WORKDIR /app
COPY --from=build /src/package.json ./
COPY --from=build /src/node_modules ./node_modules
COPY --from=build /src/dist ./dist
# The image's built-in non-root user (uid 1000).
USER node
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=3 CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/readyz"]
# node directly, not "npm start": npm writes logs and cache to $HOME, which is read-only.
# The seed runs from the same image: node dist/seed.js (ADR-036).
CMD ["node", "dist/server.js"]
