// Shared pipeline for every Matinee component (#661168, ADR-057).
//
// The job "services" (ci/jenkins/casc.yaml) runs this file for every new
// commit on main (other branches are not built). Per build:
//   1. find the components that need work;
//   2. gitleaks over the commits this build brings (once, not per component);
//   3. per component: lint + unit tests -> Semgrep -> docker build -> Trivy
//      (fixable HIGH/CRITICAL fail) -> push to ECR;
//   4. promotion (#661169, ADR-019, ADR-058): run the job that renews DEV's
//      ECR pull Secret, commit the new tags to the DEV
//      overlays, wait until Argo CD runs them in DEV, smoke-test DEV through
//      the gateway, ask for approval, then commit the same tags to the PROD
//      overlays. Jenkins changes environments only through Git: it never runs
//      kubectl against PROD and never writes to the DEV cluster.
//
// Which components run: the ones whose image tag is not in ECR yet. Tag =
// 7-character id of the last commit that changed the folder; ECR tags are
// immutable (ADR-019). So a merged pull request builds only the services it
// changed, and a docs-only or deploy-only commit builds nothing.
// Which components are promoted: the ones built now, plus those whose tag is
// already in ECR but not yet in the PROD overlay (an earlier build stopped
// before PROD). A re-run ("Build Now") therefore finishes the promotion with
// the same gates, and nobody writes a tag by hand (ADR-067).
//
// Every tool runs in its own pinned container on the VM's Docker. Such a
// container sees only this build's workspace and a cache folder (two folders of
// the Jenkins home volume), never the rest of Jenkins home (credentials, keys).

// component (= ECR repository suffix) : folder and toolchain
def components = [
  'frontend'        : [folder: 'services/frontend',         toolchain: 'node'],
  'user-svc'        : [folder: 'services/user-svc',         toolchain: 'go'],
  'catalog-svc'     : [folder: 'services/catalog-svc',      toolchain: 'node'],
  'booking-svc'     : [folder: 'services/booking-svc',      toolchain: 'go'],
  'payment-svc'     : [folder: 'services/payment-svc',      toolchain: 'python'],
  'notification-svc': [folder: 'services/notification-svc', toolchain: 'python'],
  'data-generator'  : [folder: 'tools/data-generator',      toolchain: 'python'],
  'data-export'     : [folder: 'data/export',               toolchain: 'python'],
]

// Toolchains: the same base images as the services' build stages, so the
// tests run on the versions that build the images.
def toolchainImages = [
  go    : 'golang:1.27.5-alpine3.24',
  node  : 'node:24.23.0-alpine3.24',
  python: 'python:3.14.11-slim-trixie',
]

// Scanners, pinned by tag and digest.
def gitleaksImage = 'zricethezav/gitleaks:v8.30.1@sha256:b109bc5f8f76a38196a3e413704fc5b9e3c32360bce4e4b603bd6f45b3721dbb'
def semgrepImage  = 'semgrep/semgrep:1.189.0-nonroot@sha256:8d337de5e17aec93cff77ec686ee219e003c0a5c900421b86fe22e7e9541fc0d'
def trivyImage    = 'aquasec/trivy:0.77.0@sha256:2549d88efbca87517ad102cbd43e741624b5ecd04cb86fa17798774f5a80844c'

// Lint and unit tests, the same commands as in each service's README. They run
// in the component's folder. Integration tests skip themselves without a
// database, so only unit tests run here.
def checkScripts = [
  go: '''
    unformatted=$(gofmt -l .)
    if [ -n "$unformatted" ]; then echo "gofmt: these files are not formatted:"; echo "$unformatted"; exit 1; fi
    go vet ./...
    go test ./...
  ''',
  node: '''
    npm ci --no-audit --no-fund
    npm run lint
    npm test
  ''',
  python: '''
    python -m venv /tmp/venv
    if [ -f constraints.txt ]; then set -- -c constraints.txt; fi
    /tmp/venv/bin/pip install -q "$@" -e ".[dev]"
    /tmp/venv/bin/ruff check .
    /tmp/venv/bin/ruff format --check .
    /tmp/venv/bin/python -m pytest
  ''',
]

