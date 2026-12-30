#!/usr/bin/env bash
# Add the private model to an existing installation. No registry push or app image change.
set -euo pipefail
cd "$(dirname "$0")/.."
ns=${2:-store-organizer}
kubectl_ns() { kubectl --namespace="$ns" "$@"; }
app=store-organizer
model=store-organizer-vision
auth=store-organizer-vision-auth
check_app() {
  local name label endpoint
  name=$(kubectl_ns get deployment "$app" -o 'jsonpath={.spec.template.spec.containers[?(@.name=="store-organizer")].name}')
  label=$(kubectl_ns get deployment "$app" -o 'jsonpath={.spec.template.metadata.labels.app}')
  if [[ "$name" != "$app" || "$label" != "$app" ]]; then
    echo 'Controlla il nome del container e la label app del Deployment.' >&2
    exit 1
  fi
  endpoint=$(kubectl_ns get deployment "$app" -o 'jsonpath={.spec.template.spec.containers[?(@.name=="store-organizer")].env[?(@.name=="SO_LABEL_VISION_URL")].value}')
  if [[ -n "$endpoint" && "$endpoint" != "http://store-organizer-vision:8080/v1/chat/completions" ]]; then
    echo 'Endpoint visivo personalizzato già presente. Controlla la configurazione prima di sostituirlo.' >&2
    exit 1
  fi
}
ensure_auth() {
  local existing
  existing=$(kubectl_ns get secret "$auth" --ignore-not-found -o name)
  if [[ -z "$existing" ]]; then
    umask 077
    tmp=$(mktemp -d)
    trap 'rm -f "$tmp/token"; rmdir "$tmp"' EXIT
    openssl rand -hex 32 | tr -d '\n' > "$tmp/token"
    kubectl_ns create secret generic "$auth" --from-file=token="$tmp/token"
  fi
}
case "${1:-}" in
  enable)
    check_app
    ensure_auth
    kubectl_ns apply -k k8s/vision
    kubectl_ns rollout status deployment/"$model" --timeout=20m
    kubectl_ns patch deployment "$app" --type=strategic --patch-file k8s/overlays/vision/enable.yaml
    kubectl_ns rollout status deployment/"$app" --timeout=5m
    ;;
  status)
    kubectl_ns get deployment "$app" "$model"
    kubectl_ns get service "$model"
    kubectl_ns get pvc store-organizer-vision-models
    kubectl_ns get pods -l app="$model" -o wide
    ;;
  disable)
    check_app
    kubectl_ns set env deployment/"$app" --containers="$app" \
      SO_LABEL_VISION_URL- SO_LABEL_VISION_MODEL- SO_LABEL_VISION_TIMEOUT- SO_LABEL_VISION_API_KEY-
    kubectl_ns rollout status deployment/"$app" --timeout=5m
    kubectl_ns scale deployment/"$model" --replicas=0
    ;;
  secret)
    ensure_auth
    ;;
  *)
    echo "Uso: bash scripts/vision-k8s.sh enable|status|disable|secret [namespace]" >&2
    exit 2
    ;;
esac
