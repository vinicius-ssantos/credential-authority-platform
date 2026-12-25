"""Test fixture only: read, overwrite or race the registry to drill rollback, corruption and concurrency."""
import subprocess
import sys
from pathlib import Path

PATH = Path("/vol/registry/registry.json")

if sys.argv[1] == "read":
    print(PATH.read_text(encoding="utf-8"), end="")
elif sys.argv[1] == "secret":  # For the leak scan only; the driver never prints it.
    print(Path("/vol/operator", sys.argv[2]).read_text(encoding="utf-8"))
elif sys.argv[1] == "ledger":
    print(Path("/vol/ledger/incidents.jsonl").read_text(encoding="utf-8"), end="")
elif sys.argv[1] == "ledger-write":
    Path("/vol/ledger/incidents.jsonl").write_text(sys.argv[2], encoding="utf-8")
elif sys.argv[1] == "policy-read":
    print(Path("/vol/registry/policy.json").read_text(encoding="utf-8"), end="")
elif sys.argv[1] == "policy-write":
    Path("/vol/registry/policy.json").write_text(sys.argv[2], encoding="utf-8")
elif sys.argv[1] == "settle-later":  # The drill cannot wait an hour for a token to expire.
    import time

    from .recovery import STATE
    print(STATE.settle(time.time() + 7200))
elif sys.argv[1] == "write":
    PATH.write_text(sys.argv[2], encoding="utf-8")
else:  # race: the same signed change submitted by several registrar processes at once
    token, raw = sys.argv[2], sys.argv[3]
    running = [subprocess.Popen([sys.executable, "-m", "cap.registry", "apply", token, raw],
                                stdout=subprocess.PIPE, text=True) for _ in range(8)]
    print("".join(process.communicate()[0] for process in running), end="")
