// Shared pipeline for every Matinee component (#661168, ADR-057).
//
// One multibranch job, "matinee" (ci/jenkins/casc.yaml), runs this file for
// every branch of the repository. Per build:
//   1. find the components that need work;
//   2. gitleaks over the commits this build brings (once, not per component);
//   3. per component: lint + unit tests -> Semgrep -> docker build -> Trivy
//      -> push to ECR (main only).
//
// Which components run:
//   - feature branch: the ones whose folder differs from main
//     (git diff origin/main...HEAD), so a pull request checks only its service;
//   - main: the ones whose image tag is not in ECR yet. Tag = 7-character id of
//     the last commit that changed the folder; ECR tags are immutable (ADR-019).
//     A merge pushes the new image; a docs-only or deploy-only commit builds
//     nothing.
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
]

// Toolchains: the same base images as the services' build stages, so the
// tests run on the versions that build the images.
def toolchainImages = [
  go    : 'golang:1.27.4-alpine3.24',
  node  : 'node:24.23.0-alpine3.24',
  python: 'python:3.14.10-slim-trixie',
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

def onMain = env.BRANCH_NAME == 'main'
def toBuild = []   // component names, filled in by the first stage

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
  }
  stages {
    stage('Find changed components') {
      steps {
        script {
          // Files left by the previous build of this branch (node_modules,
          // .venv, image tars) must not reach the scanners or the build context.
          sh 'git clean -ffdxq && mkdir -p .ci "$JENKINS_HOME/ci-cache"'
          if (!onMain) {
            sh 'git rev-parse --verify --quiet origin/main > /dev/null || { echo "origin/main is not in this checkout"; exit 1; }'
          }
          for (name in components.keySet()) {
            def folder = components[name].folder
            def tag = sh(returnStdout: true,
                         script: "git rev-parse --short=7 \$(git log -1 --format=%H -- ${folder})").trim()
            components[name].tag = tag
            boolean needed
            if (onMain) {
              withCredentials([string(credentialsId: 'aws-access-key-id', variable: 'AWS_ACCESS_KEY_ID'),
                               string(credentialsId: 'aws-secret-access-key', variable: 'AWS_SECRET_ACCESS_KEY')]) {
                needed = sh(returnStatus: true,
                            script: "aws ecr describe-images --repository-name trainee-30246-matinee-ecr-${name} --image-ids imageTag=${tag} > /dev/null 2>&1") != 0
              }
            } else {
              needed = sh(returnStatus: true, script: "git diff --quiet origin/main...HEAD -- ${folder}") != 0
            }
            if (needed) {
              toBuild << name
            }
          }
          echo(toBuild ? "Components to check: ${toBuild.join(', ')}" : 'No component changed: nothing to build')
        }
      }
    }

    stage('Secret scan (gitleaks)') {
      steps {
        script {
          // The commits this build brings, so a secret added and removed again
          // in the same branch is still found: on a branch, its commits not on
          // main; on main, the commits since the last successful build (all
          // history on the very first build).
          def range = ''
          if (!onMain) {
            range = '--log-opts=origin/main..HEAD'
          } else if (env.GIT_PREVIOUS_SUCCESSFUL_COMMIT) {
            range = "--log-opts=${env.GIT_PREVIOUS_SUCCESSFUL_COMMIT}..HEAD"
          }
          dockerRun(gitleaksImage, 'gitleaks', '/work', "git /work --no-banner --redact --exit-code 1 ${range}")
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

                echo "${name}: docker build"
                sh """
                  docker build --pull \\
                    --label org.opencontainers.image.revision=${c.tag} \\
                    --label org.opencontainers.image.source=https://github.com/fahimS19/matinee \\
                    -t ${image} ${c.folder}
                  docker save -o .ci/image.tar ${image}
                """

                // Lists HIGH and CRITICAL findings that have a fixed version, but
                // does not fail the build (exit code 0): most come from the base
                // images, and fixing them is tracked separately (ADR-057).
                // --timeout 30m: the first run downloads the ~80 MB database.
                echo "${name}: Trivy (report only)"
                dockerRun(trivyImage, 'trivy', '/work',
                          'image --input /work/.ci/image.tar --cache-dir /cache/trivy --timeout 30m --scanners vuln --severity HIGH,CRITICAL --ignore-unfixed --exit-code 0 --no-progress')

                if (onMain) {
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
                } else {
                  echo "${name}: not main, image not pushed"
                }
              } finally {
                sh "rm -f .ci/image.tar; docker image rm ${image} > /dev/null 2>&1 || true"
              }
            }
          }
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
