# ADR-034 Gateway: Traefik controller with the Kubernetes Gateway API

- **Problem:** The handbook wants one gateway in front of every service. Kubernetes has two ways to write routing rules: the Ingress API (frozen, no new features; the popular ingress-nginx controller is retired) and the Gateway API (its official successor). The canary (ADR-017) needs exact traffic weights.
- **Options:** Traefik + Ingress; Traefik + Traefik `IngressRoute` CRDs (vendor-specific); Traefik + Gateway API; install another controller (NGINX Gateway Fabric, Envoy Gateway, Istio).
- **Decision:** Keep the Traefik bundled with k3s as the controller and write all routing with the Gateway API (standard channel, `gateway.networking.k8s.io/v1`):
  - Traefik's Gateway API provider is enabled through a k3s `HelmChartConfig` written by `install-k3s.sh`; the chart's own default Gateway is disabled; GatewayClass `traefik`.
  - One `Gateway` `matinee-gateway` in namespace `platform`, kept in Git. DEV: HTTP listener only. PROD: HTTP + HTTPS listeners (ADR-027). Routes are accepted only from namespaces labelled `matinee.io/gateway-access: "true"`.
  - One `HTTPRoute` per exposed service, stored with the service (`deploy/apps/<service>/base/httproute.yaml`): `/` → frontend, `/api/users` → user-svc, `/api/catalog` → catalog-svc, `/api/booking` → booking-svc. `PathPrefix` matches, no path rewriting (ARCHITECTURE.md §2.2).
  - DEV admin UIs (Argo CD, Prometheus, Mailpit) get host-based `HTTPRoute`s; PROD admin UIs get none (ADR-030). Grafana runs on the laptop (ADR-044).
  - Argo Rollouts uses the `argoproj-labs/gatewayAPI` traffic-router plugin (pinned version and checksum) to set the canary weights on the `HTTPRoute`.
  - Local `docker compose`: no Kubernetes, so the gateway is a Traefik container (same version) with file-provider routes that mirror the `HTTPRoute`s.
- **Why:** Gateway API is the Kubernetes standard going forward and portable across controllers; weighted `backendRefs` give the canary exact percentages; no extra controller to install or feed with RAM, since Traefik already ships with k3s.
- **Consequences:**
  - Gateway listener ports must match Traefik's entrypoint ports (`8000` for `web`, `8443` for `websecure`); ServiceLB exposes them on the node as 80/443.
  - The Gateway API CRDs must be present (check whether the k3s Traefik CRD chart already includes them; otherwise install the pinned standard-channel CRDs from the bootstrap script).
  - Argo CD `ignoreDifferences` on `HTTPRoute` backend weights (ADR-017).
  - The Argo Rollouts controller needs RBAC to update `HTTPRoute`s, and downloads the plugin binary on start, so the version and checksum are pinned in its config.
  - Fewer copy-paste examples online than for Ingress; versions recorded in the Technical Specification.
