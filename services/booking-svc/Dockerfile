# Build stage: compile a static binary (no C library needed at runtime).
# 1.27.5: the Go standard library compiled into the binary had fixed HIGH
# findings in 1.27.4 (net/http, mime; ADR-066).
FROM golang:1.27.5-alpine3.24 AS build
WORKDIR /src
# Dependencies first, so this layer is cached until go.mod/go.sum change.
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/app .

# Runtime stage: distroless = only the binary, CA certificates and tzdata; no shell.
# The :nonroot tag moves, so it is pinned by digest (ADR-043).
FROM gcr.io/distroless/static:nonroot@sha256:8ce6dd87e9823c5b48dcfb2c8604714ccb351ce59607327bcc4957448da279b5
COPY --from=build /out/app /app
USER 65532:65532
EXPOSE 8080
# No curl in the image: the binary checks its own /readyz (healthcheck.go).
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s --retries=3 CMD ["/app", "healthcheck"]
ENTRYPOINT ["/app"]
