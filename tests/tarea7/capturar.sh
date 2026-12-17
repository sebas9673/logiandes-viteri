#!/usr/bin/env bash
set -eu
: "${BROKER_SSH:?Indica el destino SSH de APP A}"
destino=${1:?Indica el directorio donde guardar las evidencias}
prom=${PROM_URL:-http://127.0.0.1:9090}
mkdir -p -- "$destino"
while true; do
  inicio=$SECONDS
  marca=$(date -u +%Y%m%dT%H%M%SZ)
  archivo="$destino/$marca"
  {
    kubectl --request-timeout=4s -n logiandes get hpa,scaledobject,deploy
    kubectl --request-timeout=3s -n logiandes get pods -o wide
    kubectl --request-timeout=3s -n logiandes top pods
    kubectl --request-timeout=3s -n logiandes top pods --containers
    kubectl --request-timeout=4s top node
  } > "$archivo.k8s.txt" 2>&1 &
  ciclo_k8s=$!
  ssh -o BatchMode=yes -o ConnectTimeout=4 "$BROKER_SSH" \
    'sudo -n docker exec logi-rabbitmq rabbitmqctl -t 5 list_queues name messages_ready messages_unacknowledged consumers' \
    > "$archivo.colas.txt" 2>&1 &
  ciclo_rmq=$!
  while IFS='|' read -r nombre consulta; do
    curl -fsS --max-time 2 --get --data-urlencode "query=$consulta" "$prom/api/v1/query" \
      > "$archivo.$nombre.json" 2> "$archivo.$nombre.err" || true
  done <<'PROMQL'
rps|sum(rate(logiandes_http_requests_total{job="saga-t7",method="POST",route="/api/pedidos"}[1m]))
p95|histogram_quantile(0.95,sum by(le)(rate(logiandes_http_request_duration_seconds_bucket{job="saga-t7",method="POST",route="/api/pedidos"}[1m])))
http|sum by(status)(rate(logiandes_http_requests_total{job="saga-t7",method="POST",route="/api/pedidos"}[1m]))
errores|sum(rate(logiandes_http_errors_total{job="saga-t7",method="POST",route="/api/pedidos"}[1m]))
PROMQL
  wait "$ciclo_k8s" || true
  wait "$ciclo_rmq" || true
  restante=$((15 - (SECONDS - inicio)))
  if (( restante > 0 )); then sleep "$restante"; fi
done
