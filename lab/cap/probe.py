"""Sandbox-only negative probes with a real issued token. Prints booleans, never the token."""
import json
import os
from pathlib import Path

from . import custody
from .common import load_json
from .issuer import Provider, Signer


def main():
    config = load_json("/vol/registry/provider.json")
    provider = Provider(os.environ["PROVIDER_URL"], config)
    positive = config["positive_repository_id"]
    negative = next(i for i in provider.repositories if i != positive)
    signer = Signer(os.environ["BAO_URL"], Path("/vol/broker/bao-token").read_text().strip(), config["app_id"],
                    custody.context())
    status, issued = provider.issue(signer.app_jwt(), positive, {"contents": "read", "metadata": "read"})
    results = {"issued": status == 201}
    if status != 201:
        results["issue_status"] = status
        return print(json.dumps(results))
    token = issued["token"]
    read = {"operation": "repo.read_content", "repository_id": positive, "path": "README.md"}
    try:
        results["positive_control_read"] = provider.read(token, read)[0] == 200
        results["negative_repository_denied"] = provider.read(
            token, {"repository_id": negative})[0] in (403, 404)
        write_status = provider.write_probe(token, positive)[0]
        results["write_refused"] = write_status in (403, 404)
        if write_status in (200, 201):
            results["INCIDENT_write_succeeded"] = False
    finally:
        results["revoke_acknowledged"] = provider.revoke(token)[0] == 204
        results["read_after_revoke_denied"] = provider.read(token, read)[0] == 401
    print(json.dumps(results))


if __name__ == "__main__":
    main()
