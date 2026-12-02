# Build stage: type-check and bundle the app into static files (dist/).
FROM node:24.23.0-alpine3.24 AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Runtime stage: nginx that runs as a non-root user (uid 101) and listens on 8080.
FROM nginxinc/nginx-unprivileged:1.31.7-alpine3.24
# Replace the image's default site with ours.
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /src/dist /usr/share/nginx/html
USER 101:101
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/healthz"]
