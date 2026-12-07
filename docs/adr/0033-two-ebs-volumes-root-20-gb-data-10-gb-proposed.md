# ADR-033 Two EBS volumes (root 20 GB + data 10 GB) — Proposed

- **Problem:** Data should survive OS rebuilds and be snapshot separately; limit is gp3 up to 30 GB.
- **Options:** One 30 GB root; root 20 GB + data 10 GB.
- **Decision (proposed):** Two volumes, if the guideline's 30 GB is a total and a second volume is permitted.
- **Consequences:** Confirm with the trainer; fall back to one 30 GB root volume and logical backups only.
