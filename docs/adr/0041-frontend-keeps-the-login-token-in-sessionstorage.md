# ADR-041 Frontend keeps the login token in `sessionStorage`

- **Problem:** user-svc returns the JWT in the login response body (§2.4). The browser must keep it somewhere to send `Authorization: Bearer …` to booking-svc and `/me`.
- **Options:** In memory only (lost on every reload); `localStorage` (survives closing the browser, shared by all tabs); `sessionStorage` (survives reloads, gone when the tab closes); an `httpOnly` cookie set by user-svc.
- **Decision:** `sessionStorage`, key `matinee.session` = `{token, expiresAt}`. The app logs out by itself at `expiresAt` (timer), never loads an expired token, and drops the token on any `401` to a call that sent it. The hold being paid for is kept in `sessionStorage` too, so `#/checkout` survives a reload.
- **Why:** A reload keeps the user logged in, but closing the tab ends the session, which suits shared demo machines. No backend change: the contract stays "token in the body, Bearer header".
- **Consequences:**
  - Any script on the page can read `sessionStorage`, so an XSS bug could steal a token (valid up to 60 min). Accepted for this demo; React escapes rendered text and there is no third-party script.
  - The real fix is an `httpOnly`, `Secure`, `SameSite=Strict` cookie set by user-svc, which scripts can't read. It needs a cookie-based login, booking-svc reading the cookie, and CSRF protection: a new ADR if it is ever done.
  - Each tab logs in separately.
