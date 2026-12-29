<#
One command, on Windows, to recreate Docker Compose services with the secrets their task lists. Run by the owner,
from the project's directory, after copying the unseal share from the password manager:

    powershell -ExecutionPolicy Bypass -File path\to\deploy\cap-up.ps1 SERVICE [SERVICE...]

It pauses running CI runners, unseals, grants for 15 minutes, runs `docker compose up` through `cap run`, and
then, whatever happened, stops the instance, removes the share file and clears the clipboard. It resumes the
runners only if the instance stopped.
#>
param(
    [Parameter(Mandatory = $true, Position = 0, ValueFromRemainingArguments = $true)][string[]]$Service,
    [string]$Dir = "",   # Holds cap.json and, only while running, the share. Default: beside the CAP checkout.
    [string]$Name = "infra",
    [string]$Project = "",   # Default: the current directory.
    [string]$RunnerPattern = "^github-.*runner",
    [string]$Profiles = "*"   # Compose profiles to enable, so that a service in any profile can be named.
)
# $PSScriptRoot is empty inside param() in Windows PowerShell 5.1, so paths are worked out here.
$code = Split-Path -Parent $PSScriptRoot
if (-not $Dir) { $Dir = Split-Path -Parent $code }
if (-not $Project) { $Project = (Get-Location).Path }
# Absolute before Push-Location, or a relative -Dir would mean another folder afterwards.
if (Test-Path $Dir) { $Dir = (Resolve-Path $Dir).ProviderPath }
if (Test-Path $Project) { $Project = (Resolve-Path $Project).ProviderPath }
$cap = Join-Path $PSScriptRoot "cap.py"
$manifest = Join-Path $Dir "cap.json"
$share = Join-Path $Dir "share"
foreach ($needed in $cap, $manifest, $Project) {
    if (-not (Test-Path $needed)) { Write-Host "cap-up: not found: $needed (nothing was changed)"; exit 2 }
}
# Checked before the share is written, by resolved path, as cap.py does for what it is given.
py -B -c "import sys; from pathlib import Path; r, d = (Path(p).resolve() for p in sys.argv[1:]); sys.exit(r == d or r in d.parents)" $code $Dir
if ($LASTEXITCODE) { Write-Host "cap-up: -Dir must be outside the CAP checkout (nothing was changed)"; exit 2 }
if (Test-Path $share) {
    Write-Host "cap-up: $share already exists; it is never overwritten. If an interrupted run left it, delete it (nothing was changed)"
    exit 2
}
$text = "$(Get-Clipboard -Raw)".Trim()
if (-not $text) { Write-Host "cap-up: copy the unseal share first; the clipboard is empty"; exit 2 }

function Running-Runners {
    $names = @(docker ps --filter status=running --format '{{.Names}}')
    if ($LASTEXITCODE) { throw "cannot list the running containers" }
    $names | Where-Object { $_ -match $RunnerPattern }
}

$paused = @()
$late = @()
$failed = $true
$wrote = $false   # Only a share file this run created is removed.
Push-Location $Project
try {
    foreach ($runner in @(Running-Runners)) {
        docker pause $runner | Out-Null
        if ($LASTEXITCODE) { throw "cannot pause $runner" }
        $paused += $runner
    }
    $compose = @("--profile", $Profiles)
    if (Test-Path "compose/docker-compose.yml") { $compose += "-f", "compose/docker-compose.yml" }
    if (Test-Path ".env") { $compose += "--env-file", ".env" }
    New-Item -ItemType File -Path $share -Value $text -ErrorAction Stop | Out-Null   # Fails if it exists.
    $wrote = $true
    py -B $cap --name $Name start --share-file $share
    if ($LASTEXITCODE) { throw "cannot unseal: is the clipboard the share of '$Name'?" }
    $task = py -B $cap --name $Name grant --secrets-from $manifest --hours 0.25
    if ($LASTEXITCODE -or "$task" -notlike "task-*") { throw "grant failed" }
    py -B $cap --name $Name run --task $task --manifest $manifest -- docker compose @compose up -d --force-recreate --no-deps --wait @Service
    if ($LASTEXITCODE) { throw "docker compose failed" }
    $failed = $false
}
catch { Write-Host "cap-up: $_" }
finally {
    # Something else, an autoscaler for one, may have started a runner meanwhile. It cannot be prevented here.
    if ($wrote) {
        try { $late = @(Running-Runners) } catch { $late = @("unknown: $_") }
    }
    py -B $cap --name $Name stop
    $stopped = $LASTEXITCODE -eq 0
    if ($wrote) { Remove-Item $share -Force -ErrorAction SilentlyContinue }
    $removed = -not ($wrote -and (Test-Path $share))
    $cleared = $true
    try { Set-Clipboard " " -ErrorAction Stop } catch { $cleared = $false }
    # A runner can reach Docker, so it stays paused unless the instance is known to be stopped.
    $stuck = @()
    if ($stopped) {
        foreach ($runner in $paused) {
            docker unpause $runner | Out-Null
            if ($LASTEXITCODE) { $stuck += $runner }
        }
    }
    Pop-Location
}
$problems = @()
if (-not $removed) { $problems += "the share is still on disk. Delete this file: $share" }
if (-not $cleared) { $problems += "the clipboard was not cleared. Copy something else now" }
if (-not $stopped) { $problems += "the instance may still be running. Stop it, then: docker unpause $paused" }
if ($stuck) { $problems += "not resumed. Run: docker unpause $stuck" }
if ($late) { $problems += "a runner was running while the instance was: $late. Check what it ran" }
foreach ($problem in $problems) { Write-Host "cap-up: WARNING, $problem" }
if ($failed -or $problems) { exit 1 }
Write-Host "cap-up: done; instance stopped, share file removed, clipboard cleared, runners resumed"
