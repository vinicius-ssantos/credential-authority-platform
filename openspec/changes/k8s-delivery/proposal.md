# Delivery to a Kubernetes service

## Why
The owner's services run in k3s; the executor can only run a command.

## What Changes
- `deploy/k8s_secret.py`: apply the delivered values to a Secret and restart the deployment.

## Impact
Synthetic only. No rule change; no real secret or cluster.
