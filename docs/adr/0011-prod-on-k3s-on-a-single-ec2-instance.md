# ADR-011 PROD on k3s on a single EC2 instance

- **Problem:** Kubernetes required in PROD; EKS, load balancers and more than one server are not allowed; 4 GiB RAM.
- **Options:** EKS (not allowed); kubeadm; MicroK8s; k3s.
- **Decision:** k3s single node on `t3a.medium`.
- **Why:** Certified Kubernetes with the lowest overhead; bundled Traefik, ServiceLB, local-path storage, metrics-server and NetworkPolicy enforcement.
- **Consequences:** Single point of failure (documented, mitigated by auto-recover and fast rebuild). Memory budget is tight (ARCHITECTURE.md §9).
