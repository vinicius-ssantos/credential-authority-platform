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
$text = "$(Get-Clipboard -Raw)".Trim()
if (-not $text) { Write-Host "cap-up: copy the unseal share first; the clipboard is empty"; exit 2 }

$paused = @()
$failed = $true
Push-Location $Project
try {
    foreach ($runner in @(docker ps --filter status=running --format '{{.Names}}' | Where-Object { $_ -match $RunnerPattern })) {
        docker pause $runner | Out-Null
        if ($LASTEXITCODE) { throw "cannot pause $runner" }
        $paused += $runner
    }
    $compose = @("--profile", $Profiles)
    if (Test-Path "compose/docker-compose.yml") { $compose += "-f", "compose/docker-compose.yml" }
    if (Test-Path ".env") { $compose += "--env-file", ".env" }
    Set-Content -Path $share -Value $text -NoNewline -Encoding ascii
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
    py -B $cap --name $Name stop
    $stopped = $LASTEXITCODE -eq 0
    Remove-Item $share -Force -ErrorAction SilentlyContinue
    $removed = -not (Test-Path $share)
    Set-Clipboard " "
    # A runner can reach Docker, so it stays paused unless the instance is known to be stopped.
    if ($stopped) { foreach ($runner in $paused) { docker unpause $runner | Out-Null } }
    Pop-Location
}
if (-not $removed) { Write-Host "cap-up: WARNING, the share is still on disk. Delete this file: $share" }
if (-not $stopped) {
    Write-Host "cap-up: WARNING, the instance may still be running. Stop it, then: docker unpause $paused"
}
if (-not ($stopped -and $removed)) { exit 1 }
if ($failed) { exit 1 }
Write-Host "cap-up: done; instance stopped, share file removed, clipboard cleared, runners resumed"
