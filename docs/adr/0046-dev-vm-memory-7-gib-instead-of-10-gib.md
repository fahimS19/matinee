# ADR-046 DEV VM memory 7 GiB instead of 10 GiB

- **Problem:** ADR-010 sized the DEV VM at 10 GiB. The laptop has 16 GB (15.8 GB usable), so 10 GiB leaves Windows, the browser, the IDE and Docker Desktop about 6 GB.
- **Options:** Keep 10 GiB and close everything else while DEV runs; 8 GiB; 7 GiB.
- **Decision:** The DEV VM gets 7 GiB (`vb.memory = 7168`); CPU, box, IP and provider stay as in ADR-010.
- **Why:** About 9 GB stays for Windows and the daily tools. 7 GiB still holds what DEV runs: the PROD stack is budgeted at ~3.15 GiB (ARCHITECTURE.md §9), plus Jenkins, MinIO and Mailpit, which only DEV has.
- **Consequences:** DEV has less headroom than planned; memory is measured once Jenkins and monitoring run in DEV (W2–W3). If it is not enough, raise it in the `Vagrantfile` (one line) or trim DEV-only parts. PROD is unchanged (t3a.medium, 4 GiB).