// Caches live in /cache (shared by all builds); HOME is /tmp in every container.
def toolchainEnv = [
  go    : ['GOMODCACHE=/cache/go-mod', 'GOCACHE=/cache/go-build', 'CGO_ENABLED=0',
           'GOTOOLCHAIN=local', 'GOFLAGS=-buildvcs=false'],
  node  : ['npm_config_cache=/cache/npm', 'CI=true'],
  python: ['PIP_CACHE_DIR=/cache/pip', 'PIP_DISABLE_PIP_VERSION_CHECK=1', 'RUFF_CACHE_DIR=/tmp/ruff'],
]

// Starts a throw-away container on the VM's Docker and runs one command in it.
// Jenkins itself runs in a container, so its paths (/var/jenkins_home/...) mean
// nothing to the VM's Docker. That is why the Jenkins home volume is mounted
// by name, twice, each time with a subpath:
//   /work  = this build's workspace (read-write: npm ci, pip, pytest write here)
//   /cache = ci-cache, shared by all builds (Go modules, npm, pip, Trivy DB)
// It runs as uid 1000, the jenkins user, so Jenkins can delete what it leaves.
def dockerRun(String image, String entrypoint, String workdir, String args, List envVars = []) {
  def home = '/var/jenkins_home/'
  if (!env.WORKSPACE.startsWith(home)) {
    error("workspace ${env.WORKSPACE} is not under ${home}")
  }
  def workspace = env.WORKSPACE.substring(home.length())
  def envFlags = (['HOME=/tmp'] + envVars).collect { "-e ${it}" }.join(' ')
  sh """
    docker run --rm --user 1000:1000 ${envFlags} \\
      --mount type=volume,src=matinee-ci_jenkins_home,dst=/work,volume-subpath=${workspace} \\
      --mount type=volume,src=matinee-ci_jenkins_home,dst=/cache,volume-subpath=ci-cache \\
      --workdir ${workdir} --entrypoint ${entrypoint} ${image} ${args}
  """
}

// Smoke test per component after it runs in DEV: one request through the DEV
// gateway and the status code that proves the new pods answer. A protected
// route without a token must give 401. payment-svc, notification-svc,
// data-generator and data-export have no route; for them "Healthy in Argo CD" is the check.
def smokeTests = [
  'frontend'   : [path: '/',                     code: '200'],
  'user-svc'   : [path: '/api/users/me',         code: '401'],
  'catalog-svc': [path: '/api/catalog/movies',   code: '200'],
  'booking-svc': [path: '/api/booking/bookings', code: '401'],
]

// Components that are CronJobs: their pods run only when the schedule fires,
// so the DEV wait cannot expect a pod with the new image (see Deploy to DEV).
def cronJobs = ['data-generator', 'data-export']

// GitHub's SSH host key, the same one casc.yaml pins for Jenkins' own checkout.
def githubHostKey = 'github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl'

// Sets newTag in each release's overlay of one environment and pushes one
// commit to main, e.g. "refs #661168 deploy dev user-svc 3ccd8b8". The ticket
// is the one of the commit that changed the component (fallback: #661169).
// Pushing straight to main is allowed for the deploy key (ADR-058); the next
// poll of the services job then builds nothing, because no service folder
// changed. No commit when the overlays already have these tags (a re-run).
// Returns the full id of the main commit that has the tags.
def commitTags(String envName, List releases, String hostKey) {
  def files = releases.collect { "deploy/apps/${it.name}/overlays/${envName}/kustomization.yaml" }
  def tickets = []
  for (r in releases) {
    if (!tickets.contains(r.ticket)) { tickets << r.ticket }
  }
  def message = "refs #${tickets.join(', #')} deploy ${envName} " +
                releases.collect { "${it.name} ${it.tag}" }.join(', ')
  def edits = releases.collect { r ->
    def file = "deploy/apps/${r.name}/overlays/${envName}/kustomization.yaml"
    // Replace the value of the one newTag line, then check it really changed.
    "sed -i -E 's/^( *newTag: ).*/\\1\"${r.tag}\"/' ${file}\n" +
    "grep -q 'newTag: \"${r.tag}\"' ${file}"
  }.join('\n')
  writeFile file: '.ci/known_hosts', text: hostKey + '\n'
  withCredentials([sshUserPrivateKey(credentialsId: 'github-deploy-key', keyFileVariable: 'GIT_KEY')]) {
    sh """
      set -eu
      export GIT_SSH_COMMAND="ssh -i \$GIT_KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=\$PWD/.ci/known_hosts"
      # Start from the newest main: it may have moved while this build ran.
      git fetch -q origin main
      git checkout -q --detach FETCH_HEAD
      ${edits}
      git add ${files.join(' ')}
      if git diff --cached --quiet; then
        echo "${envName}: overlays already have these tags, nothing to commit"
      else
        git -c user.name=jenkins -c user.email=jenkins@matinee.local commit -q -m '${message}'
        git push -q origin HEAD:refs/heads/main
        echo "${envName}: pushed \$(git rev-parse --short=7 HEAD): ${message}"
      fi
      git rev-parse HEAD > .ci/${envName}-commit
    """
  }
  return readFile(".ci/${envName}-commit").trim()
}

