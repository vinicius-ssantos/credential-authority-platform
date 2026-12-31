# Recreates the owner's pilot with a new GitHub App key, then holds one issue task open. Owner only: it handles
# the App key and the unseal share. See docs/security/pilot-real-use.md. The old instance is destroyed.
param(
    [Parameter(Mandatory)][long]$AppId,
    [Parameter(Mandatory)][long]$InstallationId,
    [Parameter(Mandatory)][string]$Repository,  # ID=OWNER/NAME
    [string]$KeyFile,                           # default: the newest *.private-key.pem in Downloads
    [string]$Dir,                               # where the share waits until saved; default: above the checkout
    [string]$Name = "pilot",
    [string]$RunnerPattern = "^github-.*runner",
    [string]$Cap,
    [switch]$TokenDelivery                      # let your programs receive short-lived read tokens
)
$checkout = Split-Path $PSScriptRoot -Parent
if (-not $Cap) { $Cap = Join-Path $PSScriptRoot "cap.py" }
if (-not $Dir) { $Dir = Split-Path $checkout -Parent }
$share = Join-Path ([IO.Path]::GetFullPath($Dir)) "share-new"

if (-not $KeyFile) {
    $KeyFile = Get-ChildItem (Join-Path $env:USERPROFILE "Downloads") -Filter "*.private-key.pem" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime | Select-Object -Last 1 -ExpandProperty FullName
}
if (-not $KeyFile -or -not (Test-Path -LiteralPath $KeyFile)) { Write-Warning "No App key file. Generate one first."; exit 2 }
if ($Repository -notmatch "^(\d+)=[\w.-]+/[\w.-]+$") { Write-Warning "-Repository must be ID=OWNER/NAME."; exit 2 }
$repositoryId = $Matches[1]
if (Test-Path -LiteralPath $share) { Write-Warning "$share already exists. Save or delete it first."; exit 2 }
if (-not (Test-Path -LiteralPath $Cap)) { Write-Warning "cap.py not found: $Cap"; exit 2 }

$running = @(docker ps --format "{{.Names}}")
if ($LASTEXITCODE -ne 0) { Write-Warning "Docker did not answer. Nothing was changed."; exit 1 }
$runners = @($running -match $RunnerPattern)
if ($runners.Count) {
    docker pause $runners
    if ($LASTEXITCODE -ne 0) { Write-Warning "Could not pause the runners. Nothing else was done."; exit 1 }
}

$code = 1
$created = $false
try {
    py -B $Cap --name $Name destroy --yes
    py -B $Cap --name $Name init --share-file $share --github-app --app-id $AppId --installation-id $InstallationId --key-file $KeyFile --repository $Repository $(if ($TokenDelivery) { "--token-delivery" })
    if ($LASTEXITCODE -ne 0) { throw "init failed" }
    $created = $true
    Remove-Item -LiteralPath $KeyFile
    if (Test-Path -LiteralPath $KeyFile) { Write-Warning "Delete the key file yourself: $KeyFile" }

    Set-Clipboard ((Get-Content -LiteralPath $share -Raw).Trim())
    Write-Host "`nThe NEW unseal share is in the clipboard. Save it in Bitwarden now."
    while ((Read-Host "Type saved when it is stored") -ne "saved") { }
    Remove-Item -LiteralPath $share
    Set-Clipboard " "

    if ($TokenDelivery) {
        py -B $Cap --name $Name grant --repository-id $repositoryId --token contents:read --hours 8
        if ($LASTEXITCODE -ne 0) { throw "grant failed" }
        Read-Host "`nUse the command above in another window. Press Enter here to stop the instance" | Out-Null
    } else {
        py -B $Cap --name $Name grant --repository-id $repositoryId --issues --hours 0.5
        if ($LASTEXITCODE -ne 0) { throw "grant failed" }
        Read-Host "`nSend the task id to the agent. Press Enter here when it is done" | Out-Null
    }
    $code = 0
} catch {
    Write-Warning "$_"
} finally {
    $stopped = $true
    if ($created) {
        py -B $Cap --name $Name stop
        $stopped = $LASTEXITCODE -eq 0
    }
    if (Test-Path -LiteralPath $share) { Write-Warning "The share is still in $share. Save it, then delete the file."; $code = 1 }
    if (-not $stopped) {
        Write-Warning "The pilot did not stop. The runners stay paused: stop it, then docker unpause $runners"
        $code = 1
    } elseif ($runners.Count) {
        docker unpause $runners
        if ($LASTEXITCODE -ne 0) { Write-Warning "Resume them yourself: docker unpause $runners"; $code = 1 }
    }
}
exit $code
