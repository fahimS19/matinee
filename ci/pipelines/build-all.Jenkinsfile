// Builds every Matinee image and pushes it to ECR (#661152, ADR-015, ADR-019).
// Tag = first 7 characters of the last commit that changed the component's
// folder. A component nobody touched keeps its tag, the tag already exists in
// ECR (tags are IMMUTABLE), and the build skips it. So a docs-only commit
// pushes nothing. The full Phase 3 pipeline (lint, tests, scans, promotion)
// replaces this job.

// component name (= ECR repository suffix) : folder with its Dockerfile
def components = [
  'frontend'        : 'services/frontend',
  'user-svc'        : 'services/user-svc',
  'catalog-svc'     : 'services/catalog-svc',
  'booking-svc'     : 'services/booking-svc',
  'payment-svc'     : 'services/payment-svc',
  'notification-svc': 'services/notification-svc',
  'data-generator'  : 'tools/data-generator',
]

pipeline {
  agent any
  options {
    timestamps()
    disableConcurrentBuilds()
    buildDiscarder(logRotator(numToKeepStr: '20'))
    timeout(time: 60, unit: 'MINUTES')
  }
  triggers {
    pollSCM('H/5 * * * *') // GitHub cannot reach the laptop, so Jenkins asks
  }
  environment {
    AWS_REGION = 'us-east-1'
    AWS_ACCESS_KEY_ID = credentials('aws-access-key-id')
    AWS_SECRET_ACCESS_KEY = credentials('aws-secret-access-key')
    // docker login writes its token here, inside this build's workspace,
    // and the post step deletes it.
    DOCKER_CONFIG = "${WORKSPACE}@tmp/docker"
  }
  stages {
    stage('Log in to ECR') {
      steps {
        sh '''
          set -eu
          account=$(aws sts get-caller-identity --query Account --output text)
          echo "${account}.dkr.ecr.${AWS_REGION}.amazonaws.com" > registry.txt
          aws ecr get-login-password | docker login --username AWS --password-stdin "$(cat registry.txt)"
        '''
      }
    }
    stage('Build and push') {
      steps {
        script {
          def registry = readFile('registry.txt').trim()
          components.each { name, folder ->
            def tag = sh(returnStdout: true,
                         script: "git rev-parse --short=7 \$(git log -1 --format=%H -- ${folder})").trim()
            def repo = "trainee-30246-matinee-ecr-${name}"
            def exists = sh(returnStatus: true,
                            script: "aws ecr describe-images --repository-name ${repo} --image-ids imageTag=${tag} > /dev/null 2>&1") == 0
            if (exists) {
              echo "${name}:${tag} is already in ECR, skipped"
              return
            }
            sh """
              set -eu
              docker build --pull \
                --label org.opencontainers.image.revision=${tag} \
                --label org.opencontainers.image.source=https://github.com/fahimS19/matinee \
                -t ${registry}/${repo}:${tag} ${folder}
              docker push ${registry}/${repo}:${tag}
              docker image rm ${registry}/${repo}:${tag}
            """
            echo "${name}:${tag} pushed"
          }
        }
      }
    }
  }
  post {
    always {
      sh 'rm -rf "$DOCKER_CONFIG" registry.txt'
    }
  }
}
