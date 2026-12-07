ui = false
disable_mlock = true

storage "file" {
  path = "/opt/logiandes/vault/data"
}

listener "tcp" {
  address       = "10.0.21.3:8200"
  tls_cert_file = "/opt/logiandes/vault/certs/public.crt"
  tls_key_file  = "/opt/logiandes/vault/certs/private.key"
}

api_addr = "https://10.0.21.3:8200"
