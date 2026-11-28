#!/usr/bin/env bash
# Ejecutar en la consola del nodo de ensayo, antes del primer arranque.
set -euo pipefail
if [[ ${1:-} != --nodo-aislado || $# != 1 ]]; then
  printf 'Uso en el nodo de ensayo: %s --nodo-aislado\n' "$0" >&2
  exit 2
fi

ids=(210 211 212 213)
names=(app-a app-b lb bastion)
for index in "${!ids[@]}"; do
  id=${ids[index]}
  config=$(qm config "$id")
  if [[ $(qm status "$id") != 'status: stopped' ]] ||
     ! grep -Fxq "name: logi-${names[index]}" <<< "$config" ||
     ! grep -Eq '^tags: .*\blogiandes\b' <<< "$config" ||
     grep -Eq '^(lock:|onboot: 1)' <<< "$config"; then
    printf 'VM %s no coincide con una VM de ensayo detenida y sin autoarranque.\n' "$id" >&2
    exit 1
  fi
done

for id in "${ids[@]}"; do
  [[ $(qm status "$id") == 'status: stopped' ]] || exit 1
  if ! qm config "$id" | grep -Fx 'kvm: 0' >/dev/null; then
    qm set "$id" --kvm 0
  fi
  qm config "$id" | grep -Fx 'kvm: 0'
done
