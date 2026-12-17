#!/usr/bin/env bash
# Diagnóstico del contexto seleccionado. No crea pedidos ni cambia recursos.
set -euo pipefail
: "${WAF_URL:?Indique el HTTPS del WAF con el nombre de su certificado}"
[[ "$WAF_URL" == https://* ]] || exit 2
kubectl config current-context
kubectl get node -o wide
kubectl -n logiandes get deploy,pod,svc,hpa,scaledobject
kubectl -n logi-auth get deploy,pod,pvc
kubectl -n logi-observabilidad get deploy,pod,svc,pvc
kubectl -n logiandes get events --field-selector type=Warning
kubectl get apiservice v1beta1.metrics.k8s.io v1beta1.custom.metrics.k8s.io v1beta1.external.metrics.k8s.io
kubectl -n logiandes rollout status deploy/saga --timeout=10s
curl -fsS --max-time 5 "${WAF_URL%/}/healthz"
status=$(curl -sS --max-time 5 -o /dev/null -w '%{http_code}' "${WAF_URL%/}/api/saga/protected")
[[ "$status" == 401 ]] || { printf 'Saga sin Bearer devolvió %s, se esperaba 401\n' "$status" >&2; exit 1; }
printf '\nHTTPS y rechazo sin Bearer comprobados\n'
