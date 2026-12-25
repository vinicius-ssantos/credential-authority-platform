# Disposable non-dev lab server. TLS with a one-run CA; the lab driver copies the files in.
storage "raft" {
  path    = "/openbao/file"
  node_id = "cap-lab"
}
listener "tcp" {
  address         = "0.0.0.0:8200"
  tls_cert_file   = "/tls.crt"
  tls_key_file    = "/tls.key"
  tls_min_version = "tls12"
}
api_addr      = "https://bao:8200"
cluster_addr  = "https://bao:8201"
disable_mlock = true
