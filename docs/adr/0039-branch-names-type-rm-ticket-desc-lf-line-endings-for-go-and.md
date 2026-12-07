# ADR-039 Branch names `<type>/RM-<ticket>-<desc>`; LF line endings for Go and shell files

- **Problem:**
  - ADR-028 says branches are `<type>/<ticket>-<desc>` (e.g. `feat/1234-…`), but the engineer's branches are `feature/RM-<ticket>-<desc>`. The `RM-` prefix makes the Redmine ticket obvious in GitHub and Jenkins.
  - Separately, with `core.autocrlf=true` on Windows and no `.gitattributes`, Go files are checked out with CRLF. `gofmt -l` then lists every file as unformatted, although the committed files are fine.
- **Options:** Keep ADR-028's pattern and rename branches, or adopt the pattern in use. For line endings: ask every machine to set `core.autocrlf=false`, or commit a `.gitattributes`.
- **Decision:**
  - Branches are `<type>/RM-<ticket>-<short-desc>`, with type `feature`, `fix`, `infra`, `ci`, `deploy`, `docs`, `data` or `chore` (example `feature/RM-659341-implement-booking-service`).
  - Commit messages stay as in ADR-028 (replaced later by ADR-045: `refs #<ticket> <summary>`).
  - A root `.gitattributes` sets `* text=auto` and forces LF in the working tree for `*.go`, `go.mod`, `go.sum` and `*.sh`.
- **Why:** The rule should describe what is actually done. `.gitattributes` lives in the repo, so the line-ending rule holds on every clone and in Jenkins without per-machine git settings. Shell scripts with CRLF would also fail on the Linux VM and EC2.
- **Consequences:**
  - Any Jenkins branch filter must match `*/RM-*`.
  - Existing Go checkouts need their files rewritten with LF once (`gofmt -w .` in each Go service); the content does not change.