// Ticket of the last commit that changed the folder ("refs #<id> ...");
// fallback #661169 (promotion).
def ticketOf(String folder) {
  def ticket = sh(returnStdout: true,
                  script: "git log -1 --format=%s -- ${folder} | sed -n 's/^refs #\\([0-9]*\\).*/\\1/p'").trim()
  return ticket ?: '661169'
}

def toBuild = []   // component names, filled in by the first stage
// [name, tag, ticket] for promotion: images already in ECR that PROD does not
// run yet (first stage), then the components pushed by this build.
def releases = []

pipeline {
  agent any
  options {
    timestamps()
    disableConcurrentBuilds()
    buildDiscarder(logRotator(numToKeepStr: '20'))
    timeout(time: 90, unit: 'MINUTES')
  }
  environment {
    AWS_REGION = 'us-east-1'
    // docker login writes its token here, inside this build's workspace,
    // and the post step deletes it.
    DOCKER_CONFIG = "${WORKSPACE}@tmp/docker"
    // DEV cluster, read only for this job: Argo CD Applications (ADR-058).
    KUBECONFIG = '/run/secrets/kubeconfig'
    // The DEV gateway (http://matinee.local) on the VM's host-only address.
    DEV_GATEWAY = 'http://192.168.56.10'
  }
  stages {
    stage('Find changed components') {
      steps {
        script {
          // Files left by the previous build (node_modules,
          // .venv, image tars) must not reach the scanners or the build context.
          sh 'git clean -ffdxq && mkdir -p .ci "$JENKINS_HOME/ci-cache"'
          for (name in components.keySet()) {
            def folder = components[name].folder
            def tag = sh(returnStdout: true,
                         script: "git rev-parse --short=7 \$(git log -1 --format=%H -- ${folder})").trim()
            components[name].tag = tag
            // describe-images fails (exit code != 0) when the tag is not in ECR.
            boolean needed
            withCredentials([string(credentialsId: 'aws-access-key-id', variable: 'AWS_ACCESS_KEY_ID'),
                             string(credentialsId: 'aws-secret-access-key', variable: 'AWS_SECRET_ACCESS_KEY')]) {
              needed = sh(returnStatus: true,
                          script: "aws ecr describe-images --repository-name trainee-30246-matinee-ecr-${name} --image-ids imageTag=${tag} > /dev/null 2>&1") != 0
            }
            if (needed) {
              toBuild << name
            } else {
              // Already in ECR, so it passed every check when it was pushed (the
              // push is the last step). If PROD still runs another tag, this
              // image has not finished its promotion (a build stopped at the
              // DEV wait, the approval or a later component): promote it again
              // without building (#661169, ADR-067). grep|tr|cut turns
              // '  newTag: "abc1234"' into 'abc1234'.
              def prodTag = sh(returnStdout: true,
                               script: "grep -m1 'newTag:' deploy/apps/${name}/overlays/prod/kustomization.yaml | tr -d ' \"' | cut -d: -f2").trim()
              if (prodTag != tag) {
                releases << [name: name, tag: tag, ticket: ticketOf(folder)]
              }
            }
          }
          echo(toBuild ? "Components to check: ${toBuild.join(', ')}" : 'No component changed: nothing to build')
          if (releases) {
            echo "Already in ECR but not in PROD, promoted without a build: ${releases.collect { "${it.name} ${it.tag}" }.join(', ')}"
          }
        }
      }
    }

    stage('Secret scan (gitleaks)') {
      steps {
        script {
          // Every commit since the last successful build (all history on the
          // very first build), so a secret added and removed again in between
          // is still found.
          def range = ''
          if (env.GIT_PREVIOUS_SUCCESSFUL_COMMIT) {
            range = "--log-opts=${env.GIT_PREVIOUS_SUCCESSFUL_COMMIT}..HEAD"
          }
          dockerRun(gitleaksImage, 'gitleaks', '/work', "git /work --no-banner --redact --verbose --exit-code 1 ${range}")
        }
      }
    }

    stage('Components') {
      when { expression { toBuild.size() > 0 } }
      steps {
        script {
          for (name in toBuild) {
            def c = components[name]
            def image = "matinee-ci/${name}:${c.tag}"
            stage(name) {
              try {
                writeFile file: '.ci/checks.sh', text: checkScripts[c.toolchain]
                echo "${name}: lint and unit tests"
                dockerRun(toolchainImages[c.toolchain], 'sh', "/work/${c.folder}",
                          '-eu /work/.ci/checks.sh', toolchainEnv[c.toolchain])

                // Only rules marked ERROR fail the build; Semgrep reads only the
                // files Git tracks, so node_modules and .venv are skipped.
                echo "${name}: Semgrep"
                dockerRun(semgrepImage, 'semgrep', "/work/${c.folder}",
                          'scan --config p/default --severity ERROR --error --metrics=off --disable-version-check --quiet .')

                // SECURITY_UPDATES_DATE = today (UTC). The Alpine and Debian
                // runtime stages declare it just before "apk upgrade" or
                // "apt-get upgrade", so that layer is built again once a day
                // instead of reused from the cache with older packages (ADR-066).
                // The Go images (distroless, no package manager) ignore it.
                echo "${name}: docker build"
                sh """
                  docker build --pull \\
                    --build-arg SECURITY_UPDATES_DATE=\$(date -u +%F) \\
                    --label org.opencontainers.image.revision=${c.tag} \\
                    --label org.opencontainers.image.source=https://github.com/fahimS19/matinee \\
                    -t ${image} ${c.folder}
                  docker save -o .ci/image.tar ${image}
                """

                // A HIGH or CRITICAL finding that has a fixed version fails the
                // build (exit code 1), so the image is never pushed (ADR-066).
                // Findings without a fix yet are not counted (--ignore-unfixed).
                // A finding that must stay goes in .trivyignore at the repository
                // root, with a reason; Trivy reads it from /work by itself.
                // The table goes to a file that is printed and kept with the
                // build (Build Artifacts) whether the scan passes or fails.
                // --timeout 30m: the first run downloads the ~80 MB database.
                echo "${name}: Trivy"
                def report = ".ci/trivy-${name}-${c.tag}.txt"
                try {
                  dockerRun(trivyImage, 'trivy', '/work',
                            "image --input /work/.ci/image.tar --cache-dir /cache/trivy --timeout 30m --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed --exit-code 1 --no-progress --format table --output /work/${report}")
                } finally {
                  if (fileExists(report)) {
                    sh "cat ${report}"
                    archiveArtifacts artifacts: report
                  }
                }

                echo "${name}: push to ECR"
                withCredentials([string(credentialsId: 'aws-access-key-id', variable: 'AWS_ACCESS_KEY_ID'),
                                 string(credentialsId: 'aws-secret-access-key', variable: 'AWS_SECRET_ACCESS_KEY')]) {
                  sh """
                    set -eu
                    registry="\$(aws sts get-caller-identity --query Account --output text).dkr.ecr.${env.AWS_REGION}.amazonaws.com"
                    aws ecr get-login-password | docker login --username AWS --password-stdin "\$registry"
                    docker tag ${image} "\$registry/trainee-30246-matinee-ecr-${name}:${c.tag}"
                    docker push "\$registry/trainee-30246-matinee-ecr-${name}:${c.tag}"
                    docker image rm "\$registry/trainee-30246-matinee-ecr-${name}:${c.tag}"
                  """
                }
                releases << [name: name, tag: c.tag, ticket: ticketOf(c.folder)]
              } finally {
                sh "rm -f .ci/image.tar; docker image rm ${image} > /dev/null 2>&1 || true"
              }
            }
          }
        }
      }
    }

    stage('Deploy to DEV') {
      when { expression { releases.size() > 0 } }
      steps {
        script {
          // DEV pulls from ECR with Secret "ecr-pull", a token that lasts 12 h.
          // Its job runs every 6 h, but only while the VM is up: after a night
          // or a weekend off the token has expired and the new pods cannot pull
          // (ImagePullBackOff, build #41). So renew it right before each deploy.
          build job: 'refresh-ecr-pull-secret', wait: true

          def devCommit = commitTags('dev', releases, githubHostKey)

          // Argo CD polls Git every ~3 min. Done when each Application is Synced
          // and Healthy and runs the new image (a Rollout is Healthy only once
          // all its pods run the new version). Argo CD lists only the images of
          // pods it has seen, so for a CronJob it shows the last run's image, or
          // none (data-export is suspended in DEV) until the schedule fires
          // (build #43 waited 15 min on data-generator's old image). For those,
          // "Synced and Healthy at the commit with the new tag" is the proof.
          //
          // The wait stops early when an Application stays Degraded for 3
          // checks in a row (~45 s): an aborted canary (build #59) or pods that
          // cannot start (build #41) never heal by themselves, so waiting the
          // full 15 min only hides the reason. Both ways end as a failed build
          // with the last state and the commands to look further (ADR-074).
          def deadline = System.currentTimeMillis() + 15 * 60 * 1000
          for (r in releases) {
            def wanted = "trainee-30246-matinee-ecr-${r.name}:${r.tag}"
            def atDevCommit = "Synced Healthy ${devCommit}".toString()
            def state = ''
            def degradedChecks = 0
            def ok = false
            waitUntil(initialRecurrencePeriod: 15000, quiet: true) {
              state = sh(returnStdout: true, script:
                "kubectl -n argocd get application ${r.name} -o jsonpath='{.status.sync.status} {.status.health.status} {.status.sync.revision} {.status.summary.images}'").trim()
              def parts = state.tokenize(' ')   // sync, health, revision, images
              degradedChecks = (parts.size() > 1 && parts[1] == 'Degraded') ? degradedChecks + 1 : 0
              ok = state.startsWith('Synced Healthy ') &&
                   (state.contains(wanted) || (cronJobs.contains(r.name) && state.startsWith(atDevCommit)))
              return ok || degradedChecks >= 3 || System.currentTimeMillis() > deadline
            }
            if (!ok && degradedChecks >= 3) {
              error("""${r.name} is Degraded in DEV, so ${r.tag} is not released (Argo CD: ${state}).
It does not heal by itself. On the DEV VM, see why:
  sudo k3s kubectl -n matinee get rollout,cronjob,pods -l app.kubernetes.io/name=${r.name}
  sudo k3s kubectl -n matinee get rollout ${r.name} -o jsonpath='{.status.message}'
After fixing the cause, retry an aborted canary, then press Build Now (runbook §11):
  sudo k3s kubectl -n matinee patch rollout ${r.name} --subresource=status --type=merge -p '{"status":{"abort":false}}'""")
            }
            if (!ok) {
              error("${r.name}: not Synced and Healthy on ${r.tag} in DEV after 15 min (Argo CD: ${state}). " +
                    "Press Build Now once it is: the re-run finds the image in ECR and promotes it.")
            }
            echo "${r.name}: DEV runs ${r.tag}, Synced and Healthy"
          }

          // A few tries: the gateway may need a moment to see the new pods.
          for (r in releases) {
            def t = smokeTests[r.name]
            if (!t) {
              echo "${r.name}: no HTTP route, Healthy in Argo CD is the check"
              continue
            }
            sh """
              set -eu
              for i in 1 2 3 4 5; do
                code=\$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "\$DEV_GATEWAY${t.path}" || true)
                echo "${r.name}: GET ${t.path} -> \$code (want ${t.code})"
                [ "\$code" = "${t.code}" ] && exit 0
                sleep 5
              done
              exit 1
            """
          }
        }
      }
    }

    // The only manual step. The build waits here and keeps its executor, so the
    // next services build queues behind it (disableConcurrentBuilds). No answer
    // in 30 min aborts the build: DEV keeps the new version, PROD is unchanged.
    stage('Approve PROD') {
      when { expression { releases.size() > 0 } }
      steps {
        script {
          def summary = releases.collect { "${it.name} ${it.tag}" }.join(', ')
          timeout(time: 30, unit: 'MINUTES') {
            input(message: "Deploy ${summary} to PROD?", ok: 'Deploy to PROD')
          }
        }
      }
    }

    // Same tags, so PROD pulls the very images that passed DEV (ADR-019).
    // Argo CD in PROD picks the commit up by itself; Jenkins cannot see PROD.
    stage('Deploy to PROD') {
      when { expression { releases.size() > 0 } }
      steps {
        script {
          commitTags('prod', releases, githubHostKey)
        }
      }
    }
  }
  post {
    always {
      sh 'rm -rf "$DOCKER_CONFIG" .ci'
    }
  }
}
