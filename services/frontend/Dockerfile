# Build stage: type-check and bundle the app into static files (dist/).
FROM node:24.23.0-alpine3.24 AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Runtime stage: nginx that runs as a non-root user (uid 101) and listens on 8080.
FROM nginxinc/nginx-unprivileged:1.31.7-alpine3.24
# The base image is older than the Alpine 3.24 security fixes (busybox, curl,
# openssl, musl, zlib, ...): take them from the Alpine 3.24 repository at build
# time, so Trivy finds no fixable HIGH/CRITICAL issue (ADR-066). apk needs root.
USER root
# Jenkins passes today's date: a new value makes Docker run the upgrade again
# instead of reusing a cached layer with older packages.
ARG SECURITY_UPDATES_DATE
RUN apk upgrade --no-cache
# Replace the image's default site with ours.
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
USER 101:101
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/healthz"]
