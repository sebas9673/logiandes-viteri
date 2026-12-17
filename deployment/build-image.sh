#!/usr/bin/env bash
# Construir en APP B y cargar en containerd mediante SSH y llaves existentes.
set -euo pipefail
root=$(git -C "$(dirname -- "$0")" rev-parse --show-toplevel)
ref=${1:?Indique un commit o etiqueta local}
: "${BUILDER_SSH:?Indique el alias SSH autorizado de APP B}"
: "${K3S_SSH:?Indique el alias SSH autorizado de la VM 214}"
: "${K3S_ARCH:?Indique amd64 o arm64 según el nodo K3s}"
: "${PYTHON_BASE_DIGEST:?Indique el digest sha256 aprobado de python:3.12-slim}"
case "$K3S_ARCH" in amd64|arm64) ;; *) exit 2 ;; esac
[[ "$PYTHON_BASE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]] || exit 2
revision=$(git -C "$root" rev-parse --verify --end-of-options "${ref}^{commit}")
git -C "$root" show "$revision:services/Dockerfile" | grep -Fx 'FROM ${PYTHON_BASE}' >/dev/null
image="logiandes/proyecto-final:$revision-${PYTHON_BASE_DIGEST#sha256:}"
git -C "$root" archive --format=tar "$revision:services" Dockerfile requirements.txt logiandes5 |
  ssh -o BatchMode=yes -- "$BUILDER_SSH" \
    "sudo -n docker build --platform linux/$K3S_ARCH --build-arg PYTHON_BASE=python:3.12-slim@$PYTHON_BASE_DIGEST --tag $image -" >&2
# En containerd el nombre de referencia para una imagen sin registry explícito incluye docker.io.
read -r built_platform < <(ssh -o BatchMode=yes -- "$BUILDER_SSH" \
  "sudo -n docker image inspect --format '{{.Os}}/{{.Architecture}}' $image")
[[ "$built_platform" == "linux/$K3S_ARCH" ]]
ssh -o BatchMode=yes -- "$BUILDER_SSH" "sudo -n docker save $image" |
  ssh -o BatchMode=yes -- "$K3S_SSH" 'sudo -n k3s ctr -n k8s.io images import -' >&2
image_ref="docker.io/$image"
ssh -o BatchMode=yes -- "$K3S_SSH" 'sudo -n k3s ctr -n k8s.io images ls -q' |
  grep -Fx -- "$image_ref" >/dev/null
printf '%s\n' "$image_ref"
