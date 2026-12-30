# Toy restart in the VPS k3s

## Why
The restart of real pods after a delivery is untested: the build machine cannot start them.

## What Changes
- Stage A2 in `docs/security/vps-real-secrets.md`: one throwaway namespace with a toy service.

## Impact
Synthetic only. No real secret or existing workload. Only the owner integrates this.
