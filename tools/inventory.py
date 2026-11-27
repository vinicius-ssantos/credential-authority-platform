"""Read-only, commit-bound reference counts; never emit source text or paths."""
import argparse
import json
import subprocess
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

def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args],
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          check=False, timeout=60)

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
        for category, names in CATEGORIES.items():
            args = [x for name in names for x in ("-e", name)]
            result = git(root, "grep", "--no-textconv", "-I", "-l", "-z",
                         "-F", *args, sha, "--", ".", *EXCLUDES)
            if result.returncode not in (0, 1):
                record["status"] = "scan-error"
                record["references"] = {}
                return record
            # Count only; filenames and matching lines are never emitted.
            record["references"][category] = sum(bool(x) for x in result.stdout.split(b"\0"))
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
