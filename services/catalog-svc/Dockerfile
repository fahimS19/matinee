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
