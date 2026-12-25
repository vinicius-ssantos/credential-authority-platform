# Disposable non-dev lab server. Plain HTTP on an internal network only: TLS is NOT_TESTED.
storage "raft" {
  path    = "/openbao/file"
  node_id = "cap-lab"
}
listener "tcp" {
  address     = "0.0.0.0:8200"
  tls_disable = true
}
api_addr      = "http://bao:8200"
cluster_addr  = "http://bao:8201"
disable_mlock = true
