"""Read-only, commit-bound reference counts; never emit source text or paths."""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

CATEGORIES = {
    "github": ("GITHUB_TOKEN", "GH_TOKEN", "GITHUB_PAT", "GITHUB_APP_ID", "GITHUB_PRIVATE_KEY", "GITHUB_APP_PRIVATE_KEY"),
    "oauth_oidc": ("CLIENT_SECRET", "OAUTH_CLIENT_SECRET", "REFRESH_TOKEN", "OIDC_CLIENT_SECRET", "id-token: write"),
    "service_auth": ("API_KEY", "BEARER_TOKEN", "SERVICE_TOKEN", "ACCESS_TOKEN", "MCP_AUTH_TOKEN", "OWNER_TOKEN", "OWNER_PASSWORD"),
    "database": ("DATABASE_URL", "DB_PASSWORD", "POSTGRES_PASSWORD", "SPRING_DATASOURCE_PASSWORD", "REDIS_PASSWORD"),
    "cloud": ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "CLOUDFLARE_API_TOKEN", "CF_API_TOKEN", "AZURE_CLIENT_SECRET", "GOOGLE_APPLICATION_CREDENTIALS"),
    "ai": ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "HIGGSFIELD_API_KEY"),
    "telegram": ("TELEGRAM_BOT_TOKEN", "TELEGRAM_TOKEN", "BOT_TOKEN"),
    "signing_tls": ("SIGNING_KEY", "PRIVATE_KEY", "TLS_KEY", "SSH_PRIVATE_KEY", "JWT_SECRET", "KEYSTORE_PASSWORD"),
}
PROJECTS = (
    "central-mcp-gateway", "github-unified-mcp", "mcp-code-runtime",
    "mcp-dev-workspace", "ci-self-hosted-runner", "certforge", "VagaDeck",
    "jobHunterAgent", "deploy-orchestrator-mcp", "personal-platform-infra",
    "git-authority-platform",
)
# Do not inspect local .env files, key files or secret directories. These exclusions
# also apply to tracked paths; this is a reference inventory, not secret scanning.
EXCLUDES = (
    ":(exclude,glob,icase)**/.env*", ":(exclude,glob,icase)**/*.pem",
    ":(exclude,glob,icase)**/*.key", ":(exclude,glob,icase)**/*.p12",
    ":(exclude,glob,icase)**/*.pfx", ":(exclude,glob,icase)**/*.jks",
    ":(exclude,glob,icase)**/secrets/**", ":(exclude,glob,icase)**/credentials/**",
    ":(exclude,glob,icase)**/node_modules/**", ":(exclude,glob,icase)**/vendor/**",
)

def git(root, *args, stderr=subprocess.DEVNULL):
    # Prevent inherited Git overrides, global/system config and replacement
    # refs from changing snapshot resolution or matching semantics.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ATTR_NOSYSTEM="1", GIT_NO_REPLACE_OBJECTS="1")
    return subprocess.run(["git", "-C", str(root), *args], env=env,
                          stdout=subprocess.PIPE, stderr=stderr,
                          check=False, timeout=60)

def snapshot_counts(root, sha):
    objects = git(root, "rev-parse", "--path-format=absolute", "--git-path", "objects")
    if objects.returncode:
        raise ValueError("object store unavailable")
    object_path = Path(os.fsdecode(objects.stdout).rstrip("\r\n")).resolve()
    if not object_path.is_dir() or "\n" in str(object_path):
        raise ValueError("invalid object store")
    # A fresh bare repository can read immutable objects without consulting
    # the source checkout, its index, info/attributes or local configuration.
    with tempfile.TemporaryDirectory(prefix="cap-inventory-") as tmp:
        isolated = Path(tmp)
        fmt = "sha1" if len(sha) == 40 else "sha256"
        init = git(isolated, "init", "--bare", "--template=", "--object-format=" + fmt)
        if init.returncode:
            raise ValueError("isolated repository initialization failed")
        (isolated / "objects" / "info" / "alternates").write_text(
            object_path.as_posix() + "\n", encoding="utf-8", newline="\n")
        counts = {}
        for category, names in CATEGORIES.items():
            args = [x for name in names for x in ("-e", name)]
            result = git(isolated, "-c", "core.attributesFile=" + str(isolated / "no-attributes"),
                         "grep", "--no-textconv", "-I", "-l", "-z",
                         "-F", *args, sha, "--", ".", *EXCLUDES)
            if result.returncode not in (0, 1):
                raise ValueError("snapshot grep failed")
            counts[category] = sum(bool(x) for x in result.stdout.split(b"\0"))
        return counts

def scan(root, name):
    record = {"project": name, "status": "unavailable", "commit": None, "references": {}}
    if not root.is_dir() or root.is_symlink():
        return record
    try:
        top = git(root, "rev-parse", "--show-toplevel")
        if top.returncode or Path(top.stdout.decode().strip()).resolve() != root.resolve():
            return record
        head = git(root, "rev-parse", "--verify", "HEAD")
        if head.returncode:
            return record
        sha = head.stdout.decode("ascii").strip()
        if len(sha) not in (40, 64) or any(x not in "0123456789abcdef" for x in sha):
            return record
        record["commit"] = sha
        record["references"] = snapshot_counts(root, sha)
        record["status"] = "scanned"
    except (OSError, ValueError, subprocess.SubprocessError):
        record["status"] = "scan-error"
        record["references"] = {}
    return record

def inventory(workspace, home):
    return {"schemaVersion": 1, "method": "fixed-marker-tracked-commit-file-counts",
            "projects": [scan((home if n == "git-authority-platform" else workspace) / n, n)
                         for n in PROJECTS],
            "unknowns": ["live credential values and validity", "provider grants and scopes",
                         "untracked files and runtime configuration", "history and secret scanning",
                         "dynamic names and aliases", "actual usage vs documentation/test references"]}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workspace", required=True, type=Path)
    p.add_argument("--home", required=True, type=Path)
    args = p.parse_args()
    print(json.dumps(inventory(args.workspace, args.home), indent=2))

if __name__ == "__main__":
    main()
