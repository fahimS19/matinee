# ADR-010 DEV on a Vagrant + VirtualBox VM, not WSL

- **Problem:** Must-have 1 requires DEV on a virtual machine on the laptop; must-have 2 requires rebuild from code.
- **Options:** WSL2; Vagrant + VirtualBox; Vagrant + Hyper-V; Multipass.
- **Decision:** Vagrant + VirtualBox, Ubuntu 24.04, 4 vCPU, 10 GiB, private IP `192.168.56.10`.
- **Why:** Clearly a VM; `vagrant destroy -f && vagrant up` rebuilds it from the repo; fixed IP; resources defined in code; mirrors the PROD Ubuntu host. WSL has networking/systemd/iptables quirks PROD doesn't have.
- **Consequences:** Hyper-V is active (WSL2), so VirtualBox runs through it and is slower; verified on the first DEV day. Fallback: Vagrant Hyper-V provider.
