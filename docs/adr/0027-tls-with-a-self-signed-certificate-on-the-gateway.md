# ADR-027 TLS with a self-signed certificate on the Gateway

- **Problem:** No domain or certificate budget; public IP changes daily.
- **Options:** Plain HTTP; cert-manager self-signed issuer; Traefik default certificate; self-signed certificate created at bootstrap; free DNS-based certificates (third-party, not allowed).
- **Decision:** PROD: the Gateway's HTTPS listener references a self-signed certificate Secret `matinee-tls` (namespace `platform`) that `install-k3s.sh` generates with `openssl` on the node; HTTP → HTTPS redirect at Traefik's `web` entrypoint. DEV: plain HTTP. Traefik's built-in default certificate is not usable because a Gateway API HTTPS listener must reference a certificate.
- **Why:** Encrypts traffic with zero extra components; the private key never exists in Git.
- **Consequences:** Browser warning; documented as a known issue. A rebuild generates a new certificate.
