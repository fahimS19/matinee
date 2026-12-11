# ADR-055 Skip k3s's own Gateway API CRD chart; install-k3s.sh keeps installing the CRDs

- **Problem:**
  - On 11 Dec the new PROD server (#661155) used ~1.4 CPU (73 %) while all pods together used ~0.1 CPU. Cause: k3s v1.37.3 ships a packaged manifest `gateway-api-crd.yaml`, a HelmChart for the Gateway API CRDs 1.7.1 with `takeOwnership: true` and `forceConflicts: true`. Its install job failed and k3s retried it every ~15 s: 277 failed Helm releases, each a new pod and a stored release Secret.
  - The job's log: `helm upgrade --take-ownership ... --server-side=false --force-conflicts=true` → `invalid client update option(s): forceConflicts enabled when serverSideApply disabled`. k3s passes force-conflicts while turning server-side apply off, a combination Helm refuses. The chart can never succeed in this release, whether or not our CRDs are present.
  - Our test on 7 Dec (#661144) had concluded that k3s ships no Gateway API CRDs (it checked the `traefik-crd` chart only), so `install-k3s.sh` installs the v1.6.3 CRDs itself.
- **Options:** (a) drop our CRD install and let k3s's chart own them; (b) keep our CRDs and skip k3s's chart; (c) pin another k3s release.
- **Decision:** (b). `install-k3s.sh` writes `/var/lib/rancher/k3s/server/manifests/gateway-api-crd.yaml.skip` before k3s first starts: k3s never applies a packaged manifest that has a `.skip` file. On a cluster that already has the chart (built before this change), the script removes it without its uninstall step (finalizer cleared first, so no `helm uninstall` deletes the CRDs and every Gateway and HTTPRoute) and deletes its failed release Secrets. The same steps fixed the running PROD server by hand on 11 Dec: CPU 73 % → 16 %, Gateway still Programmed, 10 CRDs in place.
- **Why:**
  - (a) would loop the same way: the failing arguments come from k3s, not from the CRDs already being there.
  - (c) changes the whole cluster version one week before Checkpoint 3; the next k3s release can be re-checked then.
  - (b) keeps the tested v1.6.3 CRDs, the version Traefik 3.7.19 is built against.
- **Consequences:**
  - On PROD the loop also cost money (unlimited credits, ADR-054: ~$0.05 per hour above the baseline). After the fix the node runs below the baseline (382m of the 400m it earns).
  - When k3s is upgraded, check whether its `gateway-api-crd` chart works; if it does, this skip can go.
