#!/usr/bin/env bash
set -euo pipefail
: "${LOGI_GATEWAY:?Indique la URL HTTPS privada del Collector}"
: "${LOGI_TLS_DIR:?Indique el directorio con ca.crt, tls.crt y tls.key}"
node=${1:?Use app-a o app-b}
compose_dir=${2:?Indique el directorio services de la VM}
case "$node" in
  app-a) roles=(relay saga credito despacho) ;;
  app-b) roles=(rastreo facturacion notificaciones) ;;
  *) exit 2 ;;
esac
[[ "$LOGI_GATEWAY" == https://* ]] || exit 2
config="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)/agent.yaml"
tls="$(cd -- "$LOGI_TLS_DIR" && pwd)"
mounts=()
read -r -a k3s_roles <<< "${LOGI_K3S_ROLES:-}"
for role in "${k3s_roles[@]}"; do
  case "$role" in rastreo|facturacion|notificaciones) ;; *) printf 'Rol K3s desconocido: %s\n' "$role" >&2; exit 2 ;; esac
done
for role in "${roles[@]}"; do
  if [[ " ${k3s_roles[*]} " == *" $role "* ]]; then
    printf 'Omitido %s: administrado por K3s\n' "$role" >&2
    continue
  fi
  id=$(docker compose --project-directory "$compose_dir" -f "$compose_dir/compose.$node.yml" ps -q "$role")
  if [[ -z "$id" ]]; then
    printf 'Omitido %s: sin contenedor Docker activo\n' "$role" >&2
    continue
  fi
  [[ "$id" =~ ^[[:xdigit:]]{12,64}$ ]] || { printf 'Falta un contenedor activo para %s\n' "$role" >&2; exit 1; }
  log=$(docker inspect --format '{{if eq .HostConfig.LogConfig.Type "json-file"}}{{.LogPath}}{{end}}' "$id")
  [[ "$log" == /*.log ]] || { printf 'El servicio %s requiere json-file\n' "$role" >&2; exit 1; }
  mounts+=(--mount "type=bind,src=$(dirname -- "$log"),dst=/input/$role,readonly")
done
docker run -d --name logi-otel-agent --restart unless-stopped --network host \
  --read-only --user 0:0 --cap-drop ALL --security-opt no-new-privileges \
  --memory 128m --cpus .20 \
  -e "LOGI_NODE=logiandes-$node" -e LOGI_GATEWAY \
  --mount "type=bind,src=$config,dst=/config/agent.yaml,readonly" \
  --mount "type=bind,src=$tls,dst=/tls,readonly" "${mounts[@]}" \
  otel/opentelemetry-collector-contrib:0.143.0 --config=/config/agent.yaml
