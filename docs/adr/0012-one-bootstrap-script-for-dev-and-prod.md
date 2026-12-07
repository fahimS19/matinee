# ADR-012 One bootstrap script for DEV and PROD

- **Problem:** DEV and PROD should be built the same way.
- **Options:** Separate scripts; Ansible; one shell script.
- **Decision:** `infra/bootstrap/install-k3s.sh` is run by the Vagrant provisioner and by EC2 user-data, with environment-specific variables.
- **Why:** Same k3s version and flags in both environments; one thing to explain and test.
- **Consequences:** The script must be idempotent and parameterised.
