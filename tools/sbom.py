"""CycloneDX inventory of the pinned images and lockfiles, checked against OSV.

Needs Docker and api.osv.dev. Only package names and versions leave the machine.
"""
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OSV = "https://api.osv.dev/v1/"
NOT_INVENTORIED = ["software built from source inside the images (CPython, PostgreSQL, their vendored code)",
                   "Go modules inside the OpenBao binary", "GitHub Actions", "the host, Docker and the runner"]


def images():
    text = {name: (ROOT / name).read_text() for name in ("lab/Dockerfile", "lab/run.py", "lab/Dockerfile.postgres")}
    bao = "".join(re.findall(r'"([^"]*)"', re.search(r"BAO_IMAGE = \(([^)]*)\)", text["lab/run.py"]).group(1)))
    return [text["lab/Dockerfile"].split()[1], bao,
            re.search(r"^FROM (\S+)", text["lab/Dockerfile.postgres"], re.M).group(1)]


def apk_packages(database):
    """(origin, version) pairs from /lib/apk/db/installed."""
    found = set()
    for block in database.split("\n\n"):
        fields = dict(line.split(":", 1) for line in block.splitlines() if line[1:2] == ":")
        if "P" in fields:
            found.add((fields.get("o", fields["P"]), fields["V"]))
    return sorted(found)


def image_packages(image):
    script = ('. /etc/os-release; echo "$ID $VERSION_ID"; if [ -f /lib/apk/db/installed ]; '
              "then cat /lib/apk/db/installed; else "
              "dpkg-query -W -f '${source:Package} ${source:Version}\\n'; fi")
    out = subprocess.run(["docker", "run", "--rm", "--network", "none", "--entrypoint", "sh", image, "-c", script],
                         check=True, capture_output=True, text=True, timeout=600).stdout
    release, body = out.split("\n", 1)
    name, version = release.split()
    if name == "alpine":
        return "Alpine:v" + ".".join(version.split(".")[:2]), apk_packages(body)
    if name == "debian":
        return "Debian:" + version, sorted({tuple(line.split()) for line in body.splitlines() if line})
    raise SystemExit("unsupported distribution: " + name)


def lock_packages():
    requirements = (ROOT / "lab" / "requirements.txt").read_text()
    python = [("PyPI", n, v) for n, v in re.findall(r"^([A-Za-z0-9_.-]+)==([\w.]+)", requirements, re.M)]
    lock = json.loads((ROOT / "package-lock.json").read_text())["packages"]
    node = {("npm", path.split("node_modules/")[-1], entry["version"])
            for path, entry in lock.items() if path and "version" in entry}
    return python + sorted(node)


def document(components):
    return {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1, "components": [
        {"type": "library", "name": name, "version": version,
         "properties": [{"name": "cap:ecosystem", "value": ecosystem}, {"name": "cap:source", "value": source}]}
        for source, ecosystem, name, version in components]}


def request(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    with urllib.request.urlopen(urllib.request.Request(OSV + path, data=data), timeout=60) as response:
        return json.load(response)


def scan(components):
    found = {}
    for start in range(0, len(components), 500):
        batch = components[start:start + 500]
        queries = [{"package": {"ecosystem": e, "name": n}, "version": v} for _, e, n, v in batch]
        results = request("querybatch", {"queries": queries})["results"]
        if len(results) != len(batch):
            raise SystemExit("OSV answered fewer results than queries")
        for component, result in zip(batch, results):
            if result.get("next_page_token"):
                raise SystemExit("OSV paged a result; the report would be incomplete")
            for vulnerability in result.get("vulns", []):
                found.setdefault(component, []).append(vulnerability["id"])
    return found


def fixed_versions(record, ecosystem, name):
    """Versions that OSV lists as fixing this record for this package."""
    return sorted({event["fixed"] for affected in record.get("affected", [])
                   if affected["package"]["name"] == name and affected["package"]["ecosystem"] == ecosystem
                   for span in affected.get("ranges", []) for event in span["events"] if "fixed" in event})


def package_fixes(dockerfile):
    """The base image and the package fixes of one of our Dockerfiles, without the rest of the build."""
    lines = (ROOT / "lab" / dockerfile).read_text().splitlines()
    return "\n".join(line for line in lines if line.startswith(("FROM ", "RUN apk "))) + "\n"


def patched(dockerfile):
    """What runs is the pinned image plus these fixes, so that is what gets inventoried."""
    tag = "cap-sbom-" + dockerfile.lower().replace(".", "-") + ":local"
    subprocess.run(["docker", "build", "--quiet", "--tag", tag, "-"], input=package_fixes(dockerfile),
                   text=True, check=True, capture_output=True, timeout=600)
    return tag


def main(output):
    components = []
    built = {"python": "Dockerfile", "postgres": "Dockerfile.postgres"}
    for image in images():
        dockerfile = built.get(image.split(":")[0])
        ecosystem, packages = image_packages(patched(dockerfile) if dockerfile else image)
        components += [(image, ecosystem, name, version) for name, version in packages]
    components += [("lockfile", *item) for item in lock_packages()]
    found = scan(components)
    Path(output).mkdir(parents=True, exist_ok=True)
    (Path(output) / "sbom.cdx.json").write_text(json.dumps(document(components), indent=1))
    records = {i: request("vulns/" + i) for i in sorted({i for ids in found.values() for i in ids})}
    findings = [{"source": s, "ecosystem": e, "name": n, "version": v, "ids": sorted(ids),
                 "fixed": {i: f for i in sorted(ids) if (f := fixed_versions(records[i], e, n))}}
                for (s, e, n, v), ids in sorted(found.items())]
    (Path(output) / "findings.json").write_text(json.dumps(findings, indent=1))
    print(f"components={len(components)} affected={len(findings)}")
    for item in findings:
        print(item["source"].split("@")[0], item["name"], item["version"], f"ids={len(item['ids'])}",
              f"with_fix={len(item['fixed'])}")
    print("NOT_INVENTORIED: " + "; ".join(NOT_INVENTORIED))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sbom-out")
