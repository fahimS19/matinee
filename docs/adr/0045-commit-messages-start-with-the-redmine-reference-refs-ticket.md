# ADR-045 Commit messages start with the Redmine reference: `refs #<ticket> <summary>`

- **Problem:** ADR-028 put the reference at the end (`<type>(<scope>): <summary> refs #<ticket>`). The engineer's commits already start with `refs #<ticket>`, and the reviewer reads the ticket first.
- **Options:** Keep Conventional Commits with the reference at the end; reference first and keep `<type>(<scope>):`; reference first with a plain summary.
- **Decision:** `refs #<ticket> <summary>`: the Redmine reference first, then a short lowercase summary in the imperative (`refs #659866 add technical specification v1 and architecture diagram v1`). No `<type>(<scope>):` prefix; the type is already in the branch name (ADR-039).
- **Why:** The ticket is the first thing seen in `git log --oneline`, GitHub and Redmine's repository view; one rule, written the way it is actually done.
- **Consequences:** Jenkins' own commits follow the same pattern (`refs #<ticket> deploy <service> <sha> to dev`). Older commits keep their old messages (no history rewrite).
