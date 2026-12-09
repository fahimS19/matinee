# ADR-033 Two EBS volumes (root 20 GB + data 10 GB)

- **Problem:** Data should survive OS rebuilds and be snapshot separately; limit is gp3 up to 30 GB.
- **Options:** One 30 GB root; root 20 GB + data 10 GB.
- **Decision:** Two volumes: gp3 root 20 GB + gp3 data 10 GB. (Proposed until 9 Dec; accepted once the academy policies were read, ADR-048.)
- **Consequences:** The academy ISOLATION policy denies any volume over 30 GB or not gp3, checked per volume; 20 + 10 = 30 GB also fits if the guideline means a total. Snapshots of the data volume are not possible from a role (ADR-049, proposed); the separate volume still lets the OS be rebuilt without touching the data.
