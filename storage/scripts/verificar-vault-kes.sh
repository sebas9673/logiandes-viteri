#!/bin/sh
# SOLO BASTION. No desella Vault ni imprime secretos.
set -eu
sudo systemctl is-active vault kes
sudo env VAULT_ADDR=https://10.0.21.3:8200 \
  VAULT_CACERT=/opt/logiandes/vault/certs/ca.crt vault status
