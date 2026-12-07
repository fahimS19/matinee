# ADR-008 RS256 JWT verified locally by each service

- **Problem:** Services must know who the caller is without calling user-svc on every request.
- **Options:** Session lookup in user-svc; HS256 shared secret; RS256 key pair.
- **Decision:** user-svc signs RS256 tokens (60 min); other services verify the signature with the public key.
- **Why:** No per-request dependency on user-svc; only user-svc can mint tokens; the public key is not secret.
- **Consequences:** No server-side logout before expiry. Key rotation = new key pair + redeploy.
