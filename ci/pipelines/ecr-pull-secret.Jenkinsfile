// Renews the image pull Secret "ecr-pull" in DEV's namespace matinee (#661152).
// An ECR login token is valid for 12 hours, so this runs every 6 hours (trigger in
// ci/jenkins/casc.yaml), at every "vagrant provision" of Jenkins and before
// every "Deploy to DEV" of the services job (the VM is off at night, so the
// 6-hour token may have expired, build #41). PROD needs no Secret: its kubelet gets ECR tokens from
// the instance role (ARCHITECTURE.md §3).
//
// kubectl uses the kubeconfig of ServiceAccount jenkins-ecr-pull, which may
// only create and update this one Secret (ci/jenkins/kubernetes/ecr-pull-access.yaml).

pipeline {
  agent any
  options {
    timestamps()
    disableConcurrentBuilds()
    buildDiscarder(logRotator(numToKeepStr: '10'))
    timeout(time: 10, unit: 'MINUTES')
  }
  environment {
    AWS_REGION = 'us-east-1'
    AWS_ACCESS_KEY_ID = credentials('aws-access-key-id')
    AWS_SECRET_ACCESS_KEY = credentials('aws-secret-access-key')
    KUBECONFIG = '/run/secrets/kubeconfig'
  }
  stages {
    stage('Refresh ecr-pull') {
      steps {
        // The token is only in shell variables and a temporary file: printf is
        // a shell builtin, so the token never shows up in a process list.
        sh '''
          set -eu
          account=$(aws sts get-caller-identity --query Account --output text)
          registry="${account}.dkr.ecr.${AWS_REGION}.amazonaws.com"
          token=$(aws ecr get-login-password)
          auth=$(printf 'AWS:%s' "$token" | base64 -w0)
          file=$(mktemp)
          trap 'rm -f "$file"' EXIT
          printf '{"auths":{"%s":{"auth":"%s"}}}' "$registry" "$auth" > "$file"
          kubectl create secret generic ecr-pull -n matinee \
            --type=kubernetes.io/dockerconfigjson \
            --from-file=.dockerconfigjson="$file" \
            --dry-run=client -o yaml | kubectl apply -f -
          echo "ecr-pull renewed for $registry"
        '''
      }
    }
  }
}
